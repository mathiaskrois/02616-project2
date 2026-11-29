"""Plots of the measured results (Experiments 1-3).

    python hpc/plot_results.py [results_dir]      (default: results/; results_fb/ for the fallback)

Reads results/summary.csv and results/stream.csv (written by hpc/collect_results.py) and
writes results/plots/*.png. Plots for experiments that have not run yet are skipped, and
panels fill in as more jobs finish, so just rerun it after collect_results.py.
"""
import csv
import os
import sys
from collections import defaultdict

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

# Same colours and style as experiment_plan/make_figures.py ------------------
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
INK, INK2, MUTED = "#0b0b0b", "#52514e", "#898781"
GRID, AXIS = "#e1e0d9", "#c3c2b7"
SHAPE_COLORS = {"slabs": BLUE, "pencils": ORANGE, "cubes": AQUA}
plt.rcParams.update({
    "font.family": ["Helvetica Neue", "Arial", "DejaVu Sans"],
    "font.size": 9.5,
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
    "lines.markersize": 5,
    "legend.frameon": False,
    "legend.fontsize": 8,
    "figure.facecolor": "white",
    "savefig.dpi": 250,
})
W = 7.2                                   # inches, full text width of the report
# node types, keyed by cores per node; main() picks one from the CPU model in summary.csv
# l2_in_l3: the E5-2650 v4 L3 also holds what is in L2 (inclusive), the Gold 6226R L3 does not
HW = {32: dict(name="Xeon Gold 6226R", cpu="Gold 6226R", per_socket=16, l2=1.0, l3=22.0,
               l2_in_l3=False, ticks=[1, 4, 8, 12, 16, 24, 32]),     # L2 per core, L3 per socket, MB
      24: dict(name="Xeon E5-2650 v4", cpu="E5-2650 v4", per_socket=12, l2=0.25, l3=30.0,
               l2_in_l3=True, ticks=[1, 4, 6, 8, 12, 18, 24])}
FULL = 32                                 # cores per node of the data set, set in main()
BYTES_PER_POINT = 40                      # U, Unew, F + 2 temporaries, 8 B each (estimate)

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results")
OUT = os.path.join(ROOT, "plots")


def load():
    rows = []
    with open(os.path.join(ROOT, "summary.csv")) as f:
        for r in csv.DictReader(f):
            for k in ("P", "N", "nodes", "sweeps", "dx", "dy", "dz", "max_points_per_rank"):
                r[k] = int(r[k])
            for k in ("mlups_median", "mlups_min", "mlups_max", "elapsed_median_s",
                      "exchange_median_s", "compute_median_s", "time_per_sweep_s",
                      "ns_per_point_sweep"):
                r[k] = float(r[k])
            rows.append(r)
    stream = defaultdict(dict)
    path = os.path.join(ROOT, "stream.csv")
    if os.path.exists(path):
        with open(path) as f:
            for r in csv.DictReader(f):
                stream[r["bind"]][int(r["threads"])] = float(r["triad_GBs"])
    return rows, stream


def pick(rows, exp, variant=None, **eq):
    out = [r for r in rows if r["exp"] == exp and (variant is None or r["variant"] == variant)
           and all(r[k] == v for k, v in eq.items())]
    return sorted(out, key=lambda r: (r["P"], r["N"]))


def save(fig, name):
    os.makedirs(OUT, exist_ok=True)
    fig.savefig(os.path.join(OUT, name), bbox_inches="tight")
    plt.close(fig)
    print("wrote", os.path.join(OUT, name))


def errbar(rows):
    """asymmetric min/max error bars around the median"""
    return [[r["mlups_median"] - r["mlups_min"] for r in rows],
            [r["mlups_max"] - r["mlups_median"] for r in rows]]


