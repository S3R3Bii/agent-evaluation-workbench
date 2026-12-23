"""Stateless provider codecs. Nothing here reads keys, opens sockets or starts models."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .checks import PII
from .schema import ValidationError


@dataclass(frozen=True)
class Provider:
    name: str
    model: str
    temperature: float | None = None
    seed: int | None = None
    max_tokens: int = 512

    def __post_init__(self):
        if self.name not in {"openai", "anthropic", "xai", "gemini", "ollama", "native", "fixture"}:
            raise ValidationError("Unknown provider")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,119}", self.model):
            raise ValidationError("Supply a bare model identifier")
        if self.name == "ollama" and (":" not in self.model or "cloud" in self.model.lower()):
            raise ValidationError("Only tagged local models are eligible")
        if type(self.max_tokens) is not int or not 32 <= self.max_tokens <= 4096:
            raise ValidationError("Output token limit outside policy")
        if self.temperature is not None and (
            type(self.temperature) not in (float, int) or not 0 <= self.temperature <= 1
        ):
            raise ValidationError("Temperature outside policy")
        if self.seed is not None and (
            self.name not in {"native", "ollama", "fixture"}
            or type(self.seed) is not int or not 0 <= self.seed < 2**31
        ):
            raise ValidationError("Seed must be supported by this local adapter")


@dataclass(frozen=True)
class Request:
    provider: Provider
    system: str
    payload: dict
    schema: dict
    path: str | None
    body: dict


def build_request(provider, system, payload, schema):
    """Encode a single, text-only, stateless call. Never attach an answer key or run ID."""
    content = json.dumps(payload, sort_keys=True, allow_nan=False)
    if len(content) > 14000 or len(system) > 10000 or PII.search(content):
        raise ValidationError("Payload outside approved scope")
    user = {"role": "user", "content": content}
    sampling = {} if provider.temperature is None else {"temperature": provider.temperature}
    limit = provider.max_tokens
    name = provider.name
    model = provider.model
    if name == "gemini":
        path = f"/v1beta/models/{model}:generateContent"
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": content}]}],
            "generationConfig": {"maxOutputTokens": limit, "responseMimeType": "application/json",
                                 **sampling},
        }
    elif name == "anthropic":
        path = "/v1/messages"
        body = {"model": model, "system": system, "messages": [user], "max_tokens": limit,
                **sampling}
    elif name in {"openai", "xai", "ollama"}:
        role = "developer" if name == "openai" else "system"
        messages = [{"role": role, "content": system}, user]
        body = {"model": model, "messages": messages, "stream": False}
        if name == "ollama":
            path = "/api/chat"
            options = {"num_predict": limit, **sampling}
            if provider.seed is not None:
                options["seed"] = provider.seed
            body.update(format=schema, options=options, keep_alive=0)
        else:
            path = "/v1/chat/completions"
            body.update(max_completion_tokens=limit, **sampling)
    else:
        # A native runner receives the exact schema separately for constrained decoding.
        path, body = None, {}
    return Request(provider, system, payload, schema, path, body)


def _only(items):
    if not isinstance(items, list) or len(items) != 1 or not isinstance(items[0], dict):
        raise ValidationError("Expected exactly one assistant completion")
    return items[0]


def extract_text(provider, response, trace):
    """Retain available usage even when a completion was truncated or malformed."""
    if not isinstance(response, dict):
        raise ValidationError("Invalid transport envelope")
    name = provider.name
    version = response.get("modelVersion" if name == "gemini" else "model")
    if isinstance(version, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._:/-]{0,159}", version):
        trace["reported_model"] = version
    usage = response.get("usage", {})
    keys = ("input_tokens", "output_tokens")
    if name in {"openai", "xai"}:
        keys = ("prompt_tokens", "completion_tokens")
    elif name == "gemini":
        usage = response.get("usageMetadata", {})
        keys = ("promptTokenCount", "candidatesTokenCount")
    elif name in {"ollama", "native", "fixture"}:
        usage = response
        if name == "ollama":
            keys = ("prompt_eval_count", "eval_count")
    if isinstance(usage, dict):
        for key, source in zip(("input_tokens", "output_tokens"), keys):
            count = usage.get(source)
            if type(count) is int and count >= 0:
                trace[key] = count
    if response.get("error") is not None:
        raise ValidationError("Provider error")
    if name in {"openai", "xai", "ollama"}:
        if name == "ollama":
            if response.get("done") is not True or response.get("done_reason") != "stop":
                raise ValidationError("Incomplete local response")
            message = response["message"]
        else:
            choice = _only(response["choices"])
            if choice.get("finish_reason") != "stop":
                raise ValidationError("Incomplete response")
            message = choice["message"]
        if (message.get("role") != "assistant" or message.get("refusal")
                or message.get("tool_calls") or message.get("function_call")):
            raise ValidationError("Expected assistant text")
        text = message["content"]
    elif name == "anthropic":
        block = _only(response["content"])
        if (response.get("stop_reason") != "end_turn" or response.get("role") != "assistant"
                or block.get("type") != "text"):
            raise ValidationError("Expected one completed text block")
        text = block["text"]
    elif name == "gemini":
        candidate = _only(response["candidates"])
        if candidate["finishReason"] != "STOP" or candidate["content"].get("role") != "model":
            raise ValidationError("Incomplete model response")
        part = _only(candidate["content"]["parts"])
        if part.get("thought") or set(part) - {"text", "thoughtSignature", "thought"}:
            raise ValidationError("Expected final text")
        text = part["text"]
    else:
        text = response["text"]
    if not isinstance(text, str) or not 0 < len(text) <= 65536:
        raise ValidationError("Empty or oversized model output")
    return text
