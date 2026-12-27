"""Operator-only capture jobs. Never pass customer files or parameters directly to this CLI."""
import argparse
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image, ImageOps

from .camera import stereo


def pair(left, right, focal, baseline, disparities=64):
    def read(path):
        with Image.open(path) as im:
            if im.width*im.height > 4_000_000:
                raise ValueError('resize both images and scale focal length first')
            return np.asarray(ImageOps.exif_transpose(im).convert('RGB'))
    a, b = read(left), read(right)
    points, mask = stereo(a.mean(2), b.mean(2), focal, baseline, disparities)
    return points, a[mask]


def photos(folder):
    paths = sorted(p for p in folder.iterdir() if p.suffix.lower() in {'.jpg', '.jpeg', '.png'})
    if not 3 <= len(paths) <= 500 or any(p.is_symlink() or not p.is_file() for p in paths):
        raise ValueError('need 3–500 local images')
    return paths


def colmap(folder, output):
    photos(folder)
    output.mkdir()
    subprocess.run(['colmap', 'automatic_reconstructor', '--image_path', str(folder.resolve()),
                    '--workspace_path', str(output.resolve())], check=True, timeout=14400)
    if not any(p.stat().st_size > 100 for p in output.glob('dense/*/fused.ply')):
        raise ValueError('no dense COLMAP result')


def video(source, dest):
    """Extract up to 120 frames from operator-provided video. No network protocols."""
    dest.mkdir()
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-protocol_whitelist', 'file',
                    '-i', str(source.resolve()), '-an', '-vf', 'fps=2,scale=min(1920\\,iw):-2',
                    '-frames:v', '120', '-q:v', '2', str(dest/'%05d.jpg')],
                   check=True, timeout=180)
    return photos(dest)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument('job', choices=['pair', 'photos', 'video'])
    cli.add_argument('source', type=Path)
    cli.add_argument('output', type=Path)
    cli.add_argument('--right', type=Path)
    cli.add_argument('--focal-px', type=float)
    cli.add_argument('--baseline-m', type=float)
    args = cli.parse_args()
    dest = args.output
    if args.job == 'pair':
        if not all([args.right, args.focal_px, args.baseline_m]):
            cli.error('pair requires --right, --focal-px and --baseline-m')
        xyz, rgb = pair(args.source, args.right, args.focal_px, args.baseline_m)
        with dest.open('xb') as f:
            np.savez(f, xyz=xyz, rgb=rgb)
    elif args.job == 'video':
        frames = dest.with_name(dest.name+'-frames')
        video(args.source, frames)
        colmap(frames, dest)
    else:
        colmap(args.source, dest)


if __name__ == '__main__':
    main()
