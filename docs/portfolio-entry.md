# Can You Trust AI to Check Another AI’s Work?

**Featured · AI Engineering & Applied Research**

[Explore the live dashboard](https://james-jean-data-science.s3r3bii.chatgpt.site/assets/agent-evaluation/index.html) · [View the portfolio case study](https://james-jean-data-science.s3r3bii.chatgpt.site/?focus=agent-evaluation) · [GitHub repository](https://github.com/S3R3Bii/agent-evaluation-workbench)

![A separate review approved the submitted $31 field. The settled records support $33.](../figures/refund.svg)

Would a second AI stop a wrong number from reaching a financial report? In a local test, an AI wrote $31 for a $35 sale minus a $2 refund. A fresh session approved it. The source records give $33.

**Evidence snapshot** · December 2026 · Reproducible local research on synthetic records

## What the work demonstrates

I built a Python workbench that checks structured submissions against independent calculations, records invalid responses and tests when an automated workflow should stop. The offline dashboard lets readers trace a decision from a business record to the submitted field, reviewer vote and verified answer.

In an earlier 12-case study, two review conditions approved the same two wrong submissions. A replay shows how a mandatory calculation would have caught both. It would still have withheld one correct submission when an AI approval was required.

## Scope and next step

Both later two-model runs stopped during development. No held-out model ranking or business savings can be inferred. I would require reliable control responses and independently curated tasks before testing a larger sample.

![The first control run stopped without a usable vote. The second stopped after a wrong approval.](../figures/controls.svg)

[Inspect the seven rules and two stopped studies](decision-replay.md) · [Reproduce the evidence](reproduction.md)

**Tools** · Python, SQLite, llama.cpp, Qwen3, GPT-OSS, Jupyter, JavaScript
