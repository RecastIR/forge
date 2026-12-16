"""Run from the pinned Q5a.2 checkout. Only write new, private synthetic bundles."""
import gc
import hashlib
import json
from pathlib import Path
import runpy
import sys

BASE = Path("docs/research/tooling-architecture/tool-r7-q5a")
PIN = "c3960bd1f9c29f973c7cf1eaadbd1dbe57ec7e4e"


def main():
    if sys.argv[1:] == ["regenerate"]:
        source = None
    elif len(sys.argv) == 3 and sys.argv[1] == "negatives":
        source = Path(sys.argv[2])
    else:
        raise ValueError("regenerate | negatives RELOCATED_BUNDLES")
    # Avoid shadowing the historical module named verify.
    api = runpy.run_path(str(BASE/"verify.py"))
    with api["monitored"]("q5b-fixtures") as guard:
        if api["git"]("rev-parse","HEAD").decode().strip() != PIN:
            raise ValueError("Q5a checkout")
        binding, folder, catalogue = api["prepare"](guard)
        from mutations import Mutation
        from synthetic import Submission
        from origins import check as demand

        demand(binding["reader"] == "e23cc99476d0cf66fff741715a9bd9cdf7abd6b0", "reader")
        defs = {c["id"]: c for c in api["controls"]()}
        controls = {r["id"]: r for r in map(json.loads, (BASE/"evidence/controls.jsonl").read_bytes().splitlines())}
        generated = guard.root/"generated"
        generated.mkdir()
        if source is not None:
            api["relocated"](source)
        for profile in (("witness", "jump") if source else ("witness", "parent", "jump")):
            work = api["expected_work"](folder, catalogue, profile)
            if source is None:
                Submission(work, folder).write(generated/profile)
                if profile == "parent":
                    from historical_fixtures import write
                    material = guard.root/"history"
                    material.mkdir()
                    _, samples = api["historical"].replay(folder, catalogue, work, material)
                    write(generated/"history", samples)
                if profile == "witness":
                    Mutation(work, folder, defs["C08.watchdog-clean"]).write(generated/"watchdog")
            else:
                name = "C08.post-watchdog" if profile == "witness" else "C10.sanitize-partial"
                control = controls[name]
                assessment = api["Assessment"](work, folder, guard)
                good = assessment.verify(source/profile)
                demand(good["accepted"] and api["sha"](api["encode"](good)) == control["intact"], name)
                assessment.release()
                dest = generated/profile
                Mutation(work, folder, defs[name]).write(dest)
                wire = dest/"receipts.zip"
                demand(wire.stat().st_size < 32*1024**2, name)
                with wire.open("rb") as f:
                    demand(hashlib.file_digest(f, "sha256").hexdigest() == control["zip_sha256"], name)
                del assessment
            del work
            gc.collect()
            guard.sample()
        if source:
            api["relocated"](source)
        (guard.root/"relocated").mkdir()
        generated.rename(guard.root/"relocated/bundles")
        api["relocated"](guard.root/"relocated/bundles")


if __name__ == "__main__":
    main()
