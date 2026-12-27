# Survey and image workflows

Run these tools only on operator-controlled Linux hardware with trusted files and separate output directories. Keep original observations, CRS information, vertical datum and independent checkpoints alongside your site. None of the commands transfers processing to a cloud service.

## LAS to design

```sh
python3 -m field.survey /data/site.las /data/site-output --epsg 32616 --step 1
```

Use EPSG 32616 only for data already expressed in WGS 84 / UTM zone 16N metres. The code writes the supplied identifier, without reprojecting or confirming units. Supply uncompressed metric LAS up to 2 million points and 160 MiB. Clip and clean flags, noise and withheld returns before import. Choose a cell size that fits the site within 160 cells in each direction. The surface uses the highest observation. Ground cells use the mean of class 2 returns. If class labels are absent, `--estimate-ground` explicitly selects a preliminary morphology filter that needs inspection.

The command writes surface and ground GeoTIFFs. It exports editable site.json only for a complete ground grid. Review missing cells and crop or resample deliberately. Never represent interpolation as observation. In the studio use Projects → file input to open site.json.

Optional `--image /data/nadir.png --controls /data/controls.json` adds a single-image orthophoto, textured OBJ archive and reprojection residuals. Use an undistorted pinhole image. Supply JSON keys `controls` (at least six noncoplanar pairs), `checks` (at least three disjoint pairs) and `tolerance_px` (your predeclared maximum pixel residual). Each row is [east, north, height, pixel column, pixel row]. Pixel origin is top left. Projection samples the DSM. Verify occlusions, image edges and ground errors separately. A single projection does not resolve multiple-view seams.

## Calibrated stereo and scene preview

```sh
python3 -m field.capture pair /data/left.png /data/pair.npz --right /data/right.png --focal-px 1200 --baseline-m 0.25
python3 -m field.scene seed /data/pair.npz /data/preview.splat
python3 -m field.scene preview /data/preview.splat /data/view.png
```

Replace the example focal length and baseline with measured values. Both images must already be undistorted and horizontally rectified, with identical dimensions, centered principal point, left-to-right positive disparity and at most four megapixels each. Search range is 1–64 pixels by default. Camera coordinates use right, down, forward. For an eastward nadir pair use `field.camera.aerial` with a known left-camera centre. Neither path calibrates arbitrary drone imagery automatically.

The CPU preview initializes Gaussian sizes from point spacing. It accepts up to 100,000 binary 32-byte splats. Optionally pass a JSON 3 × 4 world-to-camera transform with `--camera`. Large radii are capped. It is a reference renderer for visual inspection.

## Optional GPU tools

Install and test local engines in an isolated GPU environment first. Use new output directories and 3–500 overlapping JPEG or PNG images. These adapters have not been validated on a target GPU.

```sh
python3 -m field.capture photos /data/photos /data/multiview
python3 -m field.capture video /data/walk.mp4 /data/walk-model
python3 -m field.scene train /data/photos /data/training
```

[COLMAP](https://colmap.github.io/cli.html) runs automatic reconstruction and requires dense output. Video uses FFmpeg to extract up to 120 frames at 2 fps first. Check overlap and registration coverage. Arbitrary reconstruction coordinates require surveyed control alignment. Use `field.cloud.fit` for a similarity transform or `register` for rigid corresponding-point registration.

[Nerfstudio](https://docs.nerf.studio/quickstart/custom_dataset.html) processes images, trains [Splatfacto](https://docs.nerf.studio/nerfology/methods/splat.html) and exports a trained PLY. Use a compatible PLY viewer for that output. The CPU preview reads the separate binary .splat format. Evaluate held-out camera views before making quality claims.
