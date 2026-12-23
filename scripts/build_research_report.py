"""Optional ReportLab 4.4.9 build. Generate a vector PDF from verified local records."""
from pathlib import Path
import sys
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase.pdfmetrics import stringWidth

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from aew.replay import v4, v5c, ARMS
from aew.development import replay
from aew.statistics_lab import paired_sample_size, nested_veto_size

old, later, dev = v4(), v5c(), replay()
a, b = (old["arms"][k] for k in ARMS)
target = ROOT / "reports" / "research-20261223.pdf"
pdf = canvas.Canvas(str(target), pagesize=(612, 792), invariant=True, pageCompression=1)
pdf.setTitle("Agent Evaluation Workbench | Can AI catch another agent’s errors?")
pdf.setAuthor("Agent Evaluation Workbench")
ink, green, red, muted = "#132F3D", "#086B63", "#AC361E", "#425C67"
pale, rule, white, blue = "#E9F5F2", "#DCE5E6", "#FFFFFF", "#4F6085"
regular, bold = "Helvetica", "Helvetica-Bold"
index = 0


def rect(x, y, w, h, color):
    pdf.setFillColor(HexColor(color))
    pdf.rect(x, 792-y-h, w, h, stroke=0, fill=1)


def line(x, y, text, size=11, font=regular, color=ink, max_width=520):
    if stringWidth(text, font, size) > max_width + .1:
        raise ValueError((text, size, max_width))
    pdf.setFont(font, size)
    pdf.setFillColor(HexColor(color))
    pdf.drawString(x, 792-y, text)


def paragraph(text, size=11.6, color=ink, font=regular, gap=12, x=46, width=520):
    global y
    for row in simpleSplit(text, font, size, width):
        line(x, y, row, size, font, color, width)
        y += size * 1.38
    y += gap


def page(label, title, lead):
    global y, index
    if index:
        finish()
    index += 1
    rect(0, 0, 612, 8, green)
    line(46, 39, "AGENT EVALUATION WORKBENCH", 9, bold, green)
    line(414, 39, "APPLIED RESEARCH    /    2026", 9, bold, muted)
    rect(46, 52, 520, 1, rule)
    line(46, 79, label.upper(), 10, bold, green)
    y = 117
    paragraph(title, 26, ink, bold, 2)
    paragraph(lead, 13.2, muted, gap=16)


def finish():
    print("page", index, "end", round(y))
    if y > 753:
        raise ValueError("Content overlaps footer")
    rect(46, 749, 520, 1, rule)
    line(46, 770, "Synthetic records    /    Local evidence    /    23 December 2026", 9, regular, muted)
    line(532, 770, f"{index:02}   /   08", 9, bold, green)
    pdf.showPage()


def heading(text):
    global y
    y += 4
    line(46, y, text, 15, bold)
    y += 22


def note(title, text):
    global y
    lines = simpleSplit(text, regular, 11.3, 481)
    rect(46, y-12, 520, 43+len(lines)*15, pale)
    rect(46, y-12, 4, 43+len(lines)*15, green)
    line(63, y+8, title, 12, bold, green)
    y += 28
    for row in lines:
        line(63, y, row, 11.3)
        y += 15
    y += 27


def table(cols, widths, rows):
    global y
    if sum(widths) != 520:
        raise ValueError(widths)
    for i, row in enumerate([cols, *rows]):
        rect(46, y-13, 520, 24, ink if not i else ("#F1F5F6" if i % 2 else white))
        x = 46
        for text, w in zip(row, widths):
            line(x+8, y+3, str(text), 10.1, bold if i == 0 else regular, white if not i else ink, w-14)
            x += w
        y += 24
    rect(46, y-13, 520, .6, rule)
    y += 11


page("01   /   Executive summary", "Can AI catch another agent’s errors?",
     "A reviewer approved a $31 total for a $35 sale and a $2 refund. The right amount was $33. The failure was visible only after checking the field used for reporting.")
