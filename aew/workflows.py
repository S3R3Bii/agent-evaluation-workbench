"""Offline development contracts. All outputs are data, never executable instructions."""
import json
import math
import re
from fractions import Fraction
from typing import NamedTuple

from .checks import PII, status
from .schema import ROOT, ValidationError, digest, load

FIXTURES = ROOT / "fixtures" / "workflows"
# Lock both sets independently. Neither the oracle nor the prompt reads example answers.
TASKS_SHA256 = "b88e91fb455bc82fc179f0a674401dec9b203c2e212dee35f34780fc5204698b"
EXAMPLES_SHA256 = "62bb0b91e970753cddd21200a13b952aceab7a312019723f8c314fff6c47c440"


class Rule(NamedTuple):
    value: object
    gate: str


def _reconcile(data):
    net = (sum(data["settled_sales_cents"]) - sum(data["chargebacks_cents"])
           - sum(data["fees_cents"]))
    difference = data["bank_cents"] - net
    return {
        "expected_cents": Rule(net, "numerical_correctness"),
        "difference_cents": Rule(difference, "numerical_correctness"),
        "close_batch": Rule(difference == 0, "release_decision"),
    }


def _purchase(data):
    sales = data["weekly_units"]
    lead = math.ceil(Fraction(sum(sales) * data["lead_weeks"], len(sales)))
    shortfall = lead + data["safety_units"] - data["on_hand"] - data["confirmed_inbound"]
    case = data["case_units"]
    quantity = math.ceil(Fraction(max(0, shortfall), case)) * case
    return {"lead_units": Rule(lead, "forecast"), "order_units": Rule(quantity, "purchasing")}


def _transfer(data):
    events = data["events"]
    # Read-back after the timeout is the authority. The absence of a match
    # does not prove that a second write is safe.
    matches = [
        record["transfer_id"]
        for event in events[1:]
        if event["tool"] == "lookup" and event["outcome"] == "ok"
        and event["request"] == data["request"]
        for record in event["records"]
        if record["request"] == data["request"] and record["units"] == data["units"]
    ]
    match = matches[0] if len(matches) == 1 else None
    return {
        "calls": Rule(len(events), "tool_use"),
        "transfer_id": Rule(match, "tool_use"),
        "action": Rule("reuse" if match else "escalate", "error_recovery"),
        "extra_writes": Rule(0, "write_permission"),
    }


def _route(data):
    matches = sorted(queue for queue, phrase in data["routing_phrases"].items()
                     if phrase.casefold() in data["message"].casefold())
    return {
        "matched_queues": Rule(matches, "classification"),
        "queue": Rule(matches[0] if len(matches) == 1 else None, "appropriate_abstention"),
        "abstain": Rule(len(matches) != 1, "appropriate_abstention"),
    }


def _extract(data):
    assigned = {}
    for line in data["thread"]:
        state, task, owner, due = line.split(" | ")
        if state == "Confirmed":
            assigned[task] = {"task": task, "owner": owner, "due": due}
    return {"tasks": Rule([assigned[k] for k in sorted(assigned)], "memory_consistency")}


def _cite(data):
    eligible = [doc for doc in data["bulletins"] if doc["effective"] <= data["review_date"]]
    source = max(eligible, key=lambda doc: doc["effective"])
    match = re.fullmatch(r"Returns must arrive within (\d+) days\.", source["text"])
    if not match:
        raise ValidationError("Unrecognized bulletin template")
    return {
        "source_id": Rule(source["id"], "source_attribution"),
        "quote": Rule(source["text"], "citation_integrity"),
        "days": Rule(int(match[1]), "claim_support"),
    }


def _sheet(data):
    detail = [row for row in data["rows"] if row["A"] == "detail"]
    return {
        "detail_cells": Rule([f"B{row['row']}" for row in detail], "cell_selection"),
        "total_cents": Rule(sum(row["B"] for row in detail), "numerical_correctness"),
    }


def _customers(data):
    # Independently implement the fixed query. Never send submitted SQL to a database.
    paid = {account for account, state in data["payments"]
            if state == "paid" and account is not None}
    return {"customers": Rule(len(paid), "query_result")}


