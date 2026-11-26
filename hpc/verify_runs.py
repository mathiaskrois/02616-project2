"""checks that every finished run did what the plan says (only std lib, runs on the cluster)

    python3 hpc/verify_runs.py [results_dir] [--fallback] [--rehearsal] [--require-all]

compares every .out in results_dir/<job>_<id>/ with the planned runs (hpc/runs.csv, or
hpc/runs_fb.csv with --fallback, both written by list_runs.py):
  - the run printed a CSV line (it finished)
  - P, split, N, sweeps and repeat are as planned (--rehearsal: sweeps are 2, only 1 repeat)
  - the CPU model is the planned one
  - placement, from the PLACEMENT table: node and core of EVERY rank must be the expected one
      compact/block (--map-by core): rank r on node r // cores_per_node, core r % cores_per_node
      spread (--map-by socket, 1 node): rank r on core r // 2 + cores_per_socket * (r % 2)
      round robin (--map-by node): rank r on node r mod #nodes, cores 0..k-1 on every node
      rank file A+B+..: A ranks on node 1, B on node 2, .., sockets alternating on every node
      grid rank file: rank w coords (x, y, z) on node (x+y+z) mod #nodes, sockets alternating
    exp 2 round robin (report runs): every pair of neighbouring ranks must be on different nodes
  - warm-up as planned, every repeat exactly once, CPU model of every node (lscpu_<host>.txt)
  - the correctness check of each job (check_parallel_P*.txt) ended w "ALL OK"
  - STREAM: all files of the Exp. 1a job have a Triad result; in the fallback also that every
    thread ran on its planned core (OMP_DISPLAY_AFFINITY lines)
  - no failures.txt
planned runs without output, or w fewer repeats than planned (a job still running), are listed as
notes; they are errors only with --require-all
exit 1 if anything is wrong
"""
import csv
import glob
import os
import re
import sys
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# cores per socket of the node types (core id // per_socket = socket, as in lscpu NUMA nodes)
MODELS = {"main": ("Gold 6226R", 16, 32), "fallback": ("E5-2650 v4", 12, 24)}
CHECKS = {"main": {"setup": 32, "two_nodes": 64, "three_nodes": 96},           # job -> P of its check
          "fallback": {"fb_1node_a": 24, "fb_1node_b": 24, "fb_1node_c": 24, "fb_2nodes": 48,
                       "fb_3nodes": 72}}
STREAM_JOB = {"main": ("exp1a_ranks", (1, 2, 4, 8, 12, 16, 24, 32)),
              "fallback": ("fb_1node_a", (1, 2, 4, 6, 8, 12, 18, 24))}
FLAGS = {"--fallback", "--rehearsal", "--require-all"}
PLACE_RE = re.compile(r"^PLACEMENT\s+(\d+)\s+(\S+)\s+\((.*?)\)\s+\(.*?\)\s+\(.*?\)\s+(\S+)")


def planned(fallback):
    path = os.path.join(ROOT, "hpc", "runs_fb.csv" if fallback else "runs.csv")
    plan = {}
    for r in csv.DictReader(open(path)):
        if r["exp"] == "calib":
            continue
        plan[(r["exp"], r["variant"], int(r["P"]), int(r["N"]))] = r
    return plan


def parse_out(path):
    run = {"path": path, "placement": [], "csv": None, "cmd": "", "model": ""}
    header = None
    for line in open(path, errors="replace"):
        if line.startswith("# mpirun") or line.startswith("# env -u"):
            run["cmd"] = line[2:].strip()
        elif line.startswith("# lscpu: Model name:"):
            run["model"] = line.split(":", 2)[2].strip()
        elif line.startswith("PLACEMENT "):
            m = PLACE_RE.match(line)
            if m:
                coords = tuple(int(x) for x in m[3].split(","))
                run["placement"].append((int(m[1]), m[2], m[4], coords))
        elif line.startswith("CSV_HEADER,"):
            header = line.strip().split(",")[1:]
        elif line.startswith("CSV,") and header:
            run["csv"] = dict(zip(header, line.strip().split(",")[1:]))
    return run


def neighbours_off_node(pl):
    """share of neighbouring rank pairs (coords differ by 1 in one axis) on different nodes"""
    host = {c: h for _, h, _, c in pl}
    pairs = cross = 0
    for c, h in host.items():
        for axis in range(3):
            n = list(c)
            n[axis] += 1
            if tuple(n) in host:
                pairs += 1
                cross += host[tuple(n)] != h
    return cross / pairs if pairs else 1.0


