import argparse
import os
import sys
from mpi4py import MPI

import numpy as np


# Run-time parameters -------------------------------------------------------
def parse_args():
    parser = argparse.ArgumentParser(description="3D Poisson, Jacobi")
    parser.add_argument("--N", type=int, default=20, help="interior points per dimension")
    parser.add_argument("--max_iter", type=int, default=1000, help="max Jacobi sweeps")
    parser.add_argument("--tol", type=float, default=1e-6,
                        help="stop when max change < tol (0 = never check)")
    parser.add_argument("--dims", type=int, nargs=3, default=None,
                        help="ranks per direction, e.g. 4 2 1 (default: MPI.Compute_dims)")
    parser.add_argument("--warmup", type=int, default=0,
                        help="untimed warm-up sweeps before the timed run (fields are reset afterwards)")
    parser.add_argument("--label", type=str, default="",
                        help="free text copied into the CSV line, e.g. exp1a_compact")
    parser.add_argument("--no_placement", action="store_true",
                        help="do not print the per-rank placement table")
    args = parser.parse_args()
    if args.N < 1 or args.max_iter < 1 or args.warmup < 0:
        parser.error("--N and --max_iter must be at least 1, --warmup at least 0")
    return args


def check_dims(comm, dims, N):
    """check that the split works with N and the number of ranks"""
    error = None
    if len(dims) != 3 or any(p < 1 for p in dims):
        error = f"--dims must be three positive integers, got {dims}"
    elif dims[0] * dims[1] * dims[2] != comm.size:
        error = (f"--dims {dims[0]} {dims[1]} {dims[2]} gives {dims[0] * dims[1] * dims[2]} ranks, "
                 f"but mpirun started {comm.size}")
    elif N < max(dims):
        error = f"N = {N} is smaller than the largest split {max(dims)}: some ranks would get no points"
    if error is not None:
        if comm.rank == 0:
            print(f"ERROR: {error}", file=sys.stderr, flush=True)
        sys.exit(1)        # all ranks get the same error so they all exit


def print_placement(cart, starts, n_locals):
    """rank 0 prints host, coords, block and cores for every rank
    (so we can check the placement afterwards)"""
    try:
        cores = sorted(os.sched_getaffinity(0))   # Linux only
        cores = ",".join(map(str, cores)) if len(cores) <= 4 else f"{cores[0]}..{cores[-1]} ({len(cores)})"
    except AttributeError:
        cores = "n/a"
    me = (cart.rank, MPI.Get_processor_name(), tuple(cart.Get_coords(cart.rank)),
          tuple(starts), tuple(n_locals), cores)
    rows = cart.gather(me, root=0)
    if cart.rank == 0:
        print("PLACEMENT rank host coords start n_local cores")
        for r, host, c, s, n, cpu in rows:
            print(f"PLACEMENT {r:4d} {host} {c} {s} {n} {cpu}")
        print(flush=True)


#  Allocate memory -------------------------------------------------------
def allocate_fields(N, n_locals):
    """local arrays, own points + 1 halo layer on each side"""
    shape = (n_locals[0] + 2, n_locals[1] + 2, n_locals[2] + 2)
    U = np.zeros(shape)
    Unew = np.zeros(shape)
    F = np.zeros(shape)
    return U, Unew, F


# Initialize fields --------------------------------------------------------
def grid(N, starts, n_locals):
    """global coords of the local points (incl padding)
    sparse=True so we dont make the full 3d arrays
    """
    x_all = np.linspace(-1, 1, N + 2) # global coordinates
    x = x_all[starts[0] : starts[0] + n_locals[0] + 2]
    y = x_all[starts[1] : starts[1] + n_locals[1] + 2]
    z = x_all[starts[2] : starts[2] + n_locals[2] + 2]

    return np.meshgrid(x, y, z, indexing="ij", sparse=True)


def fill_F(F, N, starts, n_locals):
    """f = 3 pi^2 sin(pi x) sin(pi y) sin(pi z)"""
    X, Y, Z = grid(N, starts, n_locals)
    F[:] = 3 * np.pi**2 * np.sin(np.pi * X) * np.sin(np.pi * Y) * np.sin(np.pi * Z)


def initialize_fields(U, Unew, F, N, starts, n_locals):
    """u = 0 everywhere (also boundary), fill f, returns h"""
    U[:] = 0.0      # initial guess and boundary values
    Unew[:] = 0.0   # Unew needs the boundary too
    fill_F(F, N, starts, n_locals)
    return 2.0 / (N + 1)


