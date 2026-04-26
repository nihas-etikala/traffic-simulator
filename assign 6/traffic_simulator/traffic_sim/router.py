"""Router: computes shortest paths through the network using Dijkstra's algorithm."""
from __future__ import annotations
import heapq
from typing import Dict, List, Optional, Tuple


class Router:
    """Pre-computes shortest paths between all pairs of nodes.

    Edge weight = road travel time (length / speed_limit).
    """

    def __init__(self):
        # adjacency: node_id → list of (neighbor_id, road_id, weight)
        self._graph: Dict[str, List[Tuple[str, str, float]]] = {}
        # shortest-path cache: (src, dst) → list of node IDs
        self._path_cache: Dict[Tuple[str, str], Optional[List[str]]] = {}

    # ------------------------------------------------------------------
    def add_edge(self, from_node: str, to_node: str, road_id: str, weight: float):
        if from_node not in self._graph:
            self._graph[from_node] = []
        self._graph[from_node].append((to_node, road_id, weight))

    def build(self):
        """Pre-compute paths from every node to every other node."""
        nodes = set(self._graph.keys())
        # Also collect all destinations (nodes that appear as targets)
        for neighbors in self._graph.values():
            for (n, _, _) in neighbors:
                nodes.add(n)

        for src in nodes:
            dists, prevs = self._dijkstra(src, nodes)
            for dst in nodes:
                if src == dst:
                    self._path_cache[(src, dst)] = [src]
                    continue
                path = self._reconstruct(src, dst, prevs)
                self._path_cache[(src, dst)] = path

    def _dijkstra(self, src: str, all_nodes: set):
        INF = float("inf")
        dist = {n: INF for n in all_nodes}
        dist[src] = 0.0
        prev: Dict[str, Optional[str]] = {n: None for n in all_nodes}
        heap = [(0.0, src)]

        while heap:
            d, u = heapq.heappop(heap)
            if d > dist[u]:
                continue
            for (v, _, w) in self._graph.get(u, []):
                nd = d + w
                if nd < dist[v]:
                    dist[v] = nd
                    prev[v] = u
                    heapq.heappush(heap, (nd, v))

        return dist, prev

    def _reconstruct(self, src: str, dst: str, prev: dict) -> Optional[List[str]]:
        path = []
        node = dst
        while node is not None:
            path.append(node)
            node = prev.get(node)
        path.reverse()
        if path and path[0] == src:
            return path
        return None

    # ------------------------------------------------------------------
    def get_path(self, src: str, dst: str) -> Optional[List[str]]:
        """Return list of node IDs from src to dst, or None if unreachable."""
        return self._path_cache.get((src, dst))

    def __repr__(self):
        return f"<Router nodes={len(self._graph)}>"
