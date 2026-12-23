"""Post-hoc decision rules on V4. No new judgments, model runs or production actions."""
from __future__ import annotations

from argparse import ArgumentParser
import csv
import json
import sys

from .blinded_ds import evaluate
from .replay import ARMS, REPORTS, require, v4
from .schema import load
from .statistics_lab import Observation, paired

TITLES = {
    "unchecked": "No check",
    "neutral": "Independent review",
    "assisted": "Assisted review",
    "concordance": "Both must agree",
    "rule": "Programmed check",
    "hybrid": "Independent + check",
    "assisted_hybrid": "Assisted + check",
}
ACTION = {"pass": "release", "fail": "block", "unknown": "refer"}


def mandatory(vote, check):
    if "block" in (vote, check):
        return "block"
    return "release" if vote == check == "release" else "refer"


def route(neutral, assisted, checked):
    """Compute decisions before joining labels. A vote conflict has no automatic winner."""
    a, b, c = (ACTION[v] for v in (neutral, assisted, checked))
    return dict(unchecked="release", neutral=a, assisted=b,
                concordance=a if a == b else "refer", rule=c, hybrid=mandatory(a, c),
                assisted_hybrid=mandatory(b, c))


def tally(rows, key):
    groups = {"right": [], "wrong": [], "held_right": [], "held_wrong": [], "refer": []}
    for row in rows:
        action = row["actions"][key]
        label = "right" if row["correct"] else "wrong"
        bucket = {"release": label, "block": "held_"+label, "refer": "refer"}[action]
        groups[bucket].append(row["case"])
    return {**{k: len(v) for k, v in groups.items()}, "cases": groups, "n": len(rows)}


def neutral_pair(rows):
    def obs(key):
        mapping = {"release": "pass", "block": "fail", "refer": "abstain"}
        return [Observation(task=r["case"], family=r["family"],
                            truth="pass" if r["correct"] else "fail",
                            verdict=mapping[r["actions"][key]]) for r in rows]

    return {name: paired(obs("neutral"), obs("hybrid"), cluster="family", endpoint=name)
            for name in ("correct_release", "wrong_release")}


def audit():
    original = v4()
    rows = []
    for case in original["cases"]:
        key = case["id"]
        control = load(REPORTS/"blinded-v4-20261007"/"fixtures"/f"{key}.json")
        # A frozen intended label is unnecessary for either recommendation or release.
        operational = {k: v for k, v in control.items() if k not in ("intended_label", "gold_answer")}
        check = evaluate(operational)["disposition"]
        a, b = [case["reviews"][arm] for arm in ARMS]
        decisions = route(a["verdict"], b["verdict"], check)
        require(case["label"] in ("pass", "fail"), key)
        rows.append({"case": key, "family": case["family"], "correct": case["label"] == "pass",
                     "request_a": a["request"], "request_b": b["request"], "actions": decisions})
    return {"scope": "Post-hoc routing on the same 12 authored V4 cases. No business action.",
            "titles": TITLES, "rows": rows, "policies": {k: tally(rows, k) for k in TITLES},
            "paired": neutral_pair(rows)}


def write_csv(result, fp):
    out = csv.writer(fp, lineterminator="\n")
    fields = ["case", "family", "correct", "request_a", "request_b"]
    out.writerow([*fields, *TITLES])
    for row in result["rows"]:
        out.writerow([*(row[k] for k in fields), *(row["actions"][k] for k in TITLES)])


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--csv", action="store_true")
    if parser.parse_args().csv:
        write_csv(audit(), sys.stdout)
    else:
        print(json.dumps(audit(), allow_nan=False, indent=2))
