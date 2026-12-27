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


def stereo(left, right, focal_px, baseline_m, disparities=64, window=7):
    """Rectified horizontal pair, centered principal point. XYZ in left camera frame."""
    from scipy.ndimage import uniform_filter
    a, b = np.asarray(left, float), np.asarray(right, float)
    if a.ndim != 2 or a.shape != b.shape or a.size > 4_000_000 or not np.isfinite(a+b).all():
        raise ValueError('need equal finite greyscale frames')
    h, w = a.shape
    if not (0 < focal_px and 0 < baseline_m and 2 <= disparities <= 256 and
            3 <= window <= min(h, w) and window % 2 and np.isfinite(focal_px+baseline_m)):
        raise ValueError('invalid stereo calibration or search range')
    def match(a, b):
        def mean(x):
            return uniform_filter(x, window, mode='nearest')
        av = mean(a)
        var = np.maximum(0, mean(a*a)-av*av)
        best, second = np.full(a.shape, -2.), np.full(a.shape, -2.)
        out = np.zeros(a.shape, int)
        for d in range(1, min(w-window+1, disparities+1)):
            moved = np.roll(b, d, axis=1)
            bv = mean(moved)
            denom = np.sqrt(var*np.maximum(0, mean(moved*moved)-bv*bv))
            corr = (mean(a*moved)-av*bv) / np.maximum(denom, 1e-10)
            corr[:, :d+window//2] = -2
            better = corr > best
            second = np.where(better, best, np.maximum(corr, second))
            out[better] = d
            best = np.maximum(best, corr)
        return np.where((best > .8) & (best-second > .04), out, 0)
    d = match(a, b)
    rev = match(b[:, ::-1], a[:, ::-1])[:, ::-1]
    y, x = np.indices(a.shape)
    m = (d > 0) & (rev[y, x-d] == d)
    m &= (x < w-window//2) & (y >= window//2) & (y < h-window//2)
    if m.sum() < max(12, .01*a.size):
        raise ValueError('insufficient consistent stereo matches')
    z = focal_px*baseline_m/d[m]
    return np.column_stack(((x[m]-(w-1)/2)*z/focal_px, (y[m]-(h-1)/2)*z/focal_px, z)), m


def aerial(left, right, focal_px, baseline_m, east, north, elevation, disparities=64):
    """Rectified nadir pair. Left camera looks down, image up north, baseline east."""
    from .capture import pair
    xyz, colors = pair(left, right, focal_px, baseline_m, disparities)
    return xyz*[1, -1, -1] + [east, north, elevation], colors


def ortho(g, P, image):
    """Inverse-map a single undistorted image onto a DSM. No hidden-surface recovery."""
    from scipy.ndimage import map_coordinates
    image = np.asarray(image)
    if image.ndim != 3 or image.shape[2] != 3 or image.dtype != np.uint8:
        raise ValueError('need RGB8 pixels')
    uv, depth = project(P, np.stack((*g.xy(), g.z), axis=-1))
    u, v = uv[..., 0], uv[..., 1]
    mask = (depth > 0) & (u >= 0) & (v >= 0) & (u <= image.shape[1]-1) & (v <= image.shape[0]-1)
    rgba = np.zeros((*g.z.shape, 4), dtype='u1')
    for i in range(3):
        rgba[..., i][mask] = map_coordinates(image[..., i], [v[mask], u[mask]], order=1)
    rgba[..., 3][mask] = 255
    return rgba
