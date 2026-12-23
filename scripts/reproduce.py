"""Offline verification of the packaged studies, data tables and dashboard."""
from __future__ import annotations

import argparse
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from aew import __version__
from aew.release_replay import write_csv
from aew.replay import ARMS, require
from scripts.build_explorer import build, snapshot
from scripts.verify_distribution import check
from scripts.build_portfolio_figures import figures


def exports(data):
    """Produce deterministic UTF-8 tables from sanitized records. A blank is unavailable."""
    decisions, controls = StringIO(), StringIO()
    write_csv(data["routing"], decisions)
    out = csv.writer(controls, lineterminator="\n")
    out.writerow(["protocol", "slot", "model", "role", "source_value", "proposal", "expected",
                  "observed", "status", "error", "control_result", "seconds"])
    pair = data["paired"]
    for run, rows in (("original", pair["old"]["controls"]), ("amended", pair["controls"])):
        for c in rows:
            payload = c["input"]
            stage = "invalid" if c["error"] else "pass" if c["expected"] == c["observed"] else "wrong"
            out.writerow([run, c["slot"], c["model"], c["role"], (payload["source"] or [None])[0],
                          payload.get("previous_answer", payload.get("proposed_answer")),
                          "null" if c["expected"] is None else c["expected"],
                          "null" if c["status"] == "abstain" and c["observed"] is None else c["observed"],
                          c["status"], c["error"], stage, f'{c["seconds"]:.6f}'])
    return {"decision-audit-20261223.csv": decisions.getvalue().encode(),
            "controls-20261223.csv": controls.getvalue().encode()}


def summary(data):
    early, failed, development = (data[k] for k in ("v4", "v5", "dev"))
    routing, pair = data["routing"], data["paired"]
    guard = routing["policies"]["rule"]
    checks = guard["right"] + guard["held_wrong"]
    n = len(early["cases"])
    require(checks == n == 12, "V4 deterministic coverage")
    reviews = failed["reviewer"]
    require(reviews["decisions"] == 0 and reviews["accuracy"] is None
            and reviews["brier"] is None and reviews["invalid"] == 24, "V5c eligibility")
    compact = next(v for v in development["votes"] if v["index"] == 3)
    stops = []
    for run, info, entries in (("original", pair["old"], pair["old"]["controls"]),
                               ("amended", pair["report"], pair["controls"])):
        last = entries[-1]
        resources = info["resources"]
        require(info["status"] == "failed_control" and resources["n"] == len(entries)
                and not pair["examples"], "control gate")
        stops.append({"protocol": run, "status": info["status"], "control": last["slot"],
                      "cause": last["error"] or "incorrect_decision",
                      "expected": last["expected"], "observed": last["observed"],
                      "attempts": len(entries), "seconds": round(resources["seconds"], 6),
                      "external_usd": resources["external_usd"], "total_cost_usd": None,
                      "evaluation_calls": 0, "held_out_accuracy": None})
    fields = ("n", "matches", "false_approvals", "false_rejections", "accuracy",
              "precision", "recall", "f1", "brier")
    return {
        "version": __version__, "inference_requests_on_replay": 0,
        "v4": {"cases": n, "programmed_matches": checks,
               "reviews": {a: {k: early["arms"][a][k] for k in fields} for a in ARMS}},
        "v5c": {"valid_wrong_drafts": failed["solver_counts"]["fail"],
                "invalid_drafts": sum(bool(c["error"]) for c in failed["cases"]),
                "invalid_reviews": reviews["invalid"], "accuracy": None, "brier": None},
        "development_example": {"submitted_usd": development["draft"]["answer"]["net_usd"],
                                "reference_usd": development["check"]["expected"]["net_usd"],
                                "fresh_review": compact["decision"]},
        "control_runs": stops,
        "retrospective_v4": routing["policies"],
        "authored_workflow_exercises": len(data["exercises"]),
        "simulated_strategies": len(data["methods"]),
    }


def verify(*, source_only=False):
    listed = None if source_only else check(ROOT)
    data = snapshot()
    for name, raw in exports(data).items():
        require((ROOT/"reports"/name).read_bytes() == raw, name)
    for name, raw in figures(data).items():
        require((ROOT/"figures"/name).read_bytes() == raw, name)
    require((ROOT/"dashboard"/"index.html").read_bytes() == build().encode(), "reader")
    return {**summary(data), "manifest_entries": listed,
            "manifest_sha256": None if source_only else sha256((ROOT/"SHA256SUMS").read_bytes()).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Print machine-readable evidence")
    parser.add_argument("--source-only", action="store_true",
                        help="Explicitly skip the distribution manifest in a development checkout")
    args = parser.parse_args()
    result = verify(source_only=args.source_only)
    if args.json:
        print(json.dumps(result, indent=2, allow_nan=False))
        return
    print(f"Agent Evaluation Workbench {result['version']} | Offline replay")
    if args.source_only:
        print("Source replay only. Checked two CSV tables, three figures and the dashboard. No manifest check.")
    else:
        print(f"Verified {result['manifest_entries']} files, two CSV tables, three figures and the dashboard.")
    for a, arm in result["v4"]["reviews"].items():
        print(f"V4 {a} | {arm['matches']}/{arm['n']} matches, {arm['false_approvals']} false approvals")
    print(f"V5c | {result['v5c']['invalid_reviews']} invalid reviews. Accuracy unavailable.")
    x = result["development_example"]
    print(f"Development | USD {x['submitted_usd']:.2f} submitted, USD {x['reference_usd']:.2f} verified, "
          f"review decision {x['fresh_review']}")
    for run in result["control_runs"]:
        print(f"{run['protocol'].title()} | Stopped at C{run['control']:02d} ({run['cause']}). "
              "No evaluation calls.")
    p = result["retrospective_v4"]["concordance"]
    print(f"V4 replay | Requiring two approvals would release {p['wrong']} wrong submissions.")
    print("No model was called. Successful replay verifies records, including failed studies.")


if __name__ == "__main__":
    main()
