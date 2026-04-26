"""Visualizer: renders simulation frames into a GIF or MP4 animation
   and produces a statistics dashboard figure."""
from __future__ import annotations
import math
import os
from typing import List, Dict, Any, Optional, TYPE_CHECKING

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.patheffects as pe
from matplotlib.animation import FuncAnimation, PillowWriter, FFMpegWriter
import numpy as np

if TYPE_CHECKING:
    from .engine import SimulationEngine


# ── Colour palette ──────────────────────────────────────────────────────────
BG       = "#0D1117"
ROAD_CLR = "#21262D"
ROAD_FG  = "#30363D"
JUNC_CLR = "#238636"
SRC_CLR  = "#1F6FEB"
SINK_CLR = "#DA3633"
TEXT_CLR = "#E6EDF3"
GRID_CLR = "#161B22"


def _node_pos(node):
    return getattr(node, "x", 0.0), getattr(node, "y", 0.0)


def render(
    engine: "SimulationEngine",
    output_path: str = "simulation.gif",
    fps: int = 12,
    skip_frames: int = 1,
    figsize: tuple = (14, 10),
) -> str:
    """Render the simulation as an animated GIF/MP4.

    Parameters
    ----------
    engine      : finished SimulationEngine
    output_path : file to write (.gif or .mp4)
    fps         : frames per second
    skip_frames : render every Nth frame (speed-up)
    figsize     : matplotlib figure size
    """
    nodes = engine._nodes
    roads = engine._roads
    frames = engine.frames[::skip_frames]

    # ── Figure setup ────────────────────────────────────────────────────────
    fig, ax = plt.subplots(figsize=figsize, facecolor=BG)
    ax.set_facecolor(BG)
    ax.set_aspect("equal")

    xs = [_node_pos(n)[0] for n in nodes.values()]
    ys = [_node_pos(n)[1] for n in nodes.values()]
    pad = 40
    ax.set_xlim(min(xs) - pad, max(xs) + pad)
    ax.set_ylim(min(ys) - pad, max(ys) + pad)
    ax.axis("off")

    # ── Draw static roads ───────────────────────────────────────────────────
    for road in roads.values():
        fn = nodes.get(road.from_node)
        tn = nodes.get(road.to_node)
        if fn is None or tn is None:
            continue
        fx, fy = _node_pos(fn)
        tx, ty = _node_pos(tn)

        # Offset so bidirectional roads don't overlap
        dx, dy = tx - fx, ty - fy
        length = math.hypot(dx, dy) or 1
        nx, ny = -dy / length * 4, dx / length * 4  # normal offset

        ax.annotate(
            "",
            xy=(tx + nx, ty + ny),
            xytext=(fx + nx, fy + ny),
            arrowprops=dict(
                arrowstyle="-|>",
                color=ROAD_FG,
                lw=2.5,
                mutation_scale=12,
                connectionstyle="arc3,rad=0.0",
            ),
            zorder=1,
        )
        # Road label (id)
        mx, my = (fx + tx) / 2 + nx, (fy + ty) / 2 + ny
        ax.text(
            mx, my, road.id,
            color="#58A6FF", fontsize=6, ha="center", va="center",
            alpha=0.7, zorder=2,
        )

    # ── Draw static nodes ───────────────────────────────────────────────────
    from .junction import Junction
    from .source import TrafficSource
    from .sink import Sink

    for node in nodes.values():
        x, y = _node_pos(node)
        if isinstance(node, Junction):
            color, marker, size, label = JUNC_CLR, "s", 220, node.id
        elif isinstance(node, TrafficSource):
            color, marker, size, label = SRC_CLR, "^", 260, f"SRC\n{node.id}"
        else:
            color, marker, size, label = SINK_CLR, "v", 260, f"SNK\n{node.id}"

        ax.scatter(x, y, c=color, s=size, marker=marker, zorder=5,
                   edgecolors="white", linewidths=1.0)
        ax.text(x, y - 12, label, color=TEXT_CLR, fontsize=7,
                ha="center", va="top", zorder=6,
                path_effects=[pe.withStroke(linewidth=2, foreground=BG)])

    # ── Vehicle scatter (updated each frame) ────────────────────────────────
    scat = ax.scatter([], [], s=40, zorder=10, edgecolors="white", linewidths=0.5)

    # ── HUD text ────────────────────────────────────────────────────────────
    time_txt = ax.text(
        0.01, 0.98, "", transform=ax.transAxes,
        color=TEXT_CLR, fontsize=10, va="top",
        fontfamily="monospace",
    )
    count_txt = ax.text(
        0.01, 0.93, "", transform=ax.transAxes,
        color=TEXT_CLR, fontsize=9, va="top",
        fontfamily="monospace",
    )

    # ── Title ───────────────────────────────────────────────────────────────
    ax.set_title(
        "Traffic Network Simulator",
        color=TEXT_CLR, fontsize=14, pad=10,
        fontweight="bold",
    )

    # ── Legend for destinations ─────────────────────────────────────────────
    from .vehicle import _dest_color_map
    # Build after first frame so colors are populated
    legend_patches: list = []

    def _build_legend():
        for dest_id, color in _dest_color_map.items():
            legend_patches.append(
                mpatches.Patch(color=color, label=f"→ {dest_id}")
            )
        if legend_patches:
            ax.legend(
                handles=legend_patches,
                loc="lower right",
                fontsize=7,
                framealpha=0.3,
                facecolor=BG,
                edgecolor=ROAD_FG,
                labelcolor=TEXT_CLR,
            )

    legend_built = [False]

    # ── Animation update ────────────────────────────────────────────────────
    tick_stats = engine.tick_stats[::skip_frames]

    def update(frame_idx):
        if frame_idx >= len(frames):
            return scat, time_txt, count_txt

        snapshot = frames[frame_idx]
        stats = tick_stats[frame_idx] if frame_idx < len(tick_stats) else {}

        if snapshot:
            xs_v = [v["x"] for v in snapshot]
            ys_v = [v["y"] for v in snapshot]
            colors_v = [v["color"] for v in snapshot]
            scat.set_offsets(np.c_[xs_v, ys_v])
            scat.set_color(colors_v)
        else:
            scat.set_offsets(np.empty((0, 2)))

        t = stats.get("time", frame_idx)
        active = stats.get("active", 0)
        completed = stats.get("completed", 0)
        queued = stats.get("queued", 0)

        time_txt.set_text(f"t = {t:.1f} ticks")
        count_txt.set_text(
            f"active={active}  completed={completed}  queued={queued}"
        )

        if not legend_built[0]:
            _build_legend()
            legend_built[0] = True

        return scat, time_txt, count_txt

    n_frames = len(frames)
    anim = FuncAnimation(
        fig, update,
        frames=n_frames,
        interval=1000 // fps,
        blit=False,
    )

    # ── Save ────────────────────────────────────────────────────────────────
    ext = os.path.splitext(output_path)[1].lower()
    if ext == ".mp4":
        writer = FFMpegWriter(fps=fps, bitrate=1800)
    else:
        writer = PillowWriter(fps=fps)

    anim.save(output_path, writer=writer, dpi=120)
    plt.close(fig)
    print(f"[Visualizer] Animation saved → {output_path}")
    return output_path


