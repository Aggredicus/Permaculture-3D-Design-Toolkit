import numpy as np


def slope(g):
    south, east = np.gradient(g.z, g.step)
    rise = np.hypot(east, south)
    return np.degrees(np.arctan(rise)), np.where(rise > 1e-10, np.degrees(np.arctan2(-east, south)) % 360, np.nan)


def contours(g, step=1., base=0., max_lines=100000):
    from contourpy import contour_generator
    if not np.isfinite([step, base]).all() or step < .001:
        raise ValueError('invalid interval')
    start = np.ceil((np.nanmin(g.z)-base)/step)
    stop = np.floor((np.nanmax(g.z)-base)/step)
    if stop-start > 512:
        raise ValueError('increase contour interval')
    x, y = g.xy()
    generator = contour_generator(x[0], y[:, 0], g.z, corner_mask=False)
    result = []
    for level in base + step*np.arange(start, stop+1):
        for path in generator.lines(level):
            max_lines -= len(path)
            if max_lines < 0:
                raise ValueError('too many contour vertices')
            if np.ptp(path, axis=0).max() > 1e-9:
                result.append((float(level), path.tolist()))
    return result


def drainage(g):
    """D8 on observed ground. Flats and depressions terminate flow, no forced outlets."""
    h, w = g.z.shape
    index = np.arange(g.z.size).reshape(h, w)
    z = np.pad(g.z, 1, constant_values=np.nan)
    downstream = index.copy()
    steep = np.zeros_like(g.z)
    for dr, dc in ((-1,0), (-1,1), (0,1), (1,1), (1,0), (1,-1), (0,-1), (-1,-1)):
        neighbor = z[1+dr:1+dr+h, 1+dc:1+dc+w]
        drop = (g.z-neighbor)/np.hypot(dr, dc)
        take = drop > steep
        downstream[take] = index[take] + dr*w + dc
        steep[take] = drop[take]
    dest = downstream.ravel()
    area = np.isfinite(g.z).astype(float).ravel() * g.step**2
    basin = index.ravel().copy()
    order = np.argsort(g.z.ravel())
    for i in order[::-1]:
        if dest[i] != i:
            area[dest[i]] += area[i]
    for i in order:
        basin[i] = basin[dest[i]]
    basin[~np.isfinite(g.z.ravel())] = -1
    return area.reshape(h, w), basin.reshape(h, w), downstream == index
