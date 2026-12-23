"""Prospective, strict two-model protocol. No historical answer goes through this parser."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from .paired_cases import (MODELS, PROMPTS, bounded, cases, control_slots, message, reference,
                           rule, schedule, schema)
from .schema import ROOT, digest, load

SEED = 31031
MAX_CALLS = 210
MAX_SECONDS = 2400
SOURCES = ("aew/paired_cases.py", "aew/paired_study.py", "scripts/run_paired_study.py",
           "scripts/run_local_pilot.py", "aew/generated_study.py", "aew/generated_study_compatible.py",
           "aew/native_judge.py", "aew/schema.py", "docs/paired-study-plan.md")
METHODS = ("single", "self_review", "independent", "cross_model", "deterministic", "hybrid",
           "consensus", "iterative")
FOOTER = re.compile(r"\n\[ Prompt: [0-9.]+ t/s \| Generation: [0-9.]+ t/s \]\s+Exiting\.\.\.\s*\Z")
START, END = "[Start thinking]", "[End thinking]"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pins():
    return {file: sha((ROOT/file).read_bytes()) for file in SOURCES}


def insist(ok, label):
    if not ok:
        raise ValueError(label)


def extract_final(raw, model, payload):
    """Recognize a single fixed native frame, not the first JSON-looking substring."""
    insist(model in MODELS and len(raw) < 100_000, "transport")
    insist(raw.count("\n> ") == 1, "prompt_count")
    _, body = raw.split("\n> ")
    echo, nl, body = body.partition("\n")
    expected = json.dumps(payload, ensure_ascii=True, sort_keys=True, allow_nan=False)
    truncated = echo.endswith(" ... (truncated)")
    prefix = echo.removesuffix(" ... (truncated)")
    insist(nl and (echo == expected or
                  (truncated and 200 <= len(prefix) < len(expected) and expected.startswith(prefix))),
           "prompt_mismatch")
    terminal = FOOTER.search(body)
    insist(terminal is not None and body.count("[ Prompt:") == 1, "footer")
    body = body[:terminal.start()].strip()
    has_channel = START in body or END in body
    if has_channel:
        insist(model == "gpt_oss" and body.startswith(START + "\n")
               and body.count(START) == body.count(END) == 1
               and "\n" + END + "\n" in body, "ambiguous_channel")
        body = body.split("\n" + END + "\n", 1)[1].strip()
    insist(0 < len(body) <= 500, "response_size")
    return body, has_channel


def parse(text, role):
    def exact(pairs):
        insist(len(pairs) == 1, "field_count")
        return dict(pairs)

    try:
        obj = json.loads(text, object_pairs_hook=exact)
    except (json.JSONDecodeError, RecursionError):
        raise ValueError("invalid_json") from None
    name = schema(role)["required"][0]
    insist(type(obj) is dict and set(obj) == {name}, "wrong_field")
    value = obj[name]
    if name == "answer":
        insist(value is None or bounded(value), "integer_required")
    else:
        insist(value in ("approve", "reject", "abstain"), "invalid_vote")
    return value


def decode(raw, model, role, payload):
    # Never copy free prose or non-final text into the distributable record.
    try:
        text, channel = extract_final(raw, model, payload)
        value = parse(text, role)
    except ValueError as exc:
        return {"status": "invalid", "error": str(exc), "final": None, "value": None, "channel": None}
    abstained = value is None or value == "abstain"
    return {"status": "abstain" if abstained else "valid", "error": None,
            "final": text, "value": value, "channel": channel}


def design(seed):
    records = cases(seed)
    return dict(protocol=1, seed=seed, cases=records, blocks=schedule(records, seed),
                controls=control_slots(), prompts=PROMPTS, source_sha256=pins(),
                settings=dict(seed=SEED, max_calls=MAX_CALLS, max_request_seconds=MAX_SECONDS,
                              context=4096, output_limit=512, cpu_threads=8, temperature=0.2,
                              per_call_timeout=45, external_usd=0, input_tokens=None,
                              output_tokens=None, total_cost_usd=None))


def request(task, phase, key, model, role, proposed=None):
    payload = message(task, role, proposed)
    prompt = json.dumps(payload, ensure_ascii=True, sort_keys=True, allow_nan=False)
    return dict(phase=phase, key=key, model=model, role=role, payload=payload,
                prompt_sha256=sha(prompt.encode()), system_sha256=sha(PROMPTS[role].encode()),
                grammar_sha256=digest(schema(role)) if model == "qwen" else None)


def verdict(call):
    if call is None or call["status"] != "valid":
        return "refer"
    return "release" if call["value"] == "approve" else "block"


def score(task, row):
    """Score all counterfactual routes without granting the evaluator release authority."""
    calls = row["calls"]
    first = calls.get("solve", {}).get("value")
    truth = reference(task["family"], task["complexity"], task["source"])
    gate = rule(task["family"], task["complexity"], task["source"])
    insist(truth == gate == task["answer"], "reference_disagreement")
    if row["origin"] == "constructed":
        return {"answer": task["constructed"], "correct": task["constructed"] == truth,
                "votes": {m: verdict(calls.get(m)) for m in MODELS}}
    check = "refer" if first is None else "release" if first == gate else "block"
    same, other = (verdict(calls.get(k)) for k in ("same", "other"))
    combined = ("block" if "block" in (check, same) else
                "release" if check == same == "release" else "refer")
    final = calls["correct"]["value"] if "correct" in calls else first
    correction = "refer" if final is None else "release" if final == gate else "block"
    paths = {
        "single": ("release" if first is not None else "refer", []),
        "self_review": (verdict(calls.get("self")), ["self"]),
        "independent": (same, ["same"]),
        "cross_model": (other, ["other"]),
        "deterministic": (check, []),
        "hybrid": (combined, ["same"]),
        "consensus": (same if same == other else "refer", ["same", "other"]),
        "iterative": (correction, ["correct"]),
    }
    result = {}
    for name, (action, roles) in paths.items():
        answer = final if name == "iterative" else first
        needed = [calls[k] for k in ["solve", *roles] if k in calls]
        result[name] = dict(action=action, correct=None if answer is None else answer == truth,
                            answer=answer, calls=[c["slot"] for c in needed],
                            seconds=sum(c["seconds"] for c in needed))
    return {"answer": first, "correct": None if first is None else first == truth, "methods": result}


class TransportStop(Exception):
    """An infrastructure failure ends the run. The physical attempt stays in the journal."""


def run(plan, receive, controls_only=False):
    for n, c in enumerate(plan["controls"], 1):
        req = request(c, "control", f"C{n:02}", c["model"], c["role"], c["proposed"])
        call = receive(req)
        valid = "abstain" if c["expected"] in (None, "abstain") else "valid"
        if call["status"] != valid or call["value"] != c["expected"]:
            return {"status": "failed_control", "at": req["key"], "rows": []}
    if controls_only:
        return {"status": "controls_passed", "rows": []}
    tasks = {t["id"]: t for t in plan["cases"]}
    rows = []
    for block in plan["blocks"]:
        t = tasks[block["task"]]
        author = block["origin"]
        key = t["id"] + "/" + author
        calls = {}
        row = {"task": t["id"], "family": t["family"], "complexity": t["complexity"],
               "origin": author, "reference": t["answer"], "calls": calls}
        if author == "constructed":
            draft = t["constructed"]
            for name in block["order"]:
                model = MODELS[int(name == "other")]
                calls[model] = receive(request(t, "diagnostic", key+"/"+model, model, "neutral", draft))
        else:
            calls["solve"] = receive(request(t, "generated", key+"/solve", author, "solve"))
            draft = calls["solve"]["value"]
            if draft is not None:
                peer = MODELS[1-MODELS.index(author)]
                for name in block["order"]:
                    reviewer = peer if name == "other" else author
                    role = "self" if name == "self" else "neutral"
                    calls[name] = receive(request(t, "generated", key+"/"+name, reviewer, role, draft))
                if draft != rule(t["family"], t["complexity"], t["source"]):
                    calls["correct"] = receive(request(t, "generated", key+"/correct", author, "correct", draft))
        row.update(score(t, row))
        rows.append(row)
    return {"status": "complete", "rows": rows}


def read_journal(folder):
    folder = Path(folder)
    records = [json.loads(x) for x in (folder / "calls.jsonl").read_text("utf8").splitlines()]
    return records


def verify_attempt(req, call, position):
    insist(call["request"] == req and call["slot"] == position, "call_order_or_payload")
    insist(isinstance(call["seconds"], (int, float)) and 0 <= call["seconds"] < 120,
           "request_timing")
    insist(call["external_usd"] == 0, "external_cost")
    if call["status"] in ("invalid", "transport_error"):
        insist(call["value"] is None and call["final"] is None and call["error"], "invalid_slot")
    else:
        value = parse(call["final"], req["role"])
        state = "abstain" if value in (None, "abstain") else "valid"
        insist(call["status"] == state and value == call["value"], "vote_drift")


def replay(folder):
    """Verify the frozen schedule against a sanitized journal, reconstruct every policy."""
    folder = Path(folder)
    manifest = load(folder/"manifest.json")
    for file in ("plan.json", "calls.jsonl"):
        insist(sha((folder/file).read_bytes()) == manifest[file], "digest_"+file)
    plan = load(folder/"plan.json")
    insist(plan["study"] == design(plan["study"]["seed"]), "design_drift")
    calls = read_journal(folder)
    cursor = iter(calls)
    pos = 0

    def get(req):
        nonlocal pos
        pos += 1
        c = next(cursor, None)
        insist(c is not None, "missing_slot")
        verify_attempt(req, c, pos)
        if c["status"] == "transport_error":
            raise TransportStop
        return c

    try:
        result = run(plan["study"], get)
    except TransportStop:
        result = {"status": "transport_stop", "rows": []}
    insist(pos == len(calls) == manifest["attempts"] <= MAX_CALLS, "attempts")
    insist(result["status"] == manifest["status"], "status")
    result.update(calls=calls, study=plan["study"], runtime=plan["runtime"])
    return result