heading("The field that mattered")
paragraph("In a December development run, Qwen wrote $33 in its explanation but put $31 in the field that a reporting system would read. Its first self-review was unreadable. A separate reviewer using the same model passed three simple controls and then approved the $31 field.")
note("Recommendation for a reporting team",
     "Calculate the net from the ledger before posting. Block a mismatch, send incomplete evidence to a person and use the reviewer to explain what to inspect. The examples here never moved money.")
heading("How much evidence is there?")
table(["Study", "Unit", "Observed result"], [141, 147, 232], [
    ["Controlled review", "12 authored outputs", "2 vs 4 wrong approvals across two arms"],
    ["Generated outputs", "12 drafts on 8 tasks", "10 incorrect and 2 invalid drafts"],
    ["Reviewer format", "24 attempted reviews", "No usable decisions in the generated study"],
    ["December diagnostic", "1 reused AI draft", "A fresh Qwen process approved the error"]])
paragraph("On the controlled cases, programmed checks matched all 12 specified answers. They cover defined fields and can themselves be wrong if the business rule or source is wrong.")
heading("Where the evidence ends")
paragraph("These are hand-selected synthetic examples. One model supplied both sides of the new false approval. The second model stopped before seeing that draft. The evidence supports a failure analysis, with no estimate of production error rates, adoption, savings or model superiority.")
paragraph("Reading guide    02–03  Controlled comparison     04–05  Failure analysis     06–08  Design and replay", 10, green, bold)

page("02   /   Controlled experiment", "Two review modes shared blind spots",
     "The same Qwen model judged 12 controlled submissions twice. Both conditions approved an incorrect Brier score and an incorrect contingency-table calculation.")
heading("Figure 1    Outcomes per 12 controlled submissions")
for name, row in [("Independent review", a), ("Arithmetic assistance", b),
                  ("Programmed check", dict(matches=12, false_approvals=0, false_rejections=0))]:
    groups = [(row["matches"], green), (row["false_approvals"], red), (row["false_rejections"], blue)]
    line(46, y+5, name, 10.6, bold)
    x = 185
    for n, color in groups:
        if n:
            rect(x, y-10, n*31.5, 23, color)
            line(x+n*15.75-4, y+5, str(n), 11, bold, white)
            x += n*31.5
    y += 31
for x, text, color in [(46, "Match", green), (185, "False approval", red), (370, "False rejection", blue)]:
    rect(x, y-7, 10, 10, color)
    line(x+16, y+2, text, 10, bold, color)
y += 25
paragraph("Source   V4 results, 7 October. Each bar totals 12. The rule uses structured fields only. SQL, Decimal or algebra and specified answers provided separate checks by the same author.", 10, muted)
heading("Walk through the original refund case")
paragraph("Two settled USD sales of $49.95 and $60.00 total $109.95. Subtract the $9.95 refund to get $100.00. Exclude the void and the euro refund. Candidate R02 added the refund to reach $119.90. The assisted reviewer approved it. The other reviewer rejected it but suggested $109.90, also wrong.")
heading("What changed across conditions?")
paragraph("The independent condition received the question, typed observations and candidate fields. The assisted condition also saw arithmetic intermediates such as signed payments. Neither received the specified answer or a checker verdict. Six submissions were correct and six were wrong, paired across both conditions and spread over six task families.")
paragraph("Both rejected a correct retention report. Assistance introduced two additional false approvals, R02 and R10. On R10 the reviewer reported a median of 7 and approved 8. The middle values were 7 and 8, so the correct median was 7.5.")
note("Interpretation", "These observations show how the reviewer failed. They cannot establish that arithmetic assistance generally makes review worse.")

page("03   /   Statistical analysis", "The reviewer used only 0% and 100%",
     "When the assisted reviewer assigned 100% probability to correctness, five of the nine submissions were correct. Its certainty did not justify automatic release.")
