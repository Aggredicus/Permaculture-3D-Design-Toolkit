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
