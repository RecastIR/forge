"""Five cold/cached pairs with distinct trusted session outputs."""
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import tempfile
from build import publish
from inputs import results, current, bench

VARIANTS = ["original", "stdlib", "xmltext", "helium"]


def trial(base, variants):
    rows = {}
    for i in range(5):
        for key in variants[i % len(variants):] + variants[:i % len(variants)]:
            cache = base / f"cache-{key}-{i}"
            for label in ("cold", "cached"):
                data = json.loads(subprocess.check_output([sys.executable, __file__, base, cache, key]))
                data["cache_bytes"] = bench.original.size([cache])
                rows.setdefault(key + "/" + label, []).append(data)
                (results / "builds.json").write_text(json.dumps(rows, indent=1) + "\n")
                print(i, key, label, data["total"]/1e9, flush=True)
    for key in variants:
        for kind in ("launcher", "worker"):
            current.same(len({r["hashes"][kind] for k in ("cold", "cached") for r in rows[key+"/"+k]}), 1)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        _, sample = publish(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
        children = resource.getrusage(resource.RUSAGE_CHILDREN)
        parent = resource.getrusage(resource.RUSAGE_SELF)
        sample.update(user=children.ru_utime+parent.ru_utime, system=children.ru_stime+parent.ru_stime,
                      rss=1024*max(children.ru_maxrss, parent.ru_maxrss))
        print(json.dumps(sample))
    else:
        with tempfile.TemporaryDirectory() as base:
            trial(Path(base), VARIANTS)
