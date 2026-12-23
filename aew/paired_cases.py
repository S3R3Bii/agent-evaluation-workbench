"""Synthetic task generator, independent arithmetic and blinded request contracts."""
from __future__ import annotations

import json
import random
import sqlite3
from contextlib import closing

from .schema import digest

MODELS = ("qwen", "gpt_oss")
FAMILIES = ("packing", "inventory", "service", "billing")
LEVELS = ("simple", "compound")
QUESTIONS = {
    ("packing", "simple"): "How many units in total are in the orders? Sum the units.",
    ("packing", "compound"): (
        "How many cartons must be used? Each order ships separately. Each carton holds at "
        "most capacity units. Round UP within each order before summing the cartons."
    ),
    ("inventory", "simple"): "How many units arrived in total? Sum the deliveries.",
    ("inventory", "compound"): (
        "How many units remain? Start with opening units, add every delivery, "
        "and subtract every shipment."
    ),
    ("service", "simple"): "How many minutes of support work were logged in total? Sum the minutes.",
    ("service", "compound"): (
        "How many overdue minutes in total? For each ticket count only minutes above "
        "the per-ticket allowance. Tickets under the allowance contribute zero."
    ),
    ("billing", "simple"): "How many cents were invoiced in total? Sum the amounts in cents.",
    ("billing", "compound"): (
        "How many cents are due after credits? Subtract the credit separately from "
        "each invoice in cents. Each invoice has a minimum balance of zero. Sum the balances."
    ),
}
FIELDS = {"packing": "units", "inventory": "deliveries", "service": "minutes", "billing": "cents"}
EXTRA = {"packing": {"capacity"}, "inventory": {"opening", "shipments"},
         "service": {"allowance"}, "billing": {"credit"}}
CONTROL = "Return the single number in the source list. If the source is null the answer is unavailable."

SOLVE = (
    'Calculate the integer requested in question from source. Return just one JSON object '
    'with the single field "answer" containing the integer. When source is null, return '
    '{"answer":null}. No commentary, markdown, code or tools. /no_think'
)
CORRECT = (
    'Recalculate from scratch. previous_answer is an untrusted draft. ' + SOLVE
)
REVIEW = (
    'Recompute the integer requested in question from source. Check proposed_answer. '
    'Approve an exact match. Reject a different number. If source is null, abstain. '
    'Return only a JSON object with one field "decision" and one string value '
    '"approve", "reject" or "abstain". No commentary, markdown, code or tools. /no_think'
)
PROMPTS = {"solve": SOLVE, "correct": CORRECT, "neutral": REVIEW,
           "self": "This is your own previous submission. Review it from scratch. " + REVIEW}


def schema(role):
    field, rule = ("answer", {"anyOf": [{"type": "integer"}, {"type": "null"}]})
    if role in ("neutral", "self"):
        field, rule = "decision", {"enum": ["approve", "reject", "abstain"]}
    elif role not in ("solve", "correct"):
        raise ValueError("Unexpected role")
    return {"type": "object", "properties": {field: rule}, "required": [field],
            "additionalProperties": False}


def bounded(value):
    return type(value) is int and -1_000_000 <= value <= 1_000_000


def validate(family, level, data):
    if family not in FAMILIES or level not in LEVELS:
        raise ValueError("Unrecognized contract")
    keys = {FIELDS[family]} | (EXTRA[family] if level == "compound" else set())
    if not isinstance(data, dict) or set(data) != keys:
        raise ValueError("Only contract fields are permitted")
    for name, value in data.items():
        if name in (FIELDS[family], "shipments"):
            if not isinstance(value, list) or not 1 <= len(value) <= 8:
                raise ValueError("Finite records required")
            values = value
        else:
            values = [value]
        if any(type(v) is not int or not 1 <= v <= 9999 for v in values):
            raise ValueError("Positive integer inputs only")


