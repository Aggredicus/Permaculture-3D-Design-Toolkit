"""Plan geometry in easting and northing."""
import numpy as np


def line(points, minimum=2):
    p = np.asarray(points, dtype=float)
    if p.ndim != 2 or p.shape[1] != 2 or not minimum <= len(p) <= 4096 or not np.isfinite(p).all():
        raise ValueError('bad geometry')
    return p


def measure(points, closed=False):
    p = line(points, 3 if closed else 2)
    if closed:
        p = np.vstack([p, p[0]])
    length = np.linalg.norm(np.diff(p, axis=0), axis=1).sum()
    x, y = (p - p[0]).T
    area = abs(x[:-1] @ y[1:] - x[1:] @ y[:-1]) / 2 if closed else None
    return dict(length_m=float(length), area_m2=area)


def grade(g, center, radius, delta, target=None):
    """Cosine feathered lift or level. The original surface stays intact."""
    if not np.isfinite([*center, radius, delta]).all() or radius <= 0:
        raise ValueError('invalid brush')
    x, y = g.xy()
    t = np.minimum(1, np.hypot(x-center[0], y-center[1]) / radius)
    change = delta if target is None else target - g.z
    return g.with_heights(g.z + change * (.5 + .5*np.cos(np.pi*t)))
