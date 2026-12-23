# Can You Trust AI to Check Another AI’s Work?

A $35 sale. A $2 refund. What goes on the dashboard?

In a local test, Qwen3-14B explained the arithmetic correctly. Its explanation ended with **35 − 2 = 33**. The field an automation would actually read, `net_usd`, held **31**.

Your dashboard would be wrong even if you had read the explanation and checked the math. Would a second agent catch it?

## The reviewer said yes

The [first self-review](../reports/pilot-20261223/result.json) returned invalid JSON. The workflow stopped and recorded an unknown decision. That distinction matters when a system needs a clear answer before it can act.

In a [separate development test](../reports/compact-20261223/result.json), I asked for just one decision. Qwen, running in a fresh process, approved a correct sale, rejected a refund with the wrong sign and abstained when the ledger was missing. Then it saw the two transactions and the AI-generated $31 total. **It approved the wrong number.**

The other model, GPT-OSS-20B, returned invalid JSON on the first control. Its run stopped before the $31 draft. We learned nothing about how it would have judged that answer.

All records here are synthetic. This is one visible example using the same model in two roles. No money moved.

## Try the guardrail in Python

Give the validation step its own read of the ledger. The agent supplies only the proposed total. In this example the connector has already checked the row format, filtered to settled USD sales and refunds, and converted amounts to integer cents.

```python
def check_net(entries, proposed_cents):
    # The connector supplies settled USD entries in whole cents.
    if not entries or type(proposed_cents) is not int:
        return "review"
    signs = {"sale": 1, "refund": -1}
    net = 0
    for kind, cents in entries:
        if kind not in signs or type(cents) is not int or cents < 0:
            return "review"
        net += signs[kind] * cents
    return "match" if net == proposed_cents else "hold"

draft = [("sale", 3500), ("refund", 200)]
ledger = [("sale", 4995), ("refund", 995), ("sale", 6000)]
print(check_net(draft, 3100))    # hold
print(check_net(ledger, 11990))  # hold
print(check_net(ledger, 10000))  # match
print(check_net([], 0))          # review
```

In an agent builder, put a condition immediately before the dashboard update.

1. **Match.** Continue only if the required permissions and any other release checks also pass.
2. **Hold.** Keep the proposed amount and flag the discrepancy for reconciliation.
3. **Review.** Route missing evidence, malformed input, execution errors or an unreadable required review to a person. Never treat an empty response as consent.

## What if you give the reviewer the math?

![Workbench view of the controlled refund example](../screenshots/refund.png)

In an earlier [controlled test](../reports/blinded-v4-20261007/fixtures/R02.json), I planted a different error. Two settled USD sales totaled $109.95. A $9.95 refund brought the net to **$100.00**. Adding the refund instead produced **$119.90**. A euro refund and a void were excluded.

The [arithmetic-assisted reviewer](../reports/blinded-v4-20261007/runs/request-23-result.json) saw the signed amounts and approved $119.90 with a stated probability of 1.0. The [unassisted reviewer](../reports/blinded-v4-20261007/runs/request-13-result.json) rejected it but proposed $109.90, also wrong. Even a correct rejection needs a verified replacement.

![Workbench overview of the controlled reviewer comparison](../screenshots/overview.png)

Across 12 controlled examples, the unassisted reviewer agreed with the specified labels on nine and falsely approved two. With arithmetic assistance it agreed on seven and falsely approved four. This small comparison leaves open how often either pattern occurs elsewhere.

Would requiring two approvals have helped? On those same cases, [both reviews approved two wrong answers](decision-replay.md). Recomputing the submitted fields would have caught both. That replay also shows the cost of a strict review requirement. Both reviews rejected a correct answer that the calculation accepted.

**Try this on your own workflow.** Find the field that drives a decision. Change it while leaving the explanation intact. If that bad value can still reach the next step, add an independent check there first.

[See the 90-second walkthrough script](demo-script.md) · [Explore eleven other workflow exercises](workflows.md)