# ---------------------------------------------------------------------------
def plot_exp1a(rows, stream):
    data = {v: pick(rows, "exp1a", v, N=960) for v in ("spread", "compact")}
    if not all(data.values()):
        return
    fig, (a, b) = plt.subplots(1, 2, figsize=(W, 2.9), gridspec_kw={"wspace": 0.32})
    colors = {"spread": BLUE, "compact": ORANGE}

    r1 = data["spread"][0]["mlups_median"]
    P = [r["P"] for r in data["spread"]]
    a.plot(P, [p * r1 for p in P], ls=(0, (4, 3)), color=MUTED, lw=1.2)
    hw = HW[FULL]
    ymax = max(r["mlups_max"] for rs in data.values() for r in rs) * 1.16
    a.text(0.8 * ymax / r1 - 0.6, 0.8 * ymax, "ideal", color=MUTED, fontsize=8, ha="right")
    for v, rs in data.items():
        a.errorbar([r["P"] for r in rs], [r["mlups_median"] for r in rs], yerr=errbar(rs),
                   color=colors[v], marker="o", mec="white", mew=0.8, capsize=0, label=v)
    a.axvline(hw["per_socket"] + 0.5, color=AXIS, lw=0.8)
    a.text(hw["per_socket"] + 1, 0.94 * ymax, "socket 2 →", color=INK2, fontsize=7.5)
    a.set_ylim(0, ymax)
    a.set_xlim(0, FULL + 1)
    a.set_xticks(hw["ticks"])
    a.set_xlabel("ranks P on one node (N = 960)")
    a.set_ylabel("Mlup/s")
    a.legend(loc="lower right")
    a.set_title("(a) speed", fontsize=9.5, loc="left")

    # (b) speedup of the solver vs speedup of STREAM triad, same placement
    smap = {"spread": "spread", "compact": "close"}
    for v, rs in data.items():
        base = rs[0]["mlups_median"]
        b.plot([r["P"] for r in rs], [r["mlups_median"] / base for r in rs], color=colors[v],
               marker="o", mec="white", mew=0.8, label=f"solver, {v}")
        s = stream.get(smap[v], {})
        if s and 1 in s:
            t = sorted(s)
            b.plot(t, [s[k] / s[1] for k in t], color=colors[v], ls=(0, (1, 1.5)), lw=1.6,
                   label=f"STREAM, {smap[v]}")
    b.axvline(hw["per_socket"] + 0.5, color=AXIS, lw=0.8)
    b.set_xlim(0, FULL + 1)
    top = [r["mlups_median"] / rs[0]["mlups_median"] for rs in data.values() for r in rs]
    top += [v / s[1] for s in stream.values() if 1 in s for v in s.values()]
    b.set_ylim(0, max(FULL / 2, max(top) * 1.12))
    b.set_xticks(hw["ticks"])
    b.set_xlabel("ranks / threads on one node")
    b.set_ylabel("speedup vs 1")
    b.legend(loc="lower right", ncol=1)
    b.set_title("(b) speedup: solver vs STREAM bandwidth", fontsize=9.5, loc="left")
    save(fig, "exp1a_ranks.png")


# ---------------------------------------------------------------------------
def plot_exp1b(rows):
    panels = [(p, pick(rows, "exp1b", "spread", P=p)) for p in (1, FULL)]
    panels = [(p, rs) for p, rs in panels if rs]
    if not panels:
        return
    fig, axs = plt.subplots(1, len(panels), figsize=(W, 2.7), gridspec_kw={"wspace": 0.3})
    axs = axs if len(panels) > 1 else [axs]
    for i, (ax, (p, rs)) in enumerate(zip(axs, panels)):
        N = [r["N"] for r in rs]
        ax.errorbar(N, [r["mlups_median"] for r in rs], yerr=errbar(rs), color=BLUE, marker="o",
                    mec="white", mew=0.8, capsize=0)
        # grid size whose working set equals the cache the P ranks can use (estimate)
        hw = HW[FULL]
        sockets = 1 if p <= hw["per_socket"] else 2
        cache = ((0 if hw["l2_in_l3"] else p * hw["l2"]) + sockets * hw["l3"]) * 1e6
        n_fit = (cache / BYTES_PER_POINT) ** (1 / 3)
        ax.axvline(n_fit, color=INK2, lw=1, ls=(0, (1, 2)))
        ax.set_xscale("log", base=2)
        ax.set_xticks(N)
        ax.set_xticklabels(["" if n == 768 else str(n) for n in N])   # 768 sits too close to 512/1024
        ax.minorticks_off()
        ax.set_ylim(0, max(r["mlups_max"] for r in rs) * 1.15)
        ax.text(n_fit * 1.07, ax.get_ylim()[1] * 0.06, "grid ≈ cache\n(estimate)", fontsize=7.5,
                color=INK2, ha="left")
        ax.set_xlabel("grid size N")
        ax.set_ylabel("Mlup/s")
        ax.set_title(f"({'ab'[i]}) P = {p}", fontsize=9.5, loc="left")
    save(fig, "exp1b_gridsize.png")