def face(U, d, i):
    """Plane number i of U along direction d (0 = x, 1 = y, 2 = z).
    just a helper function for the halo exchange function"""
    if d == 0:
        return U[i, :, :]
    if d == 1:
        return U[:, i, :]
    return U[:, :, i]


def make_halo_buffers(n_locals):
    """send/recv buffers for the y and z faces, made once and reused every sweep.
    x faces dont need buffers (see exchange_halos)"""
    shape = [n + 2 for n in n_locals]
    bufs = [None]
    for d in (1, 2):
        face_shape = tuple(s for i, s in enumerate(shape) if i != d)
        bufs.append({name: np.empty(face_shape)
                     for name in ("send_left", "send_right", "recv_left", "recv_right")})
    return bufs


def exchange_halos(cart, U, n_locals, lefts, rights, bufs):
    """halo exchange in x, y and z.

    x faces are contiguous (C order) so we send/recv directly in U, no copy.
    y and z faces are strided so they are copied to the buffers first and back after"""
    for d in range(3):
        n = n_locals[d]
        left, right = lefts[d], rights[d]

        if d == 0:
            # views of U. recv from PROC_NULL does nothing so the boundary stays 0
            send_right, send_left = U[n], U[1]
            recv_left, recv_right = U[0], U[n + 1]
        else:
            b = bufs[d]
            send_right, send_left = b["send_right"], b["send_left"]
            recv_left, recv_right = b["recv_left"], b["recv_right"]
            send_right[...] = face(U, d, n)   # last own face
            send_left[...]  = face(U, d, 1)   # first own face

        reqs = [
            cart.Isend(send_right, dest=right),
            cart.Isend(send_left,  dest=left),
            cart.Irecv(recv_left,  source=left),
            cart.Irecv(recv_right, source=right),
        ]
        MPI.Request.Waitall(reqs)

        if d != 0:
            # only copy if there is a neighbour. at the edge (PROC_NULL) nothing
            # is received and recv_* has old data, boundary has to stay 0
            if left != MPI.PROC_NULL:
                face(U, d, 0)[...] = recv_left
            if right != MPI.PROC_NULL:
                face(U, d, n + 1)[...] = recv_right


# Jacobi iterator -----------------------------------------------------------
def jacobi_step(U, Unew, F, h):
    """one jacobi sweep (7 point stencil) into Unew"""
    Unew[1:-1, 1:-1, 1:-1] = (1 / 6) * (
          U[ :-2, 1:-1, 1:-1] + U[2:  , 1:-1, 1:-1]   # x-1, x+1
        + U[1:-1,  :-2, 1:-1] + U[1:-1, 2:  , 1:-1]   # y-1, y+1
        + U[1:-1, 1:-1,  :-2] + U[1:-1, 1:-1, 2:  ]   # z-1, z+1
        + h**2 * F[1:-1, 1:-1, 1:-1]
    )


def local_range(N, P, coord):
    """ Input: N = global number of interior points along one dimension
               P = number of ranks along that dimension
    Return (start, n_local): which global interior indices this rank owns along one dimension."""

    n_local = N // P
    remainder = N % P
    start = coord * n_local + min(coord, remainder)   # uses the base size, before the +1 below
    if coord < remainder:
        n_local += 1
    return start, n_local


def jacobi(U, Unew, F, h, max_iter, tol, lefts, rights, n_locals, cart):
    """jacobi until max|Unew - U| < tol or max_iter

    tol <= 0 -> no convergence check (fixed sweeps, for timing)
    returns U, sweeps, elapsed, t_exchange, t_compute
    """
    bufs = make_halo_buffers(n_locals)   # outside timed loop

    cart.Barrier()                 # sync before timing
    start = MPI.Wtime()
    t_exchange = 0.0
    t_compute = 0.0

    for it in range(max_iter):

        t0 = MPI.Wtime()
        exchange_halos(cart, U, n_locals, lefts, rights, bufs)
        t1 = MPI.Wtime()
        jacobi_step(U, Unew, F, h)
        t2 = MPI.Wtime()
        t_exchange += t1 - t0
        t_compute  += t2 - t1

        if tol > 0:
            # only own points, the halo is from another sweep
            diff = np.max(np.abs(Unew[1:-1, 1:-1, 1:-1] - U[1:-1, 1:-1, 1:-1]))
            diff = cart.allreduce(diff, op=MPI.MAX) # every rank passes it own diff and every rank gets back the same number, the biggest diff.

        U, Unew = Unew, U # swap references, no copy

        if tol > 0 and diff < tol:
            if cart.rank == 0:
                print(f"Converged after {it + 1} iterations.")
            break
    else:
        if tol > 0 and cart.rank == 0:
            print(f"WARNING: did not converge after {max_iter} iterations (tol={tol})")
    elapsed = MPI.Wtime() - start
    return U, it + 1, elapsed, t_exchange, t_compute


