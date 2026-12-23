"""Windows opt-in only. Run once on pinned local files. Replay requires no runtime."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import platform
from pathlib import Path
import secrets
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from aew.generated_study import CapturedNative
from aew.generated_study_compatible import CompatibleNative
from aew.native_judge import active_native_models, gpu_snapshot
from aew.paired_cases import PROMPTS, schema
from aew.paired_study import (MAX_CALLS, MAX_SECONDS, SEED, TransportStop, decode, design, insist,
                              pins, replay, run, sha)
from aew.schema import digest, load
from scripts.run_local_pilot import file_hash, PINS, QWEN, SECOND

MODELS = {"qwen": QWEN, "gpt_oss": SECOND}
SETTINGS = {
    "runtime": "llama.cpp b11146", "sha256": PINS, "models": MODELS,
    "qwen": "constrained JSON, no Jinja, ChatML, skip chat parsing",
    "gpt_oss": "native template and channel framing, no grammar",
    "scope": "Fresh offline process. Shared GPU samples. No provider API, tools or listener.",
}


def now():
    return datetime.now(timezone.utc).isoformat()


def store(path, data):
    with path.open("x", encoding="utf8", newline="\n") as out:
        json.dump(data, out, ensure_ascii=True, sort_keys=True, indent=2, allow_nan=False)
        out.write("\n")


def readiness(model):
    # Wait only before a call. Never retry inference or interrupt a competing workload.
    until = time.monotonic() + 90
    while True:
        if active_native_models() != []:
            raise ValueError("competing_workload")
        gpu = gpu_snapshot()
        if gpu is None:
            raise ValueError("inventory_unavailable")
        limit = 13600 if model == "gpt_oss" else 11500
        if gpu["total_mib"]-gpu["used_mib"] >= limit and gpu["utilization_percent"] <= 30:
            return
        if time.monotonic() >= until:
            raise ValueError("busy_device")
        time.sleep(3)


def compact(raw, req, folder):
    """Only the final schema-bound response (or a failure category) leaves the raw folder."""
    trace = load(folder/"trace.json")
    receipt = load(folder/"input-receipt.json")
    insist(receipt == trace["input_receipt"], "input_receipt")
    for key, name in (("prompt", "prompt.json"), ("system", "system.txt")):
        insist(sha((folder/name).read_bytes()) == receipt[key+"_sha256"] == req[key+"_sha256"],
               "receipt_"+key)
    insist(receipt["seed"] == SEED and receipt["temperature"] == .2 and
           receipt["context_tokens"] == 4096 and receipt["maximum_output_tokens"] == 512
           and receipt["cpu_threads"] == 8 and receipt["offline"], "run_settings")
    if req["model"] == "qwen":
        g = folder/"generation-schema.json"
        insist(digest(load(g)) == req["grammar_sha256"]
               and sha(g.read_bytes()) == receipt["generation_schema_sha256"], "grammar")
    insist(trace["returncode"] == 0 and not trace["timed_out"] and trace["actual_external_usd"] == 0,
           "process")
    capture = decode(raw, req["model"], req["role"], req["payload"])
    # Parser error labels are fixed constants. Never publish arbitrary provider exceptions.
    capture.update(seconds=trace["request_seconds"], raw_sha256=sha(raw.encode("utf8")),
                   trace_sha256=sha((folder/"trace.json").read_bytes()),
                   gpu_peak_mib=max(g["gpu"]["used_mib"] for g in trace["gpu_samples"]),
                   external_usd=0, input_tokens=None, output_tokens=None, total_cost_usd=None)
    return capture


def audit_native(folder, private):
    result = replay(folder)
    for call in result["calls"]:
        if call["status"] == "transport_error":
            continue
        directory = private / f"{call['slot']:03}"
        raw = (directory/"stdout.txt").read_text("utf8")
        verified = compact(raw, call["request"], directory)
        insist(all(call[k] == v for k, v in verified.items()), "capture_drift")
    return result


def launch(args):
    folder = args.out.resolve()
    private = args.private.resolve()
    insist(not folder.exists() and not private.exists() and not private.is_relative_to(folder)
           and not folder.is_relative_to(private), "Use distinct unused record and raw paths")
    insist(args.runtime.name == "llama-cli.exe" and active_native_models() == [], "runtime_or_busy")
    for path in (args.runtime, args.models/QWEN, args.models/SECOND):
        insist(file_hash(path) == PINS[path.name], "binary_hash")
    study = design(secrets.randbits(32))
    config = dict(study=study, runtime=dict(SETTINGS, os=platform.system(), python=platform.python_version()),
                  frozen_utc=now())
    folder.mkdir(parents=True, exist_ok=False)
    private.mkdir(parents=True, exist_ok=False)
    store(folder/"plan.json", config)
    frozen = sha((folder/"plan.json").read_bytes())
    print("Frozen plan", frozen, flush=True)
    journal = folder/"calls.jsonl"
    elapsed, count = 0.0, 0
    started = time.monotonic()

    def receive(req):
        nonlocal elapsed, count
        insist(count < MAX_CALLS, "call_budget")
        model, role = req["model"], req["role"]
        count += 1
        dest = private/f"{count:03}"
        launched = False
        started_call = time.monotonic()
        try:
            if count == len(study["controls"])+1:
                insist(pins() == study["source_sha256"] and sha((folder/"plan.json").read_bytes()) == frozen,
                       "frozen_source_changed")
                print("All controls passed. Beginning the frozen schedule.", flush=True)
            insist(elapsed + 45 <= MAX_SECONDS, "time_budget")
            readiness(model)
            cls = CompatibleNative if model == "qwen" else CapturedNative
            adapter = cls(args.runtime, args.models/MODELS[model])
            kwargs = {"generation_schema": schema(role)} if model == "qwen" else {}
            launched = True
            raw, _ = adapter.complete(req["payload"], PROMPTS[role], SEED, dest, **kwargs)
            call = compact(raw, req, dest)
        except (OSError, ValueError, RuntimeError) as exc:
            # Keep the failure under the same slot. Private details stay off the release path.
            store(private/f"stop-{count:03}.json", dict(error=type(exc).__name__, launched=launched,
                                                        detail=str(exc)[:250], time=now()))
            measured = load(dest/"trace.json")["request_seconds"] if (dest/"trace.json").exists() else 0
            call = dict(status="transport_error", seconds=measured, external_usd=0, value=None,
                        final=None, error=type(exc).__name__, channel=None)
        call.update(request=req, slot=count, elapsed_with_checks=time.monotonic()-started_call)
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
    completion = dict(status=result["status"], attempts=count, measured_seconds=elapsed,
                      wall_seconds=time.monotonic()-started, ended_utc=now(),
                      **{"plan.json": frozen, "calls.jsonl": sha(journal.read_bytes())})
    store(folder/"manifest.json", completion)
    checked = audit_native(folder, private)
    print("Replay", checked["status"], "slots", count, "request seconds", round(elapsed, 3))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("runtime", "models", "out", "private"):
        parser.add_argument("--"+arg, type=Path, required=True)
    parser.add_argument("--run-offline", action="store_true", required=True)
    launch(parser.parse_args())