# ---------------------------------------------------------------------------
def shape_of(r):
    d = sorted((r["dx"], r["dy"], r["dz"]), reverse=True)
    return "slabs" if d[1] == 1 else ("pencils" if d[2] == 1 else "cubes")


def plot_exp2(rows):
    groups = []
    for p in (FULL, 3 * FULL):
        rs = [r for r in pick(rows, "exp2", P=p) if not r["variant"].endswith("_rr")]
        if rs:
            groups.append((p, rs))
    if not groups:
        return
    fig, axs = plt.subplots(len(groups), 2, figsize=(W, 2.7 * len(groups)), squeeze=False,
                            gridspec_kw={"wspace": 0.3, "hspace": 0.55})
    for row, (p, rs) in enumerate(groups):
        Ns = sorted({r["N"] for r in rs})
        nodes = rs[0]["nodes"]
        width = 0.26
        for k, shape in enumerate(("slabs", "pencils", "cubes")):
            sr = sorted([r for r in rs if shape_of(r) == shape], key=lambda r: r["N"])
            if not sr:
                continue
            x = [Ns.index(r["N"]) + (k - 1) * width for r in sr]
            dims = f"{sr[0]['dx']}×{sr[0]['dy']}×{sr[0]['dz']}"
            axs[row][0].bar(x, [r["mlups_median"] for r in sr], width, color=SHAPE_COLORS[shape],
                            edgecolor="white", linewidth=1, label=f"{shape} ({dims})",
                            yerr=errbar(sr), error_kw={"ecolor": INK2, "elinewidth": 0.8})
            axs[row][1].bar(x, [100 * r["exchange_median_s"] / r["elapsed_median_s"] for r in sr],
                            width, color=SHAPE_COLORS[shape], edgecolor="white", linewidth=1,
                            label=f"{shape} ({dims})")
        for c, (ylabel, title) in enumerate((("Mlup/s", "speed"),
                                             ("% of run time", "halo exchange share"))):
            ax = axs[row][c]
            ax.set_xticks(range(len(Ns)))
            ax.set_xticklabels([str(n) for n in Ns])
            ax.set_xlabel("grid size N")
            ax.set_ylabel(ylabel)
            ax.grid(axis="x", visible=False)
            ax.set_title(f"({'abcd'[2 * row + c]}) P = {p}, {nodes} node{'s' * (nodes > 1)}: "
                         f"{title}", fontsize=9.5, loc="left")
        axs[row][1].legend(loc="upper right")         # exchange share is small at large N
    fig.text(0.5, -0.11 / len(groups), "error bars: min–max of the repeats; exchange share = slowest rank's exchange "
             "time / run time (includes waiting)", ha="center", fontsize=7.5, color=INK2)
    save(fig, "exp2_shapes.png")