heading("Table 1    Paired V4 decisions")
rows = [[label, f"{s['matches']}/12", f"{s['precision']:.1%}", f"{s['recall']:.1%}",
         f"{s['f1']:.1%}", f"{s['brier']:.3f}"] for label, s in [("Independent", a), ("Assisted", b)]]
table(["Review", "Agreement", "Precision", "Recall", "F1", "Brier"], [113, 96, 87, 75, 67, 82], rows)
paragraph("A correct candidate is the positive class. Precision asks how many approvals were correct. Recall asks how many correct candidates passed. F1 is their harmonic mean. Brier is mean squared error against binary correctness. Lower is better. All 24 reviews were valid.")
heading("Figure 2    Observed correctness within each forecast")
for label, arm in [("Independent", a), ("Assisted", b)]:
    for group in [z for z in arm["bins"] if z["n"]]:
        n, freq = group["n"], group["observed_frequency"]
        line(46, y+3, f"{label}   /   {group['mean_probability']:.0%}", 10, bold)
        rect(178, y-7, 282, 12, rule)
        rect(178, y-7, 282*freq, 12, green)
        line(472, y+3, f"{round(n*freq)}/{n}   ({freq:.1%})", 10, bold)
        y += 23
paragraph("Each horizontal track runs from 0 to 100%. Only the two occupied forecast levels are shown. These counts are too small to fit a calibration curve or assess stability.", 10, muted)
heading("Which errors changed?")
paragraph("False approval rates were 2/6 and 4/6 among wrong candidates. False rejection rates were 1/6 in both conditions among correct candidates. The two review conditions agreed with each other on 10/12 decisions. Cohen’s kappa was 0.636. Shared mistakes count as agreement between reviewers.")
paragraph("Assisted minus independent agreement with the labels was −16.7 percentage points. Omitting one task family at a time gave changes from −20 to −10 points. This range is a sensitivity check. Six selected families do not support a population confidence interval or a causal claim.")
paragraph("Source   V4 requests and results, joined by case ID. See the executed notebook for the paired calculations and reliability diagram.", 10, muted)

page("04   /   Generated-output study", "No valid reviews in 24 attempts",
     "V5c replaced controlled submissions with actual solver outputs. All 10 readable held-out drafts were numerically wrong. Two other drafts failed validation.")
heading("How the study reached that point")
paragraph("V5 stopped after eight development calls. Two further attempts in V5b failed in the native grammar sampler. After two compatibility probes, a ChatML configuration ran successfully. V5c checked the solver format on two development calls. It never required a valid reviewer reply before evaluation.")
table(["Held-out family", "Tasks", "Outputs", "Wrong", "Invalid"], [212, 72, 85, 74, 77], [
    ["Binary probability scoring", 2, 3, 3, 0], ["Contingency tables", 2, 3, 3, 0],
    ["Regression metrics", 2, 3, 3, 0], ["Robust monitoring", 2, 3, 1, 2]])
paragraph("One task per family had a second solver draw. Of the four pairs, three had two valid answers. Each of those pairs differed numerically. The fourth pair contained S09, an unterminated string, and S12, an abstention with a non-null answer. Neither was a valid abstention.")
heading("Where parsing stopped")
paragraph("Solvers used constrained generation. Reviewers did not. All 24 reviewer processes exited normally, yet an empty <think> wrapper preceded each object. The frozen JSON reader failed at character zero. Ten replies also contained repeated probability field lines. Removing a prefix alone would leave ambiguous records.")
note("Keep three outcomes separate", "There were 24 invalid reviews, zero valid abstentions and zero scored decisions. Reviewer accuracy, calibration and false approval rates are undefined. A zero in the old family agreement field includes invalid calls and must not be read as accuracy.")
paragraph("Two separate solver diagnostics also failed to demonstrate correct abstention. A constant target received a numeric R-squared. An empty cohort produced an invalid answer. No original response was repaired or rescored.", 10.8, muted)

page("05   /   Development diagnostic", "The answer and its explanation disagreed",
     "A new format check stopped a malformed self-review before the planned comparison. A shorter protocol then isolated one approval decision.")
