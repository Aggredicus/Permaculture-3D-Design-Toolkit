"""Control-based camera recovery. Supply undistorted pixel coordinates."""
import numpy as np


def project(P, xyz):
    uvw = np.asarray(xyz) @ P[:, :3].T + P[:, 3]
    with np.errstate(divide='ignore', invalid='ignore'):
        return uvw[..., :2] / uvw[..., 2:], uvw[..., 2]


def normalize(p):
    center = p.mean(axis=0)
    sigma = np.linalg.norm(p-center, axis=1).mean()
    if sigma < 1e-10:
        raise ValueError('coincident points')
    transform = np.eye(p.shape[1]+1)
    transform[:-1, :-1] /= sigma
    transform[:-1, -1] = -center / sigma
    return (p-center)/sigma, transform


def camera(world, pixels):
    """Normalized DLT. Returns projection, optical center and per-control error."""
    x, u = np.asarray(world, float), np.asarray(pixels, float)
    n = len(x)
    if not 6 <= n <= 10000 or x.shape != (n, 3) or u.shape != (n, 2):
        raise ValueError('need at least six 3D/2D pairs')
    x0, a = normalize(x)
    u0, b = normalize(u)
    h = np.column_stack((x0, np.ones(n)))
    zero = np.zeros_like(h)
    A = np.vstack((np.hstack((h, zero, -u0[:, :1]*h)), np.hstack((zero, h, -u0[:, 1:]*h))))
    _, d, v = np.linalg.svd(A, full_matrices=False)
    if d[-2] < 1e-9*d[0]:
        raise ValueError('degenerate controls, vary height and position')
    P = np.linalg.solve(b, v[-1].reshape(3, 4) @ a)
    P /= np.linalg.norm(P[2, :3])
    if np.linalg.det(P[:, :3]) < 0:
        P *= -1
    reproj, depth = project(P, x)
    if np.any(depth <= 0):
        raise ValueError('control behind camera')
    return P, np.linalg.solve(P[:, :3], -P[:, 3]), np.linalg.norm(reproj-u, axis=1)
