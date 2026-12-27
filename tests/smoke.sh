#!/bin/sh
# Requires a free loopback port 8765. Keep temporary credentials off disk.
set -eu
FIELD_DATA=$(mktemp -d)
export FIELD_DATA
key=$(python3 -m field.server issue | tail -1 | awk '{print $NF}')
python3 -m field.server serve &
server=$!
trap 'kill "$server" 2>/dev/null || true; wait "$server" || true; rm -rf "$FIELD_DATA"' EXIT
for x in 1 2 3 4 5 6 7 8 9 10; do
  if curl --noproxy '*' --silent --fail http://127.0.0.1:8765/ > /dev/null; then break; fi
  sleep 0.3
done
kill -0 "$server"
printf '%s' "$key" | node tests/client.mjs
if [ "${BROWSER_TEST:-0}" = "1" ]; then
  printf '%s' "$key" | python3 tests/browser.py
fi
