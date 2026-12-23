# Can You Trust AI to Check Another AI’s Work?

**90-second screen demo** · Use saved results, captions and the [runnable example](tutorial.md). Keep “Synthetic ledger · recorded local runs” visible. Show only the relevant fields from the evidence. Hide desktop paths and notifications.

| Time | Screen direction | Narration |
|---|---|---|
| 0–10 s | Show the two ledger entries. Reveal the explanation first. | You sold something for thirty-five dollars and refunded two. The AI explains that leaves thirty-three dollars. Would you let it update your dashboard? |
| 10–21 s | Highlight `net_usd` in the [first answer](../reports/pilot-20261223/result.json). Put **31** beside **33**. | Look at the field your automation actually reads. Thirty-one. The explanation got it right, but the machine-readable answer is wrong. |
| 21–33 s | Show the invalid self-review, then cut to a separately labeled development test. Reveal [the three controls](../reports/compact-20261223/result.json). | The first self-review returned unreadable JSON, so the run stopped. In a separate test I asked the same model for just one decision. It passed three simple checks. |
| 33–43 s | Zoom to the fourth record. Show `approve` next to expected `reject`. | Then I gave it the actual thirty-one-dollar draft. It approved it. That’s one real failure on a synthetic example. |
| 43–58 s | Show the [refund screenshot](../screenshots/refund.png). Label it “Earlier study · deliberately seeded error.” Highlight the refund sign. | In an earlier test I deliberately added a refund instead of subtracting it. That overstated sales by nineteen dollars and ninety cents. Even with the signed amounts, the reviewer approved it. |
| 58–76 s | Run the tutorial snippet. Highlight the cents calculation and the four output lines in order. | Here’s the safeguard. Read the original transactions separately. Add sales, subtract refunds and compare whole cents with the proposed amount. Both wrong drafts go on hold. The hundred-dollar correction matches. Missing evidence goes to a person. |
| 76–90 s | Show the [overview](../screenshots/overview.png), then finish on “Change the field. Does the workflow stop?” | Try changing just the field that drives your next action. Keep the explanation intact. If your automation still proceeds, put an independent check immediately before that action. |

**Editing note.** Keep the generated $31 answer and the controlled $119.90 example visibly separate. GPT-OSS-20B stopped on its first control in the compact refund test. The [later two-model controls](decision-replay.md) were separate and also stopped before evaluation. Keep model rankings out of the narration. The screen demo illustrates a proposed safeguard. It never posts a transaction.
