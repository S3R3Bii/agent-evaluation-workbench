# Agent Evaluation Workbench

Would a second AI stop a wrong number from reaching a financial report? In a local test, an AI wrote $31 for a $35 sale minus a $2 refund. A fresh session approved it. The source records give $33.

**Evidence snapshot** · December 2026 · Reproducible local research on synthetic records

## What the work demonstrates

I built a Python workbench that checks structured submissions against independent calculations, records invalid responses and tests when an automated workflow should stop. The offline dashboard lets readers trace a decision from a business record to the submitted field, reviewer vote and verified answer.

In an earlier 12-case study, two review conditions approved the same two wrong submissions. A replay shows how a mandatory calculation would have caught both. It would still have withheld one correct submission when an AI approval was required.

## Scope and next step

Both later two-model runs stopped during development. No held-out model ranking or business savings can be inferred. I would require reliable control responses and independently curated tasks before testing a larger sample.

**Tools** · Python, SQLite, llama.cpp, Qwen3, GPT-OSS, Jupyter, JavaScript
