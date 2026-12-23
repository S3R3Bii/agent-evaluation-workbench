# Release boundary

The public repository contains a reviewed subset of the Agent Evaluation Workbench. Its first two releases were prepared privately. The release branch starts with commit bfc11404368fa5f942a8a66b905dbc28dbd12026 and has no shared history with the full research workspace. Only reviewed exports belong on this branch.

## Included

- Offline Python code, schemas, software tests, synthetic fixtures and two executed notebooks.
- Selected historical records sufficient for the V4 and V5c replays. The corrected October report is authoritative for R10. The new report covers the later failures.
- The two December development studies, including the unsuccessful gate. One GPT-OSS non-final transcript stays local. Its omission record retains a SHA-256 and invalid status.
- The two stopped control sequences. Each final field is either a validated typed answer or an explicit failure. Full raw console traces stay local. The two visible plans are retired from future sampling.
- Reproducible CSVs, the three-page control supplement, the standalone dashboard, screenshots, three replayable SVG figures, teaching materials, study design and portfolio metadata.

## Excluded

Original Git history, workstation-specific launch paths, local instructions, project migration and pause records, private identifiers, model files, unreviewed drafts, superseded presentation packages, the Data app authoring runtime and incidental machine logs stay outside this distribution. Historical generated-study scripts expose only their fixture constructors in the distribution. The included earlier test helpers exist for regression tests. Do not re-run an exposed case as fresh held-out evidence.

A file manifest covers the reviewed snapshot. It is not a signature. Test-only email addresses use reserved example domains. The privacy regression tests also contain deliberately synthetic patterns.

## Access and rights

[Explore the live dashboard](https://james-jean-data-science.s3r3bii.chatgpt.site/assets/agent-evaluation/index.html) · [View the portfolio case study](https://james-jean-data-science.s3r3bii.chatgpt.site/?focus=agent-evaluation)

Anyone can inspect the published evidence. The [rights notice](../LICENSE) remains in effect. This release does not add an open-source license or change data dedications. Model artifacts are outside the release. The [reproduction guide](reproduction.md) describes which checks work offline and which raw evidence remains unavailable.
