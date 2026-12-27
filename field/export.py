import numpy as np


def obj(g, textured=False):
    """Stream right-handed triangles in East, North, Up order."""
    x, y = g.xy()
    valid = np.isfinite(g.z)
    ids = np.cumsum(valid).reshape(valid.shape)*valid
    yield '# ENU metres, cell centres\n'
    for a, b, z in zip(x[valid], y[valid], g.z[valid]):
        yield f'v {a:.8f} {b:.8f} {z:.8f}\n'
    rows, cols = ids.shape
    if textured:
        yield 'mtllib site.mtl\nusemtl site\n'
        for i, j in zip(*np.nonzero(valid)):
            yield f'vt {(j+.5)/cols:.9f} {1-(i+.5)/rows:.9f}\n'
    for i in range(rows-1):
        for j in range(cols-1):
            a, b, c, d = ids[i:i+2, j:j+2].ravel()
            for tri in ((a, c, b), (b, c, d)):
                if all(tri):
                    yield 'f '+' '.join(f'{k}/{k}' if textured else str(k) for k in tri)+'\n'