def check_placement(run, plan_row, per_socket, per_node):
    """list of problems with where the ranks ran (node and core of every rank)"""
    pl = sorted(run["placement"])
    P, nodes, mp = int(plan_row["P"]), int(plan_row["nodes"]), plan_row["map"]
    if len(pl) != P or [r for r, *_ in pl] != list(range(P)):
        return [f"PLACEMENT has ranks {len(pl)}, expected 0..{P - 1}"]
    if not all(c.isdigit() for _, _, c, _ in pl):
        return [f"a rank is bound to more than one core: {sorted({c for _, _, c, _ in pl if not c.isdigit()})}"]
    hosts = [h for _, h, _, _ in pl]
    cores = [int(c) for _, _, c, _ in pl]
    order = list(dict.fromkeys(hosts))               # nodes in order of their first rank
    errs = []
    if len(set(zip(hosts, cores))) != P:
        errs.append("two ranks on the same core")
    if len(order) != nodes:
        errs.append(f"{len(order)} nodes used, planned {nodes}")
    spread_core = lambda j: (j % 2) * per_socket + j // 2      # alternate sockets
    expect = []                                       # (node index, core) per rank, None = any
    if mp == "core":                                  # compact / block
        expect = [(r // per_node, r % per_node) for r in range(P)]
    elif mp == "socket":                              # spread, one node
        expect = [(0, spread_core(r)) for r in range(P)]
    elif mp == "node":                                # round robin
        expect = [(r % nodes, None) for r in range(P)]
        for k, h in enumerate(order):
            got = sorted(c for hh, c in zip(hosts, cores) if hh == h)
            if got != list(range(len(got))):
                errs.append(f"{h}: cores {got} are not 0..{len(got) - 1}")
    elif mp.startswith("rankfile_"):
        parts = [int(x) for x in mp.split("_")[1].split("+")]
        for k, n in enumerate(parts):
            expect += [(k, spread_core(j)) for j in range(n)]
    elif mp == "grid":
        count = Counter()
        for _, _, _, c in pl:
            k = sum(c) % nodes
            expect.append((k, spread_core(count[k])))
            count[k] += 1
    else:
        return errs + [f"unknown map {mp}"]
    if len(expect) != P:
        return errs + [f"plan has {len(expect)} ranks for map {mp}, run has {P}"]
    wrong = []
    for r, (k, core) in enumerate(expect):
        want_host = order[k] if k < len(order) else f"node {k + 1}"
        if hosts[r] != want_host or (core is not None and cores[r] != core):
            wrong.append(f"rank {r} on {hosts[r]} core {cores[r]}, expected {want_host} core "
                         f"{'any' if core is None else core}")
    if wrong:
        errs.append(f"{len(wrong)} ranks misplaced, e.g. " + "; ".join(wrong[:3]))
    return errs


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = {a for a in sys.argv[1:] if a.startswith("--")}
    if flags - FLAGS or len(args) > 1:
        sys.exit(f"unknown arguments {sorted(flags - FLAGS) or args[1:]}; usage: see the top of this file")
    fallback, rehearsal = "--fallback" in flags, "--rehearsal" in flags
    results = args[0] if args else os.path.join(ROOT, "results_fb" if fallback else "results")
    if not glob.glob(os.path.join(results, "*", "*.out")):
        sys.exit(f"FAIL: no run outputs in {results}")
    campaign = "fallback" if fallback else "main"
    model, per_socket, per_node = MODELS["fallback" if fallback else "main"]
    plan = planned(fallback)
    repeats = 1 if rehearsal else 3

    warmup = "1" if rehearsal else "3"             # see FB_SMOKE in hpc/fallback.sh
    bad, good, seen = 0, 0, defaultdict(Counter)
    outs = sorted(glob.glob(os.path.join(results, "*", "*.out")))
    for path in outs:
        rel = os.path.relpath(path, results)
        run = parse_out(path)
        c = run["csv"]
        if c is None:
            print(f"FAIL {rel}: no CSV line (run did not finish)")
            bad += 1
            continue
        if c["label"].startswith("calib"):
            continue
        parts = c["label"].split(":")
        if len(parts) != 3 or not re.fullmatch(r"r\d+", parts[2]):
            print(f"FAIL {rel}: label '{c['label']}' is not exp:variant:rN")
            bad += 1
            continue
        exp, variant, rep = parts
        key = (exp, variant, int(c["P"]), int(c["N"]))
        p = plan.get(key)
        if p is None:
            print(f"FAIL {rel}: not a planned run {key}")
            bad += 1
            continue
        errs = []
        dims = f"{c['dx']}x{c['dy']}x{c['dz']}"
        if dims != p["dims"]:
            errs.append(f"split {dims}, planned {p['dims']}")
        if not rehearsal and c["sweeps"] != p["sweeps"]:
            errs.append(f"{c['sweeps']} sweeps, planned {p['sweeps']}")
        if rehearsal and c["sweeps"] != "2":
            errs.append(f"{c['sweeps']} sweeps in a rehearsal (expected 2)")
        if c["warmup"] != warmup:
            errs.append(f"warm-up {c['warmup']}, expected {warmup}")
        if int(c["nodes"]) != int(p["nodes"]):
            errs.append(f"CSV says {c['nodes']} nodes, planned {p['nodes']}")
        if model not in run["model"]:
            errs.append(f"CPU '{run['model']}', expected {model}")
        if (p["map"].startswith("rankfile_") or p["map"] == "grid") and \
                "env -u LSB_AFFINITY_HOSTFILE" not in run["cmd"]:
            errs.append("rank file run without 'env -u LSB_AFFINITY_HOSTFILE'")
        if not p["map"].startswith("rankfile_") and p["map"] != "grid" and \
                f"--map-by {p['map']} " not in run["cmd"]:
            errs.append(f"command does not use --map-by {p['map']}")
        errs += check_placement(run, p, per_socket, per_node)
        if exp == "exp2" and variant.endswith("_rr") and run["placement"]:
            off = neighbours_off_node(run["placement"])
            if off < 1:
                errs.append(f"round robin: only {100 * off:.0f} % of neighbour pairs on different nodes")
        if errs:
            print(f"FAIL {rel}: " + "; ".join(errs))
            bad += 1
        else:
            good += 1
        seen[key][rep] += 1

    for path in glob.glob(os.path.join(results, "*", "lscpu_*.txt")):
        name = [l for l in open(path, errors="replace") if l.startswith("Model name:")]
        if not name or model not in name[0]:
            print(f"FAIL {os.path.relpath(path, results)}: CPU is not {model}")
            bad += 1

    jobdirs = {os.path.basename(d).rsplit("_", 1)[0]: d for d in glob.glob(os.path.join(results, "*_*"))
               if os.path.isdir(d)}
    for job, p_check in CHECKS[campaign].items():
        if job in jobdirs:
            f = os.path.join(jobdirs[job], f"check_parallel_P{p_check}.txt")
            if not os.path.exists(f) or "ALL OK" not in [l.strip() for l in open(f, errors="replace")]:
                print(f"FAIL {os.path.relpath(f, results)}: correctness check missing or not ALL OK")
                bad += 1
    job, threads = STREAM_JOB[campaign]
    if job in jobdirs:
        for bind in ("close", "spread"):
            for t in threads:
                f = os.path.join(jobdirs[job], f"stream_{bind}_t{t}.txt")
                text = open(f, errors="replace").read() if os.path.exists(f) else ""
                if "\nTriad:" not in "\n" + text:
                    print(f"FAIL {os.path.relpath(f, results)}: STREAM result missing")
                    bad += 1
                    continue
                if not fallback:
                    continue
                got = {int(m[1]): m[2] for m in re.finditer(r"level 1 thread (\d+) affinity (\S+)", text)}
                want = {j: str((j % 2) * per_socket + j // 2 if bind == "spread" else j) for j in range(t)}
                if got != want:
                    print(f"FAIL {os.path.relpath(f, results)}: threads on cores {got or 'not logged'}, "
                          f"expected {want}")
                    bad += 1

    for path in glob.glob(os.path.join(results, "*", "failures.txt")):
        if os.path.getsize(path):
            print(f"FAIL {os.path.relpath(path, results)}:\n" + open(path).read().rstrip())
            bad += 1

    missing, partial = [], []
    want = {f"r{i}" for i in range(1, repeats + 1)}
    for key, p in plan.items():
        reps = seen.get(key, Counter())
        if not reps:
            missing.append((p["job"], key))
            continue
        if set(reps) - want or any(n > 1 for n in reps.values()):
            print(f"FAIL {p['job']}: {key} has repeats {dict(reps)}, expected each of {sorted(want)} once")
            bad += 1
        elif set(reps) != want:
            partial.append((p["job"], key, sorted(reps)))
    for job, key, reps in partial:
        print(f"{'FAIL' if '--require-all' in flags else 'note'}: {job}: {key} has repeats {reps} so far, "
              f"planned {repeats}")
    if "--require-all" in flags:
        bad += len(partial)
    by_job = Counter(job for job, _ in missing)
    for job, n in sorted(by_job.items()):
        print(f"{'FAIL' if '--require-all' in flags else 'note'}: {job}: {n} planned runs have no output yet")
    if "--require-all" in flags:
        bad += len(missing)

    print(f"{len(outs)} output files, {good} runs as planned, {len(plan) - len(missing)} of "
          f"{len(plan)} planned settings present, {bad} problems")
    print("ALL OK" if bad == 0 else "PROBLEMS FOUND")
    sys.exit(0 if bad == 0 else 1)


if __name__ == "__main__":
    main()
