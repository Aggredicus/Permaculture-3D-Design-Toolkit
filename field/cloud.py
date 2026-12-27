"""Bounded LAS reader. Caller supplies a metric, projected coordinate system."""
import struct
import numpy as np


def read_las(data, limit=2_000_000):
    if len(data) < 227 or data[:4] != b'LASF' or data[24] != 1 or data[25] > 4:
        raise ValueError('LAS 1.0–1.4 required')
    header, offset = struct.unpack_from('<HI', data, 94)
    fmt, size, n = struct.unpack_from('<BHI', data, 104)
    minimum = (20, 28, 26, 34, 57, 63, 30, 36, 38, 59, 67)
    if fmt >= len(minimum) or size < minimum[fmt] or not 227 <= header <= offset:
        raise ValueError('invalid or compressed LAS')
    if data[25] == 4:
        if header < 375 or len(data) < header:
            raise ValueError('truncated extended header')
        n = struct.unpack_from('<Q', data, 247)[0] or n
    if not 0 < n <= limit or offset + n*size > len(data):
        raise ValueError('invalid record count')
    scale, origin = np.array(struct.unpack_from('<6d', data, 131)).reshape(2, 3)
    if not (scale > 0).all():
        raise ValueError('bad resolution')
    raw = np.ndarray((n, 3), '<i4', data, offset, (size, 4))
    xyz = raw * scale + origin
    if not np.isfinite(xyz).all():
        raise ValueError('nonfinite coordinates')
    classes = np.ndarray((n,), 'u1', data, offset + (16 if fmt > 5 else 15), (size,))
    return xyz, classes & (255 if fmt > 5 else 31)


def fit(source, target, scale=True):
    """Least-squares proper similarity mapping local XYZ onto metric controls."""
    a, b = np.asarray(source, float), np.asarray(target, float)
    if a.shape != b.shape or a.ndim != 2 or a.shape[1] != 3 or len(a) < 3:
        raise ValueError('need three paired XYZ controls')
    x, y = a-a.mean(0), b-b.mean(0)
    u, d, vt = np.linalg.svd(x.T @ y)
    if d[1] <= d[0]*1e-10:
        raise ValueError('collinear controls')
    signs = np.array([1, 1, np.linalg.det(u @ vt)])
    factor = (d @ signs) / (x*x).sum() if scale else 1.
    r = factor * (u * signs) @ vt
    t = b.mean(0) - a.mean(0) @ r
    return r, t, np.linalg.norm(a @ r + t - b, axis=1)


def cells(xyz, grid):
    x, y, _ = np.asarray(xyz, float).T
    rc = np.floor(np.stack((grid.north-y, x-grid.west))/grid.step+.5)
    if not np.isfinite(rc).all() or (rc < 0).any() or (rc.T >= grid.z.shape).any():
        raise ValueError('point outside grid')
    return tuple(rc.astype(int))


def surface(xyz, grid):
    z = np.full(grid.z.shape, np.nan)
    np.fmax.at(z, cells(xyz, grid), np.asarray(xyz)[:, 2])
    return grid.with_heights(z)


def classify(xyz, grid, tolerance=.25, radius=2):
    """Progressive morphological ground candidate filter (2 ground, 1 unclassified)."""
    from scipy.ndimage import grey_opening, distance_transform_edt
    if not (0 < tolerance < 20 and 1 <= radius <= 32 and len(xyz)):
        raise ValueError('invalid filter settings')
    idx = cells(xyz, grid)
    z = np.asarray(xyz)[:, 2]
    low = np.full(grid.z.shape, np.inf)
    np.minimum.at(low, idx, z)
    nearest = distance_transform_edt(~np.isfinite(low), return_distances=False, return_indices=True)
    floor = low[tuple(nearest)]
    for r in sorted({1, radius}):
        floor = grey_opening(floor, size=(2*r+1,)*2, mode='nearest')
    return np.where(z <= floor[idx]+tolerance, 2, 1)


def las(xyz, labels, resolution=.001):
    """LAS 1.2 format 0, single returns, local metres. CRS must travel separately."""
    p = np.asarray(xyz, float)
    c = np.asarray(labels)
    if p.shape != (len(p), 3) or not 1 <= len(p) <= 2_000_000 or not np.isfinite(p).all():
        raise ValueError('invalid point array')
    if c.shape != (len(p),) or not np.isin(c, np.arange(32)).all() or not 1e-6 <= resolution <= 1:
        raise ValueError('bad LAS class or precision')
    origin = p.min(0)
    raw = np.rint((p-origin)/resolution)
    if raw.max() > np.iinfo(np.int32).max:
        raise ValueError('LAS coordinate overflow')
    header = bytearray(227)
    header[:4] = b'LASF'
    header[24:26] = bytes([1, 2])
    header[58:67] = b'Field kit'
    struct.pack_into('<HIIBHII', header, 94, 227, 227, 0, 0, 20, len(p), len(p))
    struct.pack_into('<6d', header, 131, *([resolution]*3), *origin)
    struct.pack_into('<6d', header, 179, *np.column_stack((origin+raw.max(0)*resolution, origin)).ravel())
    data = np.zeros((len(p), 20), dtype='u1')
    data[:, :12] = raw.astype('<i4').view('u1').reshape(-1, 12)
    data[:, 14] = 9
    data[:, 15] = c
    return bytes(header)+data.tobytes()


def terrain(xyz, labels, grid):
    ground = np.asarray(xyz)[np.asarray(labels) == 2]
    if not len(ground):
        raise ValueError('no classified ground')
    r, c = cells(ground, grid)
    total = np.zeros(grid.z.shape)
    counts = np.zeros_like(total)
    np.add.at(total, (r, c), ground[:, 2])
    np.add.at(counts, (r, c), 1)
    return grid.with_heights(np.divide(total, counts, out=np.full_like(total, np.nan), where=counts>0))


def register(xyz, source, target, max_rmse):
    r, t, errors = fit(source, target, scale=False)
    rmse = float(np.sqrt(np.mean(errors**2)))
    if not rmse <= max_rmse:
        raise ValueError('control error exceeds tolerance')
    return np.asarray(xyz) @ r + t, rmse
