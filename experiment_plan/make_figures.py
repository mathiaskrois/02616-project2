"""Figures for the 2b experiment plan.

Run:  python make_figures.py
  -> figures/exp0_memory.png, exp0_sweep.png, exp0_nodes.png,
     exp1_decomposition.png, exp2_scaling.png

Target hardware: DTU HPC queue `hpc`, nodes with 2x Xeon Gold 6226R (2 sockets x 16 cores
= 32 cores/node), max 100 processes per job -> at most 3 full nodes = 96 ranks.

Curves marked "sketch" are hypotheses (expected shape only, no data).
The halo numbers in exp1 are exact, computed for the busiest rank of each decomposition.
"""
from itertools import product
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyBboxPatch, Rectangle

OUT = Path(__file__).parent / "figures"
OUT.mkdir(exist_ok=True)

# Colours (colour-blind friendly) --------------------------------------------
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
INK, INK2, MUTED = "#0b0b0b", "#52514e", "#898781"
GRID, AXIS, PALE = "#e1e0d9", "#c3c2b7", "#f0efec"
BLUE_LIGHT, ORANGE_LIGHT = "#cde2fb", "#fbd9c9"
NODE_COLORS = [BLUE, ORANGE, AQUA]          # node 1, 2, 3

plt.rcParams.update({
    "font.family": ["Helvetica Neue", "Arial", "DejaVu Sans"],
    "font.size": 12,
    "text.color": INK,
    "axes.labelcolor": INK2,
    "axes.edgecolor": AXIS,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "axes.grid": True,
    "grid.color": GRID,
    "grid.linewidth": 0.6,
    "lines.linewidth": 2,
    "figure.facecolor": "white",
    "savefig.dpi": 200,
})
SKETCH = "sketches of the expected shape, not measured data"

CORES_PER_NODE = 32        # 2 x Xeon Gold 6226R (16 cores each)
MAX_RANKS = 96             # 3 full nodes (queue limit: 100 processes per job)


def sketch_tag(fig):
    fig.text(0.99, -0.01, "Curves are " + SKETCH + " (hypothesis).", ha="right", va="top",
             fontsize=10, color=MUTED, style="italic")


# ---------------------------------------------------------------------------
# Decomposition helpers
# ---------------------------------------------------------------------------
def compute_dims(P, ndims):
    """Most balanced factorisation of P into ndims factors, largest first (like MPI.Compute_dims)."""
    best = None
    for f in product(range(1, P + 1), repeat=ndims - 1):
        last, rem = divmod(P, int(np.prod(f)))
        if rem:
            continue
        dims = tuple(sorted((*f, last), reverse=True))
        if best is None or max(dims) - min(dims) < max(best) - min(best):
            best = dims
    return best


def busiest_rank(dims, N):
    """(messages, border points) for the rank with the most neighbours.

    Split along axis d into p pieces: an inner piece has 2 neighbours along d (1 if p == 2).
    """
    sub = [N / p for p in dims]
    msgs, points = 0, 0.0
    for d, p in enumerate(dims):
        if p == 1:
            continue
        n = 2 if p >= 3 else 1
        face = np.prod([sub[e] for e in range(3) if e != d])
        msgs += n
        points += n * face
    return msgs, points


# ---------------------------------------------------------------------------
# 3D helper: draw a cube split into px*py*pz subdomains, coloured per subdomain
# ---------------------------------------------------------------------------
def draw_split_cube(ax, dims, color_of, title):
    px, py, pz = dims
    filled = np.ones(dims, dtype=bool)
    colors = np.empty(dims, dtype=object)
    for i in range(px):
        for j in range(py):
            for k in range(pz):
                colors[i, j, k] = color_of(i, j, k)
    # voxel edges scaled so the whole thing is a unit cube
    x, y, z = np.indices((px + 1, py + 1, pz + 1)).astype(float)
    ax.voxels(x / px, y / py, z / pz, filled, facecolors=colors,
              edgecolor="white", linewidth=0.6 if px * py * pz > 40 else 0.8)
    ax.set_box_aspect((1, 1, 1))
    ax.set_axis_off()
    ax.view_init(elev=22, azim=-55)
    ax.set_title(title, fontsize=11.9, color=INK, pad=-4)


