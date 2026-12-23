"""Reconstruct action-level outcomes and matched reviewer diagnostics from frozen calls."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import median

from .paired_cases import FAMILIES, LEVELS, MODELS
from .paired_study import METHODS, insist, replay as first_replay
from .paired_direct import CURRENT, replay, PRIOR
from .statistics_lab import Observation, paired, summarize

DEFAULT = CURRENT
TITLES = {
    "single": "Single execution",
    "self_review": "Self-review",
    "independent": "Independent context",
    "cross_model": "Cross-model review",
    "deterministic": "Programmed check",
    "hybrid": "Review + check",
    "consensus": "Consensus",
    "iterative": "Correct and verify",
}


def action_counts(rows, method):
    """Every assigned workflow is in the denominator. Incorrect drafts may be corrected."""
    paths = [r["methods"][method] for r in rows]
    totals = Counter()
    for p in paths:
        action, label = p["action"], p["correct"]
        if action == "release":
            insist(type(label) is bool, "An unlabeled value cannot be released")
            totals["right" if label else "wrong"] += 1
        elif action in ("block", "refer"):
            totals[action] += 1
        else:
            raise ValueError("Unknown action")
    insist(sum(totals.values()) == len(rows), "Action accounting")
    return {
        "n": len(paths), "right": totals["right"], "wrong": totals["wrong"],
        "block": totals["block"], "refer": totals["refer"],
        "correct_blocked": sum(p["action"] == "block" and p["correct"] is True for p in paths),
        "calls": sum(len(p["calls"]) for p in paths),
        "median_seconds": median(p["seconds"] for p in paths) if paths else None,
        "seconds": sum(p["seconds"] for p in paths),
    }


def policy_table(rows):
    return {m: action_counts(rows, m) for m in METHODS}


def observed(row, call):
    if call["status"] == "invalid":
        verdict = "invalid"
    elif call["status"] == "abstain":
        verdict = "abstain"
    else:
        verdict = {"approve": "pass", "reject": "fail"}[call["value"]]
    return Observation(task=row["task"], attempt=row["origin"], family=row["family"],
                       complexity=row["complexity"], truth="pass" if row["correct"] else "fail",
                       verdict=verdict, seconds=call["seconds"], external_usd=0, error=call.get("error"))


def reviewers(rows):
    """Each neutral model judges the very same readable candidates. Ignore authorship cues."""
    by_model = {m: [] for m in MODELS}
    for r in rows:
        if r["answer"] is None:
            continue
        for m in MODELS:
            key = m if r["origin"] == "constructed" else "same" if m == r["origin"] else "other"
            c = r["calls"][key]
            insist(c["request"]["role"] == "neutral" and c["request"]["model"] == m, "Arm mismatch")
            by_model[m].append(observed(r, c))
    return dict(arms={model: summarize(obs) for model, obs in by_model.items()},
                paired=paired(*by_model.values(), cluster="family"),
                missing_drafts=sum(r["answer"] is None for r in rows))


def matched_veto(rows):
    """Use the same label and same review response for both policies. No post-repair comparison."""
    left, right = [], []
    for r in rows:
        if r["correct"] is None:
            continue
        for arm, key in [(left, "independent"), (right, "hybrid")]:
            action = r["methods"][key]["action"]
            # A non-release is a zero on the release endpoint regardless of referral reason.
            arm.append(Observation(task=r["task"], attempt=r["origin"], family=r["family"],
                                   truth="pass" if r["correct"] else "fail",
                                   verdict={"release": "pass", "block": "fail", "refer": "invalid"}[action]))

    def difference(endpoint):
        summary = paired(left, right, cluster="family", endpoint=endpoint)
        # Veto outcomes are actions, not independent votes. Kappa is not a routing estimand.
        return {k: summary[k] for k in ("tasks", "clusters", "delta", "n", "leave_one_out",
                                         "left_only", "right_only")}
    return {endpoint: difference(endpoint) for endpoint in ("wrong_release", "correct_release")}


def sampling(calls):
    by_phase = {}
    for phase in ("control", "generated", "diagnostic"):
        selected = [x for x in calls if x["request"]["phase"] == phase]
        by_phase[phase] = dict(count=len(selected), seconds=sum(x["seconds"] for x in selected))
    by_model = {}
    for m in MODELS:
        selected = [x for x in calls if x["request"]["model"] == m]
        values = [c["seconds"] for c in selected]
        peaks = [c["gpu_peak_mib"] for c in selected if c.get("gpu_peak_mib") is not None]
        by_model[m] = dict(n=len(values), median_seconds=median(values) if values else None,
                           seconds=sum(values), peak_device_mib=max(peaks, default=None),
                           statuses=dict(Counter(c["status"] for c in selected)))
    return dict(n=len(calls), by_phase=by_phase, by_model=by_model,
                seconds=sum(x["seconds"] for x in calls),
                external_usd=sum(x["external_usd"] for x in calls),
                total_cost_usd=None, input_tokens=None, output_tokens=None,
                errors=dict(Counter(x["error"] for x in calls if x.get("error"))))


def analyze(study):
    report = dict(status=study["status"], resources=sampling(study["calls"]))
    if study["status"] != "complete":
        report["reason"] = "Stopped study. No complete comparison is available."
        return report
    generated = [x for x in study["rows"] if x["origin"] in MODELS]
    controlled = [x for x in study["rows"] if x["origin"] == "constructed"]
    insist(len(generated) == 32 and len(controlled) == 16, "Design mismatch")
    corrected = [x for x in generated if "correct" in x["calls"]]
    report.update(
        tasks=len({r["task"] for r in generated}), drafts=len(generated),
        valid_drafts=sum(r["answer"] is not None for r in generated),
        correct_drafts=sum(r["correct"] is True for r in generated),
        wrong_drafts=sum(r["correct"] is False for r in generated),
        corrections=len(corrected),
        fixed=sum(r["methods"]["iterative"]["correct"] is True for r in corrected),
        methods=policy_table(generated), veto=matched_veto(generated),
        generated_review=reviewers(generated), controlled_review=reviewers(controlled),
        by_complexity={k: policy_table([x for x in generated if x["complexity"] == k]) for k in LEVELS},
        by_family={k: policy_table([x for x in generated if x["family"] == k]) for k in FAMILIES},
        by_solver={k: policy_table([x for x in generated if x["origin"] == k]) for k in MODELS},
    )
    return report


def examples(study):
    data = {t["id"]: t for t in study["study"]["cases"]}
    output = []
    for row in study["rows"]:
        first = next(iter(row["calls"].values()))
        item = {k: row[k] for k in ("task", "origin", "family", "complexity", "answer",
                                    "reference", "correct")}
        item["source"] = data[row["task"]]["source"]
        item["question"] = first["request"]["payload"]["question"]
        item["calls"] = {k: {**{f: v[f] for f in ("value", "slot", "status", "seconds")},
                             "model": v["request"]["model"]} for k, v in row["calls"].items()}
        if "methods" in row:
            item["methods"] = row["methods"]
        output.append(item)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=DEFAULT)
    parser.add_argument("--examples", action="store_true")
    args = parser.parse_args()
    study = first_replay(PRIOR) if args.directory.resolve() == PRIOR.resolve() else replay(args.directory)
    result = analyze(study)
    if args.examples:
        result["examples"] = examples(study)
    print(json.dumps(result, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
