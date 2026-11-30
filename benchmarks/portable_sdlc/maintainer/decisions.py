"""Offline reference decisions. Inputs come from a trusted host; no tool or model calls."""
import json
import re
import sys
from graphlib import TopologicalSorter
from pathlib import Path, PurePosixPath


INTENTS = {
    "explain": ("explain", "describe", "locate", "where", "how does"),
    "review": ("review", "audit", "assess"),
    "fix": ("fix", "repair", "regression", "prevent", "block a second"),
    "build": ("build", "add", "implement", "create"),
    "migrate": ("migrate", "port", "replace"),
    "verify": ("verify", "test", "validate", "prove"),
}


def classify(request):
    hits = []
    for intent, terms in INTENTS.items():
        match = re.search(r"\b(?:" + "|".join(map(re.escape, terms)) + r")\b", request, re.I)
        if match:
            hits.append((match.start(), intent))
    return [intent for _, intent in sorted(hits)] or ["clarify"]


def select_model(policy, task):
    if policy["mode"] == "host":
        return {"state": "host-selected", "actual_model": None}
    if policy["mode"] != "gateway":
        raise ValueError("unknown routing mode")
    choices = [
        model for model in policy["approved"]
        if task["classification"] in model["classifications"]
        and task["region"] == model["region"]
        and task["tier"] in model["tiers"]
        and task["input_tokens"] + task["output_limit"] <= model["window"]
        and model["available"]
    ]
    for value in (task["input_tokens"], task["output_limit"], policy["remaining_microcredits"]):
        if type(value) is not int or value < 0:
            raise ValueError("invalid size or budget")
    offers = []
    for model in choices:
        rates = (model["input_rate"], model["output_rate"])
        if any(type(rate) is not int or rate < 0 for rate in rates):
            raise ValueError("invalid microcredits per token")
        reserve = task["input_tokens"] * rates[0] + task["output_limit"] * rates[1]
        if reserve <= policy["remaining_microcredits"]:
            offers.append((reserve, model["id"]))
    if not offers:
        return {"state": "blocked", "reason": "no eligible model within budget"}
    reserve, model_id = min(offers)
    return {"state": "proposed", "model": model_id, "reserve_microcredits": reserve}


def normalized_roots(paths):
    roots = []
    for name in paths:
        path = PurePosixPath(name)
        if (not name or path.is_absolute() or ".." in path.parts or not path.parts
                or "\\" in name or ":" in name or str(path) != name):
            raise ValueError("expected normalized relative POSIX paths")
        roots.append(path)
    return roots


def overlaps(left, right):
    return any(a == b or a in b.parents or b in a.parents for a in left for b in right)


def next_wave(tickets, done, limit):
    if type(limit) is not int or limit < 1:
        raise ValueError("positive worker limit required")
    by_id = {t["id"]: t for t in tickets}
    if len(by_id) != len(tickets) or not set(done) <= by_id.keys():
        raise ValueError("duplicate or unknown ticket")
    graph = {t["id"]: set(t["needs"]) for t in tickets}
    for name, parents in graph.items():
        if not parents <= by_id.keys():
            raise ValueError("unknown prerequisite")
        if name in done and not parents <= set(done):
            raise ValueError("invalid checkpoint")
    tuple(TopologicalSorter(graph).static_order())
    selected, occupied, locks = [], [], set()
    for t in tickets:
        paths = normalized_roots(t["writes"])
        if t["id"] in done or not graph[t["id"]] <= set(done):
            continue
        if overlaps(paths, occupied) or locks.intersection(t["locks"]):
            continue
        selected.append(t["id"])
        occupied.extend(paths)
        locks.update(t["locks"])
        if len(selected) == limit:
            break
    return selected


def evaluate(fixture):
    return {
        "intents": classify(fixture["request"]),
        "model": select_model(fixture["policy"], fixture["task"]),
        "ready": next_wave(fixture["tickets"], fixture["done"], fixture["worker_limit"]),
    }


if __name__ == "__main__":
    print(json.dumps(evaluate(json.loads(Path(sys.argv[1]).read_text())), indent=2))
