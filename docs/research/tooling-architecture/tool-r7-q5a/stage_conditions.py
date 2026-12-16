"""Bind each download to its native close, independently of scheduling order."""
import re

from origins import check
from pairings import NATIVE
from retained import views
from strict import Rejected


def stages(work):
    """Expand from the trusted inputs, crossing only edges within that stage."""
    groups = {config: set() for config in NATIVE if config + "/inputs" in work.lanes}
    for rid, row in work.rows.items():
        lane = row["identity"]["lane"]
        config = work.lanes[lane]["preset"]
        if config not in groups:
            continue
        request = row["request"]
        if rid == config + "/inputs#0":
            preset = NATIVE[config]
            check(request["inputs"]["pairing"] == preset and
                  work.last[preset + "/ctest"] in request["after"], rid)
            groups[config].add(rid)
        elif groups[config].intersection(request["after"]):
            groups[config].add(rid)
    return groups


def bind(work, folder, amendment):
    # These are exact clauses in the pinned, source-checked workflow. The
    # controlled branch fixes Windows delivery and cancellation independently.
    workflow = (folder / "parent/.github/workflows/ci.yml").read_text()
    download = ("!cancelled() && steps.native.outcome == 'success' && "
                "needs.windows-fixtures.result == 'success' && needs.windows-fixtures.outputs.fixture_artifact_id != ''")
    consume = "!cancelled() && steps.differential_inputs.outcome == 'success'"
    for preset, configs in amendment["inputs"].items():
        body = workflow.split("\n  macos-" + preset + ":\n")[1]
        job = re.split(r"^  [a-z0-9-]+:", body, maxsplit=1, flags=re.M)[0]
        for step, condition in [("differential_inputs", download), *((c, consume) for c in configs)]:
            check("id: " + step + "\n        if: ${{ " + condition + " }}" in job, step)
    check({c: p for p, configs in amendment["inputs"].items() for c in configs} == NATIVE, "native pairings")
    mirrors = views(work)
    counts = {}
    for config, ids in stages(work).items():
        commands = sum("argv" in work.rows[rid]["request"] for rid in ids)
        files = sum(len(work.rows[rid]["artifacts"]) + len(mirrors.get(rid, {})) for rid in ids)
        counts[config] = [len(ids), commands, files]
    check(counts == amendment["counts"]["witness" if work.name == "witness" else "full"], "stage coverage")


def blocked_by(work, close):
    return {rid: close for config, ids in stages(work).items()
            if work.last[NATIVE[config] + "/ctest"] == close for rid in ids}


def supported(work, watchdogs):
    if not watchdogs or (work.name == "witness" and watchdogs == {"dev/native_console": 180}):
        return
    preset = next(iter(watchdogs)).split("/")[0]
    reason = ("workflow failure diagnostics, uploads and gate results are outside the success projection"
              if work.name != "witness" else "only the Dev console watchdog has a frozen failure projection")
    raise Rejected("projection.unsupported", work.last[preset + "/ctest"], reason, watchdogs)
