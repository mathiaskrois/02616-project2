"""Correctness check: Poisson_parallel must give exactly the same field as Poisson_modular.

Run with any number of ranks, e.g.
    mpirun -n 8  python check_parallel.py
    mpirun -n 32 python check_parallel.py --sweeps 20

For the given P it tries every way to split the grid into dx*dy*dz = P blocks
(slabs, pencils and cubes, along every axis), on a grid size that divides evenly
and one that does not, with a fixed number of sweeps (tol = 0) and once with the
convergence check on. Each parallel result is gathered on rank 0 and compared
point by point with the sequential code. Prints one line per case and exits
with code 1 if any case differs.
"""
import argparse
import contextlib
import io
import sys

import numpy as np
from mpi4py import MPI

import Poisson_modular as seq
import Poisson_parallel as par


def all_splits(P):
    """Every (dx, dy, dz) with dx*dy*dz == P."""
    return [(a, b, P // (a * b))
            for a in range(1, P + 1) if P % a == 0
            for b in range(1, P // a + 1) if (P // a) % b == 0]


def run_parallel(world, dims, N, sweeps, tol):
    """Run the parallel solver on a cart with this split; rank 0 gets the global field."""
    cart = world.Create_cart(list(dims), periods=[False, False, False])
    coords = cart.Get_coords(cart.rank)
    lefts, rights, starts, n_locals = [], [], [], []
    for d in range(3):
        left, right = cart.Shift(d, 1)
        lefts.append(left)
        rights.append(right)
        s, n = par.local_range(N, dims[d], coords[d])
        starts.append(s)
        n_locals.append(n)

    U, Unew, F = par.allocate_fields(N, n_locals)
    h = par.initialize_fields(U, Unew, F, N, starts, n_locals)
    with contextlib.redirect_stdout(io.StringIO()):          # hide "Converged after ..."
        U, iters, *_ = par.jacobi(U, Unew, F, h, sweeps, tol, lefts, rights, n_locals, cart)

    pieces = cart.gather((starts, n_locals, U[1:-1, 1:-1, 1:-1].copy()), root=0)
    cart.Free()
    if world.rank != 0:
        return None, iters
    G = np.zeros((N + 2,) * 3)
    for s, n, block in pieces:
        G[1 + s[0]:1 + s[0] + n[0],
          1 + s[1]:1 + s[1] + n[1],
          1 + s[2]:1 + s[2] + n[2]] = block
    return G, iters


def run_sequential(N, sweeps, tol):
    U, Unew, F = seq.allocate_fields(N)
    h = seq.initialize_fields(U, Unew, F, N)
    with contextlib.redirect_stdout(io.StringIO()):
        U, iters, _ = seq.jacobi(U, Unew, F, h, sweeps, tol)
    return U, iters


def main():
    parser = argparse.ArgumentParser(description="parallel vs sequential check")
    parser.add_argument("--sweeps", type=int, default=50, help="sweeps for the tol = 0 cases")
    parser.add_argument("--tol", type=float, default=1e-6, help="tolerance for the converging case")
    args = parser.parse_args()

    world = MPI.COMM_WORLD
    P = world.size
    splits = all_splits(P)
    # smallest grid every split can handle, one even and one uneven size
    base = max(24, max(max(s) for s in splits))
    N_even = base + (-base) % P                              # divisible by P, so by every split
    N_odd = N_even + 1
    cases = [(N_even, args.sweeps, 0.0), (N_odd, args.sweeps, 0.0), (min(N_odd, 31), 10000, args.tol)]

    reference = {}
    failures = 0
    if world.rank == 0:
        print(f"Checking P = {P}: {len(splits)} splits x {len(cases)} cases")
    for N, sweeps, tol in cases:
        if world.rank == 0:
            reference[(N, tol)] = run_sequential(N, sweeps, tol)
        for dims in splits:
            if N < max(dims):
                continue                                     # some ranks would get no points
            G, iters = run_parallel(world, dims, N, sweeps, tol)
            if world.rank == 0:
                U_seq, iters_seq = reference[(N, tol)]
                diff = np.max(np.abs(G - U_seq))
                ok = diff == 0.0 and iters == iters_seq
                failures += not ok
                print(f"{'OK  ' if ok else 'FAIL'} dims = {dims[0]:3d} x {dims[1]:3d} x {dims[2]:3d}"
                      f"  N = {N:4d}  tol = {tol:g}  iterations par/seq = {iters}/{iters_seq}"
                      f"  max|par - seq| = {diff:.1e}", flush=True)

    failures = world.bcast(failures, root=0)
    if world.rank == 0:
        print("ALL OK" if failures == 0 else f"{failures} case(s) FAILED")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
