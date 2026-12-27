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


def volumes(before, after):
    keys = ('step', 'north', 'west', 'epsg')
    if before.z.shape != after.z.shape or any(getattr(before, k) != getattr(after, k) for k in keys):
        raise ValueError('unaligned grids')
    d = (after.z - before.z) * before.step**2
    d = d[np.isfinite(d)]
    if not d.size:
        raise ValueError('no common footprint')
    return dict(cut_m3=float(-d[d < 0].sum()), fill_m3=float(d[d > 0].sum()),
                net_m3=float(d.sum()), coverage_m2=d.size*before.step**2)


# Editable planning symbols. Radii are illustrative, not cultivar recommendations.
PLANTS = {'Apple': (3., 'Orchard'), 'Pawpaw': (2.5, 'Understory'),
          'Serviceberry': (2., 'Small tree'), 'Elderberry': (1.8, 'Shrub'),
          'Blueberry': (.9, 'Shrub'), 'Comfrey': (.55, 'Herb'), 'Chives': (.2, 'Herb')}


def plant(name, center, others=(), radius=None):
    default, layer = PLANTS[name]
    r = float(default if radius is None else radius)
    p = line([center], 1)[0]
    if not .05 <= r <= 50:
        raise ValueError('invalid canopy radius')
    overlap = [i for i, a in enumerate(others) if np.linalg.norm(p-a['center']) < r+a['radius']]
    return dict(name=name, layer=layer, center=p.tolist(), radius=r, overlaps=overlap)
