"""
main.py — Traffic Network Simulator
====================================
Define the network topology here.  Everything else lives in traffic_sim/.

Topology (test network):
  - 6 junctions (J1–J6), 2 sources (S_North, S_West), 2 sinks (SINK_East, SINK_South)
  - 14 directional roads forming a grid-like planar graph

Usage:
    python3 main.py
"""

import os, json, time

from traffic_sim import (
    Road, Junction, TrafficSource, Sink, SimulationEngine
)
from traffic_sim.visualizer import render, render_stats

# ─────────────────────────────────────────────────────────────────────────────
# 1.  NETWORK TOPOLOGY
# ─────────────────────────────────────────────────────────────────────────────
#
#   S_North(100,280)
#       │
#      J1(100,220) ──── J2(200,220) ──── J3(300,220)
#       │                  │                  │
#      J4(100,120) ──── J5(200,120) ──── J6(300,120) ──── SINK_East(400,120)
#       │
#  SINK_South(100,30)
#
#  S_West(0,120) ──── J4
#
# ─────────────────────────────────────────────────────────────────────────────

def build_network(engine: SimulationEngine):
    """Define all nodes and roads. Only this function changes per topology."""

    # ── Sinks ──────────────────────────────────────────────────────────────
    sink_east  = Sink("SINK_East",  x=400, y=120)
    sink_south = Sink("SINK_South", x=100, y=30)

    # ── Sources ────────────────────────────────────────────────────────────
    src_north = TrafficSource(
        "S_North", x=100, y=280,
        rate=0.25,
        destinations=["SINK_East", "SINK_South"],
        mode="poisson",
    )
    src_west = TrafficSource(
        "S_West", x=0, y=120,
        rate=0.20,
        destinations=["SINK_East", "SINK_South"],
        mode="poisson",
    )

    # ── Junctions ──────────────────────────────────────────────────────────
    j1 = Junction("J1", x=100, y=220, green_duration=6, throughput_per_tick=2)
    j2 = Junction("J2", x=200, y=220, green_duration=5, throughput_per_tick=2)
    j3 = Junction("J3", x=300, y=220, green_duration=5, throughput_per_tick=2)
    j4 = Junction("J4", x=100, y=120, green_duration=7, throughput_per_tick=3)
    j5 = Junction("J5", x=200, y=120, green_duration=6, throughput_per_tick=2)
    j6 = Junction("J6", x=300, y=120, green_duration=6, throughput_per_tick=2)

    for node in [sink_east, sink_south, src_north, src_west, j1, j2, j3, j4, j5, j6]:
        engine.add_node(node)

    # ── Roads ──────────────────────────────────────────────────────────────
    # Helper: speed_limit determines travel time; capacity = max simultaneous vehicles
    def road(rid, frm, to, length=100, speed=10, cap=15):
        engine.add_road(Road(rid, frm, to, length=length, speed_limit=speed, capacity=cap))

    # Sources → grid
    road("r01", "S_North", "J1", length=60,  speed=12)
    road("r02", "S_West",  "J4", length=60,  speed=12)

    # Top row  J1 ↔ J2 ↔ J3  (bidirectional via two directed roads)
    road("r03", "J1", "J2", length=100, speed=10)
    road("r04", "J2", "J1", length=100, speed=10)
    road("r05", "J2", "J3", length=100, speed=10)
    road("r06", "J3", "J2", length=100, speed=10)

    # Bottom row  J4 ↔ J5 ↔ J6  (bidirectional)
    road("r07", "J4", "J5", length=100, speed=10)
    road("r08", "J5", "J4", length=100, speed=10)
    road("r09", "J5", "J6", length=100, speed=10)
    road("r10", "J6", "J5", length=100, speed=10)

    # Verticals  J1↔J4, J2↔J5, J3↔J6
    road("r11", "J1", "J4", length=100, speed=10)
    road("r12", "J4", "J1", length=100, speed=10)
    road("r13", "J2", "J5", length=100, speed=10)
    road("r14", "J5", "J2", length=100, speed=10)
    road("r15", "J3", "J6", length=100, speed=10)
    road("r16", "J6", "J3", length=100, speed=10)

    # Exits → sinks
    road("r17", "J6", "SINK_East",  length=60,  speed=12)
    road("r18", "J4", "SINK_South", length=60,  speed=12)


# ─────────────────────────────────────────────────────────────────────────────
# 2.  SIMULATION PARAMETERS
# ─────────────────────────────────────────────────────────────────────────────

SIM_TICKS      = 400          # total simulation ticks
DT             = 1.0          # seconds per tick
ANIM_SKIP      = 2            # render every Nth frame (lower = smoother, larger file)
FPS            = 15           # animation frames per second
OUTPUT_DIR     = "output"
SEED           = 2024

# ─────────────────────────────────────────────────────────────────────────────
# 3.  RUN
# ─────────────────────────────────────────────────────────────────────────────

def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    print("=" * 60)
    print("  🚦 Traffic Network Simulator")
    print("=" * 60)

    engine = SimulationEngine(dt=DT, seed=SEED)
    build_network(engine)
    engine.build()

    print(f"\nNetwork ready:")
    print(f"  Nodes : {len(engine._nodes)}")
    print(f"  Roads : {len(engine._roads)}")
    print(f"\nRunning {SIM_TICKS} ticks …")

    t0 = time.time()
    engine.run(max_ticks=SIM_TICKS, record_every=1)
    elapsed = time.time() - t0

    print(f"  Done in {elapsed:.2f}s")

    # ── Summary stats ────────────────────────────────────────────────────────
    summary = engine.summary()
    print("\n── Summary ──────────────────────────────────────────")
    print(f"  Spawned         : {summary['total_spawned']}")
    print(f"  Arrived at sink : {summary['total_arrived']}")
    print(f"  Avg travel time : {summary['avg_travel_time']:.2f} ticks")
    print(f"  Min/Max travel  : {summary['min_travel_time']:.1f} / {summary['max_travel_time']:.1f} ticks")
    print()
    print("  Per junction:")
    for jid, js in summary["junction_stats"].items():
        print(f"    {jid} ({js['ways']}-way): dispatched={js['dispatched']:3d}  "
              f"avg_wait={js['avg_wait_ticks']:.2f} ticks")
    print()
    print("  Per road (avg occupancy):")
    for rid, rs in summary["road_stats"].items():
        bar = "█" * int(rs["avg_occupancy"] * 10)
        print(f"    {rid:5s}  passed={rs['passed']:3d}  occ={rs['avg_occupancy']:.2f}  {bar}")

    # ── Save JSON stats ──────────────────────────────────────────────────────
    stats_json = os.path.join(OUTPUT_DIR, "stats.json")
    with open(stats_json, "w") as f:
        json.dump(summary, f, indent=2)
    print(f"\n  Stats JSON  → {stats_json}")

    # ── Visualizations ───────────────────────────────────────────────────────
    print("\nRendering animation …")
    gif_path = os.path.join(OUTPUT_DIR, "simulation.gif")
    render(engine, output_path=gif_path, fps=FPS, skip_frames=ANIM_SKIP, figsize=(14, 10))

    print("Rendering stats dashboard …")
    stats_img = os.path.join(OUTPUT_DIR, "stats_dashboard.png")
    render_stats(engine, output_path=stats_img)

    print("\n✅ All outputs written to:", OUTPUT_DIR)
    print("=" * 60)


if __name__ == "__main__":
    main()
