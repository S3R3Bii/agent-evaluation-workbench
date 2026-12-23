# Reproduce the workbench

## Start with the decision

Download the full release, extract it and open [the dashboard](../dashboard/index.html) locally. It embeds the data, styles and JavaScript. Select **Two models** to inspect the two stopped runs or **Release rules** to trace historical cases. The screen reader labels identify the plotted outcomes. Tables scroll horizontally on small screens.

The code runs from this directory tree. No package installation is needed for the following commands. Use a terminal in the repository root.

```sh
python scripts/reproduce.py
python -m unittest discover -s tests -v
```

The verification command checks the packaged SHA-256 manifest, both CSV tables, the three SVG figures, the embedded reader, study design digests and saved comparison inputs. It makes zero inference requests. A missing manifest causes a failure by default. `--source-only` is for a development checkout that deliberately has no distribution manifest. `--json` prints the results for another program. File hashes detect changes against a trusted manifest. Preserve an independent copy of the release checksum.

## Inspect the parts

| Command | Meaning |
|---|---|
| `python -m aew.replay` | Reconstruct V4 and V5c from original frozen records. Keep invalid messages unscored. |
| `python -m aew.development` | Reconcile the first two December tests, including the generated $31 field. |
| `python -m aew.release_replay --csv` | Trace the 12 authored V4 candidates to the two recorded requests and seven retrospective rules. |
| `python -m aew.paired_analysis --directory reports/paired-20261223` | Check the original two-model protocol, its 13 control attempts and stopping condition. |
| `python -m aew.paired_analysis` | Check the amended experiment and its 14 control attempts. A stopped run has no evaluation table. |
| `python -m aew.workflows` | Evaluate the 11 authored workflow pairs against data-specific rules. |
| `python -m aew.orchestration` | Exercise eight strategies with scripted calls. Timing here measures software overhead. |

Use [the two controls](decision-replay.md) to interpret the stopping conditions. The original and amended launchers document how the experiments ran. Do not launch them to replay evidence. The inputs are exposed and retired. A fresh study needs its own prospective approval, unseen inputs, suitable model configuration and resource limits.

## Environment and dependencies

- The historical study used CPython 3.10.11 on Windows. The numerical control deliberately performs left-to-right binary64 addition. [Python 3.12 changed the built-in sum](https://docs.python.org/3.12/library/functions.html#sum). Explicit addition keeps the original cancellation example comparable. A test covers both algorithms on all ten original numerical fixtures.
- The two notebook builds used Python 3.10.11, ipykernel 6.29.5, Matplotlib 3.10.9, nbclient 0.11.0 and nbformat 5.11.1. The December report builders used Python 3.12.14 with ReportLab 4.4.9. [Optional direct dependencies](../requirements-research.txt) record those versions. They are not a complete transitive lock. Exact fonts, PNG encoding and PDF bytes can vary across environments.
- Native inference used a pinned offline Windows llama.cpp b11146 executable, Qwen3-14B Q4_K_M and GPT-OSS-20B MXFP4. The [original](../reports/paired-20261223/plan.json) and [amended](../reports/direct-20261223/plan.json) plans include their hashes, sampling parameters, prompt text and constraints. Neither model weights nor an inference service are needed for this release.

### Optional research setup

Use an isolated environment with the authoring packages already available. To install from a local package directory containing the pinned wheels and their dependencies, substitute its path for `WHEEL_DIRECTORY`.

```sh
python -m venv .venv
```

Activate the environment with `.venv\Scripts\Activate.ps1` on Windows PowerShell or `source .venv/bin/activate` in a POSIX shell. Then run the following commands.

```sh
python -m pip install --no-index --find-links WHEEL_DIRECTORY -r requirements-research.txt
python -m ipykernel install --sys-prefix --name python3
```

These optional setup commands assume compatible packages on disk. No environment or dependency installation is required to inspect saved notebook output.

### Re-execute the notebooks

From a Python session in the root, run the following code. It executes fresh kernels without changing saved outputs. A different kernel or rendering library may change figure bytes. Compare the displayed numerical results before interpreting any chart.

```python
from pathlib import Path
import nbformat
from nbclient import NotebookClient

for name in ("review_lab", "paired_study"):
    document = nbformat.read(Path("notebooks") / f"{name}.ipynb", as_version=4)
    nbformat.validate(document)
    NotebookClient(document, kernel_name="python3", timeout=120).execute()
    nbformat.validate(document)
    print(name, sum(cell.cell_type == "code" for cell in document.cells))
```

### Rebuild the reader and reports

Use a disposable copy for builds. The reader, portfolio figure and main research PDF builders write to their usual packaged destinations. The control supplement requires an unused output path.

```sh
python scripts/build_explorer.py
python scripts/build_portfolio_figures.py
python scripts/build_research_report.py
python scripts/build_control_report.py --out controls-copy.pdf
```

The corrected October report is an archived source. Its bytes are retained unchanged. The reviewed distribution omits non-final model transcripts, raw machine logs and local-only material. A recipient can verify checksums, typed final messages and recorded failure states, but cannot independently reparse a quarantined transcript.
