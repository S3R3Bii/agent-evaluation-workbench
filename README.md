# Agent Evaluation Workbench

## Can You Trust AI to Check Another AI’s Work?

[Explore the live dashboard](https://james-jean-data-science.s3r3bii.chatgpt.site/assets/agent-evaluation/index.html) · [View the portfolio case study](https://james-jean-data-science.s3r3bii.chatgpt.site/?focus=agent-evaluation)

A local Qwen model explained that a $35 sale minus a $2 refund left $33. It wrote **$31** in the field an automation would read. In a separate development test, a fresh Qwen session approved that field.

For a reporting team, the practical safeguard is to recalculate critical fields from trusted records before updating a report. Block a mismatch. Send missing evidence or an unreadable required review to a person.

[Read the three-page brief](reports/controls-20261223.pdf) · [Full research report](reports/research-20261223.pdf) · [Try the tutorial](docs/tutorial.md) · [Inspect the notebook](notebooks/paired_study.ipynb)

![Two review conditions and a recorded refund error](screenshots/overview.png)

## Try it offline

Download the [latest release](https://github.com/S3R3Bii/agent-evaluation-workbench/releases/latest) or clone the repository and keep its directory structure intact. No API key, account with a model provider, server or Python installation is needed to view the dashboard.

1. Open [dashboard/index.html](dashboard/index.html) from the extracted folder in a browser with JavaScript enabled. The GitHub file viewer shows source.
2. Choose **Release rules**, select **Both must agree** and open R06 or R07. Both Qwen reviews approved the wrong field. Switch to **Programmed check** to see what would be held.
3. Choose **Two models** to inspect a stopped development check. In **Workflow lab**, switch the scripted strategy from consensus to correction.

For code, run the commands below in the extracted repository root. Standard-library Python is sufficient for the replay and tests. Python 3.10.11 was the original study environment.

```sh
python scripts/reproduce.py
python -m unittest discover -s tests -v
```

The replay checks the file manifest, rebuilds both CSV tables and all three portfolio figures, then compares the interactive reader to a fresh reconstruction. Use `python scripts/reproduce.py --json` for machine-readable results. The commands perform no inference. A failed study can be reproduced successfully.

## What the evidence supports

| Study | Observed result | Scope |
|---|---|---|
| [October V4](notebooks/review_lab.ipynb) | Independent Qwen review matched 9/12 labels and falsely approved two wrong answers. With arithmetic hints it matched 7/12 and falsely approved four. Each rejected one correct answer. | Twelve controlled submissions, six correct and six wrong. The programmed checks matched all twelve specified answers. |
| [October V5c](reports/generated-v5c-20261007/results) | Ten solver outputs were valid but incorrect. Two were invalid. **All 24 reviewer responses were invalid.** | Eight tasks and twelve solver draws. Reviewer accuracy and calibration are unavailable. |
| [December refund example](docs/tutorial.md) | Qwen approved its incorrect $31 field in a fresh session. An earlier self-review failed to parse. | One visible development example. No transaction took place. |
| [December two-model controls](reports/controls-20261223.csv) | First run stopped at C13 without a valid final vote. With constrained JSON, GPT-OSS approved 40 for the sole value 7. Qwen rejected the same proposal. | The amendment stopped at C14. Neither run reached evaluation. No held-out model ranking is available. |

### What would two approvals change?

Replaying seven policies on the October records shows why agreement alone can fail. Requiring agreement would release five correct submissions and **two wrong ones**, block three and refer two disagreements. Adding an independent programmed check to unassisted review would block both wrong approvals while still withholding one correct submission. The rule alone matched every specified answer on these small numerical tasks.

![Six incorrect submissions. The two Qwen conditions both passed R06 and R07. Programmed checks held all six.](figures/agreement.svg)

[See the seven-rule dashboard view](screenshots/rules.png)

These are hypothetical release decisions on recorded reviews. The [case-level CSV](reports/decision-audit-20261223.csv) links each row to its two requests. [Methods and sensitivity](docs/decision-replay.md) describe the denominators. The [eight-strategy simulation](docs/adapters.md) uses scripted responses. The separate [prospective two-model design](docs/paired-study-plan.md) and [amendment](docs/paired-amendment.md) preserved their failed controls. None of these studies establishes general model performance, deployment impact or financial savings.

## How the workbench separates a vote from a check

```mermaid
flowchart LR
    R[Trusted synthetic records] --> P{Permission and integrity}
    P -->|Pass| I[Allowed observations]
    P -->|Fail or unknown| H[Hold or escalate]
    I --> A[Agent draft]
    I --> C[Independent calculation]
    A --> C
    A --> J[Advisory review]
    I --> J
    C --> G{Required checks}
    J --> G
    G -->|Fail or unknown| H
    G -->|Pass| E[Eligible for policy review]
    C --> T[Offline scoring]
    J --> T
    L[Separate reference labels] --> T
```

The reviewer never receives the answer key in a blinded comparison. Assisted V4 reviewers received arithmetic intermediates. No AI approval overrides a failed mandatory check. The workbench never executes submitted code, posts transactions or writes to a business system.

### Run the original refund case

```sh
python scripts/evaluate_blinded_case.py --case reports/blinded-v4-20261007/fixtures/R02.json --out refund-check.json
```

Exit code **2** is expected. Two sales total $109.95. Subtracting the $9.95 refund gives $100.00. Adding it produced the authored $119.90 submission. Choose an unused output name on each run. Exit codes 0, 2, 3 and 4 mean pass, fail, unknown and invalid input respectively.

### Try an inventory handoff

```python
from aew.workflows import evaluate, prompt

print(prompt("erp"))
proposal = {"calls": 1, "transfer_id": None, "action": "retry", "extra_writes": 1}
print(evaluate("erp", proposal)["gates"])
```

A receipt already confirms the stock transfer. A retry risks a duplicate movement. Inspect the [eleven workflow contracts](docs/workflows.md), [synthetic inputs](fixtures/workflows/tasks.json) and [authored answers](fixtures/workflows/examples.json) separately.

## Engineering and research guide

| Goal | Starting point |
|---|---|
| Trace decisions and failures | [Historical evidence audit](docs/audit.md) · [October corrected report](reports/erratum-v4-20261007/corrected-final-report.pdf) · [Research references](docs/sources.json) |
| Inspect deterministic validation | [Original metrics](docs/metrics.csv) · [Typed calculations](aew/blinded_ds.py) · [Governance gates](aew/checks.py) · [Business rules](aew/workflows.py) |
| Compare methods | [Policy replay](aew/release_replay.py) · [Eight-strategy simulator](aew/orchestration.py) · [Prospective scorer](aew/paired_study.py) · [Response validation](aew/paired_direct.py) |
| Inspect provider interfaces | [OpenAI, Claude, Grok, Gemini, Ollama and local codecs](aew/providers.py) · [Transport boundaries](docs/adapters.md). Cloud inference requires a separately authorized transport. |
| Evaluate uncertainty | [Paired and clustered methods](aew/statistics_lab.py) · [Sample-size planning](docs/study-design.md) · [Data dictionary](docs/data-dictionary.md) |
| Present the findings | [Article](docs/tutorial.md) · [90-second script](docs/demo-script.md) · [Portfolio card](docs/portfolio-card.json) · [Portfolio entry](docs/portfolio-entry.md) |

See the [reproduction guide](docs/reproduction.md) for dependency versions, environment checks and report builds. [Release history](CHANGELOG.md), [distribution boundary](docs/release.md) and [rights](LICENSE) describe the reviewed subset. The original local Git history and quarantined transcripts remain separate.
