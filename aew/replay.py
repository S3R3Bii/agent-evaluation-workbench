"""Read-only reconstruction of the two historical studies, including failed slots."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from statistics import median
import json
import re

from .blinded_ds import build_payload, evaluate
from .ds import compare
from .generated_study import (JUDGE_SYSTEM, SOLVER_SYSTEM, generated_json, independent_check,
                              judge_payload, solver_payload, validate_solver)
from .judge import validate_judgment
from .native_judge import parse_judgment
from .schema import ROOT, load, digest
from .statistics_lab import Observation, paired, summarize, v4_rows
from scripts.make_blinded_cases import alternate

REPORTS = ROOT / "reports"
ARMS = ("reference_free", "arithmetic_assisted")


def require(condition, label):
    if not condition:
        raise ValueError(f"Evidence mismatch at {label}")


def verify(path: Path, expected):
    require(sha256(path.read_bytes()).hexdigest() == expected, path.name)


def v4(directory=REPORTS / "blinded-v4-20261007"):
    protocol = load(directory / "protocol.json")
    require(digest(load(directory / "cases.json")) == protocol["case_sha256"], "cases")
    require(digest(load(directory / "requests.json")) == protocol["request_sha256"], "requests")
    requests = load(directory / "requests.json")
    source = load(directory / "summary.json")
    cases = {c["id"]: c for c in load(directory / "cases.json")}
    records = {r["request_key"]: r for r in source["rows"]}
    require(len(records) == len(source["rows"]) == len(requests) == 24, "V4 design")
    examples, rows = {}, []
    for f in sorted((directory / "fixtures").glob("R*.json")):
        c = load(f)
        task = c["task"]
        require(c == cases[c["id"]], f.name)
        checked = evaluate(c)
        other = alternate(task["kind"], task["data"])
        for expected in (checked["oracle"], other):
            require(all(x["status"] == "pass" for x in compare(c["gold_answer"], expected, 1e-8)), f.name)
        require(checked["disposition"] == c["intended_label"], f.name)
        examples[c["id"]] = dict(id=f.stem, family=task["kind"], title=c["local_description"],
                                  data=task["data"], reference=c["gold_answer"],
                                  candidate=c["candidate"]["answer"], label=c["intended_label"],
                                  reviews={})
    require(len(examples) == len(cases) == 12, "V4 cases")
    for req in requests:
        key, mode = req["request_key"], req["condition"]
        saved = load(directory / "runs" / (key + "-result.json"))
        trace = load(directory / "runs" / (key + "-trace.json"))
        case = cases[req["case_id"]]
        item = examples[case["id"]]
        payload = build_payload(case, mode)
        require(payload == req["payload"] and mode not in item["reviews"], key)
        result = parse_judgment(trace["stdout"], payload)
        require(saved == records[key] and saved["judgment"] == result, key)
        require(saved["case_id"] == case["id"] and saved["condition"] == mode, key)
        require(saved["label"] == item["label"] and saved["prediction"] == result["verdict"]
                and saved["forecast"] == result["probability_correct"], key)
        item["reviews"][mode] = dict(request=key, verdict=result["verdict"], p=saved["forecast"],
                                     reason=result["reason"], seconds=saved["runtime_ms"]/1000)
        item["question"] = payload["question"]
        rows.append(saved)
    arms = {a: v4_rows(r for r in rows if r["condition"] == a) for a in ARMS}
    require(all(len(x) == 12 for x in arms.values()), "V4 coverage")
    return dict(cases=list(examples.values()), arms={k: summarize(v) for k, v in arms.items()},
                paired=paired(*arms.values(), cluster="family"),
                seconds=sum(r["runtime_ms"] for r in rows)/1000)


def v5c(directory=REPORTS / "generated-v5c-20261007"):
    design = load(directory / "frozen-protocol.json")
    for name in ("cases", "schedule"):
        verify(directory / f"frozen-{name}.json", design[name + "_sha256"])
    schedule = load(directory / "frozen-schedule.json")
    cases = {c["id"]: c["task"] for c in load(directory / "frozen-cases.json")}
    require(len(schedule) == len({e["request"] for e in schedule}) == 40, "V5c schedule")
    solvers, reviews, examples, seconds = {}, [], [], []
    defects = Counter()
    for slot in schedule:
        key = slot["request"]
        row = load(directory / "results" / (key + ".json"))
        require(all(row[k] == v for k, v in slot.items()), key)
        task = cases[slot["task"]]
        folder = directory / "runs" / key
        receipt = load(folder / "input-receipt.json")
        for path, field in [("prompt.json", "prompt"), ("system.txt", "system")]:
            verify(folder / path, receipt[field + "_sha256"])
        solving = slot["role"] == "solver"
        parent = None if solving else solvers[slot["solver_request"]]
        payload = solver_payload(task) if solving else judge_payload(task, parent["answer"])
        require(payload == load(folder / "prompt.json"), key)
        require((folder / "system.txt").read_text("utf8") == (SOLVER_SYSTEM if solving else JUDGE_SYSTEM), key)
        trace = load(folder / "trace.json")
        seconds.append(trace["request_seconds"])
        require(trace["returncode"] == 0 and not trace["timed_out"] and receipt["seed"] == slot["seed"], key)
        raw = (folder / "stdout.txt").read_text("utf8")
        try:
            value = generated_json(raw)
            if solving:
                validate_solver(value, task["kind"])
            else:
                validate_judgment(value, payload)
        except (ValueError, TypeError, KeyError) as exc:
            value = None
            require(row["error"] == f"{type(exc).__name__}: {exc}", key)
        require(row["schema_valid"] == (value is not None) and value == row["parsed"], key)
        if solving:
            answer = value["answer"] if value else None
            check = independent_check(task, answer)
            require(answer == row["answer"] and check == row["independent"], key)
            solvers[key] = row
            if row["split"] == "heldout":
                other = alternate(task["kind"], task["data"])
                require(all(x["status"] == "pass" for x in compare(other, check["expected"], 1e-6)), key)
                examples.append(dict(request=key, task=row["task"], family=task["kind"],
                                     answer=answer, reference=check["expected"], error=row["error"],
                                     status=check["status"], data=task["data"], question=payload["question"]))
        else:
            # Inspect framing only. Never strip a prefix to recover or grade a rejected judgment.
            response = raw.split("\n> ", 1)[1].partition("\n")[2].split("\n[ Prompt:", 1)[0].strip()
            defects["empty_think_prefix"] += int(bool(re.match(r"^<think>\s*</think>", response)))
            defects["repeated_probability_lines"] += int(
                len(re.findall(r'(?m)^\s*"probability_correct"\s*:', response)) > 1)
            require(parent["task"] == row["task"] and row["split"] == "heldout", key)
            verdict = value["verdict"] if value else "invalid"
            reviews.append(Observation(row["task"], parent["independent"]["status"],
                                       "abstain" if verdict == "unknown" else verdict,
                                       attempt=key, family=task["kind"], seconds=seconds[-1],
                                       probability=value["probability_correct"] if value else None,
                                       external_usd=0, error=row["error"]))
    require(len(reviews) == 24 and len(examples) == 12, "V5c coverage")
    totals = summarize(reviews)
    return dict(cases=examples, reviewer=totals, framing=dict(defects), calls=len(seconds),
                seconds=sum(seconds), solver_counts=dict(Counter(x["status"] for x in examples)),
                solver_median=median(load(directory/"runs"/key/"trace.json")["request_seconds"]
                                     for key in solvers))


if __name__ == "__main__":
    for study in (v4, v5c):
        print(study.__name__, json.dumps({k: v for k, v in study().items() if k != "cases"}, indent=2))