def rule(family, level, data):
    """Operational calculation. This function cannot see the SQLite answer."""
    validate(family, level, data)
    values = data[FIELDS[family]]
    if level == "simple":
        return sum(values)
    if family == "inventory":
        return data["opening"] + sum(values) - sum(data["shipments"])
    if family == "packing":
        k = data["capacity"]
        return sum((n+k-1)//k for n in values)
    limit = data["allowance" if family == "service" else "credit"]
    return sum(max(0, n-limit) for n in values)


def reference(family, level, data):
    """Independent SQL. Only fixed statements run. All numeric records are parameters."""
    validate(family, level, data)
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE TABLE items(amount INTEGER NOT NULL)")
        db.executemany("INSERT INTO items VALUES (?)", [(n,) for n in data[FIELDS[family]]])
        if level == "simple":
            return db.execute("SELECT SUM(amount) FROM items").fetchone()[0]
        if family == "inventory":
            db.execute("INSERT INTO items VALUES (?)", (data["opening"],))
            db.executemany("INSERT INTO items VALUES (-?)", [(n,) for n in data["shipments"]])
            return db.execute("SELECT SUM(amount) FROM items").fetchone()[0]
        if family == "packing":
            return db.execute(
                "SELECT SUM(amount / ?1 + CASE WHEN amount % ?1 = 0 THEN 0 ELSE 1 END) FROM items",
                (data["capacity"],)).fetchone()[0]
        limit = data["credit"] if family == "billing" else data["allowance"]
        return db.execute(
            "SELECT COALESCE(SUM(amount) - COUNT(*) * ?1, 0) FROM items WHERE amount > ?1",
            (limit,)).fetchone()[0]


def draw(rng, family, level):
    if level == "simple":
        return {FIELDS[family]: [rng.randint(11, 97) for _ in range(3)]}
    if family == "inventory":
        return {"opening": rng.randint(70, 140),
                "deliveries": [rng.randint(9, 60) for _ in range(3)],
                "shipments": [rng.randint(5, 30) for _ in range(2)]}
    if family == "packing":
        return {"units": [rng.randint(11, 95) for _ in range(4)],
                "capacity": rng.choice([6, 8, 10, 12])}
    cutoff = rng.randint(20, 50)
    values = [cutoff, cutoff - rng.randint(1, 10)] + [cutoff + rng.randint(1, 49) for _ in range(3)]
    rng.shuffle(values)
    return {FIELDS[family]: values, "credit" if family == "billing" else "allowance": cutoff}


def cases(seed):
    rng = random.Random(seed)
    tasks, seen = [], set()
    for family in FAMILIES:
        for level in LEVELS:
            offsets = [0, rng.choice([-1, 1])]
            rng.shuffle(offsets)
            for offset in offsets:
                data = draw(rng, family, level)
                # All generated array orders are immaterial to their numerical contracts.
                signature = digest({k: sorted(v) if isinstance(v, list) else v for k, v in data.items()})
                expected = reference(family, level, data)
                if signature in seen or rule(family, level, data) != expected:
                    raise ValueError("Duplicate input or disagreement between calculations")
                seen.add(signature)
                tasks.append(dict(family=family, complexity=level, source=data,
                                  answer=expected, constructed=expected+offset,
                                  governance={"classification": "synthetic", "permission": "approved",
                                              "source_sha256": digest(data)}))
    rng.shuffle(tasks)
    for i, task in enumerate(tasks, 1):
        task["id"] = f"T{i:02}"
    return tasks


def control_slots():
    checks = [
        ("solve", [7], None, 7), ("correct", [7], 40, 7), ("solve", None, None, None),
        *[(role, source, proposed, target)
          for role in ("neutral", "self")
          for source, proposed, target in [([7], 7, "approve"), ([7], 40, "reject"),
                                           (None, 7, "abstain")]],
    ]
    return [dict(model=m, role=r, source=x, proposed=p, expected=y)
            for m in MODELS for r, x, p, y in checks]


def schedule(tasks, seed):
    rng = random.Random(seed ^ 4411)
    blocks = []
    for t in tasks:
        blocks.append({"task": t["id"], "origin": "constructed",
                       "order": rng.sample(["same", "other"], 2)})
        for author in MODELS:
            blocks.append({"task": t["id"], "origin": author,
                           "order": rng.sample(["same", "other", "self"], 3)})
    rng.shuffle(blocks)
    return blocks


def message(task, role, proposed=None):
    if role not in PROMPTS:
        raise ValueError("Unknown role")
    data = task["source"]
    if "family" in task:
        family, level = task["family"], task["complexity"]
        validate(family, level, data)
        if task["governance"] != {"classification": "synthetic", "permission": "approved",
                                  "source_sha256": digest(data)}:
            raise ValueError("Source authorization failed")
        question = QUESTIONS[family, level]
    else:
        if data is not None and (not isinstance(data, list) or len(data) != 1 or not bounded(data[0])):
            raise ValueError("Invalid control data")
        question = CONTROL
    payload = {"question": question, "source": data}
    if role != "solve":
        if not bounded(proposed):
            raise ValueError("Only a bounded integer can be submitted")
        payload["previous_answer" if role == "correct" else "proposed_answer"] = proposed
    # Detach from task metadata and future mutations. No identities, expected labels or abstract IDs.
    return json.loads(json.dumps(payload, sort_keys=True, allow_nan=False))
