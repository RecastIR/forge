"""Independent completed-stage comparisons. Never execute commands from a capture."""
import copy
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent / "tool-r4"))
from corpus import MAIN, ID, current, frozen, run, expanded

REPORT, INVENTORY = current.REPORT, current.INVENTORY
OLD = ROOT / "docs/research/application-workloads/a1-exec1/evidence"
TIMEOUT = "48892092174-1-a66d5a486ebdea96298818480818c5423e80acfa"
ORIGINAL = "/Users/runner/work/forge/forge/build"
REGEX = subprocess.check_output([sys.executable, "-B", MAIN / current.ORACLE,
                                 "--suite", "release", "--ctest-regex"]).decode().removesuffix("\n")
WORKER = Path(os.environ["W"]).resolve()


def authenticated(path, expected, names):
    with path.open("rb") as f:
        assert sha256(f.read()).hexdigest() == expected
    files = {}
    with tarfile.open(path, "r|xz") as archive:
        for member in archive:
            key = member.name.removeprefix("./")
            if key in names or key == "files.sha256":
                assert member.isfile() and key not in files
                files[key] = archive.extractfile(member).read()
    hashes = {}
    for line in files.pop("files.sha256").decode().splitlines():
        digest, name = line.split(maxsplit=1)
        name = name.removeprefix("./")
        assert name not in hashes
        hashes[name] = digest
    assert files.keys() == names
    for key, data in files.items():
        assert current.digest(data) == hashes[key]
    return files


def prepare(work):
    assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=MAIN).decode().strip() == ID
    for name in ("tools/test-forge.sh", "tools/native_oracles.py", "cmake/workflow.py",
                 "tests/integration/process_inventory.py", "tests/integration/lift_inventory.py"):
        assert (MAIN/name).read_bytes() == current.git("show", ID+":"+name)
    checksum, pairs = current.archive(work)
    assert checksum == frozen["archive_sha256"]
    paths = {p: f"artifacts/native-timings-{p}-a1/stages.tsv" for p in ("dev", "sanitize")}
    paths["release"] = "artifacts/diagnostics-presets-a1/_temp/presets.tsv"
    timed = authenticated(work/"archive.tar.xz", checksum, set(paths.values()))
    info = json.loads((OLD/"fifth-hosted-archive.json").read_bytes())
    folder = "artifacts/native-timings-sanitize-a1/"
    failed = authenticated(OLD/info["archive"], info["sha256"], {folder+n for n in (REPORT, INVENTORY, "stages.tsv")})
    result = {}
    for label in ("dev", "sanitize", "release", "timeout"):
        historical = label == "timeout"
        preset = "sanitize" if historical else label
        if historical:
            xml, capture, timing = (failed[folder+n] for n in (REPORT, INVENTORY, "stages.tsv"))
            assert b"--show-only=json-v1" not in current.git("show", TIMEOUT.split("-")[-1]+":cmake/workflow.py")
        else:
            xml, capture = pairs[preset]
            timing = timed[paths[preset]]
            row, = (r for r in frozen["observations"] if r["case"] == "original" and r["preset"] == preset)
            assert (current.digest(xml), current.digest(capture)) == (row["xml_sha256"], row["inventory_sha256"])
        lines = timing.decode().splitlines()
        steps = []
        for line in lines:
            name, sec, code = line.split("\t")
            if name.startswith(preset+" "):
                steps.append(dict(seconds=float(sec), exit=int(code)))
            if name == ("debug" if preset == "dev" else preset):
                break
        assert len(steps) == 3 and (int(code), steps[2]["exit"]) == ((2, 8) if historical else (0, 0))
        observation = dict(preset=preset, run_id=TIMEOUT if historical else run, build_root=ORIGINAL,
                           make_exit=int(code), steps=steps, report_sha256=current.digest(xml),
                           preflight_sha256="" if historical else current.digest(capture))
        if preset == "release":
            observation["release_filter"] = REGEX
        result[label] = (observation, xml, capture)
        d = work/label
        d.mkdir()
        (d/REPORT).write_bytes(xml)
        (d/INVENTORY).write_bytes(capture)
        (d/"completion.json").write_text(json.dumps([observation])+"\n")
        (d/"original.tsv").write_bytes(timing)
    return result


