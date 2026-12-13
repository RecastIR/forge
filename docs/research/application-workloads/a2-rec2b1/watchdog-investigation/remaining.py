"""One-off scheduling record for campaign 441c3337 after the idle gate paused before pair 04."""
import os
from pathlib import Path
import signal
import sys
import time

from trials import (HERE, ORDER, builds, check, diff, digest, inputs, isolate, landmarks, native,
                    pair, read, successful, toolchain)


def main(root):
    check(digest(root / "plan.json") == "bc46e34e9dc38db454c9dc53ef5144260585947a701a864e4263976c5043527f",
          "wrong campaign")
    plan = read(root / "plan.json")
    for name, key in plan["sources"].items():
        check(digest(HERE / name) == key, name)
    check(digest(root.parent / "trials.log") == "ea4730bbd59468099e50cb7f942908ad96bd270123328f38ba69675f68aa2614",
          "expected the pre-pair idle check stop")
    prefix = {"01-base": "14cb4941a5c3d755441d9320be979bc31cc1dea997b64b6e6867b917e605819b",
              "02-reviewed": "16196d3a0ed27519c70110946f5b5ccda4c8c148b8ebdfcac2d0fa96dedf4691",
              "03-corrected": "172f738774db6935b9d23faf348c8d0241e3d285dc8c27f705249d11462f2ce6"}
    check({x.name for x in root.iterdir()} == set(prefix) | {"plan.json"}, "unexpected attempt")
    for name, key in prefix.items():
        path = root / name / "pair.json"
        check(digest(path) == key, name)
        rec = read(path)
        check(rec["suite"]["status"] == rec["case"]["status"] == "passed"
              and [r["variant"] for r in rec["variants"]] == list(ORDER)
              and all(successful(r["report"]) for r in rec["variants"]), name)
    check(os.environ["CMAKE_BUILD_PARALLEL_LEVEL"] == "1" and native.EXECUTION_TIMEOUT == 10, "settings")
    tools = read(HERE / "static.json")["tools_at_inspection"]
    check(toolchain() == tools, "toolchain drift")
    roots = builds()
    data = inputs()
    landmarks()
    signal.signal(signal.SIGTERM, diff.interrupt)
    for i, arm in enumerate(plan["pairs"][3:], 4):
        # Wait only for unlaunched slots. Never retry a variant.
        quiet = 0
        for _ in range(30):
            quiet = 0 if isolate.sample(os.getpid()) else quiet + 1
            if quiet == 2:
                break
            time.sleep(2)
        check(quiet == 2, "external work persisted")
        pair(root / f"{i:02}-{arm}", arm, roots[arm], data)
    check(toolchain() == tools, "final toolchain drift")
    builds()


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
