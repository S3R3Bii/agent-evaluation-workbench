"""Build the December control supplement offline with ReportLab 4.4.9."""
import argparse
from io import BytesIO
from math import isclose
from pathlib import Path
import sys

from reportlab.lib.colors import HexColor
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from aew.paired_direct import PRIOR, CURRENT
from aew.paired_study import insist
from aew.paired_view import snapshot
from aew.release_replay import audit
from aew.schema import load

INK, GREEN, RED, MUTED = "#132F3D", "#086B63", "#AC361E", "#425C67"
PALE, RULE, WHITE, BLUE = "#E9F5F2", "#DCE5E6", "#FFFFFF", "#4F6085"
REGULAR, BOLD = "Helvetica", "Helvetica-Bold"


class Report:
    def __init__(self, stream):
        self.pdf = Canvas(stream, pagesize=(612, 792), invariant=True, pageCompression=1)
        self.pdf.setTitle("Agent Evaluation Workbench | When to stop an automated review")
        self.pdf.setAuthor("Agent Evaluation Workbench")

    def box(self, x, y, width, height, color):
        self.pdf.setFillColor(HexColor(color))
        self.pdf.rect(x, 792-y-height, width, height, stroke=0, fill=1)

    def text(self, x, y, value, size=11, font=REGULAR, color=INK, width=None):
        value = str(value)
        limit = 566 - x if width is None else width
        if stringWidth(value, font, size) > limit + .1:
            raise ValueError(f"Text exceeds column at {x}, {y}: {value}")
        self.pdf.setFont(font, size)
        self.pdf.setFillColor(HexColor(color))
        self.pdf.drawString(x, 792-y, value)

    def body(self, y, text, size=11.5, color=INK, bottom=738, x=46, width=520):
        for row in simpleSplit(text, REGULAR, size, width):
            if y > bottom:
                raise ValueError(f"Paragraph exceeds frame at {y}: {row}")
            self.text(x, y, row, size, REGULAR, color, width)
            y += size * 1.36

    def page(self, number, label, title, lead):
        self.box(0, 0, 612, 8, GREEN)
        self.text(46, 39, "AGENT EVALUATION WORKBENCH", 9, BOLD, GREEN)
        self.text(408, 39, "RESEARCH SUPPLEMENT   /   2026", 9, BOLD, MUTED)
        self.box(46, 52, 520, 1, RULE)
        self.text(46, 79, f"{number:02}   /   {label.upper()}", 10, BOLD, GREEN)
        self.text(46, 117, title, 25.5, BOLD)
        self.body(150, lead, 13, MUTED, 190)
        self.box(46, 749, 520, 1, RULE)
        self.text(46, 770, "Synthetic records    /    Local evidence    /    23 December 2026", 9, REGULAR, MUTED)
        self.text(528, 770, f"{number:02}   /   03", 9, BOLD, GREEN)

    def heading(self, y, title):
        self.text(46, y, title, 14.5, BOLD)

    def note(self, top, title, message):
        self.box(46, top, 520, 91, PALE)
        self.box(46, top, 4, 91, GREEN)
        self.text(63, top+22, title, 12, BOLD, GREEN)
        self.body(top+43, message, 11.2, INK, top+78, 63, 483)


def read_evidence():
    frozen = snapshot()
    runs = []
    for folder, summary, rows in [(PRIOR, frozen["old"], frozen["old"]["controls"]),
                                  (CURRENT, frozen["report"], frozen["controls"])]:
        plan = load(folder / "plan.json")
        manifest = load(folder / "manifest.json")
        resources = summary["resources"]
        insist(summary["status"] == "failed_control" and len(rows) == resources["n"],
               "Unexpected activity outside controls")
        insist(isclose(resources["seconds"], manifest["measured_seconds"], abs_tol=1e-6)
               and resources["seconds"] <= manifest["wall_seconds"], "Timing mismatch")
        insist(plan["study"]["settings"] == frozen["settings"], "Sampling changed")
        runs.append((plan, manifest, resources, rows))
    original, amended = runs
    insist(original[0]["study"]["controls"] == amended[0]["study"]["controls"],
           "The controls changed")
    first, second = original[3][-1], amended[3][-1]
    insist(first["slot"] == 13 and first["error"] == "ambiguous_channel"
           and first["status"] == "invalid" and first["observed"] is None, "First stop")
    insist(second["slot"] == 14 and second["status"] == "valid"
           and second["expected"] == "reject" and second["observed"] == "approve", "Second stop")
    other = amended[3][4]
    insist(other["model"] == "qwen" and other["observed"] == "reject"
           and second["model"] == first["model"] == "gpt_oss"
           and other["input"] == second["input"], "Paired control")
    return runs