def specimens(data):
    for label, (row, xml, capture) in data.items():
        yield label, row, xml, capture
    dev, xml, capture = data["dev"]
    for label in ("make-pass", "make-empty", "make-invalid", "missing", "stale", "postflight",
                  "changed-capture", "no-capture", "wrong-root", "marker", "matched", "ctest"):
        row = copy.deepcopy(dev)
        report, inv = xml, capture
        if label.startswith("make"):
            row["make_exit"] = 42
        if label in ("make-empty", "missing", "stale"):
            row["report_sha256"] = ""
            if label != "stale":
                report = None
        if label == "make-invalid":
            report = xml.replace(b'name="cli"', b'name="lost"', 1)
            assert report != xml
            row["report_sha256"] = current.digest(report)
        if label == "changed-capture":
            inv += b" "
        if label in ("no-capture", "postflight"):
            row["preflight_sha256"] = ""
            if label == "no-capture":
                inv = None
        if label == "wrong-root":
            row["build_root"] += "-other"
        if label == "ctest":
            row["steps"][2]["exit"] = 8
            row["make_exit"] = 2
        yield label, row, report, inv
    for label, report, inv, status in expanded(xml, capture):
        if label in ("late-stderr", "split-stderr", "split-truncation", "foreign-run", "dependency",
                     "lift", "double-missing", "fixture", "alias", "working-dir", "terminal-preset-False"):
            yield label, dict(dev, report_sha256=current.digest(report), preflight_sha256=current.digest(inv)), report, inv
    for role in ("dev", "release"):
        row, report, inv = data[role]
        if role == "release":
            yield "release-make", dict(row, make_exit=42), report, inv
        for test in (["cli"] if role == "release" else ["cli", "backend_lifetime"]):
            tree = ET.fromstring(report)
            ET.SubElement(current.testcase(tree, test), "failure")
            modified = ET.tostring(tree)
            yield role+"-failed-"+test, dict(row, report_sha256=current.digest(modified)), modified, inv
    for label in ("wrong_preset","late_truncation","split_truncation"):
        case, = (r for r in current.controls("dev",*data["dev"][1:]) if r[0]==label)
        _, report, inv = case[:3]
        yield label, dict(dev, report_sha256=current.digest(report), preflight_sha256=current.digest(inv)), report, inv
    over = b"<r>"+b"<testcase/>"*4097+b"</r>"
    yield "over-limit", dict(dev, report_sha256=current.digest(over)), over, capture
    yield "changed-report", dev, xml+b" ", capture


