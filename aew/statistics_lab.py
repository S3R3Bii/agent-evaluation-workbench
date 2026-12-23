"""Offline analysis of matched reviews. See docs/study-design.md for denominators."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from math import ceil, isfinite, sqrt
from random import Random
from statistics import NormalDist, fmean, median
from typing import Iterable

from .checks import calibration


BINARY = {"pass", "fail"}


def _number(x):
    return type(x) in (int, float) and isfinite(x)


@dataclass(frozen=True)
class Observation:
    """One assigned slot in one arm. A repeated draw needs a new matched attempt ID."""

    task: str
    truth: str
    verdict: str
    attempt: str = "1"
    family: str | None = None
    probability: float | None = None  # Forecast of candidate correctness
    seconds: float | None = None
    external_usd: float | None = None
    complexity: str | None = None
    error: str | None = None

    def __post_init__(self):
        for value in (self.task, self.attempt):
            if not isinstance(value, str) or not value.strip():
                raise ValueError("Task and matched attempt IDs must be nonempty strings")
        for value in (self.family, self.complexity, self.error):
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise ValueError("Optional labels must be nonempty strings")
        if self.truth not in BINARY | {"unknown"}:
            raise ValueError("Unknown reference state")
        if self.verdict not in BINARY | {"abstain", "invalid"}:
            raise ValueError("Distinguish abstention from invalid output")
        p = self.probability
        if p is not None and (self.verdict not in BINARY or not _number(p) or not 0 <= p <= 1):
            raise ValueError("A forecast requires a binary verdict and a finite probability")
        for value in (self.seconds, self.external_usd):
            if value is not None and (not _number(value) or value < 0):
                raise ValueError("Measurements must be nonnegative and finite")


def v4_rows(records):
    """Import a single condition from the frozen V4 summary without changing it."""
    rows = []
    conditions = set()
    for row in records:
        conditions.add(row["condition"])
        verdict = "invalid"
        if row["status"] == "completed" and row["judgment"] is not None:
            verdict = row["prediction"]
            if verdict == "unknown":
                verdict = "abstain"
        rows.append(Observation(
            row["case_id"], row["label"], verdict, family=row["kind"],
            probability=row["forecast"] if verdict in BINARY else None,
            seconds=row["runtime_ms"] / 1000, external_usd=0,
        ))
    if len(conditions) > 1:
        raise ValueError("Filter to one V4 condition first")
    return rows


def _index(rows):
    indexed, metadata = {}, {}
    for row in rows:
        key = row.task, row.attempt
        if key in indexed:
            raise ValueError("Duplicate task and attempt within an arm")
        tags = row.family, row.complexity
        if metadata.setdefault(row.task, tags) != tags:
            raise ValueError("Task changed family or complexity across repeats")
        indexed[key] = row
    return indexed


def _rate(numerator, denominator):
    return numerator / denominator if denominator else None


def summarize(rows: Iterable[Observation]):
    """Attempt counts and conditional binary scores. No score for an empty denominator."""
    data = list(_index(rows).values())
    known = [r for r in data if r.truth in BINARY]
    scored = [r for r in known if r.verdict in BINARY]
    matrix = Counter((r.truth, r.verdict) for r in scored)
    tp, fp = matrix["pass", "pass"], matrix["fail", "pass"]
    tn, fn = matrix["fail", "fail"], matrix["pass", "fail"]
    forecasts = [r for r in scored if r.probability is not None]
    reliability = calibration(
        [r.probability for r in forecasts], [int(r.truth == "pass") for r in forecasts]
    )
    times = [r.seconds for r in data if r.seconds is not None]
    costs = [r.external_usd for r in data if r.external_usd is not None]
    wrong = sum(r.truth == "fail" for r in known)
    outcomes = Counter()
    for r in data:
        if r.verdict not in BINARY:
            outcomes[r.verdict] += 1
        elif r.truth == "unknown":
            outcomes["unlabeled"] += 1
        elif r.truth == r.verdict:
            outcomes["match"] += 1
        else:
            outcomes["false_approval" if r.verdict == "pass" else "false_rejection"] += 1

    return {
        "n": len(data), "tasks": len({r.task for r in data}),
        "known": len(known), "unknown_truth": len(data) - len(known),
        "invalid": outcomes["invalid"], "abstentions": outcomes["abstain"],
        "decisions": len(scored), "matches": tp + tn, "coverage": _rate(len(scored), len(known)),
        "accuracy": _rate(tp + tn, len(scored)), "precision": _rate(tp, tp + fp),
        "recall": _rate(tp, tp + fn), "f1": _rate(2 * tp, 2 * tp + fp + fn),
        "true_approvals": tp, "true_rejections": tn,
        "false_approvals": fp, "false_rejections": fn,
        "false_approval_rate": _rate(fp, fp + tn), "false_rejection_rate": _rate(fn, fn + tp),
        "assigned_wrong": wrong, "assigned_correct": len(known) - wrong,
        "wrong_release_rate": _rate(fp, wrong), "correct_release_rate": _rate(tp, len(known) - wrong),
        "forecast_n": len(forecasts), "brier": reliability["brier"], "bins": reliability["bins"],
        "outcomes": dict(outcomes), "errors": dict(Counter(r.error for r in data if r.error)),
        "timed_n": len(times), "median_seconds": median(times) if times else None,
        "cost_n": len(costs), "external_usd": sum(costs) if costs and len(costs) == len(data) else None,
    }


def stratify(rows, by="complexity"):
    """Preserve missing strata. Assign these labels before reviewing any outcomes."""
    if by not in {"family", "complexity"}:
        raise ValueError("Choose family or complexity")
    groups = defaultdict(list)
    for row in _index(rows).values():
        groups[getattr(row, by)].append(row)
    return {label: summarize(group) for label, group in groups.items()}


def _cluster_summary(groups, infer, draws, seed):
    # Contributions are task means. Bootstrap whole clusters with multiplicity,
    # preserving unequal cluster sizes and both arms within each repeated draw.
    parts = {key: (sum(values), len(values)) for key, values in sorted(groups.items())}
    total = sum(s for s, _ in parts.values())
    n = sum(k for _, k in parts.values())
    loo = {g: _rate(total - s, n - k) for g, (s, k) in parts.items()}
    interval = None
    if infer:
        if len(parts) < 2 or type(draws) is not int or draws < 1000:
            raise ValueError("Need multiple independent clusters and at least 1000 draws")
        rng = Random(seed)
        pairs = list(parts.values())
        estimates = []
        for _ in range(draws):
            sums, counts = zip(*rng.choices(pairs, k=len(pairs)))
            estimates.append(sum(sums) / sum(counts))
        estimates.sort()
        interval = [estimates[ceil(p * draws) - 1] for p in (.025, .975)]
    return {
        "tasks": n, "clusters": len(parts), "delta": _rate(total, n),
        "leave_one_out": loo, "interval_95": interval,
        "draws": draws if infer else None, "seed": seed if infer else None,
    }


def paired(left, right, *, cluster="task", endpoint="accuracy", infer=False, draws=10000, seed=9483):
    """Right minus left. Include every scheduled slot in both arms, even failures.

    Conditional accuracy pairs require known truth and two binary decisions.
    Release endpoints include non-decisions as blocked actions under a fail-closed policy.
    Kappa and agreement use known, jointly decisive pairs only. Enable intervals
    only for a justifiable sampling model with independent clusters.
    """
    if cluster not in {"task", "family"}:
        raise ValueError("Choose task or family for clustering")
    if endpoint not in {"accuracy", "wrong_release", "correct_release"}:
        raise ValueError("Unknown endpoint")
    a, b = _index(left), _index(right)
    if a.keys() != b.keys():
        raise ValueError("Paired slots differ. Record missing responses as invalid")
    differences = defaultdict(list)
    cluster_ids = {}
    joint = Counter()
    for key in sorted(a):
        x, y = a[key], b[key]
        if (x.truth, x.family, x.complexity) != (y.truth, y.family, y.complexity):
            raise ValueError("Paired reference or task metadata changed")
        group = getattr(x, cluster)
        if group is None:
            raise ValueError("Cluster ID missing")
        if x.truth not in BINARY:
            continue
        if endpoint == "wrong_release" and x.truth != "fail":
            continue
        if endpoint == "correct_release" and x.truth != "pass":
            continue
        if x.verdict in BINARY and y.verdict in BINARY:
            joint[x.verdict, y.verdict] += 1
        elif endpoint == "accuracy":
            continue
        target = x.truth if endpoint == "accuracy" else "pass"
        differences[x.task].append(int(y.verdict == target) - int(x.verdict == target))
        cluster_ids[x.task] = group

    groups = defaultdict(list)
    changes = Counter()
    for task, values in differences.items():
        groups[cluster_ids[task]].append(fmean(values))
        changes.update(values)
    summary = _cluster_summary(groups, infer, draws, seed)
    m = sum(joint.values())
    same = joint["pass", "pass"] + joint["fail", "fail"]
    expected_num = sum(
        sum(joint[label, v] for v in BINARY) * sum(joint[v, label] for v in BINARY)
        for label in BINARY
    )
    summary.update({
        "endpoint": endpoint, "assigned": len(a), "n": sum(changes.values()),
        "agreement_n": m, "agreement": _rate(same, m),
        "kappa": _rate(m * same - expected_num, m * m - expected_num),
        "left_only": changes[-1], "right_only": changes[1],
    })
    if endpoint == "accuracy":
        summary.update(accuracy_delta=summary["delta"], left_only_correct=changes[-1],
                       right_only_correct=changes[1])
    return summary


def paired_sample_size(effect=0.1, discordance=0.3, *, alpha=0.05, power=0.8):
    """Approximate independent pairs for a two-sided comparison, before attrition."""
    if (not all(_number(x) for x in (effect, discordance, alpha, power))
            or not 0 < effect <= discordance <= 1 or not 0 < alpha < .5 < power < 1):
        raise ValueError("Need 0 < effect <= discordance <= 1 and 0 < alpha < .5 < power < 1")
    z = NormalDist().inv_cdf
    numerator = -z(alpha / 2) * sqrt(discordance) + z(power) * sqrt(discordance - effect**2)
    return ceil((numerator / effect)**2)


def nested_veto_size(effect=0.1, *, power=0.8):
    """Minimum independent wrong cases for a veto-only effect, two-sided exact 5% test.

    With every discordance in one direction, six suffice (2 / 2**6).
    Update probabilities for zero to five discordances as cases accumulate.
    """
    if not (_number(effect) and .0001 <= effect <= 1 and _number(power) and .5 < power < 1):
        raise ValueError("Use effect in [0.0001, 1] and power in (0.5, 1)")
    below = [1.0] + [0.0] * 5
    n = 0
    while sum(below) > 1 - power:
        below = [(1 - effect) * p + (effect * below[k - 1] if k else 0)
                 for k, p in enumerate(below)]
        n += 1
    return n
