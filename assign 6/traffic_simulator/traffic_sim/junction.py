"""Junction: an intersection that manages incoming roads and dispatches vehicles."""
from __future__ import annotations
from collections import defaultdict, deque
from typing import Dict, List, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from .road import Road
    from .vehicle import Vehicle


class Junction:
    """An intersection node.

    Supports 2-way, 3-way, and 4-way configurations automatically based
    on how many roads are connected.

    Scheduling policy:
    - Round-robin traffic-light style: each incoming road gets a green phase
      of `green_duration` ticks.  Multiple vehicles can pass per green phase
      up to `throughput_per_tick` vehicles / tick.
    - Vehicles that arrive but can't move are queued at the junction.
    """

    def __init__(
        self,
        junction_id: str,
        x: float = 0.0,
        y: float = 0.0,
        green_duration: float = 5.0,
        throughput_per_tick: int = 2,
    ):
        self.id = junction_id
        self.x = x
        self.y = y
        self.green_duration = green_duration
        self.throughput_per_tick = throughput_per_tick

        # Connected roads
        self._incoming: List["Road"] = []
        self._outgoing: Dict[str, "Road"] = {}   # to_node → Road

        # Queue per incoming road: vehicles waiting at this junction
        self._queues: Dict[str, deque] = defaultdict(deque)

        # Traffic light state
        self._phase_idx: int = 0          # index into _incoming
        self._phase_timer: float = 0.0

        # Stats
        self.total_dispatched: int = 0
        self.total_waiting_vehicle_ticks: float = 0.0

    # ------------------------------------------------------------------
    def add_incoming(self, road: "Road"):
        self._incoming.append(road)
        self._queues[road.id] = deque()

    def add_outgoing(self, road: "Road"):
        self._outgoing[road.to_node] = road

    def ways(self) -> int:
        """Return the way-count (2/3/4/…) based on connected roads."""
        return max(len(self._incoming), len(self._outgoing))

    def outgoing_to(self, node_id: str) -> Optional["Road"]:
        return self._outgoing.get(node_id)

    def has_outgoing(self) -> bool:
        return len(self._outgoing) > 0

    # ------------------------------------------------------------------
    def receive_vehicle(self, vehicle: "Vehicle", from_road: "Road"):
        """Called by engine when a vehicle finishes a road and enters this junction."""
        vehicle.state = "queued_at_junction"
        vehicle.current_junction = self
        self._queues[from_road.id].append(vehicle)

    # ------------------------------------------------------------------
    def step(self, dt: float, current_time: float):
        """Advance junction by dt ticks: handle traffic light + dispatch."""
        total_queued = sum(len(q) for q in self._queues.values())
        self.total_waiting_vehicle_ticks += total_queued * dt

        if not self._incoming:
            return

        # Cycle through incoming roads (round-robin traffic light)
        self._phase_timer += dt
        if self._phase_timer >= self.green_duration:
            self._phase_timer = 0.0
            self._phase_idx = (self._phase_idx + 1) % len(self._incoming)

        active_road = self._incoming[self._phase_idx]
        queue = self._queues[active_road.id]

        dispatched_this_tick = 0
        while queue and dispatched_this_tick < self.throughput_per_tick:
            vehicle = queue[0]
            next_node = vehicle.next_node()

            if next_node is None:
                # Vehicle has arrived (this junction IS the destination sink?)
                queue.popleft()
                vehicle.state = "arrived"
                vehicle.arrive_time = current_time
                self.total_dispatched += 1
                dispatched_this_tick += 1
                continue

            outgoing = self.outgoing_to(next_node)
            if outgoing is None:
                # No road to next node — drop vehicle (routing error guard)
                queue.popleft()
                vehicle.state = "arrived"
                vehicle.arrive_time = current_time
                dispatched_this_tick += 1
                continue

            if outgoing.accept_vehicle(vehicle):
                queue.popleft()
                vehicle.advance_route()
                self.total_dispatched += 1
                dispatched_this_tick += 1
            else:
                # Road is full — vehicle stays queued
                break

    # ------------------------------------------------------------------
    def queue_length(self) -> int:
        return sum(len(q) for q in self._queues.values())

    def avg_wait_per_vehicle(self) -> float:
        if self.total_dispatched == 0:
            return 0.0
        return self.total_waiting_vehicle_ticks / max(self.total_dispatched, 1)

    def __repr__(self):
        return f"<Junction {self.id} ({self.ways()}-way) pos=({self.x},{self.y})>"
