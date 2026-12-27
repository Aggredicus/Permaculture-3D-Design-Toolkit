# Permaculture 3D Design Toolkit

**Fieldwork** is a self-hosted garden design prototype. Start with the orchard example or a local elevation grid, inspect contours and drainage, place plantings, test earthworks and export a scaled site plan. A Python service stores projects and measures compute time on the operator's Linux machine.

[35-feature evidence table](STATUS.md) · [Validation order](ops/validation.md) · [Security and hosting](SECURITY.md) · [Survey and imagery](ops/survey.md)

**Release status** — local evaluation with synthetic data. Browser rendering, consumer GPU training and survey accuracy still need field validation. There is no public demo or payment integration. GitHub Pages alone cannot run the Python service.

## Open a local workspace

Use Linux with Python 3.12, virtual environments and SQLite. Run from the repository root. The optional capture tools use separate binaries. The web editor needs no CDN or online compute.

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 -m field.server issue --slots 12 --seconds 600
python3 -m field.server serve
```

Open [the local studio](http://127.0.0.1:8765/) on that machine. Enter the access key printed once by the issue command. Keep the account ID for revocation. Projects persist in `var/field.sqlite`. Set `FIELD_DATA` consistently for every command if using another private directory.

1. Inspect **Orchard terrace**. This is a synthetic 96 × 64 m teaching site. Switch between elevation, slope, aspect, contributing area, catchments, lighting and elevation changes.
2. Select **Area**, tap three or more corners and apply. Add a plant or trace a drip run. The schedule updates from the geometry. **Undo** removes the latest point or operation.
3. Adjust a swale or grade a patch. Compare excavation and fill totals. Use **Walk 3D** on WebGL devices. Drag to look around and use the buttons or arrows to move.
4. Use **Save** to store a revision. **Projects** opens saved work, imports a project JSON, saves copies and downloads raw project files. **Clear example** starts an unplanted version of the synthetic surface. Use a survey import for real sites.
5. Export an A4 SVG plan, terrain OBJ, LAS points, editable JSON or a georeferenced TIFF. Print SVG at actual size and measure the 50 mm bar. Terrain LAS contains sampled grid points. Original raw returns stay with the operator.

## Scriptable processing

```sh
python3 -m field.project < examples/garden.json > /tmp/garden-analysis.json
python3 -m field.project svg < examples/garden.json > /tmp/garden-plan.svg
python3 -m field.project obj < examples/garden.json > /tmp/garden.obj
python3 plan.py
```

The CLI and HTTP service replay [the same project](examples/garden.json). Version 1 uses metres. Supply a `grid` with `west` and `north` at the northwest cell **centre**, positive square-cell `step`, projected metric `epsg` or 0 for local coordinates, and a rectangular array `z` ordered north to south. Operation points are absolute [east, north] pairs. Without a grid the synthetic orchard is used. Coordinates have no automatic datum conversion. Hosted bounds are 512 KiB, 160 × 160 cells, 150 operations and 400 input vertices. Offline survey preparation handles larger raw source files separately.

| Endpoint | Behavior |
|---|---|
| GET /api/projects | Account projects, UTC month, usage, limits |
| POST /api/projects | Save a new version 1 document |
| GET /api/projects/{id} | Recover an owned document and its ETag, even with no compute left |
| PUT or DELETE /api/projects/{id} | Supply the last ETag in If-Match. A stale revision returns 409 |
| POST /api/run/{format} | Run a bounded JSON project. Select json, obj, las, tif or svg |

Use an Authorization bearer header and application/json bodies. Saving checks envelope and size. Run analysis to validate geometry. Full image processing and training are operator-only. The usage report includes only HTTP compute jobs.

## Test locally

Use Node.js 24 and curl for client checks, FFmpeg for the optional video fixture, and a free port 8765 for the disposable server. Stop any existing studio first.

```sh
python3 -m pip install -r requirements-test.txt
sh tests/check.sh
```

The client test uses the real HTTP server with a small DOM substitute. For actual visual controls install Playwright and its Chromium binary in a development environment, then run `BROWSER_TEST=1 sh tests/check.sh`. The optional test checks 1280 px and 412 px layouts, WebGL startup, saving, reopening and downloading. No GitHub-hosted compute is required.

## Source

[GNU AGPL v3](LICENSE). Keep source access aligned with the deployed revision. No external survey datasets, customer projects, model weights or third-party reconstruction engines are bundled.
