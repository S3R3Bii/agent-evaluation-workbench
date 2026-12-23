"""Opt-in, single-run amended comparison. Preserve every attempt. No external transport."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import platform
import secrets
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from aew.generated_study_compatible import CompatibleNative
from aew.native_judge import active_native_models
from aew.paired_cases import PROMPTS, schema
from aew.paired_direct import CONFIG, design, pins, replay, run
from aew.paired_study import MAX_CALLS, MAX_SECONDS, SEED, TransportStop, insist, sha
from aew.schema import digest, load
from scripts.run_local_pilot import PINS, file_hash
from scripts.run_paired_study import MODELS, compact, now, readiness, store


def capture(raw, req, dest):
    data = compact(raw, req, dest)
    receipt = load(dest/"input-receipt.json")
    grammar = dest/"generation-schema.json"
    insist(receipt["constrained_decoding"] and receipt["compatibility_args"] ==
           ["--no-jinja", "--chat-template", "chatml", "--skip-chat-parsing"],
           "template")
    insist(digest(load(grammar)) == req["grammar_sha256"] == digest(schema(req["role"]))
           and sha(grammar.read_bytes()) == receipt["generation_schema_sha256"], "grammar")
    if data["channel"]:
        data.update(status="invalid", value=None, final=None, error="unexpected_channel", channel=None)
    return data


def audit_native(folder, private):
    result = replay(folder)
    for call in result["calls"]:
        if call["status"] != "transport_error":
            d = private/f"{call['slot']:03}"
            rec = capture((d/"stdout.txt").read_text("utf8"), call["request"], d)
            insist(all(call[k] == v for k, v in rec.items()), "local_evidence")
    return result


def launch(args):
    folder, private = args.out.resolve(), args.private.resolve()
    insist(not folder.exists() and not private.exists() and not folder.is_relative_to(private)
           and not private.is_relative_to(folder), "New independent directories required")
    insist(args.runtime.name == "llama-cli.exe" and active_native_models() == [], "runtime_or_busy")
    for path in (args.runtime, *(args.models/name for name in MODELS.values())):
        insist(file_hash(path) == PINS[path.name], "binary_hash")
    study = design(secrets.randbits(32))
    config = dict(study=study, frozen_utc=now(), runtime=dict(CONFIG, os=platform.system(),
                  python=platform.python_version()))
    folder.mkdir(parents=True)
    private.mkdir(parents=True)
    store(folder/"plan.json", config)
    frozen = sha((folder/"plan.json").read_bytes())
    print("Frozen amended plan", frozen, flush=True)
    journal = folder/"calls.jsonl"
    count, elapsed = 0, 0.0
    start = time.monotonic()

    def receive(req):
        nonlocal count, elapsed
        insist(count < MAX_CALLS, "call_budget")
        count += 1
        dest = private/f"{count:03}"
        before = time.monotonic()
        launched = False
        try:
            if count == len(study["controls"])+1:
                insist(pins() == study["source_sha256"] and
                       sha((folder/"plan.json").read_bytes()) == frozen, "frozen_source_changed")
                print("All controls passed. Beginning frozen evaluation.", flush=True)
            insist(elapsed + 45 <= MAX_SECONDS, "time_budget")
            model, role = req["model"], req["role"]
            readiness(model)
            adapter = CompatibleNative(args.runtime, args.models/MODELS[model])
            launched = True
            raw, _ = adapter.complete(req["payload"], PROMPTS[role], SEED, dest,
                                      generation_schema=schema(role))
            call = capture(raw, req, dest)
        except (OSError, ValueError, RuntimeError) as exc:
            store(private/f"stop-{count:03}.json", dict(error=type(exc).__name__, launched=launched,
                                                       detail=str(exc)[:250], time=now()))
            trace = dest/"trace.json"
            measured = load(trace)["request_seconds"] if trace.exists() else 0
            call = dict(status="transport_error", seconds=measured, external_usd=0, value=None,
                        final=None, error=type(exc).__name__, channel=None)
        call.update(request=req, slot=count, elapsed_with_checks=time.monotonic()-before)
        with journal.open("a", encoding="utf8", newline="\n") as out:
            out.write(json.dumps(call, sort_keys=True, allow_nan=False)+"\n")
        elapsed += call["seconds"]
        if count % 10 == 0 or req["phase"] == "control":
            print("Slot", count, "phase", req["phase"], "seconds", round(elapsed, 2), flush=True)
        if call["status"] == "transport_error":
            raise TransportStop
        return call

    try:
        result = run(study, receive)
    except TransportStop:
        result = {"status": "transport_stop"}
    store(folder/"manifest.json", dict(status=result["status"], attempts=count, measured_seconds=elapsed,
          wall_seconds=time.monotonic()-start, ended_utc=now(),
          **{"plan.json": frozen, "calls.jsonl": sha(journal.read_bytes())}))
    checked = audit_native(folder, private)
    print("Replayed", checked["status"], "attempts", count, "seconds", round(elapsed, 3))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("runtime", "models", "out", "private"):
        parser.add_argument("--"+arg, required=True, type=Path)
    parser.add_argument("--run-offline", required=True, action="store_true")
    launch(parser.parse_args())
