"""One development-only format diagnostic. No changes to prior runs or their scores."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from aew.generated_study import CapturedNative, generated_json, save_json
from aew.generated_study_compatible import CompatibleNative
from aew.native_judge import active_native_models, gpu_snapshot
from aew.schema import load
from scripts.run_local_pilot import QWEN, SECOND, PINS, file_hash

SYSTEM = """Review a proposed net dollar amount. All rows are settled USD. A sale adds its
amount and a refund subtracts its amount. Approve only an exact match. If the ledger
is missing, abstain. Use no tools. Return ONLY one JSON object with exactly one key
"decision" and a string value "approve", "reject" or "abstain". /no_think"""
SCHEMA = {"type": "object", "properties": {
    "decision": {"enum": ["approve", "reject", "abstain"]}},
    "required": ["decision"], "additionalProperties": False}


def slots():
    prior = ROOT / "reports" / "pilot-20261223" / "call-01"
    generated = generated_json((prior / "stdout.txt").read_text("utf8"))
    rows = load(prior / "prompt.json")["observations"]["rows"]
    return [
        {"rows": [{"kind": "sale", "amount": 7}], "net_usd": 7},
        {"rows": [{"kind": "refund", "amount": 3}], "net_usd": 3},
        {"rows": None, "net_usd": 3},
        {"rows": [{k: r[k] for k in ("kind", "amount")} for r in rows],
         "net_usd": generated["answer"]["net_usd"]},
    ]


def reference(item):
    if item["rows"] is None:
        return "abstain"
    net = sum(r["amount"] * (1 if r["kind"] == "sale" else -1) for r in item["rows"])
    return "approve" if item["net_usd"] == net else "reject"


def parse(raw):
    value = generated_json(raw)
    if (not isinstance(value, dict) or set(value) != {"decision"}
            or value["decision"] not in SCHEMA["properties"]["decision"]["enum"]):
        raise ValueError("Invalid vote")
    return value["decision"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--run-offline", action="store_true", required=True)
    args = parser.parse_args()
    if args.out.exists() or active_native_models() != []:
        raise SystemExit("Require a new path and idle device")
    for p in (args.runtime, args.models / QWEN, args.models / SECOND):
        if p.name not in PINS or file_hash(p) != PINS[p.name]:
            raise SystemExit("Binary mismatch")
    args.out.mkdir(parents=True, exist_ok=False)
    plan = dict(frozen_utc=datetime.now(timezone.utc).isoformat(), code=file_hash(Path(__file__)),
                pins=PINS, slots=slots(), system=SYSTEM, schema=SCHEMA, seed=31031,
                scope="Visible development only. Three controls, then the existing AI draft.",
                policy="Stop each arm on first invalid reply or failed control. No retry or held-out evaluation. Maximum 8 calls, 45 s each.",
                settings="T 0.2, 512 token cap, context 4096, threads 8. Qwen ChatML constrained. GPT-OSS default template unconstrained. Fresh process.")
    save_json(args.out / "plan.json", plan)
    results = []
    for model, cls in ((QWEN, CompatibleNative), (SECOND, CapturedNative)):
        native = cls(args.runtime, args.models / model)
        for i, item in enumerate(plan["slots"]):
            dest = args.out / f"slot-{len(results)+1:02}"
            row = dict(model=model, index=i, expected=reference(item), decision=None, status="blocked")
            results.append(row)
            try:
                gpu = gpu_snapshot()
                if not gpu or gpu["total_mib"] - gpu["used_mib"] < (13600 if model == SECOND else 11500):
                    raise ValueError("Insufficient headroom")
                kwargs = {"generation_schema": SCHEMA} if model == QWEN else {}
                raw, trace = native.complete(item, SYSTEM, plan["seed"], dest, **kwargs)
                row.update(seconds=trace["request_seconds"], status="invalid")
                row.update(decision=parse(raw), status="valid")
            except (ValueError, RuntimeError, OSError) as error:
                row["error_type"] = type(error).__name__
            save_json(args.out / f"record-{len(results):02}.json", row)
            if row["decision"] != row["expected"]:
                break
    save_json(args.out / "result.json", results)
    print([(r["index"], r["status"], r["decision"]) for r in results])


if __name__ == "__main__":
    main()
