"""Portable evidence for the reader. Excludes non-final text and private host traces."""
from .paired_analysis import TITLES, analyze, examples
from .paired_direct import PRIOR, replay
from .paired_study import replay as initial_replay


def controls(study):
    expected = study["study"]["controls"]
    return [
        {"slot": c["slot"], "model": c["request"]["model"], "role": c["request"]["role"],
         "expected": expected[c["slot"]-1]["expected"], "observed": c["value"],
         "input": c["request"]["payload"], "final": c["final"],
         "status": c["status"], "error": c["error"], "seconds": c["seconds"]}
        for c in study["calls"] if c["request"]["phase"] == "control"
    ]


def snapshot():
    old, current = initial_replay(PRIOR), replay()
    result = {
        "old": {**analyze(old), "controls": controls(old)},
        "report": analyze(current), "titles": TITLES, "controls": controls(current),
        "runtime": current["runtime"], "settings": current["study"]["settings"],
        "wall": current["manifest"]["wall_seconds"],
        "plan": current["manifest"]["plan.json"], "examples": [],
    }
    if current["status"] == "complete":
        result["examples"] = examples(current)
    return result
