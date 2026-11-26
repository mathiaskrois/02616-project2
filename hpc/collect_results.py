"""collects all the runs into csv files (only std lib so it runs on the cluster)

    python hpc/collect_results.py [results_dir]

reads the CSV lines in results/<job>_<id>/*.out + the STREAM outputs and writes
    results/all_runs.csv   every run
    results/summary.csv    median/min/max over the repeats
    results/stream.csv     STREAM triad
some settings are the same run in two experiments (exp 1c 1 node, exp 3 strong P <= 1 node),
they are copied in summary.csv with reused_from set. works for the main runs (results/, 32 cores
per node) and the fallback (results_fb/, 24 cores per node)
"""
import csv
import glob
import os
import re
import statistics
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BYTES_PER_UPDATE = (190, 260)          # bytes per update for the numpy stencil, see report
KEY = ("exp", "variant", "P", "dx", "dy", "dz", "nodes", "N", "sweeps")
STRONG_FROM_1A = {32: (1, 2, 4, 8, 16), 24: (1, 2, 4, 8, 12)}   # cores per node -> strong P < 1 node
CORES = {"Gold 6226R": 32, "E5-2650 v4": 24}                     # CPU model -> cores per node


def cores_per_node(rows):
    """cores per node from the CPU model of the runs; stops if the folder mixes node types"""
    models = {r["cpu_model"] for r in rows}
    found = {n for m in models for key, n in CORES.items() if key in m}
    if len(models) != 1 or len(found) != 1:
        sys.exit(f"expected runs from one known node type, found CPU models {sorted(models)}")
    return found.pop()


def read_runs(results):
    rows = []
    for path in sorted(glob.glob(os.path.join(results, "*", "*.out"))):
        header, cpu = None, ""
        for line in open(path, errors="replace"):
            if line.startswith("# lscpu: Model name:"):
                cpu = line.split(":", 2)[2].strip()
            elif line.startswith("CSV_HEADER,"):
                header = line.strip().split(",")[1:]
            elif line.startswith("CSV,") and header:
                row = dict(zip(header, line.strip().split(",")[1:]))
                if row["label"].startswith("calib"):
                    continue
                exp, variant, rep = (row["label"].split(":") + ["", "", ""])[:3]
                row.update(exp=exp, variant=variant, rep=rep.lstrip("r"), cpu_model=cpu,
                           file=os.path.relpath(path, results))
                rows.append(row)
    return rows


def summarize(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[tuple(r[k] for k in KEY)].append(r)
    out = []
    for key, g in groups.items():
        f = lambda name: [float(r[name]) for r in g]
        mlups = statistics.median(f("mlups"))
        elapsed = statistics.median(f("elapsed_s"))
        sweeps = int(key[KEY.index("sweeps")])
        points = int(g[0]["max_points_per_rank"])
        out.append(dict(zip(KEY, key), **{
            "repeats": len(g),
            "elapsed_median_s": f"{elapsed:.6f}",
            "elapsed_min_s": f"{min(f('elapsed_s')):.6f}",
            "elapsed_max_s": f"{max(f('elapsed_s')):.6f}",
            "exchange_median_s": f"{statistics.median(f('exchange_s')):.6f}",
            "compute_median_s": f"{statistics.median(f('compute_s')):.6f}",
            "mlups_median": f"{mlups:.3f}",
            "mlups_min": f"{min(f('mlups')):.3f}",
            "mlups_max": f"{max(f('mlups')):.3f}",
            "bandwidth_GBs_low": f"{mlups * BYTES_PER_UPDATE[0] / 1e3:.2f}",
            "bandwidth_GBs_high": f"{mlups * BYTES_PER_UPDATE[1] / 1e3:.2f}",
            "time_per_sweep_s": f"{elapsed / sweeps:.6e}",
            "max_points_per_rank": points,
            "ns_per_point_sweep": f"{elapsed / sweeps / points * 1e9:.4f}",
            "max_error": g[0]["max_error"],
            "cpu_model": g[0]["cpu_model"],
            "reused_from": "",
        }))
    return out


def add_reused(summary, full):
    """same run used twice in the report table -> copy the row (full = cores per node)"""
    extra = []
    for s in summary:
        P = int(s["P"])
        if s["exp"] == "exp1a" and s["variant"] == "spread" and P in STRONG_FROM_1A.get(full, ()):
            extra.append(dict(s, exp="exp3strong", variant="spread", reused_from="exp1a:spread"))
        if s["exp"] == "exp1a" and s["variant"] == "compact" and P == full:
            extra.append(dict(s, exp="exp3strong", variant="block", reused_from="exp1a:compact"))
        if s["exp"] == "exp1a" and s["variant"] == "spread" and P == full:
            extra.append(dict(s, exp="exp1c", variant="1node", reused_from="exp1a:spread"))
    return summary + extra


def read_stream(results):
    rows = []
    for path in sorted(glob.glob(os.path.join(results, "*", "stream_*_t*.txt"))):
        m = re.search(r"stream_(\w+)_t(\d+)\.txt$", path)
        for line in open(path, errors="replace"):
            if line.startswith("Triad:"):
                rows.append({"job": os.path.basename(os.path.dirname(path)), "bind": m[1],
                             "threads": int(m[2]), "triad_GBs": float(line.split()[1]) / 1e3})
    return rows


def write(path, rows, fields=None):
    fields = fields or list(rows[0].keys())
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {path} ({len(rows)} rows)")


def main():
    results = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "results")
    runs = read_runs(results)
    if not runs:
        sys.exit(f"no runs found in {results}")
    full = cores_per_node(runs)                 # before writing anything (stops on mixed nodes)
    write(os.path.join(results, "all_runs.csv"), runs)

    order = lambda s: (s["exp"], s["variant"], int(s["nodes"]), int(s["P"]), int(s["N"]))
    summary = sorted(add_reused(summarize(runs), full), key=order)
    write(os.path.join(results, "summary.csv"), summary)

    stream = read_stream(results)
    if stream:
        write(os.path.join(results, "stream.csv"), stream)

    for s in summary:
        if not s["reused_from"] and s["repeats"] != 3:
            print(f"note: {s['exp']} {s['variant']} P={s['P']} N={s['N']}: {s['repeats']} repeats")
    for path in glob.glob(os.path.join(results, "*", "failures.txt")):
        print(f"FAILURES in {os.path.relpath(path, results)}:\n" + open(path).read())


if __name__ == "__main__":
    main()