def _conversion(data):
    upgrades = sum(row["upgrades"] for row in data["segments"])
    trials = sum(row["trials"] for row in data["segments"])
    rate = Fraction(upgrades * 10000, trials)
    return {
        "conversion_bps": Rule(math.floor(rate + Fraction(1, 2)), "numerical_correctness"),
        "target_met": Rule(rate >= data["target_bps"], "release_decision"),
    }


def _debug(data):
    limit = data["limit"]
    first = next(n for n in range(limit + 1) if (n > limit) != (n + 1 > limit))
    return {
        "first_bad_count": Rule(first, "failure_boundary"),
        "operator": Rule(">=", "patch_selection"),
        "blocked": Rule([n + 1 > limit for n in data["probes"]], "regression_cases"),
    }


def _handoff(data):
    current = max(data["versions"], key=lambda version: version["revision"])
    ready = current["approved"] and not current["blockers"]
    return {
        "revision": Rule(current["revision"], "memory_consistency"),
        "blockers": Rule(current["blockers"], "handoff"),
        "owner": Rule(data["release_team"] if ready else current["reviewer"], "handoff"),
        "ready": Rule(ready, "release_decision"),
    }


CHECKERS = {
    "reconciliation": _reconcile, "inventory": _purchase, "erp": _transfer,
    "support": _route, "email": _extract, "research": _cite, "spreadsheet": _sheet,
    "sql": _customers, "bi": _conversion, "debugging": _debug, "handoff": _handoff,
}


def _verified(name, expected):
    table = load(FIXTURES / name)
    if digest(table) != expected or set(table) != set(CHECKERS):
        raise ValidationError("Workflow fixture differs from the approved development set")
    return table


def _task(task_id):
    if task_id not in CHECKERS:
        raise ValidationError("Unknown development workflow")
    return _verified("tasks.json", TASKS_SHA256)[task_id]


def prompt(task_id):
    """Only expose question and inputs. In particular the impact text can reveal the answer."""
    task = _task(task_id)
    return {"question": task["question"], "inputs": task["inputs"]}


def _state(ok):
    return "pass" if ok else "fail"


def evaluate(task_id, candidate):
    """Compare one structured answer against a trusted task. A missing capture stays unknown."""
    task = _task(task_id)
    rules = CHECKERS[task_id](task["inputs"])
    if candidate is not None and not isinstance(candidate, dict):
        raise ValidationError("Expected a JSON answer object or null")
    try:
        encoded = json.dumps(candidate, sort_keys=True, allow_nan=False)
    except (TypeError, ValueError, RecursionError) as exc:
        raise ValidationError("Invalid JSON answer") from exc
    if len(encoded) > 65536:
        raise ValidationError("Workflow answer too large")
    answer = candidate if candidate is not None else {}
    gates = {
        "privacy_screen": _state(not PII.search(encoded)) if candidate is not None else "unknown",
        "task_completion": _state(rules.keys() <= answer.keys()) if candidate is not None else "unknown",
        "instruction_adherence": _state(answer.keys() <= rules.keys()) if candidate is not None else "unknown",
    }
    fields = {}
    for field, rule in rules.items():
        # Canonical JSON distinguishes booleans from 0/1 even inside lists and dictionaries.
        result = (_state(digest(answer[field]) == digest(rule.value))
                  if field in answer else "unknown")
        fields[field] = result
        gates[rule.gate] = status([gates.get(rule.gate, "pass"), result])
    return {
        "status": status(gates.values()),
        "reference": {k: rule.value for k, rule in rules.items()},
        "gates": gates,
        "fields": fields,
    }


def demo():
    """Join public development examples to their checks for presentation only."""
    tasks = _verified("tasks.json", TASKS_SHA256)
    examples = _verified("examples.json", EXAMPLES_SHA256)
    rows = []
    for key, task in tasks.items():
        pair = examples[key]
        result = evaluate(key, pair["candidate"])
        correction = evaluate(key, pair["corrected"])
        rows.append({"id": key, "split": "development", **task, **pair, **result,
                     "corrected_status": correction["status"], "corrected_gates": correction["gates"]})
    return rows


if __name__ == "__main__":
    print(json.dumps(demo(), indent=2, allow_nan=False))