def plot_exp2_rr(rows):
    # P = 64 (extra, two_nodes job, main runs only) and P = 3 nodes (report), N = 384
    panels = []
    for exp, p in (("exp2x", 64), ("exp2", 3 * FULL)):
        rr = [r for r in pick(rows, exp, P=p) if r["variant"].endswith("_rr")]
        if rr:                                        # block runs at the round robin N
            panels.append((p, [r for r in pick(rows, exp, P=p) if r["N"] == rr[0]["N"]]))
    if not panels:
        return
    fig, axs = plt.subplots(1, len(panels), figsize=(W * 0.5 * len(panels), 2.7), squeeze=False,
                            gridspec_kw={"wspace": 0.3})
    for i, (p, rs) in enumerate(panels):
        ax = axs[0][i]
        for k, shape in enumerate(("slabs", "pencils", "cubes")):
            for j, rr in enumerate((False, True)):
                sr = [r for r in rs if shape_of(r) == shape and r["variant"].endswith("_rr") == rr]
                if sr:
                    ax.bar(k + (j - 0.5) * 0.36, sr[0]["mlups_median"], 0.36,
                           color=SHAPE_COLORS[shape], alpha=0.55 if rr else 1, edgecolor="white",
                           linewidth=1, hatch="//" if rr else None,
                           yerr=errbar(sr), error_kw={"ecolor": INK2, "elinewidth": 0.8})
        ax.set_xticks(range(3))
        ax.set_xticklabels(["slabs", "pencils", "cubes"])
        ax.set_ylabel("Mlup/s")
        ax.grid(axis="x", visible=False)
        ax.set_title(f"({'ab'[i]}) P = {p}, {rs[0]['nodes']} nodes, N = {rs[0]['N']}", fontsize=9.5,
                     loc="left")
    # only the report run (P = 3 full nodes) puts every neighbour on another node; the extra
    # P = 64 run uses --map-by node, which keeps some neighbours on the same node
    note = (f"P = {3 * FULL}: every neighbour on another node; P = 64: only some"
            if len(panels) > 1 else "every neighbour on another node")
    fig.text(0.5, -0.04, f"solid = block, hatched = round-robin ({note})",
             ha="center", fontsize=8, color=INK2)
    save(fig, "exp2_roundrobin.png")


def plot_diag96(rows):
    rs = pick(rows, "diag96")
    if not rs:
        return
    fig, ax = plt.subplots(figsize=(W * 0.55, 2.7))
    for shape in ("slabs", "cubes"):
        for place, ls in (("block", "-"), ("spread", (0, (1, 1.5)))):
            sr = sorted([r for r in rs if r["variant"] == f"{shape}_{place}"], key=lambda r: r["N"])
            if sr:
                ax.errorbar([r["N"] for r in sr], [r["mlups_median"] for r in sr], yerr=errbar(sr),
                            color=SHAPE_COLORS[shape], ls=ls, marker="o", mec="white", mew=0.8,
                            capsize=0, label=f"{shape}, {place}")
    ax.set_xticks(sorted({r["N"] for r in rs}))
    ax.set_ylim(0, None)
    ax.set_xlabel(f"grid size N (P = {FULL}, 1 node)")
    ax.set_ylabel("Mlup/s")
    ax.legend(loc="lower right")
    ax.set_title("Re-check of Exp. 2 at N = 96", fontsize=9.5, loc="left")
    save(fig, "diag96.png")


# ---------------------------------------------------------------------------
def plot_exp1c(rows):
    """1 node of ranks on 2 / 3 nodes vs the same ranks on 1 node; the 1-node baseline comes from the
    same job when it exists (nodes of one model differ by ~7 %), else from Exp. 1a"""
    multi = sorted([r for r in pick(rows, "exp1c") if r["nodes"] > 1], key=lambda r: r["nodes"])
    if not multi:
        return
    base = {r["variant"]: r for r in pick(rows, "base")}
    fallback = pick(rows, "exp1c", "1node")
    bars = [(1, 1.0)]
    for r in multi:
        ref = base.get(f"{r['nodes']}nodejob") or (fallback[0] if fallback else None)
        if ref:
            bars.append((r["nodes"], r["mlups_median"] / ref["mlups_median"]))
    fig, ax = plt.subplots(figsize=(W * 0.45, 2.6))
    ax.bar([b[0] for b in bars], [b[1] for b in bars], 0.55, color=BLUE, edgecolor="white")
    for n, v in bars:
        ax.text(n, v + 0.05, f"{v:.2f}×", ha="center", fontsize=8, color=INK2)
    ax.axhline(1, ls=(0, (4, 3)), color=MUTED, lw=1.2, label="if compute-bound")
    ax.set_xticks([b[0] for b in bars])
    ax.set_xlabel(f"nodes ({FULL} ranks, N = 960)")
    ax.set_ylabel("speed vs 1 node")
    ax.set_ylim(0, max(3.2, max(b[1] for b in bars) * 1.15))
    ax.grid(axis="x", visible=False)
    ax.legend(loc="upper left")
    ax.set_title("Exp. 1c", fontsize=9.5, loc="left")
    save(fig, "exp1c_nodes.png")


