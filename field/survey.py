"""Operator-only, local survey intake. Deliberately separate from hosted jobs."""
import argparse
import json
from pathlib import Path

import numpy as np

from .cloud import classify, read_las, surface, terrain
from .grid import Grid
from .project import run
from .export import geotiff, textured
from .camera import camera, ortho, project


def from_las(data, step, epsg, estimate=False):
    if not .05 <= step <= 1000 or not 1 <= epsg <= 32766 or epsg == 4326:
        raise ValueError('need a projected metric EPSG and 0.05–1000 m cells')
    xyz, labels = read_las(data)
    west, north = xyz[:, 0].min(), xyz[:, 1].max()
    width, height = np.floor(np.ptp(xyz[:, :2], axis=0)/step+.5)+1
    if not (2 <= height <= 160 and 2 <= width <= 160):
        raise ValueError('crop area or change cell size to fit 2–160 cells per axis')
    reference = Grid(np.zeros((int(height), int(width))), step, west, north, epsg)
    if estimate:
        labels = classify(xyz, reference)
    return surface(xyz, reference), terrain(xyz, labels, reference)


def site(g, title):
    if not np.isfinite(g.z).all():
        raise ValueError('unobserved ground cells, crop or resample before design')
    interval = next((a for a in (.25, .5, 1, 2, 5, 10, 20, 50, 100) if np.ptp(g.z)/a <= 20), 500)
    scale = max(10, int(np.ceil(max((g.z.shape[0]-1)/146, (g.z.shape[1]-1)/267)*g.step*1000)))
    raw = json.dumps(dict(version=1, title=title, operations=[], interval=interval, scale=scale,
                          grid=dict(west=float(g.west), north=float(g.north), step=g.step,
                                    epsg=g.epsg, z=g.z.round(6).tolist())), allow_nan=False).encode()
    run(raw)
    return raw


def photograph(g, rgb, controls, checks, tolerance_px):
    """Use separate 3D/2D rows for estimating and checking a pinhole camera."""
    a, b = np.asarray(controls, float), np.asarray(checks, float)
    if a.ndim != 2 or b.ndim != 2 or a.shape[1] != 5 or b.shape[1] != 5 or len(b) < 3:
        raise ValueError('provide >=6 controls and >=3 separate checkpoints as XYZuv')
    if set(map(tuple, a[:, :3])) & set(map(tuple, b[:, :3])):
        raise ValueError('reused check point')
    P, center, errors = camera(a[:, :3], a[:, 3:])
    pred, depths = project(P, b[:, :3])
    residuals = np.linalg.norm(pred-b[:, 3:], axis=1)
    if not (np.all(depths > 0) and np.max(residuals) <= tolerance_px and np.max(errors) <= tolerance_px):
        raise ValueError('camera check failed')
    rgba = ortho(g, P, rgb)
    if not rgba[..., 3].any():
        raise ValueError('no pixels overlap the survey')
    return rgba, dict(center=center.tolist(), control_px=errors.tolist(),
                      checkpoint_px=residuals.tolist(), covered_fraction=float((rgba[..., 3]>0).mean()))


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument('source', type=Path)
    cli.add_argument('output', type=Path)
    cli.add_argument('--step', required=True, type=float)
    cli.add_argument('--epsg', required=True, type=int)
    cli.add_argument('--estimate-ground', action='store_true')
    cli.add_argument('--image', type=Path)
    cli.add_argument('--controls', type=Path)
    args = cli.parse_args()
    if args.source.stat().st_size > 160*1024*1024:
        cli.error('clip LAS to <=160 MiB')
    dsm, dtm = from_las(args.source.read_bytes(), args.step, args.epsg, args.estimate_ground)
    out = args.output
    out.mkdir()
    for name, g in [('surface', dsm), ('ground', dtm)]:
        (out/(name+'.tif')).write_bytes(geotiff(g))
    if args.image:
        from PIL import Image
        if not args.controls:
            cli.error('pass --controls with the undistorted image')
        controls = json.loads(args.controls.read_text())
        with Image.open(args.image) as im:
            if im.width*im.height > 50_000_000:
                cli.error('image exceeds 50 megapixels')
            rgba, stats = photograph(dsm, np.asarray(im.convert('RGB')), **controls)
        (out/'ortho.tif').write_bytes(geotiff(dsm, rgba))
        (out/'textured.zip').write_bytes(textured(dsm, rgba))
        (out/'residuals.json').write_text(json.dumps(stats, indent=2))
    title = 'Estimated ground' if args.estimate_ground else 'Classified ground'
    (out/'site.json').write_bytes(site(dtm, title))


if __name__ == '__main__':
    main()
