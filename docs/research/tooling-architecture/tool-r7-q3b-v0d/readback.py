"""Read an offline receipt or a handoff-only observation. No recorder dependency."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from facts import (NS, ROWS, SCHEDULE, TEST, check_inputs, digest, natural, readings, require)
from bindings import unique


def observation(external, producer):
    check_inputs(external, producer)
    start, end, _ = readings(external, producer, observation=True)
    require(start == producer["origin"], "changed clock origin")
    earliest = start["ns"] - start["error_ns"]
    latest = start["ns"] + start["error_ns"]
    return dict(A_ns=end["ns"] - start["ns"], lower_ns=max(0, end["ns"] - end["error_ns"] - latest),
                upper_ns=end["ns"] + end["error_ns"] - earliest)


def check_plan(plan):
    phases = dict(prepare=TEST["preparation_s"], **TEST["phases_s"], replay=240, custody=300)
    require(isinstance(plan, dict) and plan.get("basis") == "synthetic-only"
            and digest(plan.get("phases")) == digest(phases)
            and sum(phases.values()) == 2700 and sum(phases.values()) - phases["custody"] == 2400,
            "phase policy")
    bounds = plan.get("bounds")
    require(isinstance(bounds, dict) and type(bounds.get("remaining")) is int
            and bounds["remaining"] == TEST["bounds_s"]["remaining"], "remaining cost")
    for phase in ("shared", "build", "ctest"):
        overhead = bounds.get(phase)
        require(natural(overhead) and overhead == TEST["bounds_s"][phase], phase + " overhead")
        charged = sum(r["limit"] for r in SCHEDULE["platform"] if r["role"] == phase)
        require(charged == SCHEDULE["seconds"][phase] and charged + overhead <= phases[phase],
                "phase reserve")
    require(SCHEDULE["prepare"] == ROWS and len(ROWS) == 22
            and [r["id"] for r in ROWS if r["parent"] == "prepare"] ==
            ["build-revision", "build-tree", "build-source-state", "tool-go", "build-runner"],
            "BUILD windows")
    return 605 + bounds["remaining"]


def verify(external, receipt):
    require(isinstance(receipt, dict) and set(receipt) == {"producer", "plan", "decision", "hashes"},
            "receipt shape")
    plan, producer = receipt["plan"], receipt["producer"]
    expected = {k: digest(receipt[k]) for k in ("producer", "plan", "decision")}
    require(receipt["hashes"] == dict(expected, external=digest(external)), "receipt digest")
    result = observation(external, producer)
    start, end, last = readings(external, producer)
    require(external.get("kind") == "synthetic", "external observation only")
    window = check_plan(plan)

    last_high = last["ns"] + last["error_ns"]
    spent = max(result["upper_ns"], last_high - (start["ns"] - start["error_ns"]))
    seconds, fraction = divmod(spent, NS)
    seconds += int(fraction != 0)
    limit = NS * TEST["test_A_limit_s"]
    bound = ("unproven" if result["upper_ns"] <= limit else
             "contradicted" if result["lower_ns"] > limit else "inconclusive")
    left = TEST["preparation_s"] - seconds
    require(seconds < 2400, "stale approval")
    fits = window <= min(left, 2400 - seconds)
    result.update(delay_ns=last["ns"] - end["ns"], charged_ns=spent, charge_s=seconds,
                  bound=bound, left_s=left, window_s=window,
                  rows=["bootstrap", "prepare"] if fits else ["bootstrap"],
                  outcome="recorded" if fits else "insufficient time reserve",
                  dispatched=0, eligible=False, authorized=False)
    require(digest(result) == digest(receipt["decision"]), "decision mismatch")
    return result


def read(path):
    with path.open("rb") as stream:
        raw = stream.read(65537)
    require(len(raw) <= 65536, "oversize input")
    return json.loads(raw, object_pairs_hook=unique)


if __name__ == "__main__":
    try:
        args = sys.argv[1:]
        only = args[:1] == ["--observe"]
        require(len(args) == 2 + only, "usage: readback.py [--observe] EXTERNAL RECORD")
        anchor, record = (read(Path(arg)) for arg in args[-2:])
        if only:
            answer = dict(observation(anchor, record), eligible=False, authorized=False, dispatched=0)
        else:
            answer = verify(anchor, record)
        print(json.dumps(answer, sort_keys=True))
    except (OSError, ValueError, RecursionError) as failure:
        sys.exit(str(failure))
