"""Protocol 2. Share the constrained transport without modifying the original experiment."""
from __future__ import annotations

from math import isclose, isfinite
from pathlib import Path
import re

from . import paired_study as v1
from .paired_cases import schema
from .schema import ROOT, digest, load
from .paired_study import TransportStop, insist, sha
from scripts.run_paired_study import SETTINGS

PRIOR = ROOT / "reports" / "paired-20261223"
CURRENT = ROOT / "reports" / "direct-20261223"
PREVIOUS_PLAN = "c8ef46f3b9486838c8abc475c9d453a87406fca2554099cd99e1322d74ecd17c"
SOURCES = ("aew/paired_direct.py", "scripts/run_paired_direct.py", "docs/paired-amendment.md",
           "tests/test_paired_direct.py", "aew/paired_analysis.py", "aew/statistics_lab.py",
           "aew/checks.py")
CONFIG = dict(SETTINGS, gpt_oss=SETTINGS["qwen"])


def pins():
    return {**v1.pins(), **{name: sha((ROOT/name).read_bytes()) for name in SOURCES}}


def signatures(tasks):
    return {digest({k: sorted(v) if isinstance(v, list) else v for k, v in t["source"].items()})
            for t in tasks}


def design(seed):
    insist(sha((PRIOR/"plan.json").read_bytes()) == PREVIOUS_PLAN, "prior_plan")
    old = v1.replay(PRIOR)
    insist(old["status"] == "failed_control" and old["at"] == "C13", "prior_status")
    plan = v1.design(seed)
    insist(not signatures(old["study"]["cases"]) & signatures(plan["cases"]), "record_overlap")
    return dict(plan, protocol=2, source_sha256=pins(), previous_plan=PREVIOUS_PLAN)


def run(plan, receive):
    def constrained(req):
        return receive(dict(req, grammar_sha256=digest(schema(req["role"]))))

    return v1.run(plan, constrained)


def verify(req, call, position):
    v1.verify_attempt(req, call, position)
    insist(type(call["slot"]) is int and type(call["seconds"]) in (float, int), "slot_type")
    elapsed = call["elapsed_with_checks"]
    insist(type(elapsed) in (float, int) and isfinite(elapsed) and elapsed >= call["seconds"],
           "elapsed")
    if call["status"] == "transport_error":
        raise TransportStop
    insist(call["channel"] is (None if call["status"] == "invalid" else False),
           "unexpected_channel")
    insist(all(call[k] is None for k in ("input_tokens", "output_tokens", "total_cost_usd")),
           "unmeasured_cost")
    insist(all(re.fullmatch("[0-9a-f]{64}", call[k]) for k in ("raw_sha256", "trace_sha256")),
           "digest_format")
    insist(type(call["gpu_peak_mib"]) in (float, int) and 0 < call["gpu_peak_mib"] < 1_000_000,
           "memory")
    if call["status"] != "invalid":
        insist(call["error"] is None and type(call["value"]) is not bool, "decision_metadata")


def replay(folder=CURRENT):
    folder = Path(folder)
    manifest = load(folder/"manifest.json")
    for name in ("plan.json", "calls.jsonl"):
        insist(sha((folder/name).read_bytes()) == manifest[name], "digest_"+name)
    config = load(folder/"plan.json")
    plan = config["study"]
    insist(plan == design(plan["seed"]), "plan_change")
    insist(all(config["runtime"].get(k) == v for k, v in CONFIG.items()), "runtime")
    calls = v1.read_journal(folder)
    position = 0

    def receive(req):
        nonlocal position
        insist(position < len(calls), "short_journal")
        call = calls[position]
        position += 1
        verify(req, call, position)
        return call

    try:
        result = run(plan, receive)
    except TransportStop:
        result = {"status": "transport_stop", "rows": []}
    insist(position == len(calls) == manifest["attempts"] <= v1.MAX_CALLS, "attempts")
    insist(result["status"] == manifest["status"], "status")
    seconds = sum(c["seconds"] for c in calls)
    insist(isclose(seconds, manifest["measured_seconds"], abs_tol=1e-6)
           and seconds <= manifest["wall_seconds"] and seconds <= v1.MAX_SECONDS, "timing")
    return dict(result, calls=calls, study=plan, runtime=config["runtime"], manifest=manifest)
