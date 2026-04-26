"""Vehicle: represents a single car traveling through the network."""
from __future__ import annotations
import itertools
from typing import List, Optional

_id_counter = itertools.count(1)

# Destination → color mapping (assigned lazily)
_DEST_COLORS = [
    "#FF6B6B", "#4ECDC4", "#FFE66D", "#A8E6CF",
    "#FF8B94", "#B8B8FF", "#FFDAC1", "#E2F0CB",
    "#C7CEEA", "#F8B195",
]
_dest_color_map: dict = {}


def vehicle_color(dest_id: str) -> str:
    if dest_id not in _dest_color_map:
        _dest_color_map[dest_id] = _DEST_COLORS[len(_dest_color_map) % len(_DEST_COLORS)]
    return _dest_color_map[dest_id]


class Vehicle:
    """A vehicle with a source, destination, planned route, and travel history."""

    def __init__(self, source_id: str, dest_id: str, spawn_time: float):
        self.id: int = next(_id_counter)
        self.source_id = source_id
        self.dest_id = dest_id
        self.spawn_time = spawn_time

        # Routing
        self.route: List[str] = []          # sequence of node IDs to visit
        self.route_idx: int = 0             # current position in route

        # State machine
        # 'on_road' | 'queued_at_junction' | 'arrived'
        self.state: str = "on_road"
        self.current_road: Optional[object] = None   # Road object
        self.current_junction: Optional[object] = None

        # Progress along current road [0.0 → 1.0]
        self.road_progress: float = 0.0

        # Stats
        self.total_wait_time: float = 0.0
        self.arrive_time: Optional[float] = None

        # Visual
        self.color: str = vehicle_color(dest_id)

        # Position for animation (set by engine each tick)
        self.x: float = 0.0
        self.y: float = 0.0

    # ------------------------------------------------------------------
    def next_node(self) -> Optional[str]:
        """Return the next node ID in route after current position."""
        if self.route_idx + 1 < len(self.route):
            return self.route[self.route_idx + 1]
        return None

    def advance_route(self):
        self.route_idx += 1

    def travel_time(self) -> Optional[float]:
        if self.arrive_time is not None:
            return self.arrive_time - self.spawn_time
        return None

    def __repr__(self):
        return f"<Vehicle#{self.id} {self.source_id}→{self.dest_id} state={self.state}>"
