"""Sequential study for Project 2: validation, convergence and baseline performance.

Re-uses the building blocks of Poisson_modular.py (allocate_fields, initialize_fields,
jacobi_step, jacobi, exact_solution), so the solver that is studied is exactly the
solver that is described in the report.

Two kinds of runs are made, because they answer different questions:

  1. CONVERGENCE runs (small/medium N, run until the stop criterion is met)
       -> iterations to converge, max error vs exact u, change-per-iteration history,
          error-vs-iteration history, slice of computed vs exact solution
  2. PERFORMANCE runs (small to large N, FIXED number of sweeps, no convergence check)
       -> wall-clock time, Mlup/s, estimated memory bandwidth (64 B per update)

Stop criterion (course slides): d = ||u - u_old||_P with P a norm; here P = max-norm.

Outputs (in --outdir): results_convergence.csv, results_performance.csv,
table_convergence.tex, table_performance.tex, summary.json, and the figures
fig_convergence, fig_error_vs_N, fig_slice, fig_performance (.pdf and .png).

Usage:
    python poisson_sequential_study.py                    # default study
    python poisson_sequential_study.py --conv_Ns 8 16 32  # quick test
"""
import argparse
import csv
import json
import os
import platform
import socket
import time

import numpy as np
try:                                   # plotting is optional: tables/CSV are written even without it
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap
except Exception as exc:               # e.g. a module that lacks a dependency such as 'six'
    print(f"WARNING: matplotlib could not be imported ({exc!r}); figures will be skipped")
    plt = LinearSegmentedColormap = None

from Poisson_modular import (allocate_fields, initialize_fields, jacobi_step,
                             jacobi, exact_solution)

BYTES_PER_LUP = 64   # course convention: 7 loads + 1 store of 8-byte doubles (no cache reuse)

# --- plot style (validated reference palette, light mode, white report paper) -----------
INK, INK2, GRID = "#0b0b0b", "#52514e", "#dcdbd6"
BLUE, ORANGE = "#2a78d6", "#eb6834"
BLUE_RAMP = ["#9ec5f4", "#6da7ec", "#3987e5", "#1c5cab", "#104281"]   # light -> dark = small -> large N
DIVERGING = (LinearSegmentedColormap.from_list("div", ["#2a78d6", "#f0efec", "#e34948"])
             if plt is not None else None)

if plt is not None:
  plt.rcParams.update({
    "font.size": 9, "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2,
    "ytick.color": INK2, "text.color": INK, "axes.spines.top": False,
    "axes.spines.right": False, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
    "axes.axisbelow": True, "lines.linewidth": 1.5, "legend.frameon": False,
    "figure.dpi": 100, "savefig.dpi": 200, "savefig.bbox": "tight",
})


# --- helpers -------------------------------------------------------------------------------
def cpu_model():
    try:
        with open("/proc/cpuinfo") as f:
            for line in f:
                if line.startswith("model name"):
                    return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or "unknown"


def save(fig, outdir, name):
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(outdir, f"{name}.{ext}"))
    plt.close(fig)


def ramp_colors(n):
    """n colours from the blue ramp (ordered: small N light, large N dark)."""
    idx = np.linspace(0, len(BLUE_RAMP) - 1, n).round().astype(int)
    return [BLUE_RAMP[i] for i in idx]


# --- 1. convergence runs ---------------------------------------------------------------------
def converge(N, tol, max_iter, n_snap=70):
    """Jacobi until max|u - u_old| < tol. Records the change per iteration and, at
    log-spaced iterations, the max error against the exact solution."""
    U, Unew, F = allocate_fields(N)
    h = initialize_fields(U, Unew, F, N)
    Uex = exact_solution(N)
    snaps = set(np.unique(np.geomspace(1, max_iter, n_snap).astype(int)).tolist())

    diffs, snap_it, snap_err = [], [], []
    solve_time, converged = 0.0, False
    for it in range(1, max_iter + 1):
        t0 = time.perf_counter()
        jacobi_step(U, Unew, F, h)
        d = np.max(np.abs(Unew - U))
        U, Unew = Unew, U                       # swap references, no copy
        solve_time += time.perf_counter() - t0  # step + stop criterion; excludes the error snapshots
        diffs.append(d)
        if d < tol:
            converged = True
        if it in snaps or converged:
            snap_it.append(it)
            snap_err.append(float(np.max(np.abs(U - Uex))))
        if converged:
            break

    return dict(N=N, h=h, iterations=it, converged=converged, time=solve_time,
                final_error=float(np.max(np.abs(U - Uex))), final_diff=float(diffs[-1]),
                diffs=np.array(diffs), snap_it=np.array(snap_it), snap_err=np.array(snap_err),
                U=U)


