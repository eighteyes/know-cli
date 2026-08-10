"""
Name: model.py
One line: Read-only in-memory index of a know graph, plus the navigator's fuzzy matcher.

Responsibilities:
- Extract the full graph once through BaseVisualizer, keeping the source record per node
- Answer one-hop "uses" and "used-by" questions with workflow ordering preserved
- Apply the entity-type / reference view filter that the NODES list renders
- Score node keys against a query string for the in-TUI fuzzy jump
"""

from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..visualizers.base import BaseVisualizer


class NavigatorSource(BaseVisualizer):
    """Extract-only visualizer.

    The navigator wants BaseVisualizer.extract()'s work — the horizon lookup, the
    entity/reference walk, the `record` payload — but renders itself, so render()
    hands the data straight back.
    """

    def render(self, data):
        return data


class GraphIndex:
    """Everything the navigator reads, built once from a GraphManager.

    The index is deliberately UNFILTERED. Type filters are a property of the NODES
    list view, not of the graph: once you have navigated to a node you are shown its
    complete one-hop neighbourhood, because hiding a real dependency behind a list
    filter would misreport the graph. It is also the only arrangement in which
    `--type feature` and a data-model detail pane can both work, which is the point
    of the feature.
    """

    def __init__(self, graph_manager):
        self.gm = graph_manager
        data = NavigatorSource(graph_manager, include_refs=True).run()

        self.graph_name: str = data.graph_name
        self.nodes: Dict[str, Dict[str, Any]] = data.nodes
        self.clusters: Dict[str, List[str]] = data.clusters

        # One-hop neighbours come from GraphManager's NetworkX view rather than a
        # second walk of the raw dict, so the navigator and `know graph up/down`
        # can never disagree about what an edge is.
        self._nx = graph_manager.build_nx_graph()

    # -- node lookup ----------------------------------------------------------

    def has(self, node_id: str) -> bool:
        return node_id in self.nodes

    def info(self, node_id: str) -> Dict[str, Any]:
        """Node metadata, or a synthetic stub for an edge target with no entry.

        A graph may name a dependency that was never declared as an entity or
        reference. Those are real edges and must stay navigable, so they get a stub
        marked `missing` rather than being dropped.
        """
        if node_id in self.nodes:
            return self.nodes[node_id]
        ntype, _, name = node_id.partition(":")
        return {
            "type": ntype,
            "name": name or node_id,
            "description": "",
            "is_ref": True,
            "record": {},
            "missing": True,
        }

    def type_of(self, node_id: str) -> str:
        return self.info(node_id).get("type", "")

    def label_of(self, node_id: str) -> str:
        return self.info(node_id).get("name", node_id)

    # -- neighbours -----------------------------------------------------------

    def uses(self, node_id: str) -> List[str]:
        """Direct dependencies, workflow-ordered first, then the rest by name.

        `depends_on_ordered` entries carry an `order` edge attribute written by
        GraphManager.build_nx_graph(). Array order is significant for workflows, so
        those sort by it; everything else sorts by (type, id) for a stable display.
        """
        out = self.gm.find_dependencies(node_id, recursive=False)
        ordered: List[Tuple[int, str]] = []
        plain: List[str] = []
        for dep in out:
            attrs = self._nx.get_edge_data(node_id, dep) or {}
            if "order" in attrs:
                ordered.append((attrs["order"], dep))
            else:
                plain.append(dep)
        ordered.sort(key=lambda pair: pair[0])
        plain.sort(key=lambda n: (self.type_of(n), n))
        return [dep for _, dep in ordered] + plain

    def used_by(self, node_id: str) -> List[str]:
        """Direct dependents, sorted by (type, id)."""
        out = self.gm.find_dependents(node_id, recursive=False)
        return sorted(out, key=lambda n: (self.type_of(n), n))

    def is_ordered_edge(self, from_id: str, to_id: str) -> bool:
        return "order" in (self._nx.get_edge_data(from_id, to_id) or {})

    # -- the NODES list view --------------------------------------------------

    def all_types(self) -> List[str]:
        """Every type present in the graph, entities before references."""
        entity_types = sorted({t for t, i in self._typed() if not i})
        ref_types = sorted({t for t, i in self._typed() if i})
        return entity_types + ref_types

    def _typed(self) -> List[Tuple[str, bool]]:
        return [(n["type"], bool(n.get("is_ref"))) for n in self.nodes.values()]

    def visible(
        self,
        types: Optional[Sequence[str]] = None,
        include_refs: bool = False,
    ) -> List[str]:
        """Node ids for the NODES list, sorted by (type, name).

        `types` is the resolved entity-type filter — the same tuple
        `_resolve_viz_types` hands the other viz subcommands. `include_refs` mirrors
        `--refs`.

        The rule is copied from BaseVisualizer.extract() rather than improved on,
        because the brief requires these filters behave identically to the rest of
        `viz`. That means, precisely:

            references are gated by `include_refs` FIRST, and only then by type

        so `--type data-model` alone yields nothing and needs `--refs` too, exactly
        as `viz tree --type data-model` yields nothing today. An earlier version of
        this method filtered by type first and so showed 11 nodes where the shared
        extract path shows 0 — a divergence in the one behaviour the brief pinned.
        If this rule is ever judged wrong, change it in BaseVisualizer.extract() so
        every visualizer moves together, not here.
        """
        wanted = set(types) if types else None
        out = []
        for node_id, info in self.nodes.items():
            if info.get("is_ref") and not include_refs:
                continue
            if wanted is not None and info["type"] not in wanted:
                continue
            out.append(node_id)
        return sorted(
            out,
            key=lambda n: (self.nodes[n]["type"], self.nodes[n]["name"].lower(), n),
        )


# -- fuzzy jump ---------------------------------------------------------------


def fuzzy_score(query: str, candidate: str) -> Optional[int]:
    """Score a candidate against a query, higher is better, None means no match.

    Subsequence matching in the fzf idiom, deliberately simple and dependency-free:
    iterfzf drives the external fzf binary, which cannot run inside a Textual
    alt-screen app.

    Ranking, strongest first:
        exact              1000
        prefix              800 - length penalty
        contiguous run      600 - offset penalty
        subsequence         400 - gap penalty
    """
    if not query:
        return 0
    q = query.lower()
    c = candidate.lower()

    if q == c:
        return 1000
    if c.startswith(q):
        return 800 - min(len(c) - len(q), 199)
    idx = c.find(q)
    if idx >= 0:
        return 600 - min(idx, 199)

    # Subsequence: every query char in order, penalised by how spread out it is.
    pos = 0
    first = None
    gaps = 0
    for ch in q:
        found = c.find(ch, pos)
        if found < 0:
            return None
        if first is None:
            first = found
        else:
            gaps += found - pos
        pos = found + 1
    return 400 - min(gaps + (first or 0), 399)


def fuzzy_rank(query: str, candidates: Sequence[str], labels: Optional[Dict[str, str]] = None,
               limit: int = 200) -> List[str]:
    """Rank candidates by the best score of their id or their display name."""
    labels = labels or {}
    scored: List[Tuple[int, str]] = []
    for cand in candidates:
        best = fuzzy_score(query, cand)
        label = labels.get(cand)
        if label:
            alt = fuzzy_score(query, label)
            if alt is not None and (best is None or alt > best):
                best = alt
        if best is not None:
            scored.append((best, cand))
    scored.sort(key=lambda pair: (-pair[0], pair[1]))
    return [cand for _, cand in scored[:limit]]
