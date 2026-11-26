"""lists all runs the job scripts will start and checks them against the report

    python hpc/list_runs.py              main runs (XeonGold6226R)
    python hpc/list_runs.py --fallback   fallback runs (XeonE5_2650v4, hpc/jobs/fb_*.sh)

runs the jobs in hpc/jobs with DRY_RUN=1 (nothing is actually run) and then
  - checks the 75 settings in table "All experiments" each have exactly one run, and no extra runs
  - checks every run is repeated REPEATS times
  - writes hpc/runs.csv + the latex tables experiment_plan/hpc_runs_table.tex and hpc_coverage_table.tex
runs of the exps in EXTRA_EXPS are extra (baselines, P = 64 network test, N = 96 re-check),
they are listed with id X.. but are not part of the coverage check
the fallback is the same 75 settings on 24 core nodes (see CAMPAIGNS), its files end in _fb
exit 1 if a check fails. run it again after calibration to get the sweep numbers
"""
import csv
import math
import os
import re
import subprocess
import sys
from collections import OrderedDict

from mpi4py import MPI

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# the report table for one node type. "full" = cores per node; the fallback uses the same
# experiments scaled to 24 core nodes (1 / 2 / 3 nodes = 24 / 48 / 72 ranks)
CAMPAIGNS = {
    "main": dict(
        jobs=["00_setup", "exp1a_ranks", "exp1b_gridsize", "exp2_shapes_1node", "exp3_weak_1node",
              "two_nodes", "three_nodes"],
        full=32, ranks_1a=(1, 2, 4, 8, 12, 16, 24, 32),
        maps_1c=("rankfile_16+16", "rankfile_11+11+10"),
        shapes={32: ("32x1x1", "8x4x1", "4x4x2"), 96: ("96x1x1", "12x8x1", "6x4x4")},
        strong=(1, 2, 4, 8, 16, 32, 64, 96),
        weak=((1, 240), (8, 480), (27, 720), (64, 960), (96, 1104)),
        exp2_N=(96, 192, 384, 768), rr_N=384, rr_map="node",
        ids=("R", "X"), suffix=""),
    "fallback": dict(
        jobs=["fb_1node_a", "fb_1node_b", "fb_1node_c", "fb_2nodes", "fb_3nodes"],
        full=24, ranks_1a=(1, 2, 4, 6, 8, 12, 18, 24),
        maps_1c=("rankfile_12+12", "rankfile_8+8+8"),
        shapes={24: ("24x1x1", "6x4x1", "4x3x2"), 72: ("72x1x1", "9x8x1", "6x4x3")},
        strong=(1, 2, 4, 8, 12, 24, 48, 72),
        weak=((1, 240), (8, 480), (24, 692), (48, 872), (72, 998)),
        exp2_N=(72, 144, 288, 576), rr_N=288, rr_map="grid",      # N = 72 x (1, 2, 4, 8), see fallback.sh
        ids=("F", "FX"), suffix="_fb"),
}
EXTRA_EXPS = {"base", "exp2x", "diag96"}     # extra runs, not in the report table
MAP_NAME = {"core": "core", "socket": "socket", "node": "node"}


def config_value(name):
    """reads NAME=... from config.sh (and calibration.env for R1_MLUPS)"""
    text = open(os.path.join(ROOT, "hpc", "config.sh")).read()
    calib = os.path.join(ROOT, "hpc", "calibration.env")
    if os.path.exists(calib):
        text += "\n" + open(calib).read()
    values = re.findall(rf'^{name}="?([^"\s#]*)"?', text, flags=re.M)
    return values[-1] if values else ""


def sweeps_for(n, target=None):
    """same as sweeps_for in config.sh"""
    r1 = config_value("R1_MLUPS")
    if not r1:
        return f"S({n})"
    target = float(target or config_value("TARGET_S"))
    s = int(target * float(r1) * 1e6 / n**3 + 0.5)
    return str(min(max(s, int(config_value("MIN_SWEEPS"))), int(config_value("MAX_SWEEPS"))))


def dims_str(p, dims):
    if dims == "auto":
        return "x".join(map(str, MPI.Compute_dims(p, 3)))
    return dims


def bsub_header(job):
    text = open(os.path.join(ROOT, "hpc", "jobs", job + ".sh")).read()
    get = lambda pat: (re.search(pat, text) or [None, "?"])[1]
    return {"n": get(r"#BSUB -n (\d+)"), "ptile": get(r"span\[ptile=(\d+)\]"),
            "W": get(r"#BSUB -W (\S+)")}