def plot_convergence(results, tol, outdir):
    cols = ramp_colors(len(results))
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(6.8, 2.8), sharex=True, constrained_layout=True)
    for r, c in zip(results, cols):
        a1.plot(np.arange(1, len(r["diffs"]) + 1), r["diffs"], color=c, label=f"N = {r['N']}")
        a2.plot(r["snap_it"], r["snap_err"], color=c, label=f"N = {r['N']}")
    a1.axhline(tol, color=INK2, lw=0.8)
    a1.text(0.98, tol * 2, "tolerance", color=INK2, fontsize=8, ha="right",
            transform=a1.get_yaxis_transform())
    for a in (a1, a2):
        a.set_xscale("log"); a.set_yscale("log")
        a.set_xlabel("Jacobi iteration")
    a1.set_ylabel(r"stop criterion  $\max|u^{(k+1)}-u^{(k)}|$")
    a2.set_ylabel(r"error vs exact  $\max|u^{(k)}-u_{exact}|$")
    a1.set_title("Change per iteration", loc="left", fontsize=9, color=INK)
    a2.set_title("Error against exact solution", loc="left", fontsize=9, color=INK)
    a2.legend(loc="lower left", fontsize=8)
    save(fig, outdir, "fig_convergence")


def fit_order(results):
    """Observed order of accuracy p in error ~ h^p (least-squares fit in log-log)."""
    hs = np.array([r["h"] for r in results])
    errs = np.array([r["final_error"] for r in results])
    return float(np.polyfit(np.log(hs), np.log(errs), 1)[0]) if len(results) > 1 else float("nan")


def plot_error_vs_N(results, outdir):
    Ns = np.array([r["N"] for r in results], float)
    errs = np.array([r["final_error"] for r in results])
    p = fit_order(results)

    fig, ax = plt.subplots(figsize=(3.4, 2.7))
    ax.plot(Ns, errs, color=BLUE, marker="o", ms=5, mec="white", mew=1.5)
    ref = errs[0] * (Ns / Ns[0]) ** -2          # slope -2 guide through the first point
    ax.plot(Ns, ref, color=ORANGE, lw=1.2, ls=(0, (4, 3)))
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xticks(Ns); ax.set_xticklabels([str(int(n)) for n in Ns])
    ax.minorticks_off()
    lo, hi = errs.min() / 1.6, errs.max() * 1.6
    ticks = [m * 10.0**e for e in range(-8, 1) for m in (1, 2, 5) if lo <= m * 10.0**e <= hi]
    ax.set_yticks(ticks); ax.set_yticklabels([f"{t:g}" for t in ticks])
    ax.set_ylim(lo, hi)
    ax.text(0.97, 0.95, f"measured order {p:.2f}", color=BLUE, ha="right", va="top",
            fontsize=8, transform=ax.transAxes)
    ax.text(0.97, 0.87, r"dashed: slope $-2$", color=INK2, ha="right", va="top",
            fontsize=8, transform=ax.transAxes)
    ax.set_xlabel("N (interior points per dimension)")
    ax.set_ylabel(r"max error vs exact $u$")
    save(fig, outdir, "fig_error_vs_N")
    return float(p)


def plot_slice(r, outdir, z0=0.5):
    """Computed vs exact on the plane z ~ z0 (u = sin(pi x) sin(pi y) sin(pi z0) there)."""
    N, U = r["N"], r["U"]
    Uex = exact_solution(N)
    x = np.linspace(-1, 1, N + 2)
    k = int(np.argmin(np.abs(x - z0)))
    comp, ex = U[:, :, k].T, Uex[:, :, k].T       # transpose: x horizontal, y vertical
    diff = comp - ex
    vmax, dmax = np.abs(ex).max(), max(np.abs(diff).max(), 1e-300)

    fig, axs = plt.subplots(1, 3, figsize=(6.8, 2.4), constrained_layout=True)
    panels = [(comp, "Computed", vmax), (ex, "Exact", vmax), (diff, "Difference", dmax)]
    for a, (img, title, lim) in zip(axs, panels):
        im = a.imshow(img, origin="lower", extent=[-1, 1, -1, 1], cmap=DIVERGING,
                      vmin=-lim, vmax=lim)
        a.set_title(title, loc="left", fontsize=9, color=INK)
        a.set_xlabel("x"); a.grid(False)
        fig.colorbar(im, ax=a, shrink=0.85, format="%.1e" if title == "Difference" else "%.2f")
    axs[0].set_ylabel("y")
    for a in axs[1:]:
        a.set_yticklabels([])
    fig.suptitle(f"N = {N}, plane z = {x[k]:.2f}", x=0.01, ha="left", fontsize=9, color=INK2)
    save(fig, outdir, "fig_slice")


