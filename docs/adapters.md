# Who checks the reviewer?

A refund sign error overstates a payment total by twice the refund. A second approval can send the same error downstream. Run this small, scripted development case to compare eight ways to handle one draft.

```sh
python -m aew.orchestration
python -m unittest discover -s tests -p test_orchestration.py -v
```

The demonstration uses a settled $130 sale, a $12 refund and a $75 pending sale. The draft adds the refund to get $142. The approved contract excludes the pending sale and subtracts the refund to get $118. The author and one additional reviewer deliberately endorse the wrong result. Another reviewer objects. Majority voting still approves. The deterministic rule blocks the draft and a single scripted correction produces $118. This illustrates the routing logic. It supplies no empirical evidence about any model, business loss or recovery rate. The original historical refund example is a separate case.

## What each path measures

Every path shares the same initial solver request. The four review contexts start fresh. A transport must prevent any cross-call conversation state. The self-review condition tells the model it is checking its own answer. Independent review uses the same model with a neutral prompt and no authorship cue. Independent context does not imply statistically independent errors.

| Method | Decision rule |
| --- | --- |
| `single` | Release any structurally valid, answered draft. This is a baseline. |
| `self_review` | Use the author's explicit self-check. |
| `independent` | Use the fresh-context review of the same structured fields. |
| `cross_model` | Use the first additional model's decision. |
| `deterministic` | Recompute all required quantities from typed observations. |
| `hybrid` | Reuse the independent review. Both it and the rule must pass. Any failure blocks. |
| `consensus` | Require two matching binary votes from the neutral same-model reviewer and one or two additional models. Ties and absent quorum go to review. |
| `iterative` | On numerical failure, send the draft values back for one recomputation and run the rule on the new output. No checker answer or error list enters the request. |

Use `disposition` for the initial deterministic result. All method decisions are comparisons only. The runner takes no business action. An unknown decision needs review. A null decision means that path was unavailable. A null error indicator means no paired binary comparison is defined. A missing or malformed draft cannot be approved. `iterative` may change the product, so its truth label refers to the final product.

## Why test both roles?

V5 stopped in development after eight requests. V5b stopped after two. In a separate runtime probe, skipping chat parsing alone still produced a grammar sampler error. A simple ChatML probe passed with a three-field object. V5c then gated only on two valid solver formats and supplied a generation grammar only for solvers. All 24 reviewer responses failed at JSON offset zero. For example, J04 carried an empty reasoning wrapper before the object and a repeated probability key inside it. Removing a prefix would not resolve that ambiguity. Keep those messages invalid and leave reviewer accuracy and calibration undefined.

The development runner now exercises the solver, each reviewer prompt and the correction path before the comparison. The first invalid reply, explicit abstention or transport failure during this format gate stops the sequence. No correctness threshold is used for admission. The runner supplies a schema for **both** roles to native and Ollama adapters, then validates output structure, evidence IDs and consistency. It rejects duplicate keys, extra text, invalid probabilities and conflicting dimensions. An explicit unknown with a reason and no probability is an abstention. The runner never retries a failed call.

This is an engineering smoke test. It does not implement the full future [study protocol](study-design.md). The comparator accepts only two distinct development records. It checks normalized observations and permission manifests but cannot verify how a caller obtained or labeled the records. Keep prior evaluation records sealed against reuse. A future held-out campaign requires independent curation, template separation, pass/fail/abstention controls, counterbalancing, frozen settings and a separate sampling budget.

## Provider contracts

`aew.providers` builds requests and normalizes replies. The workbench supplies **no network transport**. It reads no API keys and provides no provider sign-in or model download. The following contracts were checked against official documentation. Tests use synthetic envelopes. Vendor interoperability, credentials, availability and billable cost remain unverified.

