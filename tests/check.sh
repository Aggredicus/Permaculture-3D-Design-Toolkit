#!/bin/sh
set -eu
python3 -m unittest discover -s tests -f
node --check web/studio.js
node tests/walk.mjs
sh tests/smoke.sh
