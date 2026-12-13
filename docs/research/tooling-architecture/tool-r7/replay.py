"""R7 runs of immutable earlier observers on fresh trees. No historical job edits."""
import importlib.util
import os
import re
from pathlib import Path
import sys
import tempfile

import lab
import live_corpus as live
# R5 imports historical policy helpers that also have modules named controls.
sys.path.insert(0, str(lab.OLD))
import boundaries
import controls
import descriptors

spec = importlib.util.spec_from_file_location("r6_measure", lab.OLD / "measure.py")
measure = importlib.util.module_from_spec(spec)
spec.loader.exec_module(measure)


def replay(name, area):
    if name == "controls":
        # The execute call now sits below the registration-only branch.
        controls.MUTANTS["execute-invalid"] = (
            "live", "if err == nil {\n\t\t\t\terr = a.execute", "if true {\n\t\t\t\terr = a.execute")
        controls.campaign(area)
        return
    if name == "measure":
        observe = measure.observe
        instrument = measure.instrument
        original = live.lifecycle.timed
        os.environ["FORGE_SEALED_TIMINGS"] = "1"

        def phases(*args, **kwargs):
            cost, outputs = original(*args, **kwargs)
            clock = {k.decode(): int(n) for k, n in re.findall(
                rb"(?m)^sealed (\w+) (\d+)$", outputs[2])}
            if clock:
                cost["sealed_ns"] = clock
            return cost, outputs

        def probe_python(repo):
            # Only the independent incumbent timing probes add clocks. The
            # matched full runs and the tracked handoff use unmodified files.
            instrument(repo)
            script = repo / "cmake/workflow.py"
            text = controls.once(script.read_text(), "    run(\"cmake\", \"--preset\", name,",
                                 "    started_probe = time.monotonic_ns()\n    run(\"cmake\", \"--preset\", name,")
            text = controls.once(text, '    if action == "configure":',
                                 '    configured = time.monotonic_ns()\n    if action == "configure":')
            text = controls.once(text, '        run(*build, "--config", config, *parallel,',
                                 '        begin_build = time.monotonic_ns()\n        run(*build, "--config", config, *parallel,')
            text = controls.once(text, '    if action in ("test", "sanitize", "fixtures"):',
                                 '        end_build = time.monotonic_ns()\n    if action in ("test", "sanitize", "fixtures"):')
            text = controls.once(text, '        (directory / "clock").write_text',
                                 '        (directory / "clock3").write_text(f"{configured-started_probe} {end_build-begin_build}")\n        (directory / "clock").write_text')
            script.write_text(text)

        live.lifecycle.timed = phases
        measure.instrument = probe_python

        def timed(work, job, preset, owner, *args, **kwargs):
            cost, spec = observe(work, job, preset, owner, *args, **kwargs)
            if owner == "go":
                record = lab.read(job, preset)
                configure, build = record["BuildNS"]
                cost["phases_ns"].update(configure=configure, build=build, source=record["SourceChecks"])
            elif "phases_ns" in cost:
                configure, build = map(int, (work[1] / preset / "clock3").read_text().split())
                cost["phases_ns"].update(configure=configure, build=build)
            return cost, spec

        measure.observe = timed
        measure.campaign(area)
        return
    log = {}
    with live.sealed(area, log) as prefix:
        if name == "live":
            live.suite(area, prefix, log)
        elif name == "boundaries":
            log["retirement"] = boundaries.retirement(area, prefix)
            log["continuation"] = boundaries.continuation(area, prefix)
            log["descriptors"] = descriptors.observe(area / "descriptors", prefix)
        else:
            raise ValueError(name)
    log.pop("owner")
    live.write(name, log)


if __name__ == "__main__":
    assert __debug__ and lab.revision(lab.TREE) == os.environ["WORKER_REV"]
    assert lab.revision(lab.MAIN) == "c2d0bf92e0e98f3f2ac95ba9e53e7fa93e548fc6"
    for name in sys.argv[1:]:
        area = Path(tempfile.mkdtemp(dir=lab.OUT, prefix=name + "-"))
        print(area, flush=True)
        replay(name, area)