def dry_run(jobs):
    env = dict(os.environ, DRY_RUN="1")
    env.pop("LOCAL", None)
    env.pop("FB_SMOKE", None)          # the plan, never the rehearsal
    runs, extras = [], []
    for job in jobs:
        out = subprocess.run(["bash", os.path.join("hpc", "jobs", job + ".sh")], cwd=ROOT,
                             env=env, capture_output=True, text=True, check=True).stdout
        for line in out.splitlines():
            f = line.split("|")
            if f[0] == "DRYRUN":
                _, name, nodes, ptile, exp, variant, p, mp, dims, n, sweeps, rep = f
                p, nodes, ptile = int(p), int(nodes), int(ptile)
                if mp.startswith("rankfile_"):            # e.g. rankfile_11+11+10
                    used = len(mp.split("_")[1].split("+"))
                    assert sum(map(int, mp.split("_")[1].split("+"))) == p, line
                elif mp in ("node", "grid"):
                    used = min(p, nodes)
                else:
                    used = math.ceil(p / ptile)
                runs.append(dict(job=name, exp=exp, variant=variant, P=p, map=mp,
                                 dims=dims_str(p, dims), N=int(n), nodes=used,
                                 sweeps=sweeps, rep=int(rep)))
            elif f[0] == "DRYCHECK":
                extras.append((f[1], f"correctness check, every split of P = {f[2]}"))
            elif f[0] == "DRYSTREAM":
                extras.append((f[1], f"STREAM {f[2]} {f[3]} threads"))
    return runs, extras


def report_settings(c):
    """the 75 settings from table 'All experiments' in the report (scr/experimental.tex),
    for the node type of campaign c (full = cores per node)"""
    cd = lambda p: dims_str(p, "auto")
    full = c["full"]
    place = lambda p: ("socket", "spread") if p < full else ("core", "block")   # report footnote
    s = []
    for p in c["ranks_1a"]:
        s.append(("1a", "compact", p, cd(p), 960, "core", 1, sweeps_for(960)))
        s.append(("1a", "spread", p, cd(p), 960, "socket", 1, sweeps_for(960)))
    for p in (1, full):
        for n in (16, 32, 64, 128, 256, 512, 768, 1024):
            s.append(("1b", "spread", p, cd(p), n, "socket", 1, sweeps_for(n)))
    for nodes, mp in zip((1, 2, 3), ("socket",) + c["maps_1c"]):
        s.append(("1c", "spread", full, cd(full), 960, mp, nodes, sweeps_for(960)))
    for p, nodes in ((full, 1), (3 * full, 3)):
        for n in c["exp2_N"]:
            for d in c["shapes"][p]:
                s.append(("2", "block", p, d, n, "core", nodes, sweeps_for(n)))
    for d in c["shapes"][3 * full]:
        s.append(("2", "round-robin", 3 * full, d, c["rr_N"], c["rr_map"], 3, sweeps_for(c["rr_N"])))
    for p in c["strong"]:
        mp, pl = place(p)
        s.append(("3 strong", pl, p, cd(p), 960, mp, math.ceil(p / full), sweeps_for(960)))
    for p, n in c["weak"]:
        mp, pl = place(p)
        s.append(("3 weak", pl, p, cd(p), n, mp, math.ceil(p / full), sweeps_for(240)))
    return s


def tex_map(m):
    return "grid rank file" if m == "grid" else m.replace("rankfile_", "rank file ")


def tex_sweeps(s):
    return f"${s.replace('S', 's')}$" if s.startswith("S") else s