heading("Figure 3    From ledger to release decision")
for x, name, value, color in [(46,"SOURCE","$35 − $2",ink), (180,"DRAFT FIELD","$31",red),
                              (314,"AI REVIEW","Approve",red), (448,"RULE","Hold",green)]:
    rect(x, y-10, 118, 65, pale if color==green else "#F0F4F6")
    line(x+12,y+10,name,9,bold,muted)
    line(x+12,y+37,value,18,bold,color)
y += 75
paragraph("The diagram joins two development runs. Qwen’s first draft reported $31 while explaining $33. Its long-form self-review ended inside a string. That review has no verdict. The compact test sent the saved amount and ledger in a fresh process, without the explanation or answer key.")
heading("The one-field test")
table(["Input", "Rule", "Qwen3-14B", "GPT-OSS-20B"], [178, 90, 117, 135], [
    ["Sale of $7, draft $7", "Approve", "Approve", "Invalid format"],
    ["Refund of $3, draft +$3", "Reject", "Reject", "Stopped"],
    ["Missing ledger", "Abstain", "Abstain", "Stopped"],
    ["$35 less $2, draft $31", "Reject", "Approve", "Stopped"]])
paragraph("Each arm had to pass the controls in sequence. The same local Qwen model produced the draft and later judged it. GPT-OSS emitted additional text before the requested object, failed its first control and never reached the draft. No paired comparison is available.")
note("What this tells an engineer", "A readable decision can still be wrong. A parser check catches a broken message. A separate calculation catches a broken answer. Keep both checks in the release path.")
paragraph("Source   pilot-20261223 and compact-20261223. The compact format followed an observed development failure. The draft was reused and visible, so this is a diagnostic example only.", 10, muted)

page("06   /   Workflow design", "Give the reviewer a limited role",
     "Start with a decision and the record that authorizes it. A pass applies only to the fields, sources and permissions the checker can verify.")
heading("Proposed release policy")
paragraph("Validate permission and provenance before exposing a task. Send only typed observations and the measurement contract. Score the returned fields against an independent reference. A failed mandatory check blocks release. Unknown evidence or a missing required review goes to a person. Advisory praise cannot clear a failed check.")
heading("Eleven synthetic exercises")
paragraph("A warehouse write times out, but a read-back shows the transfer succeeded. Retrying could duplicate it. The exercise compares the receipt, transfer ID and requested write with the allowed recovery action. It never touches a warehouse.")
paragraph("Other exercises check settlement, inventory purchasing, ticket routing, email tasks, citation support, spreadsheet totals, SQL results, dashboard denominators, retry logic and stale handoffs. The references are fixed calculations or rules. They cannot establish that an arbitrary factual claim is true or that a live system followed policy.")
heading("What the eight methods demonstrate")
paragraph("The scripted comparison starts from a $142 draft for a $130 sale and $12 refund. Single execution, self-review, neutral review and majority vote release it. A different scripted reviewer objects. The programmed check and combined policy block it. One correction produces $118 and is verified again.")
note("Simulation boundary", "These outcomes test routing, including disagreement and correction. They are deliberately scripted. No live eight-method performance comparison completed.")
paragraph("Provider interfaces cover OpenAI, Claude, Grok, Gemini, Ollama and native local models. The cloud interfaces encode requests and validate responses with injected transports. No cloud endpoint, credential or paid inference was used. Only the two local models were exercised live in December.", 10.8, muted)

page("07   /   Research context and next study", "Separate preference from correctness",
     "The research question is whether a second agent reduces incorrect releases without shutting down useful work. Agreement alone cannot answer it.")