# --- 2. performance runs -----------------------------------------------------------------------
def perf_run(N, seconds, repeats):
    """Fixed number of sweeps, no convergence check (tol = 0), repeated; sweeps are chosen so
    that one run takes about `seconds`."""
    U, Unew, F = allocate_fields(N)
    h = initialize_fields(U, Unew, F, N)
    _, n_cal, t_cal = jacobi(U, Unew, F, h, 3, 0)            # calibration (also warms up)
    sweeps = max(5, int(seconds / (t_cal / n_cal)))
    times = []
    for _ in range(repeats):
        U, Unew, F = allocate_fields(N)
        h = initialize_fields(U, Unew, F, N)
        _, n, t = jacobi(U, Unew, F, h, sweeps, 0)
        times.append(t)
    times = np.array(times)
    t_med = float(np.median(times))
    mlups = N**3 * sweeps / t_med / 1e6
    return dict(N=N, sweeps=sweeps, time_median=t_med, time_min=float(times.min()),
                time_max=float(times.max()), mlups=mlups,
                mlups_best=N**3 * sweeps / float(times.min()) / 1e6,
                bandwidth_GBs=mlups * BYTES_PER_LUP / 1e3,
                memory_MB=3 * (N + 2) ** 3 * 8 / 1e6)


def plot_performance(rows, outdir):
    Ns = [r["N"] for r in rows]
    fig, ax = plt.subplots(figsize=(3.4, 2.7))
    lo = [r["mlups"] for r in rows]; hi = [r["mlups_best"] for r in rows]
    ax.vlines(Ns, lo, hi, color=BLUE, lw=1.5)
    ax.plot(Ns, lo, color=BLUE, marker="o", ms=5, mec="white", mew=1.5)
    ax.set_xscale("log")
    ax.set_xticks(Ns); ax.set_xticklabels([str(n) for n in Ns]); ax.minorticks_off()
    ax.set_ylim(0, max(hi) * 1.15)
    ax.set_xlabel("N (interior points per dimension)")
    ax.set_ylabel("performance [Mlup/s]")
    ax.set_title("Sequential baseline (median; bar to best of runs)", loc="left",
                 fontsize=8, color=INK2)
    save(fig, outdir, "fig_performance")


# --- tables ---------------------------------------------------------------------------------------
def write_csv(path, rows, keys):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        w.writeheader(); w.writerows(rows)


def sci_tex(x, digits=2):
    """1.234e-03 -> $1.23\\cdot 10^{-3}$"""
    mant, exp = f"{x:.{digits}e}".split("e")
    return rf"${mant}\cdot 10^{{{int(exp)}}}$"


def tex_convergence(rows, tol):
    lines = [r"\begin{table}[ht]", r"\centering",
             r"\begin{tabular}{rrrrr}", r"\toprule",
             r"$N$ & $\Delta$ & Iterations & Time [s] & Max error \\", r"\midrule"]
    for r in rows:
        lines.append(f"{r['N']} & {r['h']:.4f} & {r['iterations']} & {r['time']:.2f} & "
                     f"{sci_tex(r['final_error'])} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}",
              r"\caption{Sequential Jacobi solver run to convergence (stop criterion: "
              rf"maximum change between iterates below {sci_tex(tol, 0)}).}}",
              r"\label{tab:seq_convergence}", r"\end{table}"]
    return "\n".join(lines)


def tex_performance(rows):
    lines = [r"\begin{table}[ht]", r"\centering",
             r"\begin{tabular}{rrrrrr}", r"\toprule",
             r"$N$ & Memory [MB] & Sweeps & Time [s] & Mlup/s & GB/s (est.) \\", r"\midrule"]
    for r in rows:
        lines.append(f"{r['N']} & {r['memory_MB']:.1f} & {r['sweeps']} & {r['time_median']:.2f} & "
                     f"{r['mlups']:.1f} & {r['bandwidth_GBs']:.2f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}",
              r"\caption{Sequential performance for a fixed number of sweeps (median of "
              r"repeated runs). Bandwidth estimated as Mlup/s $\times$ 64~B.}",
              r"\label{tab:seq_performance}", r"\end{table}"]
    return "\n".join(lines)


