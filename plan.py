"""Reproduce the work queue from the attached matrix and review evidence."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
features = json.loads((ROOT / "features.json").read_text())
assert len(features) == 35 and len({r['name'] for r in features}) == 35
deps = {i: set(f["after"]) for i, f in enumerate(features, 1)}


def order(done=()):
    pending = set(deps) - set(done)
    while pending:
        ready = [i for i in pending if deps[i].isdisjoint(pending)]
        if not ready:
            raise ValueError("cycle in feature dependencies")
        def score(i):
            unlocked = sum((deps[j] & pending) == {i} for j in pending)
            return (1 + unlocked) / features[i-1]['cost']
        i = max(ready, key=lambda j: (score(j), -j))
        yield i, score(i)
        pending.remove(i)


if __name__ == '__main__':
    for i, score in order():
        f = features[i-1]
        print(f'F{i:02}  {score:4.1f}  {f["name"]}  <- {f["after"]}')
