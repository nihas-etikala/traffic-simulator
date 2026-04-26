# Traffic Network Simulator

A modular, discrete-time traffic simulator supporting multi-junction road networks with Dijkstra-based routing, Poisson vehicle generation, traffic-light scheduling, and animated visualisation.

---

## Project Structure

```
traffic_sim/
  __init__.py       — package exports
  vehicle.py        — Vehicle class (source, dest, route, state, color)
  road.py           — Directional Road (capacity, speed, queues)
  junction.py       — Junction (2/3/4-way, round-robin traffic lights)
  source.py         — TrafficSource (Poisson or constant rate spawner)
  sink.py           — Sink (absorbs vehicles, records stats)
  router.py         — Router (Dijkstra shortest-path pre-computation)
  engine.py         — SimulationEngine (discrete time-step loop)
  visualizer.py     — Animated GIF + stats dashboard renderer
main.py             — Network topology definition + entry point
output/
  simulation.gif    — Animated visualisation
  stats_dashboard.png
  stats.json
```

---

## Usage

```bash
pip install matplotlib numpy pillow
python3 main.py
```

Outputs are written to `output/`.

---

## Changing the Network Topology

Only `main.py` needs to change. Inside `build_network(engine)`:

1. Create `Sink`, `TrafficSource`, `Junction` objects with (x, y) positions.
2. Call `engine.add_node(node)` for each.
3. Call `engine.add_road(Road(id, from_node_id, to_node_id, length, speed_limit, capacity))`.
4. Routing is automatic — Dijkstra runs on `engine.build()`.

---

## Design Decisions

| Concern | Decision |
|---|---|
| Queuing | Vehicles queue at the **junction** (output of road), not on the road itself |
| Scheduling | Round-robin traffic-light per junction; green phase rotates every `green_duration` ticks |
| Routing | Pre-computed Dijkstra (weight = length / speed); path stored per vehicle at spawn |
| Vehicle generation | Poisson process (default) or constant accumulator |
| Animation | Matplotlib FuncAnimation → PillowWriter → GIF |
| Colors | Each destination gets a unique color; vehicles carry it end-to-end |

---

## Statistics Collected

- Total spawned / arrived / in-transit
- Per-vehicle: travel time, wait time
- Per-road: vehicles passed, average occupancy
- Per-junction: vehicles dispatched, average wait per vehicle
- Per-sink: received count, average travel time
- Time-series: active / completed / queued per tick