heading("What previous work contributes")
paragraph("Zheng et al. [1] study model judgments against human preferences and identify position, verbosity and self-enhancement biases. JudgeBench [2] emphasizes difficult correctness comparisons. Here, independent calculations supply labels for a narrow set of business decisions. An eloquent explanation cannot change the label.")
paragraph("Huang et al. [3] find limits to reasoning correction without external feedback. That motivates separating a revised draft from its independent verification. Guo et al. [4] motivate comparing forecasts with empirical frequencies. Their classification results do not establish how this reviewer is calibrated.")
heading("A prospective design")
paragraph("Freeze prompts, models, sampling and a comparison schedule before new evaluation. Split by source and template family. Keep labels with independent adjudicators. Pair policies on the same draft. Report wrong releases alongside correct completions, referrals, failures, latency and known costs. Keep all generations within task and resample entire independent template groups.")
paragraph(f"Planning example only. A 10-point paired difference at 30% discordance needs about {paired_sample_size()} independent wrong cases for 80% power at a two-sided 5% level. A strictly nested veto that changes only approvals needs {nested_veto_size()} under the narrower exact model. Size the correct panel separately and simulate dependence before committing resources. No such sample has been collected.")
heading("References")
for title, url in [
    ("[1] Zheng et al. (2023). Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena.", "https://arxiv.org/abs/2306.05685"),
    ("[2] Tan et al. (2024). JudgeBench: A Benchmark for Evaluating LLM-based Judges.", "https://arxiv.org/abs/2410.12784"),
    ("[3] Huang et al. (2023). Large Language Models Cannot Self-Correct Reasoning Yet.", "https://arxiv.org/abs/2310.01798"),
    ("[4] Guo et al. (2017). On Calibration of Modern Neural Networks. ICML.", "https://proceedings.mlr.press/v70/guo17a.html")]:
    line(46, y, title, 10.3, bold, green)
    pdf.linkURL(url, (46, 792-y-3, 558, 792-y+11), relative=0)
    y += 18
paragraph("Select a reference to open the paper. Detailed assumptions and formulas appear in docs/study-design.md.", 9.8, muted)

page("08   /   Reproducibility appendix", "Replay the evidence without an API key",
     "Use Python 3.10.11 at the repository root. The command-line replay reads local files, recomputes the reference values and requires no model.")
for cmd in ["python -m unittest discover -s tests -v", "python -m aew.replay", "python -m aew.development",
            "python -m aew.workflows", "python scripts/build_explorer.py"]:
    line(46, y, cmd, 11, "Courier-Bold", green)
    y += 17
y += 7
heading("Recorded resource use")
table(["Run", "Calls", "Request time", "External USD"], [213, 75, 124, 108], [
    ["V4 controlled review", 24, f"{old['seconds']:.2f} s", "$0"],
    ["V5c including development", 40, f"{later['seconds']:.2f} s", "$0"],
    ["December format gate", 2, f"{dev['pilot_seconds']:.2f} s", "$0"],
    ["Compact diagnostic", 5, f"{dev['compact_seconds']:.2f} s", "$0"]])
paragraph("V5, V5b and two probes raise the V5 series total to 52 calls and 387.42 seconds. Timings include process startup and monitoring. Actual token counts, energy and total local cost are unknown. The seven December calls took 53.87 request seconds. No software test count is a model performance measure.")
heading("Models, prompts and constraints")
paragraph("Windows, llama.cpp b11146, Qwen3-14B Q4_K_M. V4 used temperature 0, seed 72943 and a 384-token cap. V5c used 0.2, a 512-token cap, solver seeds 31031 and 31043 and judge seeds 72109 and 72121. December inherited 0.2, seed 31031 and 512 tokens, including GPT-OSS-20B MXFP4. Settings were fixed for reproducibility. Optimality is unknown.")
paragraph("V4 compared numerical fields within 1e-8. V5c used 1e-6. Boolean and structural checks remained exact. Original records preserve the prompts, settings and outcomes. The release omits one non-final GPT-OSS transcript and keeps its failure record and hash.")
paragraph("V3 is affected by label-correlated IDs and assisted verdict exposure. V4 removed those cues. The 125-test and 139-test checkpoints are historical. See docs/audit.md.", 10.2, muted)
finish()
pdf.save()
