import numpy as np


def slope(g):
    south, east = np.gradient(g.z, g.step)
    rise = np.hypot(east, south)
    return np.degrees(np.arctan(rise)), np.where(rise > 1e-10, np.degrees(np.arctan2(-east, south)) % 360, np.nan)
