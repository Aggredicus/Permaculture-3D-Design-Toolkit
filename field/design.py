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


def zone(points, number):
    from itertools import combinations
    if number not in range(6) or len(points) > 128:
        raise ValueError('invalid zone')
    p = line(points, 3)
    def side(a, b, c):
        return (b[0]-a[0])*(c[1]-a[1]) - (c[0]-a[0])*(b[1]-a[1])
    for i, j in combinations(range(len(p)), 2):
        if j == i+1 or (i == 0 and j == len(p)-1):
            continue
        a, b, c, d = p[i-1], p[i], p[j-1], p[j]
        if (np.maximum(np.minimum(a,b), np.minimum(c,d)) > np.minimum(np.maximum(a,b), np.maximum(c,d))).any():
            continue
        if side(a,b,c)*side(a,b,d) <= 0 and side(c,d,a)*side(c,d,b) <= 0:
            raise ValueError('zone intersects itself')
    result = measure(p, True)
    if result['area_m2'] <= 0:
        raise ValueError('empty zone')
    return dict(number=number, points=p.tolist(), **result)


def sector(center, bearing, spread, radius):
    if not 0 < spread <= 360 or not 0 < radius <= 10000 or not np.isfinite(bearing):
        raise ValueError('invalid sector')
    theta = np.deg2rad(bearing + np.linspace(-spread/2, spread/2, 73))
    arc = line([center], 1)[0] + radius*np.column_stack((np.sin(theta), np.cos(theta)))
    return np.vstack([center, arc, center]).tolist()


def irrigation(points, spacing_m, emitter_lph, supply_lph):
    if not all(.01 <= n <= 1e6 for n in (spacing_m, emitter_lph, supply_lph)):
        raise ValueError('invalid flow or spacing')
    length = measure(points)['length_m']
    if not length:
        raise ValueError('zero length')
    count = int(np.floor(length/spacing_m)) + 1
    return dict(pipe_m=length, emitters=count, demand_lph=count*emitter_lph,
                over_capacity=count*emitter_lph > supply_lph)


def schedule(plants, runs):
    from collections import Counter
    return dict(plants=dict(Counter(p['name'] for p in plants)),
                **{k: sum(r[k] for r in runs) for k in ('pipe_m', 'emitters', 'demand_lph')})


def swale(g, points, width, depth, bank=0.):
    """Parabolic ditch with optional symmetric spoil banks. Does not force a level invert."""
    p = line(points)
    if not (width >= 2*g.step and width <= 10000 and 0 < depth <= 50 and 0 <= bank <= 50):
        raise ValueError('check width (at least two cells), depth and bank')
    x, y = g.xy()
    distance = np.full_like(x, np.inf)
    for a, b in zip(p, p[1:]):
        vx, vy = b-a
        if not (vx or vy):
            raise ValueError('zero-length segment')
        t = np.clip(((x-a[0])*vx+(y-a[1])*vy)/(vx*vx+vy*vy), 0, 1)
        distance = np.minimum(distance, np.hypot(x-a[0]-t*vx, y-a[1]-t*vy))
    u = 2*distance/width
    return g.with_heights(g.z - depth*np.maximum(0, 1-u*u) + bank*np.maximum(0, 1-(2*u-3)**2))
