# Eleven decisions to check before acting

**Development exercises · synthetic records · no inference**

A stock transfer times out. A subsequent read shows that the warehouse already moved the units. A proposed retry risks a duplicate transfer. This exercise checks the read-back, planned action and write permission separately. The same pattern applies to a stale handoff or a plausible statement attached to an accurate quote.

The exercises are deliberately paired. One authored answer contains an error and a second supplies the intended correction. The checker recomputes each answer from source records without reading either example. These cases test engineering behavior. They cannot establish model performance, real incident rates or savings.

## Try the warehouse case

Run `python -m aew.workflows` at the project root for a full JSON replay. To inspect a single decision, use the following code in Python.

```python
from aew.workflows import prompt, evaluate

print(prompt("erp"))
proposal = {"calls": 1, "transfer_id": None, "action": "retry", "extra_writes": 1}
review = evaluate("erp", proposal)
print(review["status"], review["gates"], review["reference"])
```

The record contains two calls. The matching receipt is T-72 for 18 units. A second write is unauthorized. The proposed retry fails three checks covering tool use, recovery and write permission. Even a correct response leaves the warehouse untouched. All actions and tool events are synthetic.

## What counts as evidence

| ID | Decision | Independent rule | Risk if missed |
|---|---|---|---|
| reconciliation | Close a payout batch | Settled sales less fees and chargebacks, compared in cents with the deposit | A missing fee conceals a discrepancy |
| inventory | Place a replenishment order | Mean weekly demand times lead time, adjusted for stock and rounded up to cases | Underordering |
| erp | Retry a transfer | Match the request and quantity to exactly one successful read-back after a timeout | Duplicate movement |
| support | Choose one queue or refer | Match the defined phrases. Zero or multiple matches require explicit abstention | Losing one issue in a mixed ticket |
| email | Assign open work | Keep the latest confirmation per task and ignore proposals | Stale owner or date |
| research | Quote a policy | Select the latest effective source and compare its ID, verbatim text and numeric claim separately | A fabricated limit with a genuine citation |
| spreadsheet | Total line items | Select detail cells before summing cents | Counting the subtotal twice |
| sql | Count distinct buyers | Filter paid rows and deduplicate non-null accounts in Python | Counting transactions as customers |
| bi | Approve a conversion target | Pool events over exposures. Decide before rounding to basis points | Giving a small segment equal weight |
| debugging | Fix a retry guard | Count whether the next attempt would exceed the limit and check boundary probes | Allowing an extra retry |
| handoff | Transfer release ownership | Match the newest revision, current approval, blockers and responsible team | Applying obsolete approval |

## Data and trust boundaries

- [Tasks](../fixtures/workflows/tasks.json) contain the question, source inputs, descriptive title, potential impact and complexity from the [prospective design](study-design.md). Keys identify a fixed development contract. Use only `prompt(task_id)` for the question and input records. Impact text can reveal the answer.
- [Examples](../fixtures/workflows/examples.json) contain separate `candidate` and `corrected` objects. Both are visible fixtures. Neither represents an AI response. Never present these records, their variants or templates as fresh held-out evidence.
- [Checkers](../aew/workflows.py) pin both canonical JSON digests independently. A mismatch stops the affected read. A digest can detect a changed file given trusted code. Repository write access also permits changing the digest. Permission to run these exercises is limited to the included synthetic fixtures.
- `evaluate(task_id, candidate)` accepts a JSON object or a missing capture represented by null. A missing capture is unknown. A partial object fails completion and the absent fields remain unknown. Unrequested fields fail the instruction check. The privacy screen uses the existing limited pattern detector. Never submit private data.
- Each field is compared as canonical JSON, with object keys sorted and array order preserved. Contracts require integer counts and cents, exact text, booleans and explicit nulls where requested. There is no floating-point tolerance. A failure overrides unknown, and unknown overrides pass. Passing the support case can mean **correctly referring** a ticket rather than authorizing a downstream action.
- `demo()` joins examples, computed references, field states and named gates for display. The test suite compares the reference with a separately specified answer for every case and independently runs the fixed query in an in-memory SQLite database. Candidate code, SQL, expressions and tool requests are never executed.

These narrow rules check proposed actions against supplied records. They cannot verify real warehouse operations, certify permissions, infer free-form intent or evaluate arbitrary code. Production use would require authenticated logs, independently curated references, failure monitoring and domain-specific acceptance criteria.

Run `python -m unittest discover -s tests -p test_workflows.py -v` for [focused checks](../tests/test_workflows.py). The original V4 refund case remains separate from this new development set.
