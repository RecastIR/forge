"""One-shot diagnostic on the isolated research ref. No qualification authority."""
import hashlib
import inspect
import json
import os
from pathlib import Path
import platform
import struct
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
EVIDENCE = HERE / "evidence"
SUITE = ROOT / "tests/differential"
PRODUCT = "o2/native/bin/differential_decimal_pairs"
CASE = "arithmetic/flag_sbb"
PREFIX = "artifacts/macos-arm64-differential-debug-a1/" + CASE + "/"
ORIGINAL = "48877853344-1-28aba557c6a698d7d8940e580544a0a6fefa8b88"
SOURCES = {
    "tests/differential/native.py": "818d7f8d6a5d618c0babf43ea2ff98bd0bb0713312dd966f1662f8f37b785e37",
    "tests/differential/process_owner.py": "36169ff6d617de1018711ad862aaf7f6fe34c27db3009c839b69e25b3b161e6c",
    "tests/differential/differential.py": "da97d563633a3b8ab85ab52ad555fd95128d859228b1154a0977d9ae87d12148",
    "tests/differential/test_differential.py": "e2e9068a038de41c42b2c90cf96492335eee7a8b4baf62eeb9a71c6c1e03e7f6",
    "tests/benchmarks/compilation/profile_ownership.py": "c091dd68b79e2393e2db982030f1ab6426fc011927bcb87067abe38961718cdc",
    "tests/differential/manifests/arithmetic_flag_sbb.json": "6dc01f770b4ad99cea278c117dd463ec178506e683ca1fe4637094c7d46b7824",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def inputs():
    for path, digest in SOURCES.items():
        require(sha((ROOT / path).read_bytes()) == digest, path)
    manifest = json.loads((SUITE / "manifests/arithmetic_flag_sbb.json").read_bytes())
    run = json.loads((EVIDENCE / "fourth-hosted-run.json").read_bytes())
    archive = EVIDENCE / "fourth-hosted-receipts.tar.xz"
    digest = sha(archive.read_bytes())
    require(digest == "46be4597d6ce051875041771b8857fc7e43d5acd8f75dac42547b1b59100c615", "archive")
    wanted = {PREFIX + path for path in (PRODUCT, "o2/native/tests/optimized.ll", "result.json")}
    members = {}
    with tarfile.open(archive, "r|xz") as tar:
        for item in tar:
            if item.name in wanted or item.name == "files.sha256":
                require(item.isfile() and item.name not in members and 0 < item.size < 4_194_304, item.name)
                members[item.name] = tar.extractfile(item).read()
    index = members.pop("files.sha256").decode().splitlines()
    require(members.keys() == wanted, "missing member")
    hashes = {path: sha(data) for path, data in members.items()}
    for path, value in hashes.items():
        require(index.count(value + "  " + path) == 1, path)
    result = json.loads(members[PREFIX + "result.json"])
    row = result["variants"]["o2"]
    product = members[PREFIX + PRODUCT]
    require(result["run_id"] == row["run_id"] == ORIGINAL and row == run["failed_cases"][0]["variants"]["o2"]
            and result["fixture_id"] == manifest["id"] == CASE and row["build_config"] == "debug"
            and row["variant"] == "o2" and row["cleanup"]["group"] == 83659
            and result["reference"]["manifest_sha256"] == SOURCES["tests/differential/manifests/arithmetic_flag_sbb.json"]
            and hashes[PREFIX + "result.json"] == "665aaf6154805b4d093727b448a6842283dfc27dfa609f5fb4369a33f8ff9b6b"
            and row["compiler_ir_sha256"] == hashes[PREFIX + "o2/native/tests/optimized.ll"], "producer")
    require(len(product) == 34168 and sha(product) == "9a28ab77069b86b3806a23da6e513b1d255b5d1fa7b789eef6ae8a22a486b3a9"
            and struct.unpack_from("<4I", product) == (0xfeedfacf, 0x100000c, 0, 2), "ARM64 executable")
    return manifest, product, dict(original=ORIGINAL, archive=digest, members=hashes, sources=SOURCES)


def controls():
    sys.path.insert(0, str(SUITE))
    import test_differential as tests

    # Select only the natural status-zero subcase. Keep the fixture, supervisor,
    # assertions and both subcases of the other test verbatim.
    source = inspect.getsource(tests.NativeTests.test_normal_exit_stops_descendant_writers).lstrip()
    require(source.count("for status in (0, 1):") == 1, "writer selection")
    selected = {}
    exec(source.replace("for status in (0, 1):", "for status in (0,):"), vars(tests), selected)

    class Writer(tests.NativeTests):
        test_writer = selected["test_normal_exit_stops_descendant_writers"]

    return tests, unittest.TestSuite([Writer("test_writer"),
                                      tests.NativeTests("test_command_stops_descendants_before_returning")])


def describe(error):
    return dict(type=type(error).__name__, errno=getattr(error, "errno", None), message=str(error))


def observe(tests, suite, manifest, executable, work, receipt):
    owner = tests.process_owner
    native = tests.diff.native
    events = receipt["events"] = []
    settled = receipt["supervisions"] = []
    start = time.monotonic_ns()

    def mark(name, **values):
        events.append(dict(ns=time.monotonic_ns() - start, op=name, **values))

    def trace(frame, event, arg):
        name = frame.f_code.co_name
        line = frame.f_lineno
        local = frame.f_locals
        if event == "exception":
            mark(name + ".exception", line=line, error=describe(arg[1]))
        elif name == "_observe":
            if event == "line" and line == 103:
                mark("kqueue.control", pid=local["self"].pid, timeout=local["timeout"])
            if event == "return":
                mark("observe.return", observed=arg,
                     events=[dict(flags=e.flags, fflags=e.fflags, data=e.data) for e in local.get("events", [])])
        elif name == "_darwin_group_members" and event == "return":
            mark("membership", group=local["group"], members=arg, at_capacity=bool(arg and len(arg) == 2))
        elif name == "_send":
            if event == "line" and line == 156:
                mark(local["operation"], target=local["identity"], signal=int(local["sig"]))
            if event == "return":
                mark("send.return")
        elif name == "close" and event == "line" and line in (195, 206, 207, 212, 219):
            operation = {195: "terminate", 206: "wait", 207: "reaped", 212: "killpg.zero", 219: "occupied"}[line]
            mark(operation, group=local["self"].pid, remaining_s=local["deadline"] - time.monotonic(),
                 status=local["result"]["returncode"])
        elif name == "supervised" and event == "line":
            if line == 79:
                mark("launch", group=local["process"].pid)
            elif line == 93:
                primary = local["primary"]
                settled.append(dict(group=local["process"].pid, cleanup=local["cleanup"],
                                    primary=describe(primary) if primary is not None else None))
                mark("supervision", group=local["process"].pid)
        return trace

    # Trace read-only Python events. No wrappers, additional kernel probes,
    # sleeps, file I/O or replaced clocks on the cleanup path.
    watched = {owner.ProcessOwner._observe.__code__, owner.ProcessOwner.close.__code__,
               owner.ProcessOwner._send.__code__, owner._darwin_group_members.__code__,
               native.supervised.__wrapped__.__code__}

    def dispatch(frame, event, arg):
        return trace if frame.f_code in watched else None

    require(sys.gettrace() is None, "unexpected debugger")
    sys.settrace(dispatch)
    try:
        retirement = {}
        mark("SBB")
        try:
            actual = native.execute(executable, manifest["args"], work, retirement=retirement)
        except (Exception, KeyboardInterrupt) as error:
            receipt["sbb"] = dict(error=describe(error), facts=native.failure_facts(error))
        else:
            receipt["sbb"] = dict(returncode=actual.exit_code, cleanup=retirement,
                                  stdout=sha(actual.stdout), stderr=sha(actual.stderr))
        mark("controls")
        result = unittest.TestResult()
        suite.run(result)
    finally:
        sys.settrace(None)
    receipt["controls"] = dict(methods=result.testsRun, success=result.wasSuccessful(),
                               errors=[str(t) + ": " + msg for t, msg in result.errors + result.failures],
                               skipped=[str(t) for t, _ in result.skipped])


def main():
    require(sys.platform == "darwin" and platform.machine() == "arm64" and sys.version_info[:2] == (3, 12)
            and os.getenv("GITHUB_RUN_ATTEMPT") == "1", "target")
    manifest, product, receipt = inputs()
    tests, suite = controls()
    receipt.update(revision=os.environ["GITHUB_SHA"], run=os.environ["GITHUB_RUN_ID"], attempt=1,
                   kernel=platform.version(), macos=platform.mac_ver()[0], python=sys.version,
                   build=subprocess.check_output(["sw_vers", "-buildVersion"], text=True).strip(),
                   image=os.getenv("ImageVersion"), script=sha(Path(__file__).read_bytes()),
                   order=["Debug O2 flag_sbb", "writer exit 0", "timeout", "interrupt"])
    out = Path(os.environ["RUNNER_TEMP"]) / "retirement"
    out.mkdir()
    try:
        with tempfile.TemporaryDirectory() as folder:
            executable = Path(folder) / "differential_decimal_pairs"
            executable.write_bytes(product)
            executable.chmod(0o700)
            require(executable.read_bytes() == product, "product changed")
            subprocess.run(["codesign", "--verify", "--strict", executable], check=True)
            observe(tests, suite, manifest, executable, out, receipt)
    finally:
        raw = json.dumps(receipt, indent=2) + "\n"
        (out / "observation.json").write_text(raw)
        print("observation.json SHA-256", sha(raw.encode()))
        print("OBSERVATION", json.dumps(receipt, separators=(",", ":")))
    rows = receipt["supervisions"]
    require(len(rows) == 4 and receipt["controls"]["success"] and not receipt["controls"]["skipped"]
            and receipt["sbb"].get("returncode") == 0 and all(r["cleanup"]["status"] == "confirmed" for r in rows),
            "diagnostic incomplete or unconfirmed, retain primary and cleanup results")


if __name__ == "__main__":
    main()