# --- main --------------------------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="Sequential Poisson study")
    ap.add_argument("--conv_Ns", type=int, nargs="+", default=[8, 16, 32, 48, 64])
    ap.add_argument("--perf_Ns", type=int, nargs="+", default=[16, 32, 64, 128, 192, 256])
    ap.add_argument("--tol", type=float, default=1e-9, help="stop criterion for convergence runs")
    ap.add_argument("--max_iter", type=int, default=300000)
    ap.add_argument("--perf_seconds", type=float, default=5.0, help="target time per perf run")
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--outdir", default="results_seq")
    ap.add_argument("--skip_conv", action="store_true")
    ap.add_argument("--skip_perf", action="store_true")
    args = ap.parse_args()
    os.makedirs(args.outdir, exist_ok=True)

    env = dict(cpu=cpu_model(), host=socket.gethostname(), python=platform.python_version(),
               numpy=np.__version__, date=time.strftime("%Y-%m-%d %H:%M:%S"),
               tol=args.tol, bytes_per_lup=BYTES_PER_LUP)
    print(f"CPU: {env['cpu']}  |  host: {env['host']}  |  numpy {env['numpy']}")
    summary = {"environment": env}

    if not args.skip_conv:
        print("\n== Convergence runs ==")
        results = []
        for N in sorted(args.conv_Ns):
            r = converge(N, args.tol, args.max_iter)
            flag = "" if r["converged"] else "  (NOT CONVERGED)"
            print(f"N={N:4d}  iterations={r['iterations']:7d}  time={r['time']:8.2f} s  "
                  f"max error={r['final_error']:.3e}{flag}")
            results.append(r)

        write_csv(os.path.join(args.outdir, "results_convergence.csv"), results,
                  ["N", "h", "iterations", "converged", "time", "final_error", "final_diff"])
        with open(os.path.join(args.outdir, "table_convergence.tex"), "w") as f:
            f.write(tex_convergence(results, args.tol) + "\n")

        np.savez_compressed(os.path.join(args.outdir, "convergence_data.npz"),
                            **{f"{k}_N{r['N']}": r[k] for r in results
                               for k in ("diffs", "snap_it", "snap_err")})
        order = fit_order(results) if len(results) > 1 else None
        if plt is None:
            print("WARNING: figures skipped (matplotlib unavailable); tables, CSV and "
                  "convergence_data.npz were written")
        else:
            plot_convergence(results, args.tol, args.outdir)
            if len(results) > 1:
                plot_error_vs_N(results, args.outdir)
            plot_slice(results[-1], args.outdir)

        Ns = np.array([r["N"] for r in results], float)
        its = np.array([r["iterations"] for r in results], float)
        it_exp = float(np.polyfit(np.log(Ns), np.log(its), 1)[0]) if len(results) > 1 else None
        summary["convergence"] = dict(observed_order_error_vs_h=order,
                                      iterations_vs_N_exponent=it_exp,
                                      all_converged=all(r["converged"] for r in results))
        if order is not None:
            print(f"\nObserved order of accuracy (error ~ h^p):  p = {order:.2f}   (expected 2)")
            print(f"Iterations grow like N^{it_exp:.2f}   (slides: O(N^2 log N))")

    if not args.skip_perf:
        print("\n== Performance runs (fixed sweeps, no convergence check) ==")
        rows = []
        for N in sorted(args.perf_Ns):
            r = perf_run(N, args.perf_seconds, args.repeats)
            print(f"N={N:4d}  sweeps={r['sweeps']:6d}  time={r['time_median']:7.2f} s  "
                  f"{r['mlups']:7.1f} Mlup/s  ~{r['bandwidth_GBs']:.2f} GB/s  "
                  f"({r['memory_MB']:.0f} MB)")
            rows.append(r)
        write_csv(os.path.join(args.outdir, "results_performance.csv"), rows,
                  ["N", "sweeps", "time_median", "time_min", "time_max", "mlups", "mlups_best",
                   "bandwidth_GBs", "memory_MB"])
        with open(os.path.join(args.outdir, "table_performance.tex"), "w") as f:
            f.write(tex_performance(rows) + "\n")
        if plt is not None:
            plot_performance(rows, args.outdir)

    with open(os.path.join(args.outdir, "summary.json"), "w") as f:
        json.dump(summary, f, indent=2)
    print(f"\nAll output written to {args.outdir}/")


if __name__ == "__main__":
    main()
