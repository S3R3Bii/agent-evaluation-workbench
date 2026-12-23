# When should a workflow stop for review?

**Prospective protocol · 23 December 2026 · development only**

An extra reviewer is useful if it prevents wrong releases while keeping correct work moving. A reviewer that returns unreadable messages can make a system appear safe by stopping everything. Track both risks separately. This proposal precedes the new business examples. Those examples are visible development fixtures. No new confirmatory sample has been drawn, registered or funded.

## Two experiments with different questions

1. **Decision study.** Give each method the *same* frozen candidate. The primary comparison is an independent AI review alone (left) versus its decision with an independent deterministic veto (right). Among adjudicated wrong candidates, compare the probability of release per assigned attempt. Any missing, malformed or abstaining response routes to manual review. Record correct releases among all adjudicated correct candidates as a required countermeasure. A reduction in wrong releases alone cannot establish utility. A veto can only remove approvals by construction. Evaluate its coverage and false blocks, and never let the veto algorithm supply its own ground truth.
2. **Workflow study.** Compare unreviewed execution, self-review, fresh-context independent review, a different model as reviewer, deterministic validation, review plus gates, consensus and one correction followed by fresh verification. Pair on task and initial solver generation. Judge the *final* product independently after any correction. Compare wrong release, correct completion, referrals, time and resources per assigned task. Changes to the product break candidate-level pairing. Do not interpret post-correction differences as reviewer agreement.

All other comparisons are exploratory. Freeze the consensus quorum, referral policy, correction budget and exact model identities before any run. Match initial solver outputs and cache the same reviewer call for a veto comparison. Allocate independent contexts, counterbalance order with a recorded shuffle seed and track reuse of a call once in resource totals. Distinguish simulated routing tests from model experiments.

## Sampling and controls

- Have a separate curator draw fresh, authorized synthetic tasks from documented generators. Stratify by domain and preassigned complexity. Simple tasks need a single operation, compound tasks multiple transformations or a join, dependent tasks sequential workflow state. Include missing inputs, unsupported claims, permission conflicts, tool failures and plausible wrong answers. Maintain a separate panel of deliberately indeterminate cases to test abstention. Artificial balance cannot estimate production prevalence or savings.
- Group related templates, paraphrases, shared source records and seeds before splitting. Hold out whole groups. Deduplicate semantic variants and exact hashes across every development asset and historic run. Use only development tasks to select prompts, budgets, thresholds and error handling. Seal held-out records, independent reference computations and adjudication rules outside model inputs. Blind two adjudicators to arm, reconcile differences with a third and retain unresolved labels as unknown.
- Before inference, freeze and hash the split manifest, model versions, prompts, sampling settings, seeds, schedule, parsers, stopping rule and code. Permit only task-relevant values on the wire. Change label-correlated identifiers and metadata in a negative control and require byte-identical model inputs. Audit actual transport on development cases. Never execute submitted code.
- Require valid end-to-end development responses for both roles, including pass, fail and explicit abstention probes, before opening evaluation. If a role fails, retain the evidence and stop. No post-hoc parsing, retries, optional stopping for favorable results or tuning on exposed cases. Preallocate all slots and retain missing or failed attempts with a cause. Only a separately authorized run with available resources can proceed.

## Analysis plan

Use one independent candidate per task for primary planning. Record every repeated generation and reviewer draw under that task. Pair by task and matched attempt, average differences within task first and weight tasks equally. For shared generators, resample entire independent template groups with both arms and all repeats intact. A two-sided percentile interval uses 10,000 resamples and seed 9483 for reproducibility. Use leave-one-group-out sensitivity for tiny convenience samples. Such ranges do not support population inference. Examine scenario mix before generalizing. Report results by complexity, family and error type without fishing for significant subgroups.

Positive means candidate correct. Report counts, coverage and approval precision, recall, F1, accuracy, false approvals per wrong decision and false rejections per correct decision on valid binary decisions with known labels. Report unconditional release per assigned known-label attempt separately. Use explicit abstention only for schema-valid refusal. Invalid responses do not count as abstentions or zeros in reviewer accuracy. A missing reference is distinct from a deliberately unanswerable task. Report Brier error and the fixed five reliability bins on eligible probability forecasts, with bin counts. Compare paired decisions using raw agreement and Cohen’s kappa. Kappa is undefined when chance agreement is one. Report missingness for every comparison. Median latency and known external charges accompany counts. Unknown token, energy or local costs remain unknown.

