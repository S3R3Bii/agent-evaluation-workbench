"""Draw the three portfolio figures from the records the offline reader replays."""
from html import escape
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from aew.replay import require
from scripts.build_explorer import snapshot

INK, SUB, TEAL, RUST = "#142f43", "#40596c", "#006a60", "#aa371e"
RULE, MINT, PEACH = "#bdd2d5", "#e3f4ef", "#fbe9e1"


def label(x, y, value, size=26, color=INK, weight=500, anchor="start"):
    return (f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
            f'fill="{color}" text-anchor="{anchor}">{escape(str(value))}</text>')


def box(x, y, w, h, color, radius=0):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{color}"/>'


def page(tag, title, description, marks, note):
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="960" height="576" viewBox="0 0 960 576" '
        'role="img" aria-labelledby="title description">',
        f'<title id="title">{escape(title)}</title><desc id="description">{escape(description)}</desc>',
        '<g font-family="Arial, Helvetica, sans-serif">',
        box(0, 0, 960, 576, "#ffffff"), box(0, 0, 960, 9, TEAL),
        label(44, 61, tag, 23, TEAL, 700), label(44, 120, title, 43, INK, 700),
        *marks, box(44, 485, 872, 2, RULE), label(44, 536, note, 24, SUB),
        '</g></svg>', '',
    ]
    return "\n".join(parts).encode("utf8")


def refund(dev):
    sale, returned = dev["rows"]
    draft = dev["draft"]["answer"]["net_usd"]
    verified = dev["check"]["expected"]["net_usd"]
    vote = next(v for v in dev["votes"] if v["index"] == 3)
    require(sale["kind"] == "sale" and returned["kind"] == "refund"
            and sale["amount"] - returned["amount"] == verified != draft
            and vote["decision"] == "approve" and dev["check"]["status"] == "fail", "refund trace")
    equation = f'${sale["amount"]:g} sale  −  ${returned["amount"]:g} refund  =  ${verified:g}'
    return page("01    /    REFUND RECONCILIATION", "The reviewer approved a wrong total",
                f"The draft contained ${draft:g}. A separate Qwen session approved it. "
                f"Recalculation from the two synthetic records gives ${verified:g}.", [
                    label(44, 188, equation, 35, SUB, 500),
                    box(44, 231, 424, 214, PEACH, 12), box(492, 231, 424, 214, MINT, 12),
                    label(74, 279, "Submitted field", 29, RUST, 700),
                    label(522, 279, "Recalculated total", 29, TEAL, 700),
                    label(70, 365, f"${draft:g}", 80, RUST, 700),
                    label(518, 365, f"${verified:g}", 80, TEAL, 700),
                    label(74, 415, "Qwen approved", 27), label(522, 415, "Check caught the error", 27)
                ], "One development example  ·  Synthetic records  ·  Amounts in USD")


def agreement(routing):
    rows = [r for r in routing["rows"] if not r["correct"]]
    require(len(rows) == 6 and len(routing["rows"]) == 12, "six wrong submissions")
    shared = [r["case"] for r in rows if r["actions"]["concordance"] == "release"]
    require(len(shared) == 2, "shared approvals")
    marks = [label(44, 179, "Wrong answers", 26, SUB)]
    for j, r in enumerate(rows):
        marks.append(label(364 + j * 99, 179, r["case"], 25, SUB, 700, "middle"))
    for i, (key, name) in enumerate((("neutral", "Qwen alone"), ("assisted", "Qwen + hints"),
                                     ("rule", "Programmed check"))):
        y = 199 + i * 88
        marks.append(label(44, y + 46, name, 26, INK, 600))
        for j, r in enumerate(rows):
            release = r["actions"][key] == "release"
            x = 320 + j * 99
            marks.extend([box(x, y, 88, 70, PEACH if release else MINT, 7),
                          label(x + 44, y + 44, "Pass" if release else "Hold", 24,
                                RUST if release else TEAL, 700, "middle")])
    return page("02    /    SAME MODEL, TWO REVIEW CONDITIONS", "Both reviews missed the same errors",
                "Only the six wrong submissions from the twelve-case study are shown. "
                "A pass means a false approval. The programmed check caught all six.",
                marks, f"Only wrong submissions shown  ·  Both reviews passed {' and '.join(shared)}.")


def controls(pair):
    first, second = pair["old"]["controls"][-1], pair["controls"][-1]
    require(first["status"] == "invalid" and second["status"] == "valid"
            and second["observed"] == "approve" and second["expected"] == "reject"
            and not pair["examples"], "two stopped control runs")
    candidate = second["input"]["proposed_answer"]
    source, = second["input"]["source"]
    marks = []
    for i, (entry, name, result, detail) in enumerate((
            (first, "Original run", "No usable vote", "The final answer could not be isolated."),
            (second, "JSON required", "Valid format, wrong approval",
             f"GPT-OSS accepted {candidate}. The only source value was {source}."))):
        y = 170 + i * 151
        marks.extend([box(44, y, 162, 115, PEACH, 10),
                      label(125, y + 38, "STOP", 22, RUST, 700, "middle"),
                      label(125, y + 88, f'C{entry["slot"]:02d}', 43, RUST, 700, "middle"),
                      label(233, y + 23, name, 24, TEAL, 700), label(233, y + 65, result, 33, INK, 700),
                      label(233, y + 106, detail, 26, SUB)])
    return page("03    /    TWO-MODEL DEVELOPMENT CHECKS", "Neither run reached evaluation",
                "The original run stopped at the first invalid vote. The amended run stopped "
                "when GPT-OSS approved a deliberately wrong answer.", marks,
                "Qwen and GPT-OSS  ·  No held-out model comparison is available.")


def figures(data):
    return {"refund.svg": refund(data["dev"]), "agreement.svg": agreement(data["routing"]),
            "controls.svg": controls(data["paired"])}


if __name__ == "__main__":
    directory = ROOT / "figures"
    directory.mkdir(exist_ok=True)
    for filename, content in figures(snapshot()).items():
        (directory / filename).write_bytes(content)
