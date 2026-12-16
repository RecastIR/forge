"""Frozen timing boundaries and resealed challenges against intact twins."""
from copy import deepcopy
import csv
import json
import subprocess
import sys

from facts import GO, HERE, NS, ROWS, SUBJECT, digest, require, sha
from bindings import save
import adapter
import driver
import readback


class Trace(driver.Recorder):
    def __init__(self):
        super().__init__()
        self.offers = []

    def offer(self, row, elapsed, phase_left, window):
        self.offers.append([row["id"], elapsed, phase_left, window])
        super().offer(row, elapsed, phase_left, window)


def rejected(reason, action):
    try:
        action()
    except ValueError as error:
        require(str(error) == reason, f"expected {reason}, got {error}")
        return
    raise AssertionError("accepted instead of " + reason)


def latched(trace, reason, prefix):
    require(trace.stopped == reason and trace.rows == prefix, "first refusal")
    rejected("already stopped", lambda: trace.offer(ROWS[1], 0, 770, 620))
    require(trace.stopped == reason and trace.rows == prefix, "refusal overwritten")


def historical():
    results = {}
    for name, split in (("indivisible", False), ("illustration", True)):
        trace = Trace()
        rejected("insufficient time reserve", lambda: driver.sequence(*adapter.token(), trace, split=split))
        last = ["build-runner", 484, 116, 121] if split else ["prepare", 0, 600, 605]
        require(trace.offers[-1] == last, "historical offer")
        results[name] = trace.offers.copy()
        latched(trace, "insufficient time reserve", ROWS[:1] + (ROWS[2:6] if split else []))
    return results


def catalogue(name):
    with (HERE / name).open() as source:
        return list(csv.DictReader(source, delimiter="\t"))


def fixture(case):
    def point(offset, error=0):
        return dict(attempt="test-" + case["case"], clock="monotonic/test-boot",
                    ns=100 * NS + offset, error_ns=error)

    a, delay = int(case["A_ns"]), int(case["delay_ns"])
    external = dict(kind="synthetic", start=point(0, int(case["start_error_ns"])),
                    first_work=point(100), handoff=point(a, int(case["handoff_error_ns"])),
                    decision=point(a + delay, int(case["decision_error_ns"])),
                    checkout=dict(device=11, inode=101, clean=True, detached=True, linked=True, overlays=False),
                    cache=dict(device=11, inode=102, state="cold"),
                    artifact=dict(device=11, inode=103, path="$JOB/bootstrap", fresh=True,
                                  bytes=9, sha256=sha(b"synthetic")))
    producer = deepcopy(dict(origin=external["start"], source=SUBJECT, go=GO, command=ROWS[0],
                             checkout=external["checkout"], cache=external["cache"],
                             artifact=external["artifact"], exit=0))
    return external, producer


def boundary(case):
    external, producer = fixture(case)
    plan = adapter.budget()
    trace = Trace()
    result = adapter.record(trace, external, producer, plan)
    expected = {k: int(case[k]) for k in ("A_ns", "delay_ns", "charge_s", "left_s")}
    expected.update(bound=case["bound"], outcome=case["outcome"])
    require(all(result[key] == value for key, value in expected.items()), case["case"])
    require(trace.offers == [["bootstrap", 0, 770, 1],
                             ["prepare", expected["charge_s"], expected["left_s"], 620]], "offer arguments")
    if case["outcome"] == "recorded":
        require(trace.rows == ROWS[:2] and trace.stopped is None, "recording prefix")
        rejected("already recorded", lambda: adapter.record(trace, external, producer, plan))
    else:
        latched(trace, case["outcome"], ROWS[:1])
    receipt = adapter.seal(external, producer, plan, result)
    require(readback.verify(external, receipt) == result, "intact boundary")
    return external, receipt


# One raw edit per challenge, followed by a fresh seal. The shifted-origin
# case also replaces all derived fields with their apparent 150 s values.
DELETE = object()
EDITS = {
    "missing-start": ("external.start", DELETE),
    "missing-clock": ("external.start.clock", DELETE),
    "mixed-clock": ("external.handoff.clock", "monotonic/other"),
    "mixed-attempt": ("external.decision.attempt", "other"),
    "missing-handoff": ("external.handoff", DELETE),
    "missing-decision": ("external.decision", DELETE),
    "early-work": ("external.first_work.ns", 99 * NS),
    "reversed": ("external.decision.ns", 249 * NS),
    "negative-error": ("external.start.error_ns", -1),
    "missing-error": ("external.handoff.error_ns", DELETE),
    "boolean-time": ("external.start.ns", True),
    "fractional-time": ("external.decision.ns", 250.5),
    "wrong-subject": ("producer.source.subject", "0" * 40),
    "wrong-tree": ("producer.source.tree", "0" * 40),
    "wrong-tools": ("producer.source.tools", "0" * 40),
    "wrong-driver": ("producer.go.driver_sha256", "0" * 64),
    "wrong-archive": ("producer.go.archive_sha256", "0" * 64),
    "wrong-installation": ("producer.go.tree_sha256", "0" * 64),
    "dirty": ("producer.checkout.clean", False),
    "overlay": ("producer.checkout.overlays", True),
    "unknown-cache": ("producer.cache.state", DELETE),
    "changed-cache": ("producer.cache.state", "warm"),
    "changed-cwd": ("producer.command.cwd", "$SRC"),
    "changed-argv": ("producer.command.argv", ROWS[0]["argv"] + ["extra"]),
    "failed-bootstrap": ("producer.exit", 1),
    "missing-artifact": ("producer.artifact", DELETE),
    "wrong-artifact": ("producer.artifact.sha256", "0" * 64),
    "malformed-digest": ("producer.artifact.sha256", "x"),
    "unknown-R": ("plan.bounds.remaining", DELETE),
    "unsupported-R": ("plan.bounds.remaining", 0),
    "missing-ctest": ("plan.bounds.ctest", DELETE),
    "missing-shared": ("plan.bounds.shared", DELETE),
    "missing-build": ("plan.bounds.build", DELETE),
    "unsupported-ctest": ("plan.bounds.ctest", 0),
    "borrow-custody": ("plan.phases.custody", 299),
    "short-replay": ("plan.phases.replay", 239),
    "extra-transfer": ("plan.phases.prepare", 771),
    "double-delay": ("decision.charged_ns", 150_500_000_000),
    "split-child": ("decision.rows", ["bootstrap", "build-revision"]),
    "invented-authority": ("decision.authorized", True)
}


