"""Figures for the Results section of the report, one per experiment.

    python hpc/report_figures.py [report_image_dir]

Reads results/summary.csv and results/stream.csv (hpc/collect_results.py) and writes
results_exp1.png, results_exp2.png, results_exp2_rr.png and results_exp3.png into the report's
Billeder/ folder. Only the runs of the report's experiment table are shown (no extra runs).
Same style as hpc/plot_results.py.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.argv = sys.argv[:1] + [os.path.join(os.path.dirname(HERE), "results")] + sys.argv[1:]
import plot_results as pr                        # noqa: E402  (style, loading, helpers)
from plot_results import plt, BLUE, ORANGE, INK2, MUTED, AXIS, SHAPE_COLORS, W  # noqa: E402

OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(
    os.path.dirname(HERE), "02616___Large_scale_Modelling___Project_2", "Billeder")
FULL = 32
PER_SOCKET = 16
TICKS = [1, 4, 8, 12, 16, 24, 32]
DOT = dict(marker="o", mec="white", mew=0.8)


def save(fig, name):
    fig.savefig(os.path.join(OUT, name), bbox_inches="tight")
    plt.close(fig)
    print("wrote", os.path.join(OUT, name))


def title(ax, text):
    ax.set_title(text, fontsize=9.5, loc="left")


# ---------------------------------------------------------------------------
def fig_exp1(rows, stream):
    fig, axs = plt.subplots(2, 2, figsize=(W, 5.6), gridspec_kw={"wspace": 0.32, "hspace": 0.5})
    (a, b), (c, d) = axs
    colors = {"spread": BLUE, "compact": ORANGE}
    data = {v: pr.pick(rows, "exp1a", v, N=960) for v in ("compact", "spread")}

    # (a) speed vs ranks on one node
    r1 = data["spread"][0]["mlups_median"]
    a.plot([1, 15], [r1, 15 * r1], ls=(0, (4, 3)), color=MUTED, lw=1.2)
    a.text(13.2, 15 * r1 * 0.97, "ideal", color=MUTED, fontsize=8, ha="right")
    for v, rs in data.items():
        a.errorbar([r["P"] for r in rs], [r["mlups_median"] for r in rs], yerr=pr.errbar(rs),
                   color=colors[v], capsize=0, label=v, **DOT)
    a.axvline(PER_SOCKET + 0.5, color=AXIS, lw=0.8)
    a.text(PER_SOCKET + 1, 960, "2nd socket →", color=INK2, fontsize=7.5)
    a.set_ylim(0, 1000)
    a.set_xlim(0, FULL + 1)
    a.set_xticks(TICKS)
    a.set_xlabel("ranks P on one node (N = 960)")
    a.set_ylabel("Mlup/s")
    a.legend(loc="lower right")
    title(a, "(a) Exp. 1a: speed")

    # (b) speedup of the solver next to the speedup of STREAM, same placement.
    # STREAM spread at 24 threads is left out: libgomp put those threads 8 + 16 on the sockets
    smap = {"spread": "spread", "compact": "close"}
    for v, rs in data.items():
        base = rs[0]["mlups_median"]
        b.plot([r["P"] for r in rs], [r["mlups_median"] / base for r in rs], color=colors[v],
               label=f"solver, {v}", **DOT)
        s = stream[smap[v]]
        t = [k for k in sorted(s) if not (v == "spread" and k == 24)]
        b.plot(t, [s[k] / s[1] for k in t], color=colors[v], ls=(0, (1, 1.5)), lw=1.6,
               label=f"STREAM, {v}")
    b.axvline(PER_SOCKET + 0.5, color=AXIS, lw=0.8)
    b.set_xlim(0, FULL + 1)
    b.set_ylim(0, 20)
    b.set_xticks(TICKS)
    b.set_xlabel("ranks / threads on one node")
    b.set_ylabel("speedup vs 1 core")
    b.legend(loc="upper left", ncol=2, fontsize=7.5, columnspacing=1)
    title(b, "(b) Exp. 1a: solver vs STREAM")

    # (c) speed vs grid size, log-log so P = 1 and P = 32 fit in one panel
    for p, col in ((FULL, BLUE), (1, ORANGE)):
        rs = pr.pick(rows, "exp1b", "spread", P=p)
        N = [r["N"] for r in rs]
        c.errorbar(N, [r["mlups_median"] for r in rs], yerr=pr.errbar(rs), color=col, capsize=0,
                   label=f"P = {p}", **DOT)
    c.set_xscale("log", base=2)
    c.set_yscale("log")
    c.set_xticks([16, 32, 64, 128, 256, 512, 1024])
    c.set_xticklabels(["16", "32", "64", "128", "256", "512", "1024"])
    c.minorticks_off()
    c.set_yticks([50, 100, 200, 500, 1000, 2000])
    c.set_yticklabels(["50", "100", "200", "500", "1000", "2000"])
    c.set_ylim(40, 3500)
    c.set_xlabel("grid size N (1 node, spread)")
    c.set_ylabel("Mlup/s (log scale)")
    c.legend(loc="upper right")
    title(c, "(c) Exp. 1b: grid size")

    # (d) the same 32 ranks on 1, 2 and 3 nodes; each multi-node job also ran the 1-node case,
    # so the ratio compares runs from the same job
    multi = sorted([r for r in pr.pick(rows, "exp1c") if r["nodes"] > 1], key=lambda r: r["nodes"])
    base = {r["variant"]: r for r in pr.pick(rows, "base")}
    bars = [(1, 1.0)] + [(r["nodes"], r["mlups_median"] / base[f"{r['nodes']}nodejob"]["mlups_median"])
                         for r in multi]
    d.bar([n for n, _ in bars], [v for _, v in bars], 0.55, color=BLUE, edgecolor="white")
    for n, v in bars:
        d.text(n, v + 0.06, f"{v:.2f}×", ha="center", fontsize=8, color=INK2)
    d.axhline(1, ls=(0, (4, 3)), color=MUTED, lw=1.2, label="if compute-bound")
    d.set_xticks([1, 2, 3])
    d.set_ylim(0, 2.6)
    d.grid(axis="x", visible=False)
    d.set_xlabel("nodes (32 ranks, N = 960)")
    d.set_ylabel("speed vs 1 node")
    d.legend(loc="upper left")
    title(d, "(d) Exp. 1c: same ranks, more nodes")
    save(fig, "results_exp1.png")


# ---------------------------------------------------------------------------
def fig_exp2(rows):
    groups = [(p, [r for r in pr.pick(rows, "exp2", P=p) if not r["variant"].endswith("_rr")])
              for p in (FULL, 3 * FULL)]
    fig, axs = plt.subplots(2, 2, figsize=(W, 5.4), gridspec_kw={"wspace": 0.3, "hspace": 0.5})
    for col, (p, rs) in enumerate(groups):
        Ns = sorted({r["N"] for r in rs})
        nodes = rs[0]["nodes"]
        for k, shape in enumerate(("slabs", "pencils", "cubes")):
            sr = sorted([r for r in rs if pr.shape_of(r) == shape], key=lambda r: r["N"])
            x = [Ns.index(r["N"]) + (k - 1) * 0.27 for r in sr]
            dims = f"{sr[0]['dx']}×{sr[0]['dy']}×{sr[0]['dz']}"
            axs[0][col].bar(x, [r["mlups_median"] for r in sr], 0.27, color=SHAPE_COLORS[shape],
                            edgecolor="white", linewidth=1, label=f"{shape} ({dims})",
                            yerr=pr.errbar(sr), error_kw={"ecolor": INK2, "elinewidth": 0.8})
            axs[1][col].bar(x, [100 * r["exchange_median_s"] / r["elapsed_median_s"] for r in sr],
                            0.27, color=SHAPE_COLORS[shape], edgecolor="white", linewidth=1)
        for row, (lab, name) in enumerate((("Mlup/s", "speed"), ("% of run time", "exchange share"))):
            ax = axs[row][col]
            ax.set_xticks(range(len(Ns)))
            ax.set_xticklabels([str(n) for n in Ns])
            ax.set_xlabel("grid size N")
            ax.set_ylabel(lab)
            ax.grid(axis="x", visible=False)
            title(ax, f"({'ab'[col] if row == 0 else 'cd'[col]}) P = {p}, {nodes} "
                      f"node{'s' * (nodes > 1)}: {name}")
        axs[0][col].legend(loc="upper right", fontsize=7.5)
        axs[1][col].set_ylim(0, 55)
    save(fig, "results_exp2.png")


def fig_exp2_rr(rows):
    rs = pr.pick(rows, "exp2", P=3 * FULL, N=384)
    fig, ax = plt.subplots(figsize=(W * 0.55, 2.6))
    for k, shape in enumerate(("slabs", "pencils", "cubes")):
        for j, rr in enumerate((False, True)):
            sr = [r for r in rs if pr.shape_of(r) == shape and r["variant"].endswith("_rr") == rr]
            ax.bar(k + (j - 0.5) * 0.36, sr[0]["mlups_median"], 0.36, color=SHAPE_COLORS[shape],
                   alpha=0.55 if rr else 1, edgecolor="white", linewidth=1,
                   hatch="//" if rr else None, label=("round-robin" if rr else "block") if k == 0 else None,
                   yerr=pr.errbar(sr), error_kw={"ecolor": INK2, "elinewidth": 0.8})
    ax.set_xticks(range(3))
    ax.set_xticklabels(["slabs", "pencils", "cubes"])
    ax.set_ylim(0, 3200)
    ax.set_ylabel("Mlup/s")
    ax.grid(axis="x", visible=False)
    leg = ax.legend(loc="upper left", ncol=2)
    for h in leg.legend_handles:
        h.set_facecolor(MUTED)
    title(ax, "P = 96, 3 nodes, N = 384")
    save(fig, "results_exp2_rr.png")


# ---------------------------------------------------------------------------
def fig_exp3(rows):
    strong = sorted(pr.pick(rows, "exp3strong", N=960), key=lambda r: r["P"])
    weak = sorted(pr.pick(rows, "exp3weak"), key=lambda r: r["P"])
    fig, (a, b) = plt.subplots(1, 2, figsize=(W, 2.9), gridspec_kw={"wspace": 0.32})
    t1 = strong[0]["elapsed_median_s"]
    P = [r["P"] for r in strong]
    a.plot([1, 96], [1, 96], ls=(0, (4, 3)), color=MUTED, lw=1.2)
    a.text(78, 84, "ideal", color=MUTED, fontsize=8, ha="right")
    s32 = t1 / [r for r in strong if r["P"] == FULL][0]["elapsed_median_s"]
    a.plot([FULL, 2 * FULL, 3 * FULL], [s32, 2 * s32, 3 * s32], ls=(0, (1, 1.5)), color=ORANGE,
           lw=1.6, label="1 full node × nodes")
    a.plot(P, [t1 / r["elapsed_median_s"] for r in strong], color=BLUE, label="measured", **DOT)
    for r in [r for r in strong if r["P"] >= 16]:
        a.annotate(f"{t1 / r['elapsed_median_s']:.1f}", (r["P"], t1 / r["elapsed_median_s"]),
                   textcoords="offset points", xytext=(5, -11), fontsize=7.5, color=INK2)
    for x in (FULL, 2 * FULL):
        a.axvline(x + 0.5, color=AXIS, lw=0.8)
    a.set_xticks([1, 16, 32, 64, 96])
    a.set_xlabel("ranks P (N = 960)")
    a.set_ylabel("speedup")
    a.set_ylim(0, 100)
    a.legend(loc="upper left")
    title(a, "(a) strong scaling")

    b.plot([r["P"] for r in weak], [r["ns_per_point_sweep"] for r in weak], color=BLUE, **DOT)
    for r in weak:                                  # P = 1 label below the line, the rest above
        b.annotate(f"{r['ns_per_point_sweep']:.1f}", (r["P"], r["ns_per_point_sweep"]),
                   textcoords="offset points", xytext=(0, -13 if r["P"] == 1 else 7), fontsize=7.5,
                   color=INK2, ha="center")
    for x in (FULL, 2 * FULL):
        b.axvline(x + 0.5, color=AXIS, lw=0.8)
    for x, lab in ((16, "1 node"), (48, "2 nodes"), (80, "3 nodes")):
        b.text(x, 3, lab, ha="center", fontsize=7.5, color=MUTED)
    b.set_ylim(0, 50)
    b.set_xlim(-4, 100)
    b.set_xticks([r["P"] for r in weak])
    b.set_xlabel("ranks P (about 240³ points per rank)")
    b.set_ylabel("ns per point and sweep")
    title(b, "(b) weak scaling (flat = ideal)")
    save(fig, "results_exp3.png")


def main():
    rows, stream = pr.load()
    if {r["cpu_model"] for r in rows} != {"Intel(R) Xeon(R) Gold 6226R CPU @ 2.90GHz"}:
        sys.exit("expected only Xeon Gold 6226R runs (the main campaign)")
    pr.FULL = FULL
    os.makedirs(OUT, exist_ok=True)
    fig_exp1(rows, stream)
    fig_exp2(rows)
    fig_exp2_rr(rows)
    fig_exp3(rows)


if __name__ == "__main__":
    main()
