"""Sink: terminal node where vehicles exit the network."""
from __future__ import annotations
from typing import List, TYPE_CHECKING

if TYPE_CHECKING:
    from .vehicle import Vehicle


class Sink:
    """A sink absorbs vehicles and records their stats."""

    def __init__(self, sink_id: str, x: float = 0.0, y: float = 0.0):
        self.id = sink_id
        self.x = x
        self.y = y

        self._arrived: List["Vehicle"] = []

        # Fake outgoing dict so engine can treat sink like junction generically
        self._outgoing_roads: dict = {}

    # ------------------------------------------------------------------
    def add_outgoing(self, road):
        self._outgoing_roads[road.to_node] = road

    def outgoing_to(self, node_id):
        return self._outgoing_roads.get(node_id)

    def has_outgoing(self) -> bool:
        return False

    def queue_length(self) -> int:
        return 0

    # ------------------------------------------------------------------
    def receive_vehicle(self, vehicle: "Vehicle", current_time: float):
        vehicle.state = "arrived"
        vehicle.arrive_time = current_time
        self._arrived.append(vehicle)

    # ------------------------------------------------------------------
    @property
    def total_received(self) -> int:
        return len(self._arrived)

    def avg_travel_time(self) -> float:
        times = [v.travel_time() for v in self._arrived if v.travel_time() is not None]
        return sum(times) / len(times) if times else 0.0

    def avg_wait_time(self) -> float:
        waits = [v.total_wait_time for v in self._arrived]
        return sum(waits) / len(waits) if waits else 0.0

    def __repr__(self):
        return f"<Sink {self.id} received={self.total_received}>"