| Adapter | Request and response boundary |
| --- | --- |
| [OpenAI Chat Completions](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create) | `openai` uses developer and user messages, `max_completion_tokens` and one completed text choice. |
| [Anthropic Claude Messages](https://platform.claude.com/docs/en/api/messages/create) | `anthropic` uses a top-level system prompt, `max_tokens` and a single text block with `end_turn`. Pin the API version in an authorized transport. |
| [Grok Chat Completions](https://docs.grok.com/developers/rest-api-reference/inference/chat-completions) | `xai` uses the stateless chat format with system and user messages. The visible output cap does not cap reasoning tokens. |
| [Gemini generateContent](https://ai.google.dev/api/generate-content) | `gemini` uses a model-specific path, system instruction, JSON MIME type and one completed model text part. |
| [Ollama chat](https://docs.ollama.com/api/chat) | `ollama` accepts a tagged local model. Supply an offline transport that checks the exact installed digest and rejects remote models, proxies and redirects. |
| Native Qwen or compatible local models | `native` supplies the system, payload and generation schema separately. A runner must verify the model file and runtime, enforce resource limits and return the raw CLI output in a `text` field. |
| Scripted fixture | `fixture` uses an in-process function. No model is sampled. |

Inspect an outgoing request without credentials, a network or a provider account.

```python
from aew.providers import Provider, build_request
from aew.orchestration import REVIEW, review_schema
from aew.generated_study import judge_payload
from aew.schema import digest

data = {"rows": [
    {"kind": "sale", "currency": "USD", "settled": True, "amount": 130},
    {"kind": "refund", "currency": "USD", "settled": True, "amount": 12},
    {"kind": "sale", "currency": "USD", "settled": False, "amount": 75},
]}
task = {"kind": "revenue", "data": data, "governance": {
    "classification": "synthetic", "permission": "approved", "data_sha256": digest(data),
}}
draft = {"net_usd": 142, "included_rows": 2, "excluded_rows": 1}
payload = judge_payload(task, draft)
request = build_request(Provider("openai", "fixture-only"), REVIEW, payload, review_schema())
print(request.path, sorted(request.body))
```

### Integrating an authorized transport

Call `run(preflight, case, solver, transport, reviewers=(), reference=None)` from `aew.orchestration`. Each record wraps the task shown above as `{"split": "development", "task": task}`. Use a distinct dataset for preflight. The six supported numerical contracts are defined in `aew.blinded_ds.CONTRACTS`. The eleven broader workflow fixtures have their own deterministic evaluator.

* `solver` and up to two additional reviewers are immutable `Provider` settings. Use separately pinned versions and check for aliases to the same underlying model. Reject unavailable settings instead of silently switching to another model. Null temperature or seed means the setting was omitted. The inherited default cap of 512 requested output tokens preserves the earlier development bound. It has not been optimized. Provider token definitions and model support vary.
* `transport(request)` receives a detached request with `provider`, `system`, `payload`, `schema`, `path` and `body`. Return the decoded vendor envelope, or a dictionary containing `text`, `model` and optional `input_tokens` and `output_tokens` for native or scripted calls. Validate response size before decoding. Raise an `OSError`, `RuntimeError` or `ValueError` on transport failure to stop further calls and retain the error type. The transport owns authorization, endpoint restrictions, timeouts, accounting and a private append-only evidence store. Never log authorization headers. The evaluator accepts one completed text response and excludes tool calls and multi-block responses.
* `reference` is an optional independently curated answer dictionary. It never reaches a model. Without it, AI-only comparisons use the deterministic rule as their label and policies that use the same rule have unknown truth to avoid circular scoring. The numerical comparison uses the inherited absolute tolerance of 0.000001. This finite-field check cannot establish general accuracy or evaluate arbitrary prose. A discrepancy between reference and rule needs human adjudication.

## Reading a trace

A run uses at most twice the sum of four and the number of additional reviewers. The ceiling is twelve calls including development preflight. Each method lists zero-based indices into `calls`. Count each trace once for total resources. Summing per-method times double-counts shared work. `transport_seconds` excludes preflight and deterministic processing. The scripted duration measures Python overhead only.

Request, prompt, response and reference fingerprints use the project's SHA-256 of canonical JSON. String fingerprints include JSON quoting and escaping. These differ from raw file hashes. The trace retains normalized decisions or numeric answers, elapsed transport seconds, requested configuration, reported model when available, Python and OS family. The caller must retain actual prompts, wire captures, model digests, runtime details and any metering separately. Frozen prompt constants live in `aew.generated_study` and `aew.orchestration`.

Local native and scripted calls assume zero external spend under their offline contract. Missing consumption stays null. Token fields are provider-specific counts and may omit cache or reasoning usage. Reported identifiers and usage are declarations from the transport. They do not establish billing, complete resource cost, model identity or independence.

## Later control study

The [two-model protocol](paired-study-plan.md) uses a different, single-field contract. It checks both roles and both models against known outputs before any evaluation. The [one amendment](paired-amendment.md) constrained both roles and models to a shared grammar. The first attempt returned an unusable GPT-OSS control. The amended attempt returned a usable but incorrect approval. No evaluation panel ran. See [the stopped controls and separate decision replay](decision-replay.md). The three-vote scripted consensus above and two-vote prospective consensus have different quorums.
