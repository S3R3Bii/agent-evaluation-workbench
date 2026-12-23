# Two local models, one release decision

**Protocol 1 · 23 December 2026 · exploratory engineering study**

Would a second model prevent a wrong submission from reaching a business system while allowing correct work to proceed? The main comparison pairs the neutral same-model review with that same vote plus a deterministic check. Both use the identical generated draft. Requiring an additional pass cannot increase approvals. Count losses of correct releases as well as prevented errors. This finite study is deliberately smaller than the separately [proposed confirmatory study](study-design.md). There is no independent human adjudication or new claim about a deployment population.

## Freeze and scope

1. Commit this plan before generating study inputs. Pin the generator, scorer, orchestration, prompts, framing parser, inference wrapper, model files and native executable before launch. Save the seed, task records, control inputs, random order, slot schedule and source digests in a new directory. A new random seed is drawn once, after the code is fixed. The inputs can then be regenerated from it. Preserve failed attempts. No silent restart, adaptive tuning or repair of rejected responses.
2. Use only the existing offline Windows runtime and two existing GGUF files. No network transport, service, tool calls, submitted code execution, downloads or third-party data. Each request starts a new process. Reuse earlier context, sampling and maximum output settings for comparability within this engineering environment. Use temperature 0.2, seed 31031, context 4096, eight threads and a 512-token maximum. The settings have not been tuned. Record effective configuration differences. Qwen uses the existing ChatML compatibility flags and a compact JSON grammar. GPT-OSS uses its native template without a generation grammar. These are different systems, so an observed difference cannot be attributed solely to model weights.
3. Use a new, strict prospective parser. Remove the runtime banner, one corroborated prompt echo and the terminal performance footer. For the native GPT-OSS template only, separate one complete, unambiguous CLI non-final channel from its final answer. Quarantine the non-final text locally. Require one bare JSON object, no duplicate keys or extra fields. No search for plausible JSON inside prose. An invalid reply has no vote and is never an abstention. No historical judgments will be reparsed under this rule.
4. Gate on a distinct, trivial development contract with a known integer, its correction and a missing-data example. Require both solvers to answer and correct the trivial case and abstain for missing input. Require each review prompt on each model to approve a match, reject a mismatch and abstain on absent evidence. Each model has nine development calls. Stop on any failed control, preserve the receipt and do not open evaluation. The underlying templates, ground truth and random schedule do not depend on any development response.
5. Cap the run at 210 completed or attempted requests, 45 seconds per process and 2,400 cumulative seconds of request time. Check idle workload and available GPU memory before each native request. Short bounded waits for readiness can occur before a launch. A process error, timeout, unavailable device or failed integrity check stops inference. A format failure on evaluation is recorded without retry. Missing downstream calls are explicit in replay. Never stop on a favorable or unfavorable performance estimate.

## Units and cases

Four synthetic business families cover packing, inventory, customer service and billing. Each has two simple and two compound cases. Simple contracts use one aggregation. Compound contracts add a transformation or conditional business rule. Draw two fresh independent record sets per family and complexity. Reject duplicate canonical observations and keep development and evaluation templates disjoint. The primary rule is implemented in Python. A separately expressed, fixed SQLite calculation supplies reference values. Both share the same task author. Require agreement before launch. The SQLite query is selected by trusted code and never read from a candidate.

Both models solve each of the 16 tasks. That yields 32 potential drafts, with at most five calls per draft. Use each draft in three fresh review contexts. The first prompt identifies the reviewer as the author. The other two prompts are neutral, one per model. Randomize model and reviewer order before inference. A self-review is an authorship cue in a fresh context, without access to the original conversation. Do not send IDs, labels, solver metadata, reference answers, filenames, hidden provenance or outcome text. Do not send an invalid or missing draft for review.

A separate diagnostic panel uses one constructed candidate per task, one correct and one deliberately wrong within each family and complexity. Both models see identical inputs in neutral contexts. The wrong candidate is one integer unit away. Its purpose is to ensure both classes occur irrespective of solver quality. The two panels share tasks. They must never be pooled or counted as independent sampling units. All generated, constructed and historical inputs become visible after the study and must not be reused as new evidence.

## Policies and estimands

| Policy | Release rule on generated drafts |
|---|---|
| Single | Release a valid integer draft without review. |
| Self-review | Require approval by the author-cued reviewer. |
| Independent context | Require the neutral same-model vote to approve. Statistical independence is not presumed. |
| Cross-model | Require approval by the neutral other model. |
| Deterministic | Release only a match to the Python rule. |
| Hybrid | Require the neutral same-model approval and a match to the Python rule. |
| Consensus | Both neutral reviewers must approve. Two rejections block. Other combinations refer. |
| Iterative | For a valid rule mismatch only, ask the author to recompute once from the record and previous number. Verify the returned field again. No answer key is supplied. |

A failed mandatory check blocks. Missing evidence, abstention, invalid output and disagreement without a quorum refer to a human. The single, AI-only and consensus policies are counterfactual routing comparisons. No business action is taken. Evaluate every release against the separate SQLite reference. For corrections, score the final field rather than the original. Include all planned tasks in denominators for workflow outcomes on a complete run. Conditional reviewer scores use only jointly labeled, valid binary decisions. Report their coverage and distribute missingness by cause.

Use task-level paired comparisons, retaining both solver drafts inside their task and reporting leave-one-family-out sensitivity. Describe observed differences, counts and denominators. No population confidence interval, significance test or model ranking is planned for these four selected families. Report correct and wrong releases, blocked and referred cases, latency, model calls, completion, correction attempts and outcomes, complexity, reviewer disagreement and calibration eligibility. Compact votes have no probability field. Brier scores and calibration curves therefore remain unavailable for this study. The historical V4 analysis is separate.

Resource totals count each physical request once. Policy-level call totals may overlap. Include measured process time, whole-device samples where available and observed external spend. Mark unobserved token totals and actual electricity or computation costs unknown. A recorded control failure is an engineering result, never evidence of model inaccuracy on unseen tasks.
