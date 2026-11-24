"""Report-sized figures (text width ≈ 14 cm) for the 'Experimental setup' section.

Run:  python make_report_figures.py
  -> ../02616___Large_scale_Modelling___Project_2/Billeder/report_*.png

Same palette, numbers and helpers as make_figures.py / make_setup_figures.py,
but smaller canvases and larger fonts so the text stays readable at text width.
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Rectangle

import make_figures as mf
import make_setup_figures as sf
from make_figures import (AXIS, BLUE, BLUE_LIGHT, INK, INK2, MUTED, ORANGE, ORANGE_LIGHT, PALE)
from make_setup_figures import AQUA_LIGHT, AQUA, box, arrow

OUT = Path(__file__).parent.parent / "02616___Large_scale_Modelling___Project_2" / "Billeder"
OUT.mkdir(exist_ok=True)
plt.rcParams.update({"font.size": 9.5, "savefig.dpi": 250})
W = 7.2                                         # figure width in inches


# ---------------------------------------------------------------------------
# Hardware: one node, simplified
# ---------------------------------------------------------------------------
def fig_hardware():
    fig, ax = plt.subplots(figsize=(W, 4.3))
    ax.set_xlim(0, 24)
    ax.set_ylim(0, 14.4)
    ax.set_axis_off()

    # cluster strip
    for i, x0 in enumerate([1.0, 9.5, 18.0]):
        box(ax, x0, 12.6, 5.0, 1.4, fc=BLUE_LIGHT if i == 0 else "white", ec=BLUE if i == 0 else AXIS)
        ax.text(x0 + 2.5, 13.3, f"node {i + 1}" + (" (below)" if i == 0 else ""), ha="center",
                va="center", fontsize=9)
    ax.plot([6.0, 9.5], [13.3, 13.3], color=MUTED, lw=1.2)
    ax.plot([14.5, 18.0], [13.3, 13.3], color=MUTED, lw=1.2)
    ax.text(7.75, 12.25, "network", ha="center", fontsize=8.5, color=INK2)
    ax.text(16.25, 12.25, "network", ha="center", fontsize=8.5, color=INK2)

    # node box
    box(ax, 0.2, 0.1, 23.6, 11.6, fc="white", ec=BLUE, lw=1.3, r=0.25)
    ax.text(0.6, 11.25, "one node: 2 × Intel Xeon Gold 6226R, 384 or 768 GB RAM", fontsize=9.5, va="top")
    for s, x0 in enumerate([0.8, 13.0]):
        box(ax, x0, 4.3, 10.2, 6.1, fc=PALE, ec=AXIS)
        ax.text(x0 + 0.3, 10.05, f"socket {s}: 16 cores", fontsize=9.5, va="top")
        tw, th, g = 1.1, 1.3, 0.1
        for c in range(16):
            cx = x0 + 0.35 + (c % 8) * (tw + g)
            cy = 7.25 if c < 8 else 5.85
            ax.add_patch(Rectangle((cx, cy), tw, th, fc=BLUE_LIGHT, ec=BLUE, lw=0.7))
        box(ax, x0 + 0.35, 4.55, 9.5, 1.05, fc=AQUA_LIGHT, ec=AQUA, r=0.06)
        ax.text(x0 + 5.1, 5.07, "L3 cache 22 MB (shared)", ha="center", va="center", fontsize=9)
        for d in range(6):
            dx = x0 + 0.5 + d * 1.6
            ax.plot([dx + 0.6, dx + 0.6], [2.2, 4.3], color=ORANGE, lw=1.4)
            ax.add_patch(Rectangle((dx, 0.55), 1.2, 1.65, fc=ORANGE, ec=ORANGE))
        ax.text(x0 + 5.1, 3.25, "6 × DDR4-2933 ≈ 141 GB/s", ha="center", va="center", fontsize=9,
                backgroundcolor="white")
    arrow(ax, (11.0, 7.9), (13.0, 7.9), style="<|-|>", color=INK, lw=1.3)
    ax.text(12.0, 7.5, "UPI\n≈ 42 GB/s", ha="center", va="top", fontsize=8.5, color=INK2)
    ax.text(12.0, 2.0, "node:\n≈ 282\nGB/s", ha="center", va="center", fontsize=9, color=INK)
    ax.text(0.8, -0.55, "Each core: 2.9 GHz, own L1 (32 KB) and L2 (1 MB) cache.  "
            "Orange = memory channels.", fontsize=8.5, color=INK2, va="top")
    fig.savefig(OUT / "report_hardware.png", bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Roofline
# ---------------------------------------------------------------------------
def fig_roofline():
    bw, peak = sf.MEM_BW_NODE, sf.PEAK_NODE
    fig, ax = plt.subplots(figsize=(W, 3.3))
    ai = np.logspace(-2.3, 2, 300)
    ax.plot(ai, np.minimum(peak, bw * ai), color=INK, lw=2)
    ridge = peak / bw
    ax.axvline(ridge, color=AXIS, lw=0.8, ls=(0, (2, 2)))
    ax.text(ridge * 1.12, 1.6, f"ridge ≈ {ridge:.0f} FLOP/B", fontsize=8.5, color=MUTED)
    ax.text(25, peak * 1.3, f"compute ≈ {peak / 1000:.1f} TFLOP/s", ha="center", fontsize=8.5, color=INK2)
    ax.text(0.011, bw * 0.011 * 1.7, f"memory: {bw:.0f} GB/s", rotation=27, fontsize=8.5, color=INK2)
    lo, hi = 8 / 260, 8 / 190
    ax.axvspan(lo, hi, color=ORANGE_LIGHT, lw=0)
    mid = np.sqrt(lo * hi)
    ax.plot([mid], [bw * mid], "o", color=ORANGE, ms=7, mec="white", mew=1.2)
    ax.annotate("our NumPy stencil\n≈ 1100–1500 Mlup/s per node (max)", xy=(mid, bw * mid),
                xytext=(0.09, 1.6), fontsize=8.8, arrowprops=dict(arrowstyle="-", color=MUTED, lw=0.8))
    ax.plot([0.25], [bw * 0.25], "o", color=BLUE, ms=7, mec="white", mew=1.2)
    ax.annotate("ideal stencil (32 B/update)\n≈ 8800 Mlup/s per node", xy=(0.25, bw * 0.25),
                xytext=(0.7, 20), fontsize=8.8, arrowprops=dict(arrowstyle="-", color=MUTED, lw=0.8))
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(0.005, 100)
    ax.set_ylim(1, 10000)
    ax.set_xlabel("arithmetic intensity (FLOP per byte from memory)")
    ax.set_ylabel("GFLOP/s per node")
    fig.savefig(OUT / "report_roofline.png", bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Decompositions: shapes (P = 32) + exact border data
# ---------------------------------------------------------------------------
def fig_decomposition():
    fig = plt.figure(figsize=(W, 5.0))
    gs = fig.add_gridspec(2, 3, height_ratios=[1, 1.15], hspace=0.28)

    def highlight(target):
        return lambda i, j, k: BLUE if (i, j, k) == target else (PALE if (i + j + k) % 2 else "#dcdad3")

    cases = [((32, 1, 1), (16, 0, 0), "slabs 32×1×1"),
             ((8, 4, 1), (3, 2, 0), "pencils 8×4×1"),
             ((4, 4, 2), (2, 1, 1), "cubes 4×4×2")]
    for col, (dims, tgt, title) in enumerate(cases):
        ax = fig.add_subplot(gs[0, col], projection="3d")
        mf.draw_split_cube(ax, dims, highlight(tgt), title)
        ax.title.set_fontsize(9.5)

    ax = fig.add_subplot(gs[1, :])
    N, B = 768, 8
    P = np.array([8, 16, 32, 64, 96])
    for kind, c, name in [("slab", ORANGE, "slabs"), ("pencil", AQUA, "pencils"), ("cube", BLUE, "cubes")]:
        y, msgs = [], []
        for p in P:
            dims = {"slab": (p, 1, 1), "pencil": (*mf.compute_dims(p, 2), 1),
                    "cube": mf.compute_dims(p, 3)}[kind]
            m, pts = mf.busiest_rank(dims, N)
            y.append(pts * B / 1e6)
            msgs.append(m)
        ax.plot(P, y, color=c, marker="o", ms=4.5, mec="white", mew=1)
        ax.text(P[-1] * 1.07, y[-1], f"{name} ({msgs[-1]} msgs)", va="center", fontsize=8.8)
    ax.set_xscale("log", base=2)
    ax.set_yscale("log")
    ax.set_xticks(P)
    ax.set_xticklabels([str(p) for p in P])
    ax.minorticks_off()
    ax.set_xlim(7, 200)
    ax.set_ylim(0.9, 15)
    ax.set_yticks([1, 2, 5, 10])
    ax.set_yticklabels(["1", "2", "5", "10"])
    ax.set_xlabel("number of ranks P")
    ax.set_ylabel("border data per sweep\nbusiest rank (MB)")
    ax.set_title("N = 768: border data sent by the busiest rank", fontsize=9.5, loc="left")
    fig.savefig(OUT / "report_decomposition.png", bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Rank placement for the network test (P = 96 cubes): block vs round-robin
# ---------------------------------------------------------------------------
def fig_placement():
    dims, focus = (6, 4, 4), 21
    nbrs = sf.cart_neighbours(focus, dims)
    all_rows = sf.placements()
    rows = [all_rows[0], all_rows[2]]          # block and round-robin
    labels = ["block (--map-by core)", "round-robin (--map-by node)"]
    fig, ax = plt.subplots(figsize=(W, 3.6))
    ax.set_xlim(0, 31.5)
    ax.set_ylim(0, 8.3)
    ax.set_axis_off()
    for row, ((_, place), lab) in enumerate(zip(rows, labels)):
        y0 = 4.35 - row * 4.15
        ax.text(0, y0 + sf.NODE_H + 0.45, lab, fontsize=9.5, va="center")
        where = {r: place(r) for r in range(96)}
        inv = {v: r for r, v in where.items()}
        for node in range(3):
            def fc(s, c, node=node):
                r = inv[(node, s, c)]
                return BLUE if r == focus else ORANGE if r in nbrs else "#e4e2dc"
            sf.draw_mini_node(ax, node * 7.9, y0, f"node {node + 1}", fc)
        same = sum(where[n][:2] == where[focus][:2] for n in nbrs)
        upi = sum(where[n][0] == where[focus][0] and where[n][1] != where[focus][1] for n in nbrs)
        net = sum(where[n][0] != where[focus][0] for n in nbrs)
        for k, (n, t) in enumerate([(same, "same socket"), (upi, "other socket"), (net, "other node")]):
            ax.text(24.0, y0 + 1.95 - k * 0.75, f"{n}  {t}", fontsize=9, va="center",
                    color=INK if k == 2 else INK2, weight="bold" if k == 2 else "normal")
    fig.savefig(OUT / "report_placement.png", bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Expected shapes (sketches) for experiments 1a, 1c and 3
# ---------------------------------------------------------------------------
def fig_expectations():
    fig, axs = plt.subplots(1, 3, figsize=(W, 2.5), gridspec_kw={"width_ratios": [1.15, 0.8, 1.15],
                                                                  "wspace": 0.35})
    cap = 5.0

    def sock(r):
        return cap * (1 - np.exp(-r / cap))

    # (a) ranks on one node
    ax = axs[0]
    P = np.linspace(1, 32, 200)
    spread = 2 * sock(P / 2)
    compact = np.where(P <= 16, sock(np.minimum(P, 16)), sock(16) + sock(np.maximum(P - 16, 0)))
    ax.plot(P, P, ls=(0, (4, 3)), color=MUTED, lw=1.2)
    ax.plot(P, spread, color=BLUE, label="spread")
    ax.plot(P, compact, color=ORANGE, label="compact")
    ax.axhline(2 * cap, color=INK2, lw=1, ls=(0, (1, 2)))
    ax.text(31, 2 * cap + 0.35, "memory limit", ha="right", fontsize=8, color=INK2)
    ax.set_xlim(0, 32)
    ax.set_ylim(0, 12)
    ax.set_xticks([1, 8, 16, 24, 32])
    ax.set_yticklabels([])
    ax.set_xlabel("ranks on one node")
    ax.set_ylabel("Mlup/s")
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    ax.set_title("(a) Exp. 1a", fontsize=9.5, loc="left")

    # (b) 32 ranks on 1/2/3 nodes
    ax = axs[1]
    nodes = np.array([1, 2, 3])
    speed = nodes * 6 * (1 - np.exp(-(32 / nodes) / 6))
    speed = speed / speed[0]
    ax.bar(nodes, speed, width=0.55, color=BLUE)
    ax.axhline(1, ls=(0, (4, 3)), color=MUTED, lw=1.2, label="if compute-bound")
    ax.legend(frameon=False, fontsize=7.5, loc="upper left")
    ax.set_ylabel("speed vs 1 node")
    ax.set_xticks(nodes)
    ax.set_xticklabels(["1", "2", "3"])
    ax.set_xlabel("nodes (32 ranks)")
    ax.set_yticklabels([])
    ax.set_ylim(0, 3.4)
    ax.grid(axis="x", visible=False)
    ax.set_title("(b) Exp. 1c", fontsize=9.5, loc="left")

    # (c) strong scaling
    ax = axs[2]
    P = np.arange(1, 97)
    n = np.ceil(P / 32)
    sp = n * 6 * (1 - np.exp(-(P / n) / 6))
    sp = sp / sp[0]
    ax.plot(P, P, ls=(0, (4, 3)), color=MUTED, lw=1.2)
    ax.plot(P, sp, color=BLUE)
    pts = np.array([1, 2, 4, 8, 16, 32, 64, 96])
    ax.plot(pts, sp[pts - 1], "o", color=BLUE, ms=3.5, mec="white", mew=0.8)
    for b in (32, 64):
        ax.axvline(b + 0.5, color=AXIS, lw=0.8)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 25)
    ax.set_xticks([1, 32, 64, 96])
    ax.set_xlabel("ranks P (N = 960)")
    ax.set_ylabel("speedup")
    ax.set_title("(c) Exp. 3, strong", fontsize=9.5, loc="left")
    fig.savefig(OUT / "report_expectations.png", bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    fig_hardware()
    fig_roofline()
    fig_decomposition()
    fig_placement()
    fig_expectations()
    print("wrote", *sorted(p.name for p in OUT.glob("report_*.png")))
