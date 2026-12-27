"""North-up cell centres. All distances in metres. NaN is unobserved."""
from dataclasses import dataclass, replace

import numpy as np


@dataclass(frozen=True)
class Grid:
    z: np.ndarray
    step: float = 1.
    west: float = 0.
    north: float = 0.
    epsg: int = 0

    def __post_init__(self):
        z = np.array(self.z, dtype=float, copy=True)
        if z.ndim != 2 or min(z.shape) < 2 or z.size > 4_000_000:
            raise ValueError('grid dimensions')
        if not np.isfinite([self.west, self.north, self.step]).all() or self.step <= 0:
            raise ValueError('invalid geotransform')
        if np.isinf(z).any() or not np.isfinite(z).any():
            raise ValueError('invalid elevations')
        z.setflags(write=False)
        object.__setattr__(self, 'z', z)

    def xy(self):
        row, col = np.indices(self.z.shape)
        return self.west + self.step * col, self.north - self.step * row

    def with_heights(self, z):
        if np.shape(z) != self.z.shape:
            raise ValueError('shape changed')
        return replace(self, z=z)


def sample():
    y, x = np.mgrid[0:65, 0:97]
    z = 207 - .087*y - .032*x + 1.8*np.sin(x/17 + y/29)
    z -= 2.1*np.exp(-((x-61-y/6)**2)/92)
    return Grid(z, north=64)