# ── Statistics dashboard ─────────────────────────────────────────────────────

def render_stats(engine: "SimulationEngine", output_path: str = "stats.png") -> str:
    """Produce a multi-panel statistics figure."""
    summary = engine.summary()
    tick_stats = engine.tick_stats

    times = [s["time"] for s in tick_stats]
    active = [s["active"] for s in tick_stats]
    completed = [s["completed"] for s in tick_stats]
    queued = [s["queued"] for s in tick_stats]

    fig = plt.figure(figsize=(16, 10), facecolor=BG)
    fig.suptitle("Traffic Simulation — Statistics Dashboard",
                 color=TEXT_CLR, fontsize=15, fontweight="bold", y=0.98)

    gs = fig.add_gridspec(2, 3, hspace=0.45, wspace=0.35,
                          left=0.07, right=0.97, top=0.92, bottom=0.08)

    def _ax(row, col, colspan=1):
        if colspan > 1:
            a = fig.add_subplot(gs[row, col:col + colspan])
        else:
            a = fig.add_subplot(gs[row, col])
        a.set_facecolor(GRID_CLR)
        for spine in a.spines.values():
            spine.set_edgecolor(ROAD_FG)
        a.tick_params(colors=TEXT_CLR, labelsize=8)
        a.xaxis.label.set_color(TEXT_CLR)
        a.yaxis.label.set_color(TEXT_CLR)
        a.title.set_color(TEXT_CLR)
        return a

    # Panel 1: Active / Completed over time
    ax1 = _ax(0, 0, colspan=2)
    ax1.plot(times, active, color="#58A6FF", lw=1.5, label="Active")
    ax1.plot(times, completed, color="#3FB950", lw=1.5, label="Completed")
    ax1.fill_between(times, active, alpha=0.15, color="#58A6FF")
    ax1.set_title("Vehicles Over Time")
    ax1.set_xlabel("Time (ticks)")
    ax1.legend(fontsize=8, labelcolor=TEXT_CLR, framealpha=0.2, facecolor=BG)

    # Panel 2: Queue length over time
    ax2 = _ax(0, 2)
    ax2.plot(times, queued, color="#F78166", lw=1.5)
    ax2.fill_between(times, queued, alpha=0.2, color="#F78166")
    ax2.set_title("Total Queued Vehicles")
    ax2.set_xlabel("Time (ticks)")

    # Panel 3: Road occupancy bar chart
    ax3 = _ax(1, 0)
    road_ids = list(summary["road_stats"].keys())
    occ = [summary["road_stats"][r]["avg_occupancy"] for r in road_ids]
    bars = ax3.barh(road_ids, occ, color="#E3B341", edgecolor=BG, linewidth=0.5)
    ax3.set_title("Avg Road Occupancy")
    ax3.set_xlabel("Vehicles")
    ax3.set_xlim(0, max(occ) * 1.3 if occ else 1)
    for bar, v in zip(bars, occ):
        ax3.text(v + 0.05, bar.get_y() + bar.get_height() / 2,
                 f"{v:.2f}", va="center", color=TEXT_CLR, fontsize=7)

    # Panel 4: Junction wait times
    ax4 = _ax(1, 1)
    junc_ids = list(summary["junction_stats"].keys())
    waits = [summary["junction_stats"][j]["avg_wait_ticks"] for j in junc_ids]
    bars2 = ax4.bar(junc_ids, waits, color="#BC8CFF", edgecolor=BG, linewidth=0.5)
    ax4.set_title("Avg Wait per Junction (ticks)")
    ax4.set_xlabel("Junction")
    for bar, v in zip(bars2, waits):
        ax4.text(bar.get_x() + bar.get_width() / 2, v + 0.1,
                 f"{v:.1f}", ha="center", color=TEXT_CLR, fontsize=7)

    # Panel 5: Summary text
    ax5 = _ax(1, 2)
    ax5.axis("off")
    lines = [
        f"Total spawned:    {summary['total_spawned']}",
        f"Total arrived:    {summary['total_arrived']}",
        f"Avg travel time:  {summary['avg_travel_time']:.1f} ticks",
        f"Min travel time:  {summary['min_travel_time']:.1f} ticks",
        f"Max travel time:  {summary['max_travel_time']:.1f} ticks",
        "",
    ]
    for s in summary["sink_stats"].values():
        lines.append(f"Sink avg TT: {s['avg_travel_time']:.1f} ticks")
    text = "\n".join(lines)
    ax5.text(0.05, 0.95, text, transform=ax5.transAxes,
             color=TEXT_CLR, fontsize=9, va="top", fontfamily="monospace",
             bbox=dict(facecolor=ROAD_CLR, alpha=0.6, boxstyle="round,pad=0.5"))
    ax5.set_title("Summary")

    fig.savefig(output_path, dpi=120, bbox_inches="tight", facecolor=BG)
    plt.close(fig)
    print(f"[Visualizer] Stats dashboard saved → {output_path}")
    return output_path
