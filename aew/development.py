"""Check the captured local development attempts separately from historical results."""
from .generated_study import generated_json, independent_check, validate_solver
from .replay import REPORTS, require, verify
from .schema import load
from scripts.compact_review import parse, reference, slots
from scripts.run_local_pilot import QWEN, SECOND


def transport(folder):
    trace = load(folder / "trace.json")
    receipt = load(folder / "input-receipt.json")
    require(trace["input_receipt"] == receipt and trace["returncode"] == 0
            and trace["actual_external_usd"] == 0 and not trace["timed_out"], folder.name)
    verify(folder / "prompt.json", receipt["prompt_sha256"])
    verify(folder / "system.txt", receipt["system_sha256"])
    if receipt.get("generation_schema_sha256"):
        verify(folder / "generation-schema.json", receipt["generation_schema_sha256"])
    return trace["request_seconds"]


def replay():
    pilot = REPORTS / "pilot-20261223"
    compact = REPORTS / "compact-20261223"
    first = load(pilot / "result.json")
    task = load(pilot / "design.json")["preflight"]["task"]
    elapsed = []
    for i, call in enumerate(first["calls"], 1):
        folder = pilot / f"call-{i:02}"
        elapsed.append(transport(folder))
        raw = (folder / "stdout.txt").read_text("utf8")
        if i == 1:
            draft = validate_solver(generated_json(raw), "revenue")
            require(draft["answer"] == call["answer"], "solver")
        else:
            try:
                generated_json(raw)
            except ValueError:
                require(call["status"] == "invalid", "preflight")
            else:
                raise ValueError("Expected an incomplete review")
    require(len(elapsed) == 2 and first["status"] == "preflight_failed", "pilot")
    check = independent_check(task, draft["answer"])
    design = load(compact / "plan.json")
    require(design["slots"] == slots(), "compact inputs")
    results = load(compact / "result.json")
    require([(x["model"], x["index"]) for x in results] ==
            [(QWEN, i) for i in range(4)] + [(SECOND, 0)], "compact schedule")
    for i, row in enumerate(results, 1):
        folder = compact / f"slot-{i:02}"
        require(row == load(compact / f"record-{i:02}.json"), folder.name)
        elapsed.append(transport(folder))
        item = load(folder / "prompt.json")
        require(item == design["slots"][row["index"]] and reference(item) == row["expected"]
                and elapsed[-1] == row["seconds"], folder.name)
        if i == 5 and not (folder / "stdout.txt").exists():
            # The distribution omits one non-final model transcript. Keep its failure explicit.
            marker = load(folder / "omission.json")
            require(marker["status"] == row["status"] == "invalid" and row["decision"] is None
                    and len(marker["original_sha256"]) == 64, "omission")
            continue
        try:
            vote = parse((folder / "stdout.txt").read_text("utf8"))
        except ValueError:
            vote = None
        require(vote == row["decision"] and (vote is None) == (row["status"] == "invalid"), folder.name)
    return dict(draft=draft, check=check, rows=task["data"]["rows"], votes=results,
                pilot_seconds=sum(elapsed[:2]), compact_seconds=sum(elapsed[2:]),
                total_seconds=sum(elapsed), calls=len(elapsed), self_review=first["calls"][1]["status"],
                gpt_raw_available=(compact / "slot-05" / "stdout.txt").exists())


if __name__ == "__main__":
    import json
    print(json.dumps(replay(), indent=2))
