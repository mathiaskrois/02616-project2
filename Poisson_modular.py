"""3D Poisson problem solved with Jacobi iterations (sequential version).

    -laplace(u) = f  on [-1, 1]^3,  u = 0 on the boundary
    f = 3*pi^2 sin(pi x) sin(pi y) sin(pi z),  exact u = sin(pi x) sin(pi y) sin(pi z)
"""
import argparse
import time

import numpy as np


# Run-time parameters -------------------------------------------------------
def parse_args():
    parser = argparse.ArgumentParser(description="3D Poisson, Jacobi")
    parser.add_argument("--N", type=int, default=20, help="interior points per dimension")
    parser.add_argument("--max_iter", type=int, default=1000, help="max Jacobi sweeps")
    parser.add_argument("--tol", type=float, default=1e-6,
                        help="stop when max change < tol (0 = never check)")
    args = parser.parse_args()
    if args.N < 1 or args.max_iter < 1:
        parser.error("--N and --max_iter must be at least 1")
    return args


#  Allocate memory -------------------------------------------------------
def allocate_fields(N):
    """Arrays of shape (N+2)^3: N interior points + 1 boundary layer on each side."""
    shape = (N + 2, N + 2, N + 2)
    U = np.zeros(shape)
    Unew = np.zeros(shape)
    F = np.zeros(shape)
    return U, Unew, F


# Initialize fields --------------------------------------------------------
def grid(N):
    """Coordinates of all (N+2)^3 grid points, boundaries included."""
    x = np.linspace(-1, 1, N + 2)
    return np.meshgrid(x, x, x, indexing="ij")


def fill_F(F, N):
    """Source term f = 3 pi^2 sin(pi x) sin(pi y) sin(pi z)."""
    X, Y, Z = grid(N)
    F[:] = 3 * np.pi**2 * np.sin(np.pi * X) * np.sin(np.pi * Y) * np.sin(np.pi * Z)


def initialize_fields(U, Unew, F, N):
    """Initial guess u = 0, Dirichlet boundary u = 0, fill f. Returns grid spacing h."""
    U[:] = 0.0      # initial guess and boundary values
    Unew[:] = 0.0   # boundary layer of Unew must hold the same boundary values
    fill_F(F, N)
    return 2.0 / (N + 1)


# Jacobi iterator -----------------------------------------------------------
def jacobi_step(U, Unew, F, h):
    """One Jacobi sweep of the 7-point stencil, writes into Unew."""
    Unew[1:-1, 1:-1, 1:-1] = (1 / 6) * (
          U[ :-2, 1:-1, 1:-1] + U[2:  , 1:-1, 1:-1]   # x-1, x+1
        + U[1:-1,  :-2, 1:-1] + U[1:-1, 2:  , 1:-1]   # y-1, y+1
        + U[1:-1, 1:-1,  :-2] + U[1:-1, 1:-1, 2:  ]   # z-1, z+1
        + h**2 * F[1:-1, 1:-1, 1:-1]
    )


def jacobi(U, Unew, F, h, max_iter, tol):
    """Iterate until max|U_new - U_old| < tol or max_iter sweeps.

    tol <= 0 disables the convergence check (fixed number of sweeps, for timing).
    Returns (U, sweeps, elapsed_seconds).
    """
    start = time.perf_counter()
    for it in range(max_iter):
        jacobi_step(U, Unew, F, h)
        if tol > 0:
            diff = np.max(np.abs(Unew - U))
        U, Unew = Unew, U          # swap references, no copy
        if tol > 0 and diff < tol:
            print(f"Converged after {it + 1} iterations.")
            break
    else:
        if tol > 0:
            print(f"WARNING: did not converge after {max_iter} iterations (tol={tol})")
    elapsed = time.perf_counter() - start
    return U, it + 1, elapsed


# Results -------------------------------------------------------------------
def exact_solution(N):
    X, Y, Z = grid(N)
    return np.sin(np.pi * X) * np.sin(np.pi * Y) * np.sin(np.pi * Z)


def report(U, N, sweeps, elapsed):
    mlups = N**3 * sweeps / elapsed / 1e6
    error = np.max(np.abs(U - exact_solution(N)))
    print(f"N = {N}, sweeps = {sweeps}")
    print(f"Elapsed time: {elapsed:.3f} s")
    print(f"Performance: {mlups:.1f} Mlup/s")
    print(f"Max error vs exact solution: {error:.3e}")


if __name__ == "__main__":
    args = parse_args()                                                  
    U, Unew, F = allocate_fields(args.N)                                 
    h = initialize_fields(U, Unew, F, args.N)                            
    U, sweeps, elapsed = jacobi(U, Unew, F, h, args.max_iter, args.tol)  
    report(U, args.N, sweeps, elapsed)                                   
