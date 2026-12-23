# Agent Evaluation Workbench

**Would you let an AI reviewer approve a financial report?** In a local test, Qwen wrote that a $35 sale minus a $2 refund left $33. It put **$31** in the field a reporting system would read. In a separate, fresh session, the same model approved that field.

A practical safeguard follows. Recompute decision-critical fields from a trusted record. Hold mismatches and refer missing evidence to a person. Use the reviewer to help locate problems.

[Research report](reports/research-20261223.pdf) · [Executed notebook](notebooks/review_lab.ipynb) · [Tutorial](docs/tutorial.md) · [Study design](docs/study-design.md) · [Audit](docs/audit.md)

![Controlled reviewer results and the $31 development example](screenshots/overview.png)

## Run in under a minute without inference

Download and extract the full folder. Open [dashboard/index.html](dashboard/index.html) locally in a browser with JavaScript enabled. All data are embedded. Use the case explorer to compare what the reviewer said with the input, the submitted field and the checked answer. A GitHub file preview displays source.

For programmatic replay, run from the extracted repository root in Python **3.10.11**. No package installation, server, account, API key or model is needed. Keep the data directories beside the code. This is a source-tree application.

```sh
python -m unittest discover -s tests -v
python -m aew.replay
python -m aew.development
python -m aew.workflows
python -m aew.orchestration
```

The first command tests software. The next two recompute saved studies. The last two run authored exercises and scripted routing decisions. The numerical demo now performs the original sequential addition explicitly. [Python 3.12 changed floating-point summation](https://docs.python.org/3.12/library/functions.html#sum). Replacing this deliberately simple baseline with the newer built-in would change the example.

## What the data support

| Evidence | Result | Interpretation |
|---|---|---|
| V4, 12 controlled submissions, six correct and six incorrect | Independent AI review agreed on 9/12, with two false approvals. Arithmetic-assisted review agreed on 7/12, with four. Each rejected one correct submission. | Same Qwen model and same submissions. The difference is descriptive. |
| Programmed checks on V4 | 12/12 matched specified answers | Finite numerical contracts with a second calculation by the same implementer. |
| V5c, 12 generated submissions on eight tasks | 10 valid but wrong, two invalid. **All 24 reviews were invalid.** | Reviewer accuracy and calibration are unavailable. |
| December development tests | Incomplete self-review stopped the first run. A shorter review approved the actual $31 draft. GPT-OSS failed an earlier format control. | One exposed example. No paired cross-model claim. |

The [corrected historical report](reports/erratum-v4-20261007/corrected-final-report.pdf) is retained alongside the new report. Older V3 results were affected by label-correlated identifiers and assisted access to checker verdicts. No production impact, cost savings, general accuracy or scientific novelty has been established.

## How a decision moves through the system

```mermaid
flowchart LR
  T[Trusted synthetic records] --> P{Permission and integrity}
  P -->|Pass| B[Allowlisted observations]
  B --> S[Solver]
  S --> D[Structured draft]
  D --> J[Advisory reviewer]
  D --> C[Independent validator]
  T --> C
  J --> M[Compare verdicts]
  C --> M
  M --> A[Evidence and error analysis]
  C --> G{Required gates}
  P -->|Fail or unknown| H[Hold or escalate]
  G -->|Fail or unknown| H
  G -->|Pass| E[Eligible for policy review]
```

Only the trusted validator receives the reference. The model cannot override a failed check. Nothing posts a transaction, executes a submitted program or modifies a business system. The historical single-submission CLI can optionally supply checker findings to an explicitly assisted judge. Keep that mode out of blinded comparisons.

### Try the original refund example

```sh
python scripts/evaluate_blinded_case.py --case reports/blinded-v4-20261007/fixtures/R02.json --out refund-check.json
```

An exit code of **2** is expected. Two sales total $109.95. Subtracting the $9.95 refund gives $100.00. Adding it produces the submitted $119.90. Use a new output name for a rerun. Exit codes 0, 2, 3 and 4 mean pass, fail, unknown and invalid input respectively.

### Change a decision

```python
from aew.workflows import evaluate, prompt
print(prompt("erp"))
answer = {"calls": 1, "transfer_id": None, "action": "retry", "extra_writes": 1}
print(evaluate("erp", answer)["gates"])
```

A transfer receipt already exists. A retry risks duplicate inventory movement. [Explore all eleven workflows](docs/workflows.md) or inspect the [input records](fixtures/workflows/tasks.json) separately from the [authored examples](fixtures/workflows/examples.json).

## Engineering and research guide

| Area | Start here |
|---|---|
| Blinded numerical checks and separate references | [Typed contracts](aew/blinded_ds.py), [alternate arithmetic](scripts/make_blinded_cases.py), [governance checks](aew/checks.py) |
| Eight routing strategies | [Orchestration](aew/orchestration.py), [comparison rules](docs/adapters.md), [tests](tests/test_orchestration.py) |
| Provider boundaries | [Codecs](aew/providers.py) for OpenAI, Claude, Grok, Gemini, Ollama and native local inference. Cloud calls require a separately supplied, authorized transport. |
| Statistical methods | [Paired comparisons](aew/statistics_lab.py), [sample-size calculations](docs/study-design.md), [data dictionary](docs/data-dictionary.md) |
| Reader resources | [Walkthrough](docs/demo-script.md), [portfolio card](docs/portfolio-card.json), [release history](CHANGELOG.md), [rights](LICENSE) |

## Rebuild and verify

Run `python scripts/build_explorer.py` to regenerate the interactive file. The optional report builder uses ReportLab 4.4.9 and `python scripts/build_research_report.py`. The executed notebook used Matplotlib 3.10.9, ipykernel 6.29.5, nbclient 0.11.0 and nbformat 5.11.1. Open it with a Python 3.10 kernel from the root or notebooks directory. [Reproduction notes](docs/audit.md) describe exact evidence, settings, checks and exclusions.

The release archive includes `SHA256SUMS`. From its root run `python scripts/verify_distribution.py` before rebuilding. The manifest detects changes relative to the packaged snapshot. Keep an independent copy of its digest when relying on it for integrity.

**Private release.** The sanitized 0.3.0 snapshot is preserved at commit `bfc1140`. The original local history, raw non-final transcripts and workstation-specific files stay outside this repository. Use only synthetic data for the exercises. See the [release boundary](docs/release.md) and [prospective two-model plan](docs/paired-study-plan.md).
