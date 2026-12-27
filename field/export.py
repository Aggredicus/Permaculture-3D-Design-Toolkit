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


def geotiff(g, rgba=None):
    """PixelIsArea. Only use a projected horizontal CRS with metre units."""
    import io
    from PIL import Image, TiffImagePlugin
    if not 1 <= g.epsg < 32767 or g.epsg == 4326:
        raise ValueError('supply projected EPSG code for metric elevations')
    tags = TiffImagePlugin.ImageFileDirectory_v2()
    tags[33550] = (float(g.step), float(g.step), 0.)
    tags[33922] = (0., 0., 0., g.west-g.step/2, g.north+g.step/2, 0.)
    tags.tagtype[34735] = 3
    tags[34735] = (1, 1, 0, 4, 1024, 0, 1, 1, 1025, 0, 1, 1,
                   3072, 0, 1, int(g.epsg), 3076, 0, 1, 9001)
    if rgba is None:
        tags[42113] = 'nan'
        image = Image.fromarray(g.z.astype('f4'))
    else:
        if rgba.shape != (*g.z.shape, 4) or rgba.dtype != np.uint8:
            raise ValueError('need aligned RGBA image')
        image = Image.fromarray(rgba)
    out = io.BytesIO()
    image.save(out, 'TIFF', tiffinfo=tags)
    return out.getvalue()


def textured(g, rgba):
    """Portable Wavefront archive with aligned texture."""
    from PIL import Image
    from zipfile import ZipFile, ZIP_DEFLATED
    import io
    if rgba.shape != (*g.z.shape, 4) or rgba.dtype != np.uint8:
        raise ValueError('expected aligned RGBA')
    buf = io.BytesIO()
    with ZipFile(buf, 'w', ZIP_DEFLATED) as z:
        z.writestr('site.mtl', 'newmtl site\nKd 1 1 1\nmap_Kd site.png\n')
        with z.open('site.obj', 'w') as f:
            for row in obj(g, True):
                f.write(row.encode())
        with z.open('site.png', 'w') as f:
            Image.fromarray(rgba).save(f, 'PNG')
    return buf.getvalue()