def stops(p, runs):
    old, new = runs
    c13, c14, c05 = old[3][-1], new[3][-1], new[3][4]
    value, proposal = c14["input"]["source"][0], c14["input"]["proposed_answer"]
    count = len(old[0]["study"]["controls"])
    p.page(1, "December development controls", "When should automated review stop?",
           f"The source contained only {value}. A reviewer approved {proposal}. An independent comparison "
           "would have stopped that value before it entered a report. Both development runs "
           "stopped before any evaluation task reached a model.")
    p.heading(221, "Figure 1    Where the two runs stopped")
    for i, (label, run) in enumerate(zip(("Original", "Amended"), runs)):
        y = 244 + i*32
        slot = run[3][-1]["slot"]
        p.text(46, y+15, label, 10.6, BOLD)
        for n in range(1, count+1):
            fill = GREEN if n < slot else RED if n == slot else RULE
            x = 131 + (n-1) * (435/count)
            p.box(x, y, 435/count-2, 22, fill)
            p.text(x+5, y+15, f"{n:02}", 10, BOLD, MUTED if n > slot else WHITE)
    for x, color, text in [(46, GREEN, "Passed"), (154, RED, "Stopped"), (265, RULE, "Unattempted")]:
        p.box(x, 313, 10, 10, color)
        p.text(x+16, 322, text, 10, BOLD, MUTED)
    p.body(345, f"Each row follows the same {count} required checks in order. A correct abstention counts as a pass. "
           "Each model had to solve, correct and review simple cases, including missing inputs.", 10.5, MUTED, 374)
    p.heading(397, f"Original C{c13['slot']:02}    No usable vote")
    p.body(420, "The GPT-OSS response opened a non-final section without closing it. The reader could "
           "not isolate a final answer. The run stopped with an invalid response. It supplied neither "
           "a rejection nor an abstention. The cause of the incomplete message remains unknown.", bottom=463)
    p.heading(496, f"Amendment C{c14['slot']:02}    A readable but incorrect approval")
    for i, (label, text, color) in enumerate([
        ("SOURCE LIST", str(c14["input"]["source"]), INK), ("PROPOSAL", proposal, INK),
        (f"QWEN   /   C{c05['slot']:02}", c05["observed"].title(), GREEN),
        (f"GPT-OSS   /   C{c14['slot']:02}", c14["observed"].title(), RED)]):
        x = 46 + i*133
        p.box(x, 512, 121, 60, "#F0F4F6")
        p.text(x+11, 531, label, 9.2, BOLD, MUTED)
        p.text(x+11, 557, text, 17, BOLD, color)
    p.body(595, "Both models received the same neutral review task. The new format restricted the possible "
           "responses. It could not force the correct choice. This single control cannot rank models.", bottom=632)
    p.note(644, "Recommendation for a reporting team",
           "Validate the message first. Recompute the proposed field from trusted records before writing "
           "it. Block mismatches and refer missing evidence or an unreadable required review to a person. "
           "No business action occurred in these tests.")
    p.pdf.showPage()


def routing(p, result):
    policy = result["policies"]
    agree = policy["concordance"]
    split = agree["cases"]
    insist(split["wrong"] == ["R06", "R07"] and split["held_right"] == ["R04"]
           and split["refer"] == ["R02", "R10"], "Review disagreements changed")
    total = len(result["rows"])
    right = sum(r["correct"] for r in result["rows"])
    wrong = total - right
    p.page(2, "October V4   /   Post-hoc replay", "Agreement can let the same error through",
           f"Requiring two approvals would still have released {agree['wrong']} wrong answers. This separate "
           f"replay applies {len(policy)} rules to {total} authored submissions. Qwen saw the records "
           "in both modes. Assisted review also supplied intermediate calculations.")
    p.heading(218, "Figure 2    Which submissions would move forward?")
    columns = [(194, "right", "Correct released", right, GREEN),
               (318, "wrong", "Wrong released", wrong, RED),
               (442, "refer", "Referred", total, BLUE)]
    p.text(46, 245, "Decision rule", 10.3, BOLD, MUTED)
    for x, _, title, den, col in columns:
        p.text(x, 245, f"{title} / {den}", 10, BOLD, col, 122)
    for i, (key, name) in enumerate(result["titles"].items()):
        y = 268 + i * 27
        row = policy[key]
        if i % 2 == 0:
            p.box(46, y-15, 520, 24, "#F3F7F8")
        p.text(51, y+1, name, 10.2, BOLD, INK, 140)
        for x, group, _, den, color in columns:
            n = row[group]
            p.box(x, y-9, 78, 11, RULE)
            if n:
                p.box(x, y-9, 78*n/den, 11, color)
            p.text(x+87, y+1, n, 10.7, BOLD, color)
    p.body(462, "Bars start at zero and use the denominator above each column. Remaining submissions are blocked. "
           "Referral means human review. Each row reuses the same decisions. No new model ran.", 10.2, MUTED, 490)
    p.heading(516, "What the totals conceal")
    p.body(539, f"Both modes approved {split['wrong'][0]} (an incorrect Brier score) and {split['wrong'][1]} "
           f"(an incorrect chi-square statistic). Both rejected {split['held_right'][0]}, a correct retention result. "
           f"Under the agreement rule, conflicting votes on {split['refer'][0]} and {split['refer'][1]} would send "
           "the refund and median calculations to a person.", bottom=578)
    p.body(605, f"Adding a mandatory programmed check to independent review cut wrong releases from "
           f"{policy['neutral']['wrong']} to {policy['hybrid']['wrong']}. Correct releases stayed at "
           f"{policy['hybrid']['right']} of {right}. The check alone released all {right} correct submissions.", bottom=635)
    p.note(644, "Why the result is limited",
           "The programmed rule checks specified fields against a calculation. The same author designed "
           "the cases and checks. A different mix of errors, incomplete records or an incorrect business "
           "rule could change these results. No production rate or savings can be inferred.")
    p.pdf.showPage()


