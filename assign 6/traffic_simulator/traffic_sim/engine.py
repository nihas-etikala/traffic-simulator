"""SimulationEngine: discrete time-step simulation engine."""
from __future__ import annotations
import random
from typing import Dict, List, Optional, Tuple, TYPE_CHECKING

from .road import Road
from .junction import Junction
from .source import TrafficSource
from .sink import Sink
from .router import Router
from .vehicle import Vehicle

# Snapshot stored each tick for animation
FrameSnapshot = List[Tuple[float, float, str, str, float]]  # x,y,color,state,progress


class SimulationEngine:
    """Orchestrates the entire simulation.

    Usage
    -----
    eng = SimulationEngine(dt=1.0)
    eng.add_node(junction / source / sink)
    eng.add_road(road)
    eng.build()
    eng.run(max_ticks=300)
    """

    def __init__(self, dt: float = 1.0, seed: Optional[int] = 42):
        self.dt = dt
        self.current_time: float = 0.0
        if seed is not None:
            random.seed(seed)

        self._nodes: Dict[str, object] = {}   # id → Junction | Source | Sink
        self._roads: Dict[str, Road] = {}     # id → Road
        self._router = Router()

        # All live vehicles in the system
        self._active_vehicles: List[Vehicle] = []
        self._completed_vehicles: List[Vehicle] = []

        # Animation frames: list of per-tick snapshots
        self.frames: List[List[dict]] = []
        # Stats per tick
        self.tick_stats: List[dict] = []

        self._built = False

    # ------------------------------------------------------------------
    # Network construction API
    # ------------------------------------------------------------------

    def add_node(self, node):
        """Add a Junction, TrafficSource, or Sink."""
        self._nodes[node.id] = node

    def add_road(self, road: Road):
        """Register a road and wire it to its endpoint nodes."""
        self._roads[road.id] = road

    def build(self):
        """Wire roads to nodes, build router. Call once after all add_* calls."""
        for road in self._roads.values():
            from_node = self._nodes.get(road.from_node)
            to_node = self._nodes.get(road.to_node)

            if from_node is None or to_node is None:
                raise ValueError(
                    f"Road {road.id}: node '{road.from_node}' or '{road.to_node}' not found."
                )

            # Wire outgoing
            if hasattr(from_node, "add_outgoing"):
                from_node.add_outgoing(road)

            # Wire incoming (only junctions have incoming queues)
            if isinstance(to_node, Junction):
                to_node.add_incoming(road)

            # Register edge in router
            weight = road.length / road.speed_limit
            self._router.add_edge(road.from_node, road.to_node, road.id, weight)

        self._router.build()
        self._built = True

    # ------------------------------------------------------------------
    # Main simulation loop
    # ------------------------------------------------------------------

    def run(self, max_ticks: int = 300, record_every: int = 1):
        assert self._built, "Call build() before run()."

        for tick in range(max_ticks):
            self.current_time = tick * self.dt
            self._step(tick, record_every)

        # Drain remaining vehicles
        self._drain_completed()

    def _step(self, tick: int, record_every: int):
        t = self.current_time

        # 1. Sources generate vehicles
        for node in self._nodes.values():
            if isinstance(node, TrafficSource):
                new_vehicles = node.generate(t, self.dt)
                for v in new_vehicles:
                    self._route_and_spawn(v, node, t)

        # 2. Advance roads (move vehicles along)
        for road in self._roads.values():
            road.step(self.dt)

        # 3. Deliver vehicles that finished roads → junction or sink
        for road in self._roads.values():
            while road.has_arrived():
                v = road.pop_arrived()
                dest_node = self._nodes.get(road.to_node)
                if dest_node is None:
                    continue
                if isinstance(dest_node, Sink):
                    dest_node.receive_vehicle(v, t)
                    self._active_vehicles.remove(v)
                    self._completed_vehicles.append(v)
                elif isinstance(dest_node, Junction):
                    dest_node.receive_vehicle(v, road)
                    # Check if this junction IS the vehicle's final destination
                    if road.to_node == v.dest_id:
                        dest_node._queues[road.id].remove(v)
                        v.state = "arrived"
                        v.arrive_time = t
                        self._active_vehicles.remove(v)
                        self._completed_vehicles.append(v)

        # 4. Junctions dispatch vehicles
        for node in self._nodes.values():
            if isinstance(node, Junction):
                node.step(self.dt, t)
                # Move newly dispatched vehicles from active list tracking
                # (vehicles on roads are still in _active_vehicles)

        # 5. Record frame
        if tick % record_every == 0:
            self._record_frame(t)
            self._record_stats(t)

    # ------------------------------------------------------------------
    def _route_and_spawn(self, v: Vehicle, source: TrafficSource, t: float):
        """Assign route to vehicle and place it on the first road."""
        path = self._router.get_path(source.id, v.dest_id)
        if path is None or len(path) < 2:
            return  # unreachable destination, discard

        v.route = path
        v.route_idx = 0

        # Next node is path[1]
        next_node_id = path[1]
        road = source.outgoing_to(next_node_id)
        if road is None:
            # Try to find any road from source toward next_node
            for r in self._roads.values():
                if r.from_node == source.id and r.to_node == next_node_id:
                    road = r
                    break

        if road is None or road.is_full():
            return  # Can't spawn right now

        if road.accept_vehicle(v):
            v.advance_route()  # mark first step taken
            self._active_vehicles.append(v)

    def _drain_completed(self):
        """Mark any still-active vehicles as arrived at end of sim."""
        for v in list(self._active_vehicles):
            if v.state != "arrived":
                v.state = "arrived"
                v.arrive_time = self.current_time
            self._completed_vehicles.append(v)
        self._active_vehicles.clear()

    # ------------------------------------------------------------------
    # Frame recording
    # ------------------------------------------------------------------

    def _record_frame(self, t: float):
        """Capture positions of all active vehicles for animation."""
        snapshot = []
        for v in self._active_vehicles:
            if v.state == "on_road" and v.current_road is not None:
                road = v.current_road
                fn = self._nodes.get(road.from_node)
                tn = self._nodes.get(road.to_node)
                if fn and tn:
                    fx, fy = _node_pos(fn)
                    tx, ty = _node_pos(tn)
                    p = v.road_progress
                    vx = fx + (tx - fx) * p
                    vy = fy + (ty - fy) * p
                    v.x, v.y = vx, vy
                    snapshot.append({
                        "id": v.id,
                        "x": vx, "y": vy,
                        "color": v.color,
                        "state": "on_road",
                        "dest": v.dest_id,
                    })
            elif v.state == "queued_at_junction" and v.current_junction is not None:
                jx, jy = v.current_junction.x, v.current_junction.y
                # Add slight jitter so stacked vehicles are visible
                jitter_x = random.uniform(-4, 4)
                jitter_y = random.uniform(-4, 4)
                snapshot.append({
                    "id": v.id,
                    "x": jx + jitter_x,
                    "y": jy + jitter_y,
                    "color": v.color,
                    "state": "queued",
                    "dest": v.dest_id,
                })
        self.frames.append(snapshot)

    def _record_stats(self, t: float):
        active = len(self._active_vehicles)
        completed = len(self._completed_vehicles)
        total_queued = sum(
            n.queue_length()
            for n in self._nodes.values()
            if hasattr(n, "queue_length")
        )
        self.tick_stats.append({
            "time": t,
            "active": active,
            "completed": completed,
            "queued": total_queued,
        })

    # ------------------------------------------------------------------
    # Statistics
    # ------------------------------------------------------------------

    def summary(self) -> dict:
        completed = self._completed_vehicles
        travel_times = [v.travel_time() for v in completed if v.travel_time() is not None]
        sources = [n for n in self._nodes.values() if isinstance(n, TrafficSource)]
        sinks = [n for n in self._nodes.values() if isinstance(n, Sink)]

        total_spawned = sum(s.total_spawned for s in sources)
        total_arrived = sum(s.total_received for s in sinks)

        return {
            "total_spawned": total_spawned,
            "total_arrived": total_arrived,
            "total_completed_any": len(completed),
            "avg_travel_time": sum(travel_times) / len(travel_times) if travel_times else 0,
            "min_travel_time": min(travel_times) if travel_times else 0,
            "max_travel_time": max(travel_times) if travel_times else 0,
            "road_stats": {
                r.id: {
                    "passed": r.total_vehicles_passed,
                    "avg_occupancy": r.avg_occupancy(),
                    "capacity": r.capacity,
                }
                for r in self._roads.values()
            },
            "junction_stats": {
                j.id: {
                    "dispatched": j.total_dispatched,
                    "avg_wait_ticks": j.avg_wait_per_vehicle(),
                    "ways": j.ways(),
                }
                for j in self._nodes.values()
                if isinstance(j, Junction)
            },
            "sink_stats": {
                s.id: {
                    "received": s.total_received,
                    "avg_travel_time": s.avg_travel_time(),
                }
                for s in sinks
            },
        }


def _node_pos(node) -> Tuple[float, float]:
    return getattr(node, "x", 0.0), getattr(node, "y", 0.0)