# ---------------------------------------------------------------------------
# Experiment 0a: ranks on one node
# ---------------------------------------------------------------------------
def fig_exp0():
    fig, (axL, axR) = plt.subplots(1, 2, figsize=(10, 3.8),
                                   gridspec_kw={"width_ratios": [1, 1.25]})

    # Left: node sketch -- 2 sockets x 16 cores, each socket with its own memory pipe
    axL.set_xlim(0, 10)
    axL.set_ylim(0, 7)
    axL.set_axis_off()
    axL.set_title("What we do: add ranks on one node", fontsize=13.1, loc="left")
    axL.add_patch(FancyBboxPatch((0.2, 0.2), 9.6, 6.4, boxstyle="round,pad=0.05,rounding_size=0.3",
                                 fc="white", ec=AXIS, lw=1))
    axL.text(0.45, 6.25, "node: 2 × Xeon Gold 6226R", fontsize=10.6, color=MUTED)
    busy = 5  # cores in use per socket in the drawing
    for s, x0 in enumerate([0.7, 5.3]):
        axL.add_patch(Rectangle((x0, 3.4), 4.0, 2.5, fc=PALE, ec=AXIS, lw=0.8))
        axL.text(x0 + 2.0, 5.6, f"socket {s} (16 cores)", ha="center", fontsize=10.6, color=INK2)
        for c in range(16):
            cx = x0 + 0.25 + (c % 8) * 0.45
            cy = 4.45 - (c // 8) * 0.55 + 0.5
            axL.add_patch(Rectangle((cx, cy - 0.5), 0.36, 0.42,
                                    fc=BLUE if c < busy else "white", ec=AXIS, lw=0.6))
        # memory pipe + memory box
        axL.add_patch(Rectangle((x0 + 1.6, 1.75), 0.8, 1.65, fc=ORANGE_LIGHT, ec=ORANGE, lw=1))
        axL.add_patch(Rectangle((x0 + 0.4, 0.6), 3.2, 1.15, fc=ORANGE, ec=ORANGE, lw=1))
        axL.text(x0 + 2.0, 1.15, "6 × DDR4-2933", ha="center", va="center", fontsize=10.6, color="white")
    axL.text(5.0, 2.55, "≈ 141 GB/s\nper socket", ha="center", va="center", fontsize=10, color=INK2)
    axL.text(5.9, 6.22, "■", color=BLUE, fontsize=11.2)
    axL.text(6.25, 6.25, "= core running a rank", fontsize=10, color=INK2)

    # Right: expected performance vs ranks (sketch)
    P = np.linspace(1, 32, 200)
    per_core = 1.0                       # one rank's speed (arbitrary units)
    socket_cap = 5.0                     # one socket's memory limit in "ranks worth"

    def socket_perf(r):                  # smooth saturation of one socket
        return socket_cap * (1 - np.exp(-per_core * r / socket_cap))

    spread = 2 * socket_perf(P / 2)                                  # ranks split over both sockets
    compact = np.where(P <= 16, socket_perf(np.minimum(P, 16)),      # fill socket 0 first
                       socket_perf(16) + socket_perf(np.maximum(P - 16, 0)))
    axR.plot(P, P * per_core, ls=(0, (4, 3)), color=MUTED, lw=1.5)
    axR.text(0.8, 11.85, "ideal: every rank\nadds the same speed", fontsize=10, color=MUTED, va="top")
    axR.axhline(2 * socket_cap, color=INK2, lw=1.2, ls=(0, (1, 2)))
    axR.text(31.5, 2 * socket_cap + 0.25, "memory limit of node (STREAM; spec 282 GB/s)",
             ha="right", fontsize=10, color=INK2)
    axR.plot(P, spread, color=BLUE)
    axR.plot(P, compact, color=ORANGE)
    axR.text(12.5, 9.35, "spread over both sockets", color=INK, fontsize=10.6, va="center")
    axR.text(17.5, 4.0, "socket 0 filled first,\nthen socket 1", color=INK, fontsize=10.6)
    axR.plot([], [], color=BLUE, label="spread (--map-by socket)")
    axR.plot([], [], color=ORANGE, label="compact (--map-by core)")
    axR.legend(frameon=False, fontsize=10, loc="lower right", bbox_to_anchor=(1, 0.07))
    axR.axvline(16, color=AXIS, lw=0.8)
    axR.text(15.7, 0.4, "socket 0 full", fontsize=9.4, color=MUTED, ha="right")
    axR.set_xlim(0, 32)
    axR.set_ylim(0, 12)
    axR.set_yticklabels([])
    axR.set_xticks([1, 4, 8, 12, 16, 20, 24, 28, 32])
    axR.set_xlabel("number of ranks on the node")
    axR.set_ylabel("performance (Mlup/s)")
    axR.set_title("What we expect: speed stops growing (memory full)", fontsize=13.1, loc="left")

    fig.tight_layout()
    sketch_tag(fig)
    fig.savefig(OUT / "exp0_memory.png", bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Experiment 0b: grid-size sweep (cache -> memory)   +   0c: 32 ranks on 1/2/3 nodes
# ---------------------------------------------------------------------------
def fig_exp0_sweep_nodes():
    fig, (axS, axN) = plt.subplots(1, 2, figsize=(10, 3.8),
                                   gridspec_kw={"width_ratios": [1.35, 1]})

    # Left: Mlup/s vs N, 1 rank and full node (sketch, log-log)
    N = np.logspace(np.log2(16), np.log2(1024), 200, base=2)
    n_cache = 100                                     # ≈ where 3 fields stop fitting in L3

    def curve(cache_level, mem_level, overhead_n):
        step = mem_level + (cache_level - mem_level) / (1 + (N / n_cache) ** 6)
        return step * (1 - np.exp(-(N / overhead_n) ** 2))   # small N: Python/NumPy overhead

    one = curve(1.0, 0.55, 20)
    node = curve(30.0, 8.0, 40)
    axS.axvspan(70, 130, color=PALE, lw=0)
    axS.text(97, 0.32, "arrays leave\nL3 cache\n(22 MB/socket)", ha="center", va="top",
             fontsize=9.4, color=INK2)
    axS.plot(N, node, color=BLUE)
    axS.plot(N, one, color=ORANGE)
    axS.text(1100, node[-1], "full node\n(32 ranks)", va="center", fontsize=10.6)
    axS.text(1100, one[-1], "1 rank", va="center", fontsize=10.6)
    axS.text(17, 60, "small N: Python/NumPy\ncall overhead dominates", fontsize=9.4, color=MUTED, va="top")
    axS.set_xscale("log", base=2)
    axS.set_yscale("log")
    ticks = [16, 32, 64, 128, 256, 512, 1024]
    axS.set_xticks(ticks)
    axS.set_xticklabels([str(t) for t in ticks])
    axS.set_yticklabels([])
    axS.minorticks_off()
    axS.set_xlim(14, 2400)
    axS.set_ylim(0.1, 80)
    axS.set_xlabel("grid size N")
    axS.set_ylabel("performance (Mlup/s, log)")
    axS.set_title("0b: speed drops when the grid leaves cache", fontsize=13.1, loc="left")

    # Right: 32 ranks on 1, 2, 3 nodes (sketch, same saturation model as exp0)
    cap = 6.0
    nodes = np.array([1, 2, 3])
    ranks_per_node = 32 / nodes
    speed = nodes * cap * (1 - np.exp(-ranks_per_node / cap))
    speed = speed / speed[0]
    axN.bar(nodes, speed, width=0.55, color=BLUE)
    for n, s, r in zip(nodes, speed, ["32", "16+16", "11+11+10"]):
        axN.text(n, s + 0.06, f"{s:.1f}×", ha="center", fontsize=10.6)
        axN.text(n, 0.06, r, ha="center", fontsize=8.6, color="white")
    axN.axhline(1, ls=(0, (4, 3)), color=MUTED, lw=1.5, label="if compute-bound: no gain")
    axN.legend(frameon=False, fontsize=9.4, loc="upper left")
    axN.set_xticks(nodes)
    axN.set_xticklabels(["1 node", "2 nodes", "3 nodes"])
    axN.set_ylim(0, speed.max() * 1.25)
    axN.set_yticklabels([])
    axN.grid(axis="x", visible=False)
    axN.set_ylabel("performance vs 1 node")
    axN.set_title("0c: same 32 ranks, more nodes", fontsize=13.1, loc="left")

    fig.tight_layout()
    sketch_tag(fig)
    fig.savefig(OUT / "exp0_sweep_nodes.png", bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Experiment 1: slabs vs pencils vs cubes
# ---------------------------------------------------------------------------
def fig_exp1():
    fig = plt.figure(figsize=(10, 6.6))
    gs = fig.add_gridspec(2, 3, height_ratios=[1, 1.35], hspace=0.18)

    def highlight(target):
        return lambda i, j, k: BLUE if (i, j, k) == target else (PALE if (i + j + k) % 2 else "#dcdad3")

    cases = [((32, 1, 1), (16, 0, 0), "Slabs  32×1×1\n2 neighbours, no copying"),
             ((8, 4, 1), (3, 2, 0), "Pencils  8×4×1\n4 neighbours, 2 faces copied"),
             ((4, 4, 2), (2, 1, 1), "Cubes  4×4×2\n5 neighbours, 3 faces copied")]
    for col, (dims, tgt, title) in enumerate(cases):
        ax = fig.add_subplot(gs[0, col], projection="3d")
        draw_split_cube(ax, dims, highlight(tgt), title)
    fig.text(0.5, 0.965, "P = 32 on one node  ·  blue = busiest rank", ha="center",
             fontsize=10.6, color=INK2)

    # Bottom: exact halo data sent by the busiest rank per sweep, N = 768
    ax = fig.add_subplot(gs[1, :])
    N, B = 768, 8
    P = np.array([8, 16, 32, 64, 96])
    for kind, c, name in [("slab", ORANGE, "slabs"), ("pencil", AQUA, "pencils"), ("cube", BLUE, "cubes")]:
        y, msgs = [], []
        for p in P:
            dims = {"slab": (p, 1, 1),
                    "pencil": (*compute_dims(p, 2), 1),
                    "cube": compute_dims(p, 3)}[kind]
            m, pts = busiest_rank(dims, N)
            y.append(pts * B / 1e6)
            msgs.append(m)
        ax.plot(P, y, color=c, marker="o", ms=5, mec="white", mew=1.2, label=name)
        ax.text(P[-1] * 1.08, y[-1], f"{name}, {msgs[-1]} msgs", va="center", fontsize=10.6, color=INK)
    ax.set_xscale("log", base=2)
    ax.set_yscale("log")
    ax.set_xticks(P)
    ax.set_xticklabels([str(p) for p in P])
    ax.minorticks_off()
    ax.set_xlim(6.5, 190)
    ax.set_ylim(0.8, 20)
    ax.set_yticks([1, 2, 5, 10, 20])
    ax.set_yticklabels(["1", "2", "5", "10", "20"])
    ax.axvline(32.5, color=AXIS, lw=0.8)
    ax.axvline(64.5, color=AXIS, lw=0.8)
    ax.text(33.5, 17, "+1 node", fontsize=9.4, color=MUTED)
    ax.text(66, 17, "+1 node", fontsize=9.4, color=MUTED)
    ax.set_xlabel("number of ranks P  (cubes/pencils: MPI.Compute_dims)")
    ax.set_ylabel("border data sent by the\nbusiest rank per sweep (MB)")
    ax.set_title("Exact numbers (N = 768): cubes send the least data, but the most messages",
                 fontsize=13.1, loc="left")
    ax.legend(frameon=False, fontsize=10, loc="lower left")
    ax.annotate("for comparison: the stencil itself moves\n≈ 0.9–1.2 GB per rank per sweep at P = 96\n"
                "→ border exchange is only ≈ 0.1–1 %",
                xy=(96, 1.38), xytext=(11, 1.1), fontsize=10, color=INK2,
                arrowprops=dict(arrowstyle="-", color=MUTED, lw=0.8))

    fig.savefig(OUT / "exp1_decomposition.png", bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Experiment 2: strong + weak scaling with cubes
# ---------------------------------------------------------------------------
def fig_exp2():
    fig = plt.figure(figsize=(10, 6.4))
    gs = fig.add_gridspec(2, 10, height_ratios=[1, 1.35], hspace=0.2, wspace=0.6)

    def by_node(dims):
        px, py, pz = dims
        def col(i, j, k):
            rank = (i * py + j) * pz + k           # row-major cart order, reorder=False
            return NODE_COLORS[rank // CORES_PER_NODE]
        return col

    for c, P in enumerate([1, 8, 32, 64, 96]):
        dims = compute_dims(P, 3)
        nodes = -(-P // CORES_PER_NODE)
        ax = fig.add_subplot(gs[0, 2 * c:2 * c + 2], projection="3d")
        draw_split_cube(ax, dims, by_node(dims),
                        f"P = {P}\n{'×'.join(map(str, dims))}, {nodes} node{'s' if nodes > 1 else ''}")
    fig.text(0.5, 0.95, "same total grid (N = 960), cut into more and more pieces  ·  "
             "blue = node 1, orange = node 2, green = node 3", ha="center", fontsize=10.6, color=INK2)

    # Strong scaling sketch
    axS = fig.add_subplot(gs[1, :5])
    P = np.arange(1, MAX_RANKS + 1)
    cap = 6.0                                           # one node ≈ 6 single-rank speeds (assumption)
    nodes = np.ceil(P / CORES_PER_NODE)
    per_node = P / nodes
    speed = nodes * cap * (1 - np.exp(-per_node / cap))
    speed = speed / speed[0]
    axS.plot(P, P, ls=(0, (4, 3)), color=MUTED, lw=1.5)
    axS.text(23.5, 21, "← ideal", fontsize=10, color=MUTED, va="center")
    axS.plot(P, speed, color=BLUE)
    pts = np.array([1, 2, 4, 8, 16, 32, 64, 96])
    axS.plot(pts, speed[pts - 1], "o", color=BLUE, ms=6, mec="white", mew=1.2)
    for b in [32, 64]:
        axS.axvline(b + 0.5, color=AXIS, lw=0.8)
        axS.text(b + 1.5, 23.5, "+1 node", fontsize=9.4, color=MUTED)
    axS.annotate("8 → 32: same node,\nmemory full → little gain",
                 xy=(32, speed[31]), xytext=(36, 2.0), fontsize=10, color=INK2,
                 arrowprops=dict(arrowstyle="-", color=MUTED, lw=0.8))
    axS.set_xlim(0, 100)
    axS.set_ylim(0, 25)
    axS.set_yticks([0, 5, 10, 15, 20, 25])
    axS.set_xticks([1, 8, 16, 32, 64, 96])
    axS.set_xlabel("number of ranks P")
    axS.set_ylabel("speedup vs 1 rank")
    axS.set_title("Strong scaling: speedup follows nodes", fontsize=13.1, loc="left")

    # Weak scaling sketch: time per sweep with ≈240^3 per rank
    axW = fig.add_subplot(gs[1, 5:])
    Pw = np.array([1, 8, 27, 64, 96])
    t = []
    for p in Pw:
        n_nodes = -(-p // CORES_PER_NODE)
        r = p / n_nodes                                  # ranks per node
        node_speed = cap * (1 - np.exp(-r / cap))        # in single-rank units
        t.append(r / node_speed * (1.05 if n_nodes > 1 else 1.0))  # small extra for network halos
    t = np.array(t) / t[0]
    axW.axhline(1, ls=(0, (4, 3)), color=MUTED, lw=1.5)
    axW.text(70, 1.12, "ideal (flat)", fontsize=10, color=MUTED)
    axW.plot(Pw, t, color=ORANGE, marker="o", ms=6, mec="white", mew=1.2)
    axW.annotate("inside one node: ranks share\nthe memory pipe → slower", xy=(27, t[2]),
                 xytext=(32, t[2] * 0.5), fontsize=10, color=INK2,
                 arrowprops=dict(arrowstyle="-", color=MUTED, lw=0.8))
    axW.annotate("more nodes: ≈ flat\n(+ a little network cost)", xy=(96, t[4]),
                 xytext=(48, t[4] * 1.1), fontsize=10, color=INK2)
    axW.set_xticks(list(Pw))
    axW.set_xlim(-2, 102)
    axW.set_ylim(0, t.max() * 1.35)
    axW.set_yticklabels([])
    axW.set_xlabel("number of ranks P  (≈ 240³ points per rank)")
    axW.set_ylabel("time per sweep")
    axW.set_title("Weak scaling: grid grows with P", fontsize=13.1, loc="left")
    sketch_tag(fig)

    fig.savefig(OUT / "exp2_scaling.png", bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    fig_exp0()
    fig_exp0_sweep_nodes()
    fig_exp1()
    fig_exp2()
    print("wrote", *sorted(p.name for p in OUT.glob("*.png")))
