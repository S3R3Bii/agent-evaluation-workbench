# Evidence audit and reproduction notes

**23 December 2026 · version 0.3.0 · local release candidate**

The priority was to find out whether a usable decision reached the workflow at all. Success requires a fresh replay of captured outputs, no change to frozen evidence, separation of development and evaluation, distinct invalid and abstention outcomes, reproducible examples, a legible offline reader and a separately tested distribution with no private material. A failed experiment is an acceptable research result.

## What survived the pause

The canonical main branch had no remote and ended at `1e90968`. Its 1,086 pending paths included the October pause note, modified analysis, V5c sources, logs, unfinished report and corrected handoff. Checkpoint `d9b40e6` retained their bytes locally, including existing line endings. No Desktop snapshot was edited. The reviewed 358-member archive matched both the canonical corrected bundle and the Desktop review tree. Its SHA-256 was `20f265dba9ed6a0570d2448d1954eadfc221c41fa3e8588d6aee9893f9cd535f`.

An inventory covered the code, tests, scripts, protocols, receipts, reports and archived copies. The historical V4 receipt records 125 tests, 72 metadata substitutions and 24 corroborated prompt prefixes. The revised baseline ran 139 tests on Python 3.10.11 before new work. These are software checks. The [15 original measures](metrics.csv) remain separate from the new workflow fields.

## Interpret the versions separately

- The six-case numerical pilot had two false approvals. V2's revised rubric rejected all 12 outputs, including six correct ones. V3 exposed label-correlated identifiers and gave its assisted condition checker verdicts. None of these results establishes independent judge performance.
- V4 compared the same 12 authored submissions across two conditions, one per case per condition. The model saw typed records and answers without IDs, arbitrary prose, labels, ordering metadata or checker verdicts. Only the assisted condition saw arithmetic intermediates. V4 has truncated echo evidence, not a complete live prompt capture. The R10 correction is preserved in the historical report. Replaying V4 verifies the frozen canonical JSON digests, individual result and trace records, SQL/Decimal or algebra calculations, specified answers and outcome counts.
- V5 and V5b ended in development. Two additional probes preceded V5c. The 52 requests and 387.42 s in the pause checkpoint include all 40 V5c calls. Do not add the 40 again. V5c used eight held-out tasks across four families, with a second generation for four preselected tasks. Two reviewer calls per solver output yield 24 dependent review attempts. V5 families were separated internally but overlapped earlier studies.
- The two-page October completion draft was unfinished. Its statement that two solver messages ended as incomplete JSON is incorrect. S09 failed on an unterminated string. S12 returned a non-null answer while claiming abstention. The old per-family agreement fields included invalid replies. Use [the new replay](../aew/replay.py) and [current report](../reports/research-20261223.pdf). The historical draft, summaries and all failed runs remain in local history.
- The solver-only format check let an untested judge format through. All 24 reviewer messages had an empty reasoning wrapper before the JSON. Ten included repeated probability field lines. J04 illustrates both. These are framing diagnostics, not repaired judgments. No causal attribution to one runtime flag is possible.

## What changed in December

The [design](study-design.md) was saved at `2253311` before adding eleven authored development exercises. The native development comparison used a fresh synthetic ledger. It stopped at self-review. The separate, predeclared one-field diagnostic reused the exposed draft to compare transport behavior. It required a correct response to the sale, refund and missing-ledger controls in sequence. Receipt hashes bind the submitted files. No new held-out observation was used for tuning or evaluation.

| Local run | Model and contract | Evidence |
|---|---|---|
| First gate | Qwen3-14B Q4_K_M, ChatML and role-specific grammar | [Frozen settings](../reports/pilot-20261223/design.json) and [two calls](../reports/pilot-20261223/result.json) |
| Compact vote | Same Qwen, one-field grammar. GPT-OSS-20B MXFP4, default native template without grammar | [Plan](../reports/compact-20261223/plan.json) and [five calls](../reports/compact-20261223/result.json) |

The local llama.cpp b11146 executable and two existing model files were hashed before launch. Each request used a fresh offline Windows process, eight threads, 4096 context tokens and a 45-second timeout. The December runs inherited temperature 0.2, seed 31031 and a 512-token output limit from the V5c solver. These are reproducibility choices without evidence of optimality. The two models used different generation constraints. No cloud calls, installation, account changes, listeners for inference or retries. GPU samples describe a shared device. Neither the samples nor the CLI's displayed rates establish per-process energy or exact token counts.

## Replay boundaries

`python -m aew.replay` checks the two historical studies without changing files. `python -m aew.development` checks both December attempts. The local archive contains every original transcript. The release substitutes an explicit omission record and SHA-256 for one non-final GPT-OSS transcript. The negative result is retained. A release user can verify its recorded status and inputs but cannot independently reparse that omitted raw response. The October frozen protocol lists hashes of historical campaign code, some of which is local only. Use the supplied replay commands for this release.

The [notebook](../notebooks/review_lab.ipynb) was executed in a Python kernel and includes independent counts and figures. For a clean rerun with its optional dependencies installed, run this from the repository root.

```python
from pathlib import Path
import nbformat
from nbclient import NotebookClient

path = Path("notebooks/review_lab.ipynb")
notebook = nbformat.read(path, as_version=4)
NotebookClient(notebook, kernel_name="python3", timeout=120).execute()
nbformat.validate(notebook)
```

A future evaluation needs independently curated tasks, a separate ground truth, adequate independent sample size and explicit access to every provider. The exposed records in this distribution are teaching material and regression inputs only.

## December follow-up · 0.4.0

The earlier sections document the 0.3.0 snapshot. A later [two-model plan](paired-study-plan.md) was committed before sampling. The first attempt stopped at control 13. A single [format amendment](paired-amendment.md) was frozen before the next sample. It stopped at control 14. No evaluation example reached a model in either run. The [supplement](../reports/controls-20261223.pdf) and [notebook](../notebooks/paired_study.ipynb) distinguish those development failures from the new, retrospective [V4 policy analysis](decision-replay.md).

The two study folders include hashes of source files, private traces, model identities and the inference binary. The local audit checked the typed final fields against the retained traces. Recipients can reproduce the saved results and verify the projected evidence. They cannot infer raw trace authenticity from a checksum alone. The complete project history never entered the private release branch. Use the [current reproduction instructions](reproduction.md).
