"""Road: a directional link between two nodes with capacity and speed."""
from __future__ import annotations
from collections import deque
from typing import TYPE_CHECKING, Optional, List

if TYPE_CHECKING:
    from .vehicle import Vehicle


class Road:
    """Directional road connecting two nodes (junctions / sources / sinks).

    Vehicles travel at `speed` (units/tick). The road has:
    - A travel queue: vehicles currently moving along the road.
    - An output queue: vehicles that have reached the end and wait to enter the next junction.
    - A capacity limit (max simultaneous vehicles on road).
    """

    def __init__(
        self,
        road_id: str,
        from_node: str,
        to_node: str,
        length: float = 100.0,
        speed_limit: float = 10.0,
        capacity: int = 20,
    ):
        self.id = road_id
        self.from_node = from_node
        self.to_node = to_node
        self.length = length
        self.speed_limit = speed_limit
        self.capacity = capacity

        # Vehicles currently travelling (list of Vehicle)
        self._travelling: List["Vehicle"] = []
        # Vehicles that finished the road and queue at the end junction
        self._output_queue: deque = deque()

        # Stats
        self.total_vehicles_passed: int = 0
        self.cumulative_occupancy: float = 0.0   # vehicle-ticks
        self._tick_count: int = 0

    # ------------------------------------------------------------------
    def is_full(self) -> bool:
        return (len(self._travelling) + len(self._output_queue)) >= self.capacity

    def vehicle_count(self) -> int:
        return len(self._travelling) + len(self._output_queue)

    def occupancy_ratio(self) -> float:
        return self.vehicle_count() / max(self.capacity, 1)

    # ------------------------------------------------------------------
    def accept_vehicle(self, vehicle: "Vehicle") -> bool:
        """Try to place a vehicle onto this road. Returns True on success."""
        if self.is_full():
            return False
        vehicle.current_road = self
        vehicle.road_progress = 0.0
        vehicle.state = "on_road"
        self._travelling.append(vehicle)
        return True

    def step(self, dt: float):
        """Advance all travelling vehicles by dt ticks."""
        self._tick_count += 1
        self.cumulative_occupancy += self.vehicle_count()

        advance = (self.speed_limit * dt) / self.length   # fraction of road per tick

        still_travelling = []
        for v in self._travelling:
            v.road_progress += advance
            if v.road_progress >= 1.0:
                v.road_progress = 1.0
                v.current_road = None
                self._output_queue.append(v)
                self.total_vehicles_passed += 1
            else:
                still_travelling.append(v)
        self._travelling = still_travelling

    def pop_arrived(self) -> Optional["Vehicle"]:
        """Return the next vehicle that has reached the end of this road."""
        if self._output_queue:
            return self._output_queue.popleft()
        return None

    def has_arrived(self) -> bool:
        return len(self._output_queue) > 0

    def avg_occupancy(self) -> float:
        if self._tick_count == 0:
            return 0.0
        return self.cumulative_occupancy / self._tick_count

    def travel_time_ticks(self) -> float:
        """Theoretical travel time (ticks) at full speed."""
        return self.length / self.speed_limit

    def __repr__(self):
        return f"<Road {self.id}: {self.from_node}→{self.to_node} len={self.length}>"