def main():
    c = CAMPAIGNS["fallback" if "--fallback" in sys.argv[1:] else "main"]
    sfx = c["suffix"]
    runs, extras = dry_run(c["jobs"])
    repeats = int(config_value("REPEATS"))
    distinct = OrderedDict()
    for r in runs:
        key = (r["P"], r["dims"], r["N"], r["map"], r["nodes"], r["sweeps"])
        if r["exp"] in EXTRA_EXPS:      # never merge an extra run into a report run w same setting
            key = (r["job"], r["exp"], r["variant"]) + key
        distinct.setdefault(key, dict(r, reps=set()))["reps"].add(r["rep"])
    ok = True

    i = x = 0
    for d in distinct.values():
        if d["exp"] == "calib":
            d["id"] = "CAL"
            continue
        if d["exp"] in EXTRA_EXPS:
            x += 1
            d["id"] = f"{c['ids'][1]}{x:02d}"
        else:
            i += 1
            d["id"] = f"{c['ids'][0]}{i:02d}"
        if d["reps"] != set(range(1, repeats + 1)):
            print(f"FAIL repeats {d['id']} {d['exp']} {d['variant']}: {sorted(d['reps'])}")
            ok = False

    settings = report_settings(c)
    covered = []
    for row, place, p, dims, n, mp, nodes, sweeps in settings:
        d = distinct.get((p, dims, n, mp, nodes, sweeps))
        if d is None:
            print(f"FAIL report setting not run: Exp {row} {place} P={p} {dims} N={n} nodes={nodes}")
            ok = False
        covered.append((row, place, p, dims, n, nodes, d))
    used = {id(c[-1]) for c in covered if c[-1] is not None}
    timed = [d for d in distinct.values() if d["exp"] != "calib" and d["exp"] not in EXTRA_EXPS]
    extra = [d for d in distinct.values() if d["exp"] in EXTRA_EXPS]
    for d in timed:
        if id(d) not in used:
            print(f"FAIL run not in the report: {d['id']} {d['exp']} {d['variant']} P={d['P']} N={d['N']}")
            ok = False

    n_timed = sum(len(d["reps"]) for d in timed)
    print(f"report settings: {len(settings)}   distinct timed runs: {len(timed)}   "
          f"timed runs incl. repeats: {n_timed}")
    print(f"extra runs (not in the report table): {len(extra)} distinct, "
          f"{sum(len(d['reps']) for d in extra)} incl. repeats")

    if not ok:                         # verify_runs.py uses runs*.csv as the plan: keep the old one
        print("CHECKS FAILED, files not written")
        sys.exit(1)
    with open(os.path.join(ROOT, "hpc", f"runs{sfx}.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "job", "exp", "variant", "P", "dims", "N", "nodes", "map", "sweeps", "repeats"])
        for d in distinct.values():
            w.writerow([d["id"], d["job"], d["exp"], d["variant"], d["P"], d["dims"], d["N"],
                        d["nodes"], d["map"], d["sweeps"], len(d["reps"])])

    # latex table, runs per job
    lines = []
    for job in c["jobs"]:
        h = bsub_header(job)
        jr = [d for d in distinct.values() if d["job"] == job.replace("00_", "")]
        nodes = math.ceil(int(h["n"]) / int(h["ptile"]))
        lines.append(f"\\subsubsection*{{\\texttt{{{job.replace('_', chr(92) + '_')}.sh}} "
                     f"--- {nodes} node{'s' if nodes > 1 else ''}, "
                     f"\\texttt{{-n {h['n']}}}, \\texttt{{ptile={h['ptile']}}}, \\texttt{{-W {h['W']}}}}}")
        ex = [e for j, e in extras if j == job.replace("00_", "")]
        if ex:
            lines.append("Also: " + "; ".join(sorted(set(
                re.sub(r"STREAM (\w+) \d+ threads", rf"STREAM (\1, 1--{c['full']} threads)", e) for e in ex))) + ".\n")
        lines += ["\\begin{center}\\small", "\\begin{tabular}{@{}lllrlrrlr@{}}", "\\toprule",
                  "Run & Exp. & Variant & $P$ & Split & $N$ & Nodes & \\texttt{-{}-map-by} & Sweeps \\\\",
                  "\\midrule"]
        for d in jr:
            lines.append(f"{d['id']} & {d['exp']} & {d['variant'].replace('_', chr(92) + '_')} & {d['P']} & "
                         f"${d['dims'].replace('x', chr(92) + 'times ')}$ & {d['N']} & {d['nodes']} & "
                         f"{tex_map(d['map'])} & {tex_sweeps(d['sweeps'])} \\\\")
        lines += ["\\bottomrule", "\\end{tabular}", "\\end{center}", ""]
    with open(os.path.join(ROOT, "experiment_plan", f"hpc{sfx}_runs_table.tex"), "w") as f:
        f.write("% generated by hpc/list_runs.py -- do not edit by hand\n" + "\n".join(lines))

    # latex table, coverage
    lines = ["\\begin{longtable}{@{}rllrlrrl@{}}", "\\toprule",
             "\\# & Exp. & Placement & $P$ & Split & $N$ & Nodes & Run \\\\", "\\midrule", "\\endhead"]
    for i, (row, place, p, dims, n, nodes, d) in enumerate(covered, 1):
        run = d["id"] if d else "\\textbf{missing}"
        own_exp = {"1a": "exp1a", "1b": "exp1b", "1c": "exp1c", "2": "exp2",
                   "3 strong": "exp3strong", "3 weak": "exp3weak"}[row]
        if d is not None and d["exp"] != own_exp:
            run += f" (same run as Exp {d['exp'][3:]} {d['variant']})"
        lines.append(f"{i} & {row} & {place} & {p} & ${dims.replace('x', chr(92) + 'times ')}$ & "
                     f"{n} & {nodes} & {run} \\\\")
    lines += ["\\bottomrule", "\\end{longtable}"]
    with open(os.path.join(ROOT, "experiment_plan", f"hpc{sfx}_coverage_table.tex"), "w") as f:
        f.write("% generated by hpc/list_runs.py -- do not edit by hand\n" + "\n".join(lines) + "\n")

    print(f"wrote hpc/runs{sfx}.csv, experiment_plan/hpc{sfx}_runs_table.tex, "
          f"experiment_plan/hpc{sfx}_coverage_table.tex")
    print("ALL CHECKS OK" if ok else "CHECKS FAILED")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
