"""Reference lookup of a bounded project graph. Caller supplies trusted scope and snapshot."""
import json
from collections import deque
from pathlib import Path


def lookup(graph, *, term, tenant, revision, allowed_sources, byte_limit=3200, max_hops=3):
    if byte_limit <= 0 or max_hops < 0:
        raise ValueError("invalid lookup limits")
    visible = {
        fact["id"]: fact for fact in graph["facts"]
        if fact["tenant"] == tenant and fact["revision"] == revision
        and fact["source"] in allowed_sources and fact["status"] in {"approved", "observed"}
    }
    query = term.strip().casefold()
    seeds = [key for key, fact in visible.items()
             if query in {s.casefold() for s in [key, fact["label"], *fact["aliases"]]}]
    if len(seeds) != 1:
        return {"state": "clarify" if seeds else "no evidence", "matches": sorted(seeds)}
    adjacency = {}
    for link in graph["links"]:
        if (link["from"] in visible and link["to"] in visible and link["tenant"] == tenant
                and link["revision"] == revision and link["source"] in allowed_sources
                and link["status"] in {"approved", "observed"}):
            adjacency.setdefault(link["from"], []).append(link)
    queue, seen = deque([(seeds[0], 0, None)]), set()
    packet, used, partial = [], 0, False
    while queue:
        key, depth, incoming = queue.popleft()
        if key in seen:
            continue
        seen.add(key)
        fact = visible[key]
        item = {k: fact[k] for k in ("id", "label", "source", "revision", "status")}
        if incoming:
            item["via"] = {k: incoming[k] for k in ("from", "relation", "source")}
        size = len(json.dumps(item, ensure_ascii=False).encode("utf-8"))
        if size + used > byte_limit:
            partial = True
            continue
        used += size
        packet.append(item)
        if depth < max_hops:
            for edge in adjacency.get(key, []):
                queue.append((edge["to"], depth + 1, edge))
    return {"state": "partial" if partial else "found", "facts": packet}


if __name__ == "__main__":
    case = json.loads((Path(__file__).resolve().parents[1] / "pilot/context.json").read_text())
    print(json.dumps(lookup(case["graph"], **case["query"]), indent=2))
