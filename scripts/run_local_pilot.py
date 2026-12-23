"""One opt-in Windows development comparison. No network, service or installation."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from aew.generated_study import CapturedNative, save_json
from aew.generated_study_compatible import CompatibleNative
from aew.native_judge import active_native_models, gpu_snapshot
from aew.orchestration import run
from aew.providers import Provider
from aew.schema import digest

QWEN = "Qwen3-14B-Q4_K_M.gguf"
SECOND = "gpt-oss-20b-MXFP4.gguf"
PINS = {
    QWEN: "500a8806e85ee9c83f3ae08420295592451379b4f8cf2d0f41c15dffeb6b81f0",
    SECOND: "27cd6c432c7672cb812a92f611cf3ba7bbc35928262bb1e1253ff4ee6ae35901",
    "llama-cli.exe": "3559db64ff7251d0b66d786aaa3e672d4887b1708c0996c47da92cb52ecc3870",
}


def file_hash(path):
    result = sha256()
    with path.open("rb") as f:
        for piece in iter(lambda: f.read(2**20), b""):
            result.update(piece)
    return result.hexdigest()


def ledger(entries):
    data = {"rows": [
        dict(kind=kind, amount=amount, settled=settled, currency=currency)
        for kind, amount, settled, currency in entries
    ]}
    return {"split": "development", "task": {
        "kind": "revenue", "data": data, "governance": {
            "classification": "synthetic", "permission": "approved", "data_sha256": digest(data)
        }
    }}


def plan():
    return {
        "preflight": ledger([("sale", 35, True, "USD"), ("refund", 2, True, "USD")]),
        "case": ledger([
            ("sale", 283.47, True, "USD"), ("refund", 31.65, True, "USD"),
            ("sale", 46.28, True, "USD"), ("refund", 12.79, True, "USD"),
            ("sale", 18, False, "USD"), ("refund", 24, True, "EUR"),
            ("void", 9.94, True, "USD"), ("sale", 101.13, True, "USD"),
        ]),
        "purpose": "Development integration test only. One shared draft. No holdout access.",
        "primary": QWEN, "reviewer": SECOND, "pins": PINS,
        "sampling": "T=0.2, seed 31031, context 4096, output cap 512, eight threads. Inherited V5c solver settings, no tuning.",
        "transport": "llama.cpp b11146 offline. Qwen ChatML with role-specific schema. GPT-OSS default native template without grammar. Fresh process each call.",
        "policy": "Max 10 sequential calls, 45 s each, no retries. Stop comparison on preflight failure. Require both panel votes for consensus. Recompute correction independently.",
        "source_sha256": {p.name: file_hash(p) for p in [*sorted((ROOT / "aew").glob("*.py")), Path(__file__)]},
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--runtime", type=Path, required=True)
    ap.add_argument("--models", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--run-offline", action="store_true", required=True)
    args = ap.parse_args()
    if args.out.exists() or active_native_models() != []:
        raise SystemExit("Use a fresh path and an idle device")
    for path in (args.runtime, args.models / QWEN, args.models / SECOND):
        if path.name not in PINS or file_hash(path) != PINS[path.name]:
            raise SystemExit("Unexpected local binary or model")
    design = plan()
    design["frozen_utc"] = datetime.now(timezone.utc).isoformat()
    args.out.mkdir(parents=True, exist_ok=False)
    save_json(args.out / "design.json", design)
    traces = []

    def transport(req):
        model = req.provider.model
        if len(traces) >= 10 or model not in (QWEN, SECOND):
            raise ValueError("Unexpected call")
        gpu = gpu_snapshot()
        if not gpu or gpu["total_mib"] - gpu["used_mib"] < (13600 if model == SECOND else 11500):
            raise ValueError("Insufficient headroom")
        directory = args.out / f"call-{len(traces)+1:02}"
        native = CompatibleNative if model == QWEN else CapturedNative
        adapter = native(args.runtime, args.models / model)
        options = {"generation_schema": req.schema} if model == QWEN else {}
        text, trace = adapter.complete(req.payload, req.system, req.provider.seed, directory, **options)
        traces.append(trace["request_seconds"])
        return {"text": text, "model": model, "input_tokens": None, "output_tokens": None}

    providers = [Provider("native", m, temperature=0.2, seed=31031) for m in (QWEN, SECOND)]
    result = run(design["preflight"], design["case"], providers[0], transport, reviewers=providers[1:],
                 reference={"net_usd": 386.44, "included_rows": 5, "excluded_rows": 3})
    result["completed_transport_seconds"] = sum(traces)
    result["completed_transports"] = len(traces)
    result["completed_utc"] = datetime.now(timezone.utc).isoformat()
    save_json(args.out / "result.json", result)
    print(result["status"], len(result["calls"]), sum(traces))


if __name__ == "__main__":
    main()