# Results -------------------------------------------------------------------
def exact_solution(N, starts, n_locals):
    X, Y, Z = grid(N, starts, n_locals)
    return np.sin(np.pi * X) * np.sin(np.pi * Y) * np.sin(np.pi * Z)


CSV_COLUMNS = ("label,jobid,P,dx,dy,dz,nodes,N,sweeps,warmup,tol,"
               "elapsed_s,exchange_s,compute_s,mlups,max_points_per_rank,max_error")


def report(U, N, sweeps, elapsed, starts, n_locals, cart, t_exchange, t_compute, args):
    """prints results + one CSV line (grep '^CSV,' *.out).
    times are from the slowest rank. exchange and compute are maxed separately
    so they dont have to add up to elapsed"""
    elapsed = cart.allreduce(elapsed, op=MPI.MAX)
    t_exchange = cart.allreduce(t_exchange, op=MPI.MAX)
    t_compute = cart.allreduce(t_compute, op=MPI.MAX)
    # biggest block, for weak scaling when N doesnt split evenly
    max_points = cart.allreduce(n_locals[0] * n_locals[1] * n_locals[2], op=MPI.MAX)
    hosts = cart.gather(MPI.Get_processor_name(), root=0)

    mlups = N**3 * sweeps / elapsed / 1e6
    # only own points (not halo)
    error = np.max(np.abs(U[1:-1, 1:-1, 1:-1]
                          - exact_solution(N, starts, n_locals)[1:-1, 1:-1, 1:-1]))
    error = cart.allreduce(error, op=MPI.MAX)

    if cart.rank == 0:
        dims = cart.dims
        nodes = len(set(hosts))
        print(f"P = {cart.size}, dims = {dims[0]}x{dims[1]}x{dims[2]}, nodes = {nodes}")
        print(f"N = {N}, sweeps = {sweeps}")
        print(f"Elapsed time: {elapsed:.3f} s")
        print(f"  exchange: {t_exchange:.3f} s, compute: {t_compute:.3f} s")
        print(f"Performance: {mlups:.1f} Mlup/s")
        print(f"Max error vs exact solution: {error:.3e}")
        jobid = os.environ.get("LSB_JOBID", "")
        print(f"CSV_HEADER,{CSV_COLUMNS}")
        print(f"CSV,{args.label},{jobid},{cart.size},{dims[0]},{dims[1]},{dims[2]},{nodes},"
              f"{N},{sweeps},{args.warmup},{args.tol},"
              f"{elapsed:.6f},{t_exchange:.6f},{t_compute:.6f},{mlups:.3f},{max_points},{error:.6e}",
              flush=True)


if __name__ == "__main__":
    args = parse_args()

    comm = MPI.COMM_WORLD
    if args.dims is None:
        dims = MPI.Compute_dims(comm.size, 3)
    else:
        dims = args.dims
    check_dims(comm, dims, args.N)

    # fx for 8 ranks total
    # slabs = [8, 1, 1]
    # pencils = [4, 2, 1]
    # cubes = [2, 2, 2]

    cart = comm.Create_cart(dims, periods = [False, False, False])
    coords = cart.Get_coords(cart.rank)

    lefts, rights = [], []
    for d in range(3):
        k, j = cart.Shift(d, 1)
        lefts.append(k)
        rights.append(j)

    starts, n_locals = [], []
    for d in range(3):
        s, n = local_range(args.N, dims[d], coords[d]) # dims[d] is how many ranks share this direction and coord is the position in this direction
        starts.append(s)
        n_locals.append(n)

    if not args.no_placement:
        print_placement(cart, starts, n_locals)

    U, Unew, F = allocate_fields(args.N, n_locals)
    h = initialize_fields(U, Unew, F, args.N, starts, n_locals)

    if args.warmup > 0:
        # warmup (not timed), then reset fields
        jacobi(U, Unew, F, h, args.warmup, 0, lefts, rights, n_locals, cart)
        h = initialize_fields(U, Unew, F, args.N, starts, n_locals)

    U, sweeps, elapsed, t_exchange, t_compute = jacobi(U, Unew, F, h, args.max_iter, args.tol, lefts, rights, n_locals, cart)

    report(U, args.N, sweeps, elapsed, starts, n_locals, cart, t_exchange, t_compute, args)