def challenge(row, twins, output):
    label, why = row["label"], row["check"]
    original, intact = twins[row["twin"]]
    readback.verify(original, intact)
    external, changed = deepcopy((original, intact))
    producer, plan = changed["producer"], changed["plan"]
    if label == "shifted-origin":
        producer["origin"]["ns"] += NS
        restored = deepcopy(producer)
        restored["origin"]["ns"] -= NS
        require(restored == intact["producer"] and external == original and plan == intact["plan"],
                "unrelated origin edit")
        # Recompute the apparent fit solely from the producer's false origin.
        apparent = external["handoff"]["ns"] - producer["origin"]["ns"]
        charge = (apparent + NS - 1) // NS
        changed["decision"].update(A_ns=apparent, lower_ns=apparent, upper_ns=apparent,
                                   charged_ns=apparent, charge_s=charge, bound="unproven",
                                   left_s=plan["phases"]["prepare"] - charge,
                                   rows=["bootstrap", "prepare"], outcome="recorded")
        require(changed["decision"] == twins["fit"][1]["decision"], "apparent fit")
    elif label == "forged-fit":
        changed["decision"] = twins["fit"][1]["decision"]
    else:
        path, value = EDITS[label]
        *parents, field = path.split(".")
        obj = dict(changed, external=external)
        for part in parents:
            obj = obj[part]
        if value is DELETE:
            del obj[field]
        else:
            obj[field] = value

    receipt = adapter.seal(external, producer, plan, changed["decision"])
    require(receipt["hashes"] != intact["hashes"], "ineffective edit " + label)
    rejected(why, lambda: readback.verify(external, receipt))
    if why != "decision mismatch":
        trace = Trace()
        rejected(why, lambda: adapter.record(trace, external, producer, plan))
        latched(trace, why, [])
    if label == "shifted-origin":
        require(receipt["hashes"]["external"] == intact["hashes"]["external"], "external drift")
        save(output / "shifted.json", receipt)
    return dict(reason=why, twin=row["twin"], hashes_sha256=digest(receipt["hashes"]))


def cli(output, twins):
    external, receipt = twins["one-second"]
    save(output / "external.json", external)
    save(output / "intact.json", receipt)
    save(output / "producer.json", receipt["producer"])
    for args, status in ((["external.json", "intact.json"], 0),
                         (["external.json", "shifted.json"], 1),
                         (["--observe", "external.json", "producer.json"], 0)):
        print("python3.12 -I -B -S readback.py", *args, flush=True)
        run = subprocess.run([sys.executable, "-I", "-B", "-S", HERE / "readback.py", *args],
                             cwd=output, capture_output=True, text=True)
        require(run.returncode == status, "reader exit " + run.stderr)
        if status:
            require(not run.stdout and run.stderr == "changed clock origin\n", "reader diagnostic")
        else:
            result = json.loads(run.stdout)
            expected = receipt["decision"] if len(args) == 2 else dict(
                A_ns=151 * NS, lower_ns=151 * NS, upper_ns=151 * NS, eligible=False,
                authorized=False, dispatched=0)
            require(not run.stderr and result == expected, "reader output")
        print("exit", status, (run.stderr or run.stdout).strip(), flush=True)


def run(output):
    old = historical()
    twins = {case["case"]: boundary(case) for case in catalogue("cases.tsv")}
    challenges = {row["label"]: challenge(row, twins, output) for row in catalogue("challenges.tsv")}
    require(len(twins) == 10 and len(challenges) == 42
            and set(challenges) == set(EDITS) | {"shifted-origin", "forged-fit"}, "catalogue")
    external, receipt = deepcopy(twins["fit"])
    receipt["decision"]["authorized"] = True
    rejected("receipt digest", lambda: readback.verify(external, receipt))
    external["kind"] = "external"
    trace = Trace()
    rejected("external observation only", lambda: adapter.record(
        trace, external, receipt["producer"], receipt["plan"]))
    latched(trace, "external observation only", [])
    del external["decision"]
    require(readback.observation(external, receipt["producer"])["A_ns"] == 150 * NS, "handoff only")
    cli(output, twins)
    print("L1 historical refusals, 10 boundaries, 42 intact-first challenges, digest and external guards",
          flush=True)
    return dict(historical=old, cases={name: r["decision"] for name, (_, r) in twins.items()},
                challenges=challenges, live_credit=0)
