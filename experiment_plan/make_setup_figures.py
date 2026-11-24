"""Illustrations of the whole setup (problem, hardware, rank placement, ghost layers, experiments).

Run:  python make_setup_figures.py   -> figures/setup_*.png   (used by setup_illustrated.tex)

Hardware numbers are for DTU HPC queue `hpc` nodes with 2x Intel Xeon Gold 6226R
(Intel spec sheet). Verify on the cluster with lscpu / ibstat / bqueues -l hpc.
"""
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle

import make_figures as mf
from make_figures import (AXIS, AQUA, BLUE, BLUE_LIGHT, GRID, INK, INK2, MUTED, ORANGE,
                          ORANGE_LIGHT, PALE)

OUT = mf.OUT
AQUA_LIGHT = "#cdeee1"

# Hardware facts (Xeon Gold 6226R, 2 sockets per node) -----------------------
CORES_PER_SOCKET, SOCKETS, NODES = 16, 2, 3
GHZ = 2.9
MEM_BW_SOCKET = 6 * 2933e6 * 8 / 1e9            # GB/s  (6 channels DDR4-2933)
MEM_BW_NODE = SOCKETS * MEM_BW_SOCKET            # ≈ 282 GB/s
PEAK_NODE = CORES_PER_SOCKET * SOCKETS * GHZ * 32  # GFLOP/s: 2 AVX-512 FMA units x 8 doubles x 2
FLOP_PER_LUP = 8


def box(ax, x, y, w, h, fc="white", ec=AXIS, lw=1.0, r=0.12, **kw):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}",
                                fc=fc, ec=ec, lw=lw, **kw))


def arrow(ax, p, q, color=INK2, style="-|>", lw=1.2, ls="-", **kw):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle=style, mutation_scale=12, color=color,
                                 lw=lw, ls=ls, shrinkA=0, shrinkB=0, **kw))


