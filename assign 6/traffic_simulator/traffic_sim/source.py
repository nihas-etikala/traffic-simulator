"""TrafficSource: generates vehicles at a constant or Poisson rate."""
from __future__ import annotations
import random
from typing import List, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from .vehicle import Vehicle
    from .road import Road


class TrafficSource:
    """A source node that spawns vehicles.

    Parameters
    ----------
    source_id   : unique node ID (used in routing)
    x, y        : visual position
    rate        : vehicles per tick (expected rate for Poisson process)
    destinations: list of possible destination IDs (chosen uniformly at random)
    mode        : 'poisson' or 'constant'
    """

    def __init__(
        self,
        source_id: str,
        x: float = 0.0,
        y: float = 0.0,
        rate: float = 0.2,
        destinations: Optional[List[str]] = None,
        mode: str = "poisson",
    ):
        self.id = source_id
        self.x = x
        self.y = y
        self.rate = rate
        self.destinations = destinations or []
        self.mode = mode

        # Outgoing road (set by engine when network is built)
        self._outgoing_roads: dict = {}   # to_node → Road

        # Stats
        self.total_spawned: int = 0
        self._constant_accumulator: float = 0.0

    # ------------------------------------------------------------------
    def add_outgoing(self, road: "Road"):
        self._outgoing_roads[road.to_node] = road

    def outgoing_to(self, node_id: str) -> Optional["Road"]:
        return self._outgoing_roads.get(node_id)

    def has_outgoing(self) -> bool:
        return len(self._outgoing_roads) > 0

    # ------------------------------------------------------------------
    def generate(self, current_time: float, dt: float) -> List["Vehicle"]:
        """Return list of new Vehicle objects spawned this tick."""
        from .vehicle import Vehicle

        if not self.destinations:
            return []

        spawned = []
        if self.mode == "poisson":
            # Number of arrivals ~ Poisson(rate * dt)
            expected = self.rate * dt
            n = _poisson(expected)
        else:  # constant
            self._constant_accumulator += self.rate * dt
            n = int(self._constant_accumulator)
            self._constant_accumulator -= n

        for _ in range(n):
            dest = random.choice(self.destinations)
            v = Vehicle(source_id=self.id, dest_id=dest, spawn_time=current_time)
            spawned.append(v)
            self.total_spawned += 1

        return spawned

    def queue_length(self) -> int:
        return 0   # sources don't queue

    def __repr__(self):
        return f"<Source {self.id} rate={self.rate} mode={self.mode}>"


def _poisson(lam: float) -> int:
    """Draw a sample from Poisson(lam) using Knuth's algorithm."""
    if lam <= 0:
        return 0
    import math
    L = math.exp(-lam)
    k, p = 0, 1.0
    while p > L:
        k += 1
        p *= random.random()
    return k - 1