## Feasibility before launch

A proposed smallest effect worth detecting is ten percentage points, or one fewer release per ten wrong candidates. This is a planning choice awaiting stakeholder review. For a two-sided 5% test with 80% power, assume paired binary disagreement probability q and absolute difference d. The paired difference takes values −1, 0 and 1, with variance q − d². A normal approximation uses

    n = ceil((1.960 √q + 0.842 √(q − d²))² / d²)

Using full normal quantiles and d = 0.10, disagreement assumptions of 20%, 30% and 40% imply approximately 155, 234 and 312 independent wrong-candidate pairs. These are sensitivity scenarios for general paired comparisons. For a perfectly nested veto, disagreement equals the effect. Under that directional alternative, an exact two-sided paired sign test needs at least six discordances all in one direction. Plan separately for correct releases and validate the final design by simulation with development estimates of dependence and attrition before launch. An equally sized correct panel doubles candidate count. Repeated generations do not buy independent tasks. No available budget or effect is implied by these calculations. If resources fall short, label the run exploratory.

## Historical boundary

V3 identifiers carried label information. V4 replaced those identifiers and evaluated controlled candidates. V5c produced no valid held-out reviews. The old per-family agreement fields count unsuccessful calls against known labels and cannot estimate reviewer accuracy. Preserve the failed runs. The new design cannot retroactively turn any of these studies into a confirmatory trial.

## Reproduce the planning calculations

Run these examples in Python from the repository root. They use synthetic assumptions, with no calls to a provider.

```python
from aew.statistics_lab import nested_veto_size, paired_sample_size

print(nested_veto_size(effect=.10))                        # 78
print(paired_sample_size(effect=.10, discordance=.30))     # 234
```

For the veto scenario, six same-direction discordances would cross the conventional two-sided paired sign threshold under the exchangeable null (2 / 64). With a ten-point veto effect and no opposite-direction changes, the chance of observing at least six discordances reaches 80.42% at 78 independent wrong cases, up from 79.41% at 77. This conservative planning calculation does not validate the release policy. A strict veto makes the direction mechanical. The proportion of correct work blocked and the absolute size of the improvement matter more than a directional test. Under the illustrative balanced design, 78 wrong plus 78 correct candidates need 156 reviewer requests if calls are reused and each case is reviewed once. That budget excludes solver calls, diagnostics and repeated generations. It provides no precision guarantee for rare harms on the correct panel. Confirm a tolerable false-block margin with stakeholders before sizing that panel.

## Analysis interface

Create one `Observation` per assigned slot in each arm, pairing by `task` and `attempt`. Supply `pass`, `fail` or `unknown` as independent truth. Map a schema-valid refusal to `abstain` and any missing or unusable response to `invalid`. An optional `error` label records its cause. A binary verdict may include the probability that the *candidate* was correct. Store only measured request seconds and external charges. Reserve `None` for missing values.

Use `summarize(rows)` for pooled counts and rates. Coverage is the fraction of known-label slots with binary decisions. Unconditional release rates assume fail-closed handling of every non-decision and describe the corresponding policy, even when applied retrospectively. Use `stratify(rows)` for complexity and `stratify(rows, "family")` for domain. Use `paired(left, right, cluster="family", endpoint="wrong_release")` for task-weighted changes, replacing the endpoint with `correct_release` for the required countermeasure or `accuracy` for jointly decisive cases. Report paired accuracy separately from release rates, as missing decisions can differ by arm. The paired counts, agreement and kappa describe attempts. Only the difference statistic and its sensitivity analysis average within task. Intervals are off by default. Set `infer=True` only when the independent-cluster sampling design warrants it. The 1,000-draw minimum guards against extremely coarse percentile estimates. The exact veto planner bounds effects below by 0.0001 to constrain computation. Neither numerical bound is a business threshold.