# ---------------------------------------------------------------------------
# 1. The problem on the computer
# ---------------------------------------------------------------------------
def fig_problem():
    fig = plt.figure(figsize=(12, 4.4))
    gs = fig.add_gridspec(1, 3, width_ratios=[1, 1, 1.2], wspace=0.22)

    # (a) one slice of the grid
    ax = fig.add_subplot(gs[0])
    n = 6
    x = np.linspace(-1, 1, n + 2)
    X, Y = np.meshgrid(x, x, indexing="ij")
    bd = (np.abs(X) == 1) | (np.abs(Y) == 1)
    ax.scatter(X[~bd], Y[~bd], s=46, color=BLUE, zorder=3)
    ax.scatter(X[bd], Y[bd], s=46, facecolor="white", edgecolor=MUTED, lw=1.2, zorder=3)
    c = (x[3], x[4])
    h = x[1] - x[0]
    for dx, dy in [(h, 0), (-h, 0), (0, h), (0, -h)]:
        ax.plot([c[0], c[0] + dx], [c[1], c[1] + dy], color=ORANGE, lw=2, zorder=2)
    ax.scatter(*c, s=90, color=ORANGE, zorder=4)
    ax.annotate("", xy=(x[1], -1.17), xytext=(x[2], -1.17),
                arrowprops=dict(arrowstyle="<->", color=INK2, lw=1))
    ax.text((x[1] + x[2]) / 2, -1.3, "h = 2/(N+1)", ha="center", va="top", fontsize=10, color=INK2)
    ax.set_aspect("equal")
    ax.set_xlim(-1.25, 1.25)
    ax.set_ylim(-1.5, 1.25)
    ax.set_xticks([-1, 0, 1])
    ax.set_yticks([-1, 0, 1])
    ax.grid(False)
    ax.set_xlabel("x")
    ax.set_ylabel("y")
    ax.set_title("(a) one slice of the grid (N = 6 shown)", fontsize=12, loc="left")
    ax.scatter([], [], s=46, color=BLUE, label="inner point: updated every sweep")
    ax.scatter([], [], s=46, facecolor="white", edgecolor=MUTED, label="boundary: u = 0, fixed")
    ax.legend(frameon=False, fontsize=9, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=1)

    # (b) the 7-point stencil in 3D
    ax3 = fig.add_subplot(gs[1], projection="3d")
    nbrs = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]
    for p in nbrs:
        ax3.plot([0, p[0]], [0, p[1]], [0, p[2]], color=ORANGE, lw=2)
        ax3.scatter(*p, s=70, color=BLUE, depthshade=False)
    ax3.scatter(0, 0, 0, s=150, color=ORANGE, depthshade=False)
    for p, lab in [((1.25, 0, 0), "i+1"), ((-1.3, 0, 0), "i−1"), ((0, 1.3, 0), "j+1"),
                   ((0, -1.35, 0), "j−1"), ((0, 0, 1.25), "k+1"), ((0, 0, -1.4), "k−1")]:
        ax3.text(*p, lab, fontsize=9.5, color=INK2, ha="center")
    ax3.set_box_aspect((1, 1, 1))
    ax3.set_axis_off()
    ax3.view_init(elev=20, azim=-60)
    ax3.set_title("(b) 7-point stencil: 1 update ≈ 8 FLOP", fontsize=12, loc="left")
    ax3.text2D(0.02, -0.04, "u_new = (sum of 6 neighbours + h²·f) / 6\n"
               "5 + 1 additions, 2 multiplications", transform=ax3.transAxes,
               fontsize=9.5, color=INK2)

    # (c) the three arrays in memory
    ax = fig.add_subplot(gs[2])
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 8)
    ax.set_axis_off()
    ax.set_title("(c) what lives in memory (N = 960)", fontsize=12, loc="left")
    gb = (960 + 2) ** 3 * 8 / 1e9
    for y, name, fc, ec, note in [(5.8, "U  (old values)", BLUE_LIGHT, BLUE, "read"),
                                  (3.9, "F  (source term)", AQUA_LIGHT, AQUA, "read"),
                                  (2.0, "Unew  (new values)", ORANGE_LIGHT, ORANGE, "write")]:
        box(ax, 0.2, y, 5.6, 1.4, fc=fc, ec=ec)
        ax.text(0.45, y + 0.95, name, fontsize=10.5, va="center")
        ax.text(0.45, y + 0.4, f"(N+2)³ × 8 B ≈ {gb:.1f} GB", fontsize=9.5, color=INK2, va="center")
        ax.text(6.1, y + 0.7, note, fontsize=10, color=INK2, va="center")
    arrow(ax, (7.2, 6.5), (7.2, 2.7), color=INK2)
    ax.text(7.45, 4.6, "one\nsweep", fontsize=10, color=INK2, va="center")
    ax.text(0.2, 1.3, "after each sweep: swap U ↔ Unew (no copy)\n"
            "C order: index k (z) is contiguous in memory\n"
            "NumPy temporaries: ≈ 190–260 B moved per update", fontsize=9.5, color=INK2, va="top")

    fig.savefig(OUT / "setup_problem.png", bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------------------
# 2. The hardware: cluster -> node -> socket -> core
# ---------------------------------------------------------------------------
def fig_hardware():
    fig, ax = plt.subplots(figsize=(12, 7.8))
    ax.set_xlim(0, 24)
    ax.set_ylim(0, 15.4)
    ax.set_axis_off()

    # Cluster strip
    ax.text(0.2, 15.2, "Cluster (LSF queue hpc): up to 3 identical nodes per job = 96 cores",
            fontsize=12.5, va="top")
    sw = (10.5, 11.25, 3.0, 0.8)
    box(ax, *sw, fc=PALE)
    ax.text(sw[0] + 1.5, sw[1] + 0.4, "network switch", ha="center", va="center", fontsize=10)
    node_xs = [2.5, 10.5, 18.5]
    for i, x0 in enumerate(node_xs):
        box(ax, x0, 12.75, 3.0, 1.0, fc=BLUE_LIGHT if i == 0 else "white", ec=BLUE if i == 0 else AXIS)
        ax.text(x0 + 1.5, 13.25, f"node {i + 1}, 32 cores" + ("\n(zoomed below)" if i == 0 else ""),
                ha="center", va="center", fontsize=9.5)
        ax.plot([x0 + 1.5, sw[0] + 1.5], [12.75, sw[1] + 0.8], color=MUTED, lw=1.2)
    ax.text(14.2, 11.65, "network: other nodes are only\nreachable through here (slowest link)",
            fontsize=9.2, color=INK2, va="center")
    # zoom lines from node 1 to the big node box
    ax.plot([2.5, 0.2], [12.75, 10.75], color=BLUE, lw=0.8, ls=(0, (3, 3)))

    # Node box
    box(ax, 0.2, 0.15, 23.6, 10.6, fc="white", ec=BLUE, lw=1.4, r=0.25)
    ax.text(0.5, 10.45, "One node: Lenovo SD530, 2 × Intel Xeon Gold 6226R, 384 or 768 GB RAM",
            fontsize=11.5, va="top")
    # NIC
    box(ax, 19.6, 9.85, 3.9, 0.7, fc=PALE)
    ax.text(21.55, 10.2, "network card", ha="center", va="center", fontsize=9.5)
    ax.plot([21.55, 21.55], [10.55, 10.75], color=MUTED, lw=1.2)

    for s, x0 in enumerate([0.8, 13.0]):
        box(ax, x0, 3.95, 10.2, 5.7, fc=PALE, ec=AXIS)
        ax.text(x0 + 0.3, 9.4, f"socket {s}: 16 cores, {GHZ} GHz (one NUMA domain)",
                fontsize=10.5, va="top")
        tw, th, gap = 1.1, 1.45, 0.1
        for c in range(16):
            cx = x0 + 0.35 + (c % 8) * (tw + gap)
            cy = 7.25 if c < 8 else 5.65
            box(ax, cx, cy, tw, th, fc=BLUE_LIGHT, ec=BLUE, lw=0.8, r=0.06)
            ax.text(cx + tw / 2, cy + th - 0.32, f"core {c + 16 * s}", ha="center", fontsize=7.6,
                    color=INK)
            ax.text(cx + tw / 2, cy + 0.5, "L1 32 KB\nL2 1 MB", ha="center", va="center",
                    fontsize=6.9, color=INK2)
        box(ax, x0 + 0.35, 4.25, 9.5, 1.15, fc=AQUA_LIGHT, ec=AQUA, r=0.06)
        ax.text(x0 + 5.1, 4.82, "L3 cache 22 MB, shared by the 16 cores of this socket",
                ha="center", va="center", fontsize=9.5)
        # memory channels
        for d in range(6):
            dx = x0 + 0.5 + d * 1.6
            ax.plot([dx + 0.6, dx + 0.6], [2.45, 3.95], color=ORANGE, lw=1.6)
            box(ax, dx, 0.6, 1.2, 1.85, fc=ORANGE, ec=ORANGE, r=0.05)
            ax.text(dx + 0.6, 1.52, "DDR4\n2933", ha="center", va="center", fontsize=8, color="white")
        ax.text(x0 + 5.1, 3.2, f"6 memory channels: 6 × 2933 MT/s × 8 B ≈ {MEM_BW_SOCKET:.0f} GB/s",
                ha="center", va="center", fontsize=9.5, color=INK, backgroundcolor="white")

    # UPI link between sockets
    arrow(ax, (11.0, 6.9), (13.0, 6.9), style="<|-|>", color=INK, lw=1.4)
    ax.text(12.0, 6.55, "UPI link\n2 × 10.4 GT/s\n≈ 42 GB/s\neach way", ha="center", va="top",
            fontsize=8.2, color=INK2)
    ax.text(12.0, 2.3, f"node total:\n≈ {MEM_BW_NODE:.0f} GB/s\nmemory\nbandwidth",
            ha="center", va="center", fontsize=9.2, color=INK)

    fig.savefig(OUT / "setup_hardware.png", bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------------------
# 3. Roofline: why memory is the limit
# ---------------------------------------------------------------------------
def fig_roofline():
    fig, ax = plt.subplots(figsize=(9, 4.8))
    ai = np.logspace(-2.3, 2, 300)
    roof = np.minimum(PEAK_NODE, MEM_BW_NODE * ai)
    ax.plot(ai, roof, color=INK, lw=2)
    ridge = PEAK_NODE / MEM_BW_NODE
    ax.text(0.012, MEM_BW_NODE * 0.012 * 1.6, f"memory roof: {MEM_BW_NODE:.0f} GB/s × FLOP/B",
            rotation=33, fontsize=9.5, color=INK2)
    ax.text(30, PEAK_NODE * 1.15, f"compute roof ≈ {PEAK_NODE / 1000:.1f} TFLOP/s\n(32 cores × 2.9 GHz × 32 FLOP/cycle)",
            ha="center", fontsize=9.5, color=INK2)
    ax.axvline(ridge, color=AXIS, lw=0.8, ls=(0, (2, 2)))
    ax.text(ridge * 1.1, 2.0, f"ridge ≈ {ridge:.0f} FLOP/B:\ncodes left of this are\nmemory-bound",
            fontsize=9, color=MUTED)

    lo, hi = FLOP_PER_LUP / 260, FLOP_PER_LUP / 190
    ax.axvspan(lo, hi, color=ORANGE_LIGHT, lw=0)
    y_np = MEM_BW_NODE * np.sqrt(lo * hi)
    ax.plot([np.sqrt(lo * hi)], [y_np], "o", color=ORANGE, ms=8, mec="white", mew=1.4)
    ax.annotate(f"our NumPy stencil: 8 FLOP / 190–260 B\n≈ {MEM_BW_NODE * lo:.0f}–{MEM_BW_NODE * hi:.0f} GFLOP/s"
                f" ≈ {round(MEM_BW_NODE * lo / 8 * 10) * 100:.0f}–{round(MEM_BW_NODE * hi / 8 * 10) * 100:.0f} Mlup/s per node (upper bound)",
                xy=(np.sqrt(lo * hi), y_np), xytext=(0.07, 1.5), fontsize=9.5, color=INK,
                arrowprops=dict(arrowstyle="-", color=MUTED, lw=0.8))
    ai_min = FLOP_PER_LUP / 32
    ax.plot([ai_min], [MEM_BW_NODE * ai_min], "o", color=BLUE, ms=8, mec="white", mew=1.4)
    ax.annotate(f"perfect stencil (32 B/update)\n≈ {round(MEM_BW_NODE * ai_min / 8 * 10) * 100:.0f} Mlup/s per node",
                xy=(ai_min, MEM_BW_NODE * ai_min), xytext=(0.6, 25), fontsize=9.5, color=INK,
                arrowprops=dict(arrowstyle="-", color=MUTED, lw=0.8))
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(0.005, 100)
    ax.set_ylim(1, 10000)
    ax.set_xlabel("arithmetic intensity (FLOP per byte moved to/from memory)")
    ax.set_ylabel("GFLOP/s per node")
    ax.set_title("Roofline for one node: the stencil sits far left → memory-bound",
                 fontsize=12.5, loc="left")
    fig.savefig(OUT / "setup_roofline.png", bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------------------
# helpers: draw a small node with 2 sockets x 16 cores
# ---------------------------------------------------------------------------
NODE_W, NODE_H = 7.6, 2.7


def draw_mini_node(ax, x0, y0, label, tile_fc, tile_text=None, tile_tc=None, ec=AXIS):
    """tile_fc(socket, core) -> colour; tile_text(socket, core) -> str or None."""
    box(ax, x0, y0, NODE_W, NODE_H, fc="white", ec=ec, r=0.12)
    ax.text(x0 + 0.12, y0 + NODE_H - 0.12, label, fontsize=8.6, va="top", color=INK2)
    tw, th, g = 0.405, 0.78, 0.04
    for s in range(2):
        sx = x0 + 0.15 + s * 3.7
        box(ax, sx, y0 + 0.12, 3.6, 1.84, fc=PALE, ec=AXIS, lw=0.6, r=0.06)
        for c in range(16):
            cx = sx + 0.07 + (c % 8) * (tw + g)
            cy = y0 + 0.2 + (1 - c // 8) * (th + 0.12)
            ax.add_patch(Rectangle((cx, cy), tw, th, fc=tile_fc(s, c), ec="white", lw=0.6))
            if tile_text is not None:
                t = tile_text(s, c)
                if t is not None:
                    ax.text(cx + tw / 2, cy + th / 2, t, ha="center", va="center", fontsize=6.4,
                            color=tile_tc(s, c) if tile_tc else INK)


# ---------------------------------------------------------------------------
# 4. Where do the ranks go? (P = 96, cubes 6x4x4)
# ---------------------------------------------------------------------------
def placements():
    def by_core(r):                    # block: fill node 1 first, socket 0 first
        loc = r % 32
        return r // 32, loc // 16, loc % 16

    def by_socket(r):                  # fill node first, alternate sockets inside it
        loc = r % 32
        return r // 32, loc % 2, loc // 2

    def by_node(r):                    # round-robin over the 3 nodes
        loc = r // 3
        return r % 3, loc // 16, loc % 16

    return [("--map-by core   (block: ranks 0–31 on node 1, socket 0 first)", by_core),
            ("--map-by socket   (alternate sockets inside each node)", by_socket),
            ("--map-by node   (round-robin: rank r on node r mod 3)", by_node)]


def cart_neighbours(rank, dims):
    px, py, pz = dims
    i, j, k = rank // (py * pz), (rank // pz) % py, rank % pz
    out = []
    for d, (p, c) in enumerate(zip(dims, (i, j, k))):
        for step in (-1, 1):
            if 0 <= c + step < p:
                ijk = [i, j, k]
                ijk[d] += step
                out.append((ijk[0] * py + ijk[1]) * pz + ijk[2])
    return out


def fig_placement():
    dims = (6, 4, 4)
    focus = 21                                   # coords (1,1,1): an inner rank with 6 neighbours
    nbrs = cart_neighbours(focus, dims)
    fig, ax = plt.subplots(figsize=(12, 9.2))
    ax.set_xlim(0, 31.5)
    ax.set_ylim(0, 12.6)
    ax.set_axis_off()
    ax.text(0, 12.55, f"P = 96 cubes (6×4×4).  Blue = rank {focus}, orange = its 6 neighbours "
            f"({', '.join(map(str, sorted(nbrs)))}).  Number in each core = rank.",
            fontsize=10.5, va="top")
    for row, (title, place) in enumerate(placements()):
        y0 = 8.1 - row * 4.0
        ax.text(0, y0 + NODE_H + 0.45, title, fontsize=10.8, va="center", family="monospace")
        where = {r: place(r) for r in range(96)}
        inv = {v: r for r, v in where.items()}
        same_sock = sum(where[n][:2] == where[focus][:2] for n in nbrs)
        other_sock = sum(where[n][0] == where[focus][0] and where[n][1] != where[focus][1] for n in nbrs)
        other_node = sum(where[n][0] != where[focus][0] for n in nbrs)
        for node in range(3):
            def fc(s, c, node=node):
                r = inv[(node, s, c)]
                return BLUE if r == focus else ORANGE if r in nbrs else "#e4e2dc"

            def tc(s, c, node=node):
                r = inv[(node, s, c)]
                return "white" if r == focus or r in nbrs else INK2

            draw_mini_node(ax, node * 7.9, y0, f"node {node + 1}", fc,
                           lambda s, c, node=node: str(inv[(node, s, c)]), tc)
        ax.text(23.9, y0 + 1.95, "neighbours of rank 21:", fontsize=9.6, va="center")
        for k, (n, lab, col) in enumerate([(same_sock, "same socket (shared memory)", AQUA),
                                           (other_sock, "other socket (UPI link)", ORANGE),
                                           (other_node, "other node (network)", INK)]):
            ax.text(23.9, y0 + 1.35 - k * 0.55, f"{n}", fontsize=11, va="center", color=col,
                    weight="bold")
            ax.text(24.5, y0 + 1.35 - k * 0.55, lab, fontsize=9.2, va="center", color=INK2)
    fig.savefig(OUT / "setup_placement.png", bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------------------
# 5. Ghost layers and what a message is
# ---------------------------------------------------------------------------
def fig_halo():
    fig = plt.figure(figsize=(12, 5.2))
    gs = fig.add_gridspec(1, 2, width_ratios=[1, 1.25], wspace=0.12)

    # (a) local array with ghost ring (2D cut)
    ax = fig.add_subplot(gs[0])
    ax.set_xlim(-3.2, 11.4)
    ax.set_ylim(-4.2, 10.6)
    ax.set_aspect("equal")
    ax.set_axis_off()
    ax.set_title("(a) one rank's local array (2D cut, 6×6 owned points)", fontsize=12, loc="left")
    n = 6
    for i in range(n + 2):
        for j in range(n + 2):
            ghost = i in (0, n + 1) or j in (0, n + 1)
            corner = i in (0, n + 1) and j in (0, n + 1)
            if corner:
                continue
            fc = ORANGE_LIGHT if ghost else BLUE_LIGHT
            ec = ORANGE if ghost else BLUE
            ax.add_patch(Rectangle((i + 0.5, j + 0.5), 0.92, 0.92, fc=fc, ec=ec, lw=0.7))
    # neighbour hints
    for (x, y, w, h, lab, ha, va) in [(-3.1, 1.5, 2.4, 6, "left\nneighbour", "center", "center"),
                                      (8.8, 1.5, 2.4, 6, "right\nneighbour", "center", "center"),
                                      (1.5, -2.5, 6, 1.9, "lower neighbour", "center", "center"),
                                      (1.5, 8.6, 6, 1.9, "upper neighbour", "center", "center")]:
        box(ax, x, y, w, h, fc="white", ec=AXIS, r=0.1, ls=(0, (3, 2)))
        top = w < 3                                   # side boxes: label at the top
        ax.text(x + w / 2, y + h - 0.3 if top else y + h / 2, lab, ha=ha,
                va="top" if top else va, fontsize=9, color=MUTED)
    arrow(ax, (-0.8, 4.4), (0.9, 4.4), color=ORANGE)
    arrow(ax, (1.9, 3.5), (-0.8, 3.5), color=BLUE)
    ax.text(4.5, 5.0, "owned points\n(updated by this rank)", ha="center", va="center", fontsize=9.5,
            bbox=dict(boxstyle="round,pad=0.25", fc="white", ec=BLUE, lw=0.6))
    ax.text(-1.9, 4.75, "receive", fontsize=8.4, color=ORANGE, ha="center")
    ax.text(-1.9, 3.0, "send", fontsize=8.4, color=BLUE, ha="center")
    ax.text(4.5, -0.25, "", fontsize=1)
    ax.text(-3.1, -2.8, "orange ring = ghost layer: copies of the neighbours' edge values.\n"
            "Each sweep: 1) swap edges with neighbours, 2) update the owned points.",
            fontsize=9.3, color=INK2, va="top")

    # (b) memory layout of a 4x4x4 block in C order
    ax = fig.add_subplot(gs[1])
    ax.set_xlim(0, 17.5)
    ax.set_ylim(-0.2, 11)
    ax.set_axis_off()
    ax.set_title("(b) which faces can be sent without copying? (C order, 4×4×4 block)",
                 fontsize=12, loc="left")
    cases = [("x-face  (i = 0)", lambda i, j, k: i == 0, "1 contiguous block → send directly", AQUA),
             ("y-face  (j = 0)", lambda i, j, k: j == 0, "4 short pieces → copy into a buffer", ORANGE),
             ("z-face  (k = 0)", lambda i, j, k: k == 0, "16 scattered values → copy into a buffer", ORANGE)]
    for row, (lab, sel, note, col) in enumerate(cases):
        y = 8.6 - row * 3.4
        ax.text(0, y + 1.25, lab, fontsize=10.2, va="center")
        ax.text(17.3, y + 1.25, note, fontsize=9.2, va="center", ha="right", color=INK2)
        for idx in range(64):
            i, j, k = idx // 16, (idx // 4) % 4, idx % 4
            cx = idx % 32 * 0.53 + (0.25 if idx % 32 >= 16 else 0)
            cy = y - (idx // 32) * 0.65
            on = sel(i, j, k)
            ax.add_patch(Rectangle((cx, cy), 0.48, 0.55, fc=col if on else "#e4e2dc",
                                   ec="white", lw=0.5))
        if row == 0:
            ax.text(0, y - 1.0, "memory addresses →  (one row = 32 values; i = 0 | 1 on top, 2 | 3 below)",
                    fontsize=8.6, color=MUTED)
    ax.text(0, -0.15, "Slabs are cut along x, so they only send x-faces. Pencils also send y-faces,\n"
            "and cubes send y- and z-faces, which must be copied first (extra work in Python).",
            fontsize=9.3, color=INK2, va="bottom")

    fig.savefig(OUT / "setup_halo.png", bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------------------
# 6. The experiments drawn on the hardware (which cores are busy)
# ---------------------------------------------------------------------------
def busy_set(P, nodes, policy):
    """Set of (node, socket, core) used by P ranks spread evenly over `nodes` nodes."""
    used = set()
    per = [P // nodes + (1 if n < P % nodes else 0) for n in range(nodes)]
    for n, cnt in enumerate(per):
        for loc in range(cnt):
            if policy == "core":
                used.add((n, loc // 16, loc % 16))
            else:                                      # socket: alternate sockets
                used.add((n, loc % 2, loc // 2))
    return used


def fig_occupancy():
    rows = [("0a", "P = 8, socket 0 first (--map-by core)", 8, 1, "core"),
            ("0a", "P = 8, spread (--map-by socket)", 8, 1, "socket"),
            ("0a/0b/1/2", "P = 32, full node", 32, 1, "core"),
            ("0c", "P = 32 on 2 nodes (16 + 16)", 32, 2, "socket"),
            ("0c", "P = 32 on 3 nodes (11 + 11 + 10)", 32, 3, "socket"),
            ("2", "P = 64, 2 full nodes", 64, 2, "core"),
            ("1/2", "P = 96, 3 full nodes (maximum)", 96, 3, "core")]
    fig, ax = plt.subplots(figsize=(12, 11.2))
    ax.set_xlim(0, 31.5)
    ax.set_ylim(0, len(rows) * 3.25 + 0.4)
    ax.set_axis_off()
    for r, (exp, title, P, nodes, pol) in enumerate(rows):
        y0 = (len(rows) - 1 - r) * 3.25
        used = busy_set(P, nodes, pol)
        ax.text(0, y0 + 1.35, f"Exp {exp}", fontsize=11, weight="bold", va="center")
        ax.text(0, y0 + 0.8, title, fontsize=9.2, va="center", color=INK2, wrap=True)
        for n in range(3):
            active = n < nodes
            draw_mini_node(ax, 7.2 + n * 8.1, y0, f"node {n + 1}" + ("" if active else "  (not used)"),
                           lambda s, c, n=n: BLUE if (n, s, c) in used else ("#e4e2dc" if n < nodes else "white"),
                           ec=AXIS if active else GRID)
        sockets_used = len({(n, s) for n, s, _ in used})
        ax.text(0, y0 + 0.25, f"{P} ranks · {sockets_used} socket memory system"
                + ("s" if sockets_used > 1 else ""), fontsize=8.8, color=MUTED)
    ax.text(0, len(rows) * 3.25 + 0.3, "Blue = core running one MPI rank. More memory systems "
            "(sockets) in use → more bandwidth for a memory-bound code.", fontsize=10.5, va="top")
    fig.savefig(OUT / "setup_occupancy.png", bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    fig_problem()
    fig_hardware()
    fig_roofline()
    fig_placement()
    fig_halo()
    fig_occupancy()
    print("wrote", *sorted(p.name for p in OUT.glob("setup_*.png")))