def plot_exp3(rows):
    strong = sorted(pick(rows, "exp3strong", N=960), key=lambda r: r["P"])
    weak = sorted(pick(rows, "exp3weak"), key=lambda r: r["P"])
    if not strong:
        return
    ncols = 2 if weak else 1
    fig, axs = plt.subplots(1, ncols, figsize=(W if weak else W * 0.55, 2.8), squeeze=False,
                            gridspec_kw={"wspace": 0.32})
    ax = axs[0][0]
    t1 = strong[0]["elapsed_median_s"]
    P = [r["P"] for r in strong]
    top = max(P)
    ax.plot([1, top], [1, top], ls=(0, (4, 3)), color=MUTED, lw=1.2)
    ax.text(top * 0.8, top * 0.86, "ideal", color=MUTED, fontsize=8, ha="right")
    ax.plot(P, [t1 / r["elapsed_median_s"] for r in strong], color=BLUE, marker="o", mec="white",
            mew=0.8)
    for r in [r for r in strong if r["P"] >= FULL // 2]:
        ax.annotate(f"{t1 / r['elapsed_median_s']:.1f}", (r["P"], t1 / r["elapsed_median_s"]),
                    textcoords="offset points", xytext=(4, -10), fontsize=7.5, color=INK2)
    for b in (FULL, 2 * FULL):
        if b < top:
            ax.axvline(b + 0.5, color=AXIS, lw=0.8)
    ax.set_xticks([p for p in (1, FULL // 2, FULL, 2 * FULL, 3 * FULL) if p <= top])
    ax.set_xlabel("ranks P (N = 960)")
    ax.set_ylabel("speedup")
    ax.set_ylim(0, top * 1.05)
    ax.set_title("(a) strong scaling" + ("" if top > FULL else ", 1 node so far"), fontsize=9.5,
                 loc="left")
    if weak:
        ax = axs[0][1]
        ax.plot([r["P"] for r in weak], [r["ns_per_point_sweep"] for r in weak], color=BLUE,
                marker="o", mec="white", mew=0.8)
        ax.set_ylim(0, max(r["ns_per_point_sweep"] for r in weak) * 1.2)
        ax.set_xticks([r["P"] for r in weak])
        ax.set_xlabel("ranks P (~240³ points per rank)")
        ax.set_ylabel("ns per point and sweep")
        ax.set_title("(b) weak scaling (flat = ideal)", fontsize=9.5, loc="left")
    save(fig, "exp3_scaling.png")


def main():
    global FULL
    rows, stream = load()
    models = {r["cpu_model"] for r in rows}
    found = [n for n, hw in HW.items() if any(hw["cpu"] in m for m in models)]
    if len(models) != 1 or len(found) != 1:
        sys.exit(f"expected one known node type, found CPU models {sorted(models)}")
    FULL = found[0]
    print(f"node type: {HW[FULL]['name']} ({FULL} cores per node)")
    plot_exp1a(rows, stream)
    plot_exp1b(rows)
    plot_exp1c(rows)
    plot_exp2(rows)
    plot_exp2_rr(rows)
    plot_diag96(rows)
    plot_exp3(rows)


if __name__ == "__main__":
    main()
