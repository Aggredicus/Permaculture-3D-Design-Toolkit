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
