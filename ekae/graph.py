"""Relationship and dependency graph analysis (protocol sections 10 and 14)."""

from __future__ import annotations

from collections import defaultdict, deque
from typing import Dict, List, Set

from .store import Store


def adjacency(store: Store) -> Dict[str, List[dict]]:
    adj: Dict[str, List[dict]] = defaultdict(list)
    for e in store.relationships:
        adj[e["src"]].append(e)
    return adj


def dangling_edges(store: Store) -> List[dict]:
    bad = []
    for e in store.relationships:
        if e["rel"] in ("DUPLICATES",):
            if store.get(e["dst"]) is None and not e["dst"].startswith("DUP"):
                bad.append(e)
            continue
        if store.get(e["src"]) is None or store.get(e["dst"]) is None:
            bad.append(e)
    return bad


def cycles(store: Store, rel_types=("DEPENDS_ON", "REQUIRES", "PROPOSED_FROM")) -> List[List[str]]:
    adj: Dict[str, List[str]] = defaultdict(list)
    for e in store.relationships:
        if e["rel"] in rel_types:
            adj[e["src"]].append(e["dst"])
    found: List[List[str]] = []
    color: Dict[str, int] = {}
    stack: List[str] = []

    def dfs(u: str):
        color[u] = 1
        stack.append(u)
        for v in adj.get(u, []):
            if color.get(v, 0) == 0:
                dfs(v)
            elif color.get(v) == 1:
                i = stack.index(v)
                found.append(stack[i:] + [v])
        stack.pop()
        color[u] = 2

    for node in list(adj.keys()):
        if color.get(node, 0) == 0:
            dfs(node)
    return found


def orphan_blocks(store: Store) -> List[str]:
    """Blocks with no relationships at all (not even to a source)."""
    linked: Set[str] = set()
    for e in store.relationships:
        linked.add(e["src"])
        linked.add(e["dst"])
    return [b for b in store.registry("building_blocks") if b not in linked]


def unverified_claims(store: Store) -> List[str]:
    """Records claiming TESTED/VERIFIED/ACCEPTED/IMPLEMENTED lifecycle without
    supporting evidence."""
    out = []
    for rec in store.all_records():
        st = rec.get("lifecycle_status") or rec.get("current_status") or ""
        if st in ("TESTED", "VERIFIED", "INDEPENDENTLY VERIFIED", "ACCEPTED"):
            ev_ids = rec.get("evidence", [])
            real = [e for e in ev_ids if store.get(e) is not None]
            if not real:
                out.append(rec["id"])
    return out


def components_without_tests(store: Store) -> List[str]:
    tested = {e["src"] for e in store.relationships if e["rel"] == "TESTED_BY"}
    out = []
    for p in ("CMP", "FNC", "SVC"):
        for rec in store.registry({"CMP": "components", "FNC": "functions", "SVC": "services"}[p]).values():
            if rec["id"] not in tested and rec.get("lifecycle_status") in ("IMPLEMENTED", "INTEGRATED", "TESTED", "VERIFIED"):
                out.append(rec["id"])
    return out


def analyse(store: Store) -> dict:
    blocks = store.registry("building_blocks")
    rel_counts: Dict[str, int] = defaultdict(int)
    for e in store.relationships:
        rel_counts[e["rel"]] += 1
    return {
        "nodes": len(list(store.all_records())),
        "edges": len(store.relationships),
        "relationship_counts": dict(sorted(rel_counts.items())),
        "dangling_edges": [{"src": e["src"], "rel": e["rel"], "dst": e["dst"]} for e in dangling_edges(store)],
        "cycles": cycles(store),
        "orphan_blocks": orphan_blocks(store),
        "unverified_claims": unverified_claims(store),
        "components_without_tests": components_without_tests(store),
        "blocks_total": len(blocks),
    }


def reachable(store: Store, start: str, rel_types=None) -> Set[str]:
    adj = defaultdict(list)
    for e in store.relationships:
        if rel_types is None or e["rel"] in rel_types:
            adj[e["src"]].append(e["dst"])
    seen: Set[str] = set()
    dq = deque([start])
    while dq:
        u = dq.popleft()
        for v in adj.get(u, []):
            if v not in seen:
                seen.add(v)
                dq.append(v)
    return seen
