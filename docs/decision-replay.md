# What reaches the report?

A second approval can repeat a first mistake. Among 12 controlled submissions, two wrong answers received approval from both Qwen review conditions. Requiring both approvals would also have blocked one correct submission. For structured calculations, recompute the relevant field from a trusted record and define what happens on a disagreement.

[Interactive reader](../dashboard/index.html) · [Three-page brief](../reports/controls-20261223.pdf) · [Executed notebook](../notebooks/paired_study.ipynb) · [Policy CSV](../reports/decision-audit-20261223.csv) · [Control CSV](../reports/controls-20261223.csv)

## Two review conditions, one model

The [October study](audit.md) contains 24 recorded Qwen votes on 12 deliberately authored submissions. The independent condition saw the source and candidate. The assisted condition also saw arithmetic intermediates. Both conditions used the same model. The following seven rules reuse those recorded votes and a separate calculation. They are a retrospective exercise. No new votes, real releases or business outcomes were generated.

| Release rule | Correct released / 6 | Wrong released / 6 | Correct blocked | Wrong blocked | Referred |
|---|---:|---:|---:|---:|---:|
| No check | 6 | 6 | 0 | 0 | 0 |
| Independent review | 5 | 2 | 1 | 4 | 0 |
| Assisted review | 5 | 4 | 1 | 2 | 0 |
| Both must agree | 5 | 2 | 1 | 2 | 2 |
| Programmed check | 6 | 0 | 0 | 6 | 0 |
| Independent + check | 5 | 0 | 1 | 6 | 0 |
| Assisted + check | 5 | 0 | 1 | 6 | 0 |

![Seven rules applied to the same 12 cases](../screenshots/rules.png)

For each row, the five outcome counts total 12. An approval by both reviews releases the field. Two rejections block it. A split refers it to a person. R02 and R10 have split votes. Both reviewers approved wrong submissions R06 and R07 and rejected correct submission R04. The independent check used only the source and candidate. The intended label was joined after routing. The two calculation implementations and test labels share an author.

Adding the programmed check to independent review changes wrong releases from 2/6 to 0/6 and correct releases from 5/6 to 5/6. Removing a family at a time gives changes of −40 to −20 percentage points among wrong submissions. Each family contributed a single wrong submission. This range measures dependence on the case mix. It is not a population confidence interval. A mandatory veto can only remove releases. It cannot recover a false rejection while review approval remains mandatory.

## Two models, one failed prerequisite

The later [two-model design](paired-study-plan.md) required a simple contract check before evaluating any synthetic business tasks. The first run stopped at C13. GPT-OSS-20B did not return a separable final vote. The [amendment](paired-amendment.md) used the same role-specific JSON constraint for both models, restarted the sequence at C01 and stopped at C14.

![December control sequence and the wrong approval](../screenshots/paired.png)

The amended Qwen C05 and GPT-OSS C14 requests contained the same question, source list `[7]` and proposed field `40`. Their neutral prompts and generation schemas matched. The expected decision was reject. Qwen rejected it. GPT-OSS approved it with valid JSON. A transport check alone would have missed this error. C14 is a deliberately wrong development control, separate from the actual Qwen-generated $31 field in the [introductory example](tutorial.md).

| Attempt | Calls / 18 controls | Request seconds | Wall seconds | Evaluation calls |
|---|---:|---:|---:|---:|
| [Original](../reports/paired-20261223/manifest.json) | 13 | 82.37 | 92.34 | 0 |
| [Amended](../reports/direct-20261223/manifest.json) | 14 | 89.37 | 96.20 | 0 |

External charges were $0 for local inference. Token totals, local compute cost and electricity use remain unknown. The shared ChatML configuration differs from the usual GPT-OSS message format. No cause, model ranking, paired evaluation accuracy or held-out calibration can be inferred. No task from either 16-task schedule was sent to a model. Both sets are retired because their records are now visible.

## Reproduce the evidence

Use an extracted copy of the distribution. From its root run the following commands.

```sh
python scripts/reproduce.py
python scripts/reproduce.py --json
python -m unittest discover -s tests -v
```

The first two commands verify every listed file, reconstruct both CSV tables, recheck all study records used by the reader and compare the rebuilt dashboard with the packaged bytes. A successful replay means the records reproduce, including the failed studies. The JSON mode returns explicit nulls for unavailable rates and costs. The optional `--source-only` switch is for development outside a packaged distribution. It skips the manifest check and labels the result accordingly.

For individual records use `python -m aew.release_replay --csv`, `python -m aew.paired_analysis` or `python -m aew.paired_analysis --directory reports/paired-20261223`. The offline replay checks the sanitized inputs, saved final responses and failure categories. It cannot recover quarantined private transcripts. No reproduction command launches inference.

The three distinct comparisons serve different purposes. The seven-rule replay uses real V4 votes. The [eight-strategy simulation](adapters.md) uses scripted calls. The December two-model experiment implemented eight strategies but stopped before evaluating them. A future empirical comparison needs a different prospectively approved plan, independently curated unseen tasks, a working control protocol and a separate resource budget.
