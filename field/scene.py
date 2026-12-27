"""Operator-only scene generation, local model training and camera preview."""
import argparse
import json
from pathlib import Path
import subprocess
import numpy as np
from PIL import Image

from .capture import photos
from .splats import generate, render


def train(folder, dest):
    """Optional Nerfstudio adapter. Use an isolated GPU environment with local binaries."""
    photos(folder)
    dest.mkdir()
    data, models, export = (dest.resolve()/p for p in ('data', 'models', 'export'))
    subprocess.run(['ns-process-data', 'images', '--data', str(folder.resolve()), '--output-dir',
                    str(data)], check=True, timeout=14400)
    if not (data/'transforms.json').is_file():
        raise ValueError('image registration did not produce transforms')
    subprocess.run(['ns-train', 'splatfacto', '--data', str(data), '--output-dir', str(models),
                    '--vis', 'tensorboard'], check=True, timeout=28800)
    configs = list(models.rglob('config.yml'))
    if len(configs) != 1:
        raise ValueError('expected a single training configuration')
    subprocess.run(['ns-export', 'gaussian-splat', '--load-config', str(configs[0]),
                    '--output-dir', str(export)], check=True, timeout=1800)
    if not any(p.stat().st_size > 100 for p in export.glob('*.ply')):
        raise ValueError('no trained PLY output')


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument('action', choices=['seed', 'preview', 'train'])
    cli.add_argument('source', type=Path)
    cli.add_argument('output', type=Path)
    cli.add_argument('--focal-px', type=float, default=500)
    cli.add_argument('--camera', type=Path)
    args = cli.parse_args()
    if args.action == 'train':
        train(args.source, args.output)
    elif args.action == 'seed':
        with np.load(args.source, allow_pickle=False) as pair:
            xyz, rgb = pair['xyz'], pair['rgb']
            # Deterministic subsample before constructing the CPU preview.
            idx = np.linspace(0, len(xyz)-1, min(100000, len(xyz)), dtype=int)
            blob = generate(xyz[idx], rgb[idx])
        with args.output.open('xb') as out:
            out.write(blob)
    else:
        camera = np.eye(3, 4) if not args.camera else np.asarray(json.loads(args.camera.read_text()))
        if camera.shape != (3, 4) or not np.isfinite(camera).all():
            cli.error('expected a finite 3 by 4 camera transform')
        with args.source.open('rb') as f:
            blob = f.read(32*100000+1)
        frame = render(blob, camera, args.focal_px)
        with args.output.open('xb') as out:
            Image.fromarray(frame).save(out, 'PNG')


if __name__ == '__main__':
    main()