def methods(p, runs):
    plan = runs[-1][0]
    cfg, env = plan["study"]["settings"], plan["runtime"]
    p.page(3, "Methods and evidence", "What ran and how to verify it",
           "The December question was whether review could prevent a wrong release while preserving "
           "correct work. The mandatory controls stopped both runs. Reviewer accuracy and policy "
           "comparisons on the planned evaluation tasks are unavailable.")
    p.heading(219, "Table 1    Measured resources by run")
    grid = [["Protocol", "Calls", "Request time", "Elapsed", "Peak MiB", "External USD"]]
    for label, (_, receipt, resources, _) in zip(("Original", "Amended"), runs):
        peak = max(m["peak_device_mib"] for m in resources["by_model"].values())
        grid.append([label, resources["n"], f"{resources['seconds']:.2f} s",
                     f"{receipt['wall_seconds']:.2f} s", f"{peak:,.0f}", f"${resources['external_usd']:.2f}"])
    for i, row in enumerate(grid):
        y = 234 + 24*i
        p.box(46, y, 520, 24, INK if i == 0 else "#F0F4F6" if i == 1 else WHITE)
        for x, cell in zip([55, 146, 206, 314, 394, 477], row):
            p.text(x, y+16, cell, 10.3, BOLD if not i else REGULAR, WHITE if not i else INK)
    p.body(325, "Request time sums physical calls once. Elapsed time includes surrounding checks. Peak memory "
           "covers the whole GPU, including other workloads. Token totals, energy and local cost are unknown.",
           10.5, MUTED, 360)
    p.heading(385, "What changed between runs")
    p.body(407, "Originally, Qwen used constrained ChatML and GPT-OSS used its native template without "
           "a grammar. The amendment required both to return one bare JSON object using constrained "
           "ChatML. This compatibility mode may disadvantage GPT-OSS. The effect of the format is unknown.",
           bottom=458)
    p.body(483, f"{env['os']}, Python {env['python']}, {env['runtime']}. Models used "
           f"{env['models']['qwen'].removesuffix('.gguf')} and {env['models']['gpt_oss'].removesuffix('.gguf')}. "
           f"Each fresh process used {cfg['cpu_threads']} threads, a {cfg['context']:,}-token context, a "
           f"{cfg['output_limit']}-token output cap, temperature {cfg['temperature']}, seed {cfg['seed']} and a "
           f"{cfg['per_call_timeout']}-second timeout. The inherited settings were not optimized.", bottom=540)
    p.heading(565, "Replay from the repository root")
    for i, cmd in enumerate([f"python -m aew.paired_analysis --directory reports/{PRIOR.name}",
                             "python -m aew.paired_analysis", "python -m aew.release_replay --csv"]):
        p.text(46, 589+16*i, cmd, 10.5, "Courier-Bold", GREEN)
    p.body(650, f"Sources   reports/{PRIOR.name}/ and reports/{CURRENT.name}/ each contain plan.json, "
           "calls.jsonl and manifest.json. The V4 replay uses reports/blinded-v4-20261007/. "
           "See docs/paired-study-plan.md and docs/paired-amendment.md for the stopping rules.",
           10.7, MUTED, 693)
    p.body(715, "Rebuild with ReportLab 4.4.9 using python scripts/build_control_report.py --out copy.pdf. "
           "The builder reads frozen records offline and requires an unused destination.", 10.7, MUTED)
    p.pdf.showPage()


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--out", type=Path, default=ROOT / "reports" / "controls-20261223.pdf")
    target = args.parse_args().out
    stream = BytesIO()
    report = Report(stream)
    runs = read_evidence()
    stops(report, runs)
    routing(report, audit())
    methods(report, runs)
    report.pdf.save()
    with target.open("xb") as output:
        output.write(stream.getvalue())


if __name__ == "__main__":
    main()
