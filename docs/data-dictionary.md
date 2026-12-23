# Data dictionary

Start with the [original 15 measures](metrics.csv). The tables below describe the added research and workflow records. Files under `reports/` are observed local runs on synthetic data. The eleven examples and eight-method comparison are authored simulations. The HTML file stores a derived snapshot for offline use.

## Units and identifiers

| File or function | One record means | Fields and units |
|---|---|---|
| V4 `fixtures/R*.json` | One controlled case | `id` joins requests locally. `task.kind` selects the numerical contract. `task.data` is the source. `candidate.answer` is the submitted object. `gold_answer` and `intended_label` are trusted test fixtures excluded from prompts. |
| V4 `requests.json`, `runs/*-result.json` | One advisory call | `request_key` links payload, result and trace. `condition` is reference_free or arithmetic_assisted. `prediction` is the decision. `label` is the independent binary reference. `forecast` is P(candidate numerically correct). `runtime_ms` is elapsed milliseconds. |
| V5c `frozen-cases.json`, `frozen-schedule.json` | One task or assigned slot | Task IDs group solver draws. Request IDs distinguish calls. `solver_request` links a reviewer to its draft. `split` is development, heldout or diagnostic. Only heldout slots enter the main comparison. |
| V5c `results/*.json` | One attempt | `schema_valid` describes output usability. `parsed` is null for invalid output. `error` preserves the failure. `independent.status` scores structured solver answers only. `expected` is the calculated reference. |
| `runs/*/trace.json` or December call folders | One local process | `request_seconds` is wall-clock time including local overhead. `gpu_samples` are whole-device snapshots in MiB, percent and watts. `actual_external_usd` excludes compute. Null cost and token counts are unknown. |
| `pilot-20261223/result.json` | Format test | `calls` in execution order. A valid draft may still be wrong. `methods` is empty if preflight failed. The planned comparison ledger was never sent. |
| `compact-20261223/result.json` | One role-specific probe | `index` 0–2 covers the controls, 3 the reused draft. `expected` is computed by rule. `decision` is approve, reject, abstain or null. `seconds` is request time. |
| `aew.workflows.demo()` | One visible business exercise | `inputs` are typed observations. `fields` and `gates` separately evaluate proposed values and requirements. `candidate` and `corrected` are authored. `impact` is hypothetical. See [contracts](workflows.md). |

## Scoring conventions

A known positive is a correct candidate. Approval is the positive decision. A false approval is an incorrect candidate passed. A false rejection is a correct candidate failed. A valid abstention is a deliberate unknown with required evidence. Invalid means no usable response. Neither state counts as a correct or incorrect binary decision. An unknown label is never imputed.

| Measure | Calculation |
|---|---|
| Coverage | Valid binary decisions on known labels divided by all assigned known-label attempts |
| Conditional accuracy | Matches divided by valid binary decisions with known labels |
| Approval precision, recall, F1 | TP/(TP+FP), TP/(TP+FN), 2TP/(2TP+FP+FN) |
| False approval and rejection rates | FP/(FP+TN) and FN/(FN+TP) on scored decisions |
| Wrong and correct release rates | FP/all assigned wrong, TP/all assigned correct. Missing or invalid responses never release under this policy. |
| Brier score | Mean squared difference between probability and the 0/1 reference. Five equal-width bins include 1 in the last bin. Empty bins have null means. |
| Reviewer agreement | Same binary vote among jointly decisive known-label pairs. Cohen’s kappa adjusts for observed marginal vote frequencies. |
| Paired difference | Right minus left per matched attempt, averaged within task and then equally across tasks. Optional bootstrap resamples entire clusters. |
| Median latency | Median observed seconds with a timing count. Simulated calls do not estimate live latency. |

Undefined rates return null. Counts of zero valid decisions describe coverage only. [Analysis plan and uncertainty](study-design.md) and [provider contracts](adapters.md) give additional details.

## December control and routing exports

The [decision audit](../reports/decision-audit-20261223.csv) has one row per historical V4 submission. `case` is its display alias, `family` identifies the task contract and `correct` is the intended binary label verified by separate calculations. `request_a` points to the unassisted request, `request_b` to the arithmetic-assisted request. The seven fields from `unchecked` through `assisted_hybrid` each record one hypothetical action. `release` allows the field, `block` stops it and `refer` requests manual review. These columns share votes and cases. The 84 entries are not independent trials.

The [control table](../reports/controls-20261223.csv) has 27 attempted development calls. The key is `protocol` with one-based `slot`. The original and amended sequences start over at slot 1. Model names are aliases for the binaries in each plan. `role` distinguishes solve, correction, neutral review and author-cued review. `source_value` is blank for missing evidence. `proposal` contains the earlier draft or proposed integer on non-solver calls. A blank observed field means there was no usable response. Literal `null` is the solver's explicit no-answer field. A reviewer can instead return `abstain`. `status` describes parsing and abstention. `control_result` compares a usable response with `expected`. An explicit abstention can pass a missing-evidence control. Seconds include startup and are rounded to six decimals for CSV export.

Each study folder retains a plan, a JSON Lines request journal and a manifest. The plan names the source hashes, model and runtime identities, prompt text, settings, controls and retired schedule. The journal contains only projected inputs, validated final JSON or a failure code, trace fingerprints and measured resources. The original run stopped with `ambiguous_channel`. The later C14 response has valid format and a wrong decision. Its transport error field is empty. Whole-device memory peaks are in MiB. Unknown tokens and costs stay null. [Decision rules and counts](decision-replay.md) give the denominators.