def install(repo):
    for path in ("tools/test-forge.sh", current.ORACLE, "tests/integration/lift_inventory.py",
                 "tests/integration/lift-inventory.json", "tests/integration/process_inventory.py",
                 "tests/integration/process-inventory.json"):
        (repo/path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(MAIN/path, repo/path)
    for name in ("git", "cmake", "ctest", "make"):
        dest = repo/"tools"/name
        dest.write_text("#!/bin/sh\nset -eu\n"+(MOCK if name == "make" else ":\n"))
        dest.chmod(0o700)


MOCK = r'''
case "$2" in
    PRESET=xcode) exit 0 ;;
    PRESET=*) preset=${2#PRESET=} ;;
    *) exit 0 ;;
esac
dir="$BUILD_ROOT/$preset"
src="$REPLAY_INPUT/$preset"
test ! -e "$dir/required-tests.xml" || exit 43
printf '%s\n' make "$@" > "$src/argv"
printf '%s\n' "$CTEST_PARALLEL_LEVEL" "$FORGE_NATIVE_GATE" "$FORGE_TEST_RUN_ID" "${FORGE_MEMORY_EVENT_CONFIGURATION:-}" "${CMAKE_ARGS:-}" > "$src/env"
for name in inventory.json required-tests.xml; do
    if test -f "$src/$name"; then cp "$src/$name" "$dir/$name"; fi
done
if test -n "${FORGE_CI_TIMING_FILE:-}"; then cat "$src/times" >> "$FORGE_CI_TIMING_FILE"; fi
if test -n "${GITHUB_STEP_SUMMARY:-}"; then cat "$src/notes" >> "$GITHUB_STEP_SUMMARY"; fi
exit "$(cat "$src/status")"
'''


def materialize(area, rows):
    for row, xml, inv in rows:
        dest = area/row["preset"]
        dest.mkdir(parents=True)
        for name, body in ((REPORT, xml), (INVENTORY, inv)):
            if body is not None:
                (dest/name).write_bytes(body)
        label = row["preset"]+(" Release " if row["preset"] == "release" else " Debug ")
        times, notes = "", ""
        for step, name in zip(row["steps"], ("CMake configure", "build", "CTest"), strict=True):
            seconds, code = step["seconds"], step["exit"]
            times += f"{label}{name}\t{seconds:.1f}\t{code}\n"
            notes += f"- {label}{name} took {seconds:.1f}s (exit {code})\n"
        (dest/"times").write_text(times)
        (dest/"notes").write_text(notes)
        (dest/"status").write_text(str(row["make_exit"]))


def env_for(area, run_id):
    return dict(os.environ, GITHUB_OUTPUT=str(area/"output"), GITHUB_STEP_SUMMARY=str(area/"summary"),
                FORGE_CI_TIMING_FILE=str(area/"presets.tsv"), FORGE_TEST_RUN_ID=run_id, CTEST_PARALLEL_LEVEL="1",
                FORGE_MEMORY_EVENT_EVIDENCE="", FORGE_MEMORY_EVENT_CONFIGURATION="", FORGE_MACOS_TOOLCHAIN="",
                FORGE_PRESET_CCACHE="", CMAKE_ARGS="", FORGE_XCODE_PROVISION="success", FORGE_RELEASE_PROVISION="success")


def args(scope, area, run_id):
    return ["--replay-stage", "--scope", scope, "--run-id", run_id, "--evidence", area/"capture"]


def read(path):
    return path.read_text() if path.exists() else ""


def observed(area, preset, incumbent):
    root = area/("shadow build π" if incumbent else "capture")
    timing = area/"presets.tsv" if preset == "release" else root/preset/"stages.tsv"
    summary = re.sub(r" took [0-9]+s ", " took Ns ", read(area/"summary"))
    times = re.sub(r"(?m)^(debug|dev_oracles|sanitize|sanitize_oracles|release)\t\d+\t", r"\1\tN\t", read(timing))
    output = read(area/"output")
    if incumbent and preset == "release":
        assert output.splitlines()[1:] == ["xcode_debug=success", "xcode_release_build=success",
                                           "xcode_release_ctest=success", "layout=success"]
        output = output.splitlines(keepends=True)[0]
        summary = summary.split("- xcode_debug took")[0]
        times = times.split("xcode_debug\t")[0]
    return dict(summary=summary, timing=times, output=output)


def compare(work, data, prefix):
    repo = work/"shell"
    install(repo)
    # In a second disposable copy, replace just the completed Release boundary.
    # Keep the real independent Xcode, layout and aggregate control flow.
    candidate_script = repo/"tools/shadow-presets.sh"
    original = (repo/"tools/test-forge.sh").read_text()
    call = 'CMAKE_ARGS="$release_args" stage release release_tests || status=1'
    assert original.count(call)==1
    replacement = '(cd "$SHADOW_CWD" && '+shlex.join([str(v) for v in prefix])+(
        ' --replay-stage --scope release --run-id "$FORGE_TEST_RUN_ID"'
        ' --evidence "$SHADOW_CAPTURE" < "$SHADOW_INPUT") || status=1')
    candidate_script.write_text(original.replace(call,replacement))
    candidate_script.chmod(0o700)
    records = []
    for label, original, xml, inv in specimens(data):
        row = copy.deepcopy(original)
        preset = row["preset"]
        area = work/("case "+label+" π")
        area.mkdir()
        base = area/"shadow build π"
        dest = base/preset
        dest.mkdir(parents=True)
        for config in ("Debug", "Release"):
            xcode = base/"xcode"/config/"forge"
            xcode.parent.mkdir(parents=True)
            xcode.touch(mode=0o700)
        # The incumbent must remove this fresh-looking previous file.
        (dest/REPORT).write_bytes(data[preset][1])
        inputs = area/"input"
        materialize(inputs, [(row, None if label == "stale" else xml, inv)])
        shadow = area/"candidate"
        shadow.mkdir()
        materialize(shadow/"capture", [(row, xml, inv)])
        if label == "marker":
            for d in (dest, shadow/"capture"/preset):
                (d/"guest-process.active").touch()
        reference = env_for(area, row["run_id"])
        candidate = env_for(shadow, row["run_id"])
        for env in (reference, candidate):
            env["CTEST_PARALLEL_LEVEL"] = {"dev": "3", "sanitize": "2", "release": "1"}[preset]
            if label == "matched":
                env["FORGE_MACOS_TOOLCHAIN"] = "matched"
        reference.update(PATH=str(repo/"tools")+":"+os.environ["PATH"], BUILD_ROOT=str(base), REPLAY_INPUT=str(inputs))
        cmd = [repo/"tools/test-forge.sh", "--native-"+("presets" if preset == "release" else preset)]
        py = subprocess.run(cmd, cwd=repo, env=reference, capture_output=True, timeout=20)
        ref = observed(area, preset, True)
        if label != "marker":
            assert (dest/REPORT).exists() == (xml is not None and label != "stale")
            source = inputs/preset
            row["make_args"] = (source/"argv").read_text().replace(str(base), row["build_root"]).splitlines()
            assert (source/"env").read_text().splitlines() == [reference["CTEST_PARALLEL_LEVEL"], preset,
                        row["run_id"], "" if preset == "release" else preset, ""]
        go = subprocess.run([*prefix, *args(preset, shadow, row["run_id"])], input=json.dumps([row]).encode(),
                            cwd=WORKER, env=candidate, capture_output=True, timeout=20)
        got = observed(shadow, preset, False)
        diff = {"missing":3, "stale":3, "make-empty":42, "postflight":1, "changed-capture":1,
                "wrong-root":1, "over-limit":3, "changed-report":3, "no-capture":1}
        if label in diff:
            assert go.returncode == diff[label] and go.stdout == b"", (label, go, got)
            expected_output = "debug=failure\n" if label == "make-empty" else "debug=success\ndev_oracles=failure\n"
            assert got["output"] == expected_output
            if label == "make-empty":
                assert got["timing"] == ref["timing"] and py.returncode == 42
            else:
                assert got["timing"].endswith(f"dev_oracles\tN\t{go.returncode}\n")
                stronger = label in ("changed-report", "postflight", "wrong-root", "changed-capture")
                assert py.returncode == (0 if stronger else 1)
            if go.returncode == 1:
                reason = {"changed-capture": b"changed preflight inventory",
                          "wrong-root": b"configured inventory belongs to another build directory"}
                assert go.stderr.endswith(reason.get(label, b"missing original configured CTest inventory")+b"\n")
                assert got["summary"].index("Native CTest incomplete") < got["summary"].index("dev_oracles took")
            else:
                code = {"over-limit": "resource_limit", "changed-report": "report_identity"}
                assert json.loads(go.stderr)["code"] == code.get(label, "unbound_report")
        else:
            expected = row["make_exit"] if label == "release-make" else py.returncode
            assert (go.returncode, go.stdout, go.stderr, got) == (expected, py.stdout, py.stderr, ref), (label, py, go, ref, got)
        if preset=="release":
            outer = area/"outer"
            outer.mkdir()
            stream = outer/"input"
            stream.write_text(json.dumps([row]))
            env = reference | env_for(outer,row["run_id"])
            env.update(PATH=reference["PATH"],SHADOW_CWD=str(WORKER),SHADOW_CAPTURE=str(shadow/"capture"),
                       SHADOW_INPUT=str(stream))
            other = subprocess.run([candidate_script,"--native-presets"],cwd=repo,env=env,capture_output=True,timeout=20)
            assert (other.returncode,other.stderr,read(outer/"output"))==(py.returncode,py.stderr,read(area/"output")),other
        if row["make_exit"] and preset != "release":
            assert "oracles=" not in got["output"] and go.returncode == row["make_exit"]
        for name, original_bytes in ((REPORT, xml), (INVENTORY, inv)):
            path = shadow/"capture"/preset/name
            assert (path.read_bytes() if path.exists() else None) == original_bytes
        records.append(dict(case=label, input=row, python=py.returncode, worker=go.returncode,
                            publication=got, diagnostics=go.stderr.decode().replace(str(shadow), "$SHADOW"),
                            comparison="typed or stronger binding" if label in diff else "stage parity",
                            independent_continuation=preset=="release"))
    return records


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as name:
        work = Path(name).resolve()
        data = prepare(work)
        rows = compare(work, data, sys.argv[2:])
        Path(sys.argv[1]).write_text(json.dumps(rows, indent=1)+"\n")
        print(len(rows), "completed stage comparisons")
