"""Reviewed guest-process partition, configured commands and terminal receipts."""
import hashlib
import json
import math
from pathlib import Path
import re

GROUPS = {"guest_process": "process", "guest_process_managed": "managed"}
WATCHDOG = {"process": 95, "managed": 65}
TARGET = {"process": 75, "managed": 50}
PREFIX = "process record "
MANAGED = "test_memory_event_qualification"
RETIREMENT = "test_native_fault_retirement"
SOURCES = ("tests/integration/process_inventory.py", "tests/integration/process-inventory.json",
           "tests/integration/process_execution.py")


def unique(pairs):
    mapping = dict(pairs)
    if len(mapping) != len(pairs):
        raise ValueError("duplicate process inventory key")
    return mapping


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def inventory():
    groups = json.loads(Path(__file__).with_name("process-inventory.json").read_bytes(), object_pairs_hook=unique)
    if (set(groups) != set(GROUPS.values()) or list(groups["managed"]) != [MANAGED]
            or MANAGED in groups["process"] or RETIREMENT not in groups["process"]
            or len(groups["process"]) != 27):
        raise ValueError("invalid process method partition")
    for group, totals in (("process", (162, 64, 623, 146, 424)), ("managed", (88, 29, 281, 58, 206))):
        rows = groups[group].values()
        if tuple(sum(row[k] for row in rows) for k in
                 ("subtests", "batches", "calls", "products", "occurrences")) != totals:
            raise ValueError(f"{group}: reviewed process totals differ")
    return groups


def method_summary(subtests, batches, calls, references):
    # Incidental platform queries vary with Python and host caches.
    required = [row for row in calls if row[0] != "host"]
    return dict(subtests=len(subtests), batches=len(batches), calls=len(required),
                products=sum(row[0] == "link" for row in required),
                occurrences=sum(row[4] for row in required),
                sha256=digest([subtests, batches, required, references]))


def properties(test):
    return unique([(p["name"], p["value"]) for p in test["properties"]])


def validate_configuration(tests, preset):
    """Bind the command to the configured PE generator and native build products."""
    if preset not in ("dev", "sanitize", "release"):
        raise ValueError("unknown native preset")
    by_name = unique([(t["name"], t) for t in tests])
    selected = {"guest_process": "process"} if preset == "release" else GROUPS
    actual = {name for name, row in by_name.items() if name.startswith("guest_process")
              or any(Path(arg).name == "test_process.py" for arg in row.get("command", []))}
    if actual != set(selected) or "fixtures" not in by_name or sum(WATCHDOG.values()) != 160:
        raise ValueError("invalid guest_process group selection or budget")
    fixture = by_name["fixtures"]
    setup = fixture.get("command", [])
    if (len(setup) < 4 or setup[1] != "-B" or not setup[2].endswith("/tests/fixtures/generate.py")
            or properties(fixture).get("FIXTURES_SETUP") != ["pe_images"]):
        raise ValueError("invalid process fixture command")
    config = "Release" if preset == "release" else "Debug"
    fixtures = Path(setup[3])
    build = fixtures.parent.parent
    if fixtures != build / "fixtures" / config or not fixtures.is_absolute():
        raise ValueError("wrong process fixture configuration")
    script = Path(setup[2]).parents[1] / "integration/test_process.py"
    executable = by_name.get("native_executable", {}).get("command", [])
    commands = {}
    for name, group in selected.items():
        row = by_name[name]
        command = row.get("command", [])
        props = properties(row)
        if (row.get("config", config) != config or props.get("FIXTURES_REQUIRED") != ["pe_images"]
                or props.get("DEPENDS") != ["fixtures"] or props.get("RESOURCE_LOCK") != ["guest_process"]
                or props.get("SKIP_RETURN_CODE") != 77 or props.get("TIMEOUT") != WATCHDOG[group]
                or props.get("WORKING_DIRECTORY") != str(build / "tests")
                or set(props) - {"FIXTURES_REQUIRED", "DEPENDS", "RESOURCE_LOCK", "TIMEOUT",
                                 "SKIP_RETURN_CODE", "WORKING_DIRECTORY", "COST"}):
            raise ValueError(f"{name}: invalid scheduling, fixture or watchdog")
        if len(command) < 18:
            raise ValueError(f"{name}: incomplete process command")
        llvm = Path(command[6]).parent
        objects = build / "tests/CMakeFiles"
        expected = [setup[0], "-B", str(script), "--group=" + group, str(build / "forge"), str(fixtures),
                    str(llvm / "opt"), str(llvm / "llc"), str(build / "tests/lift_contract"),
                    str(objects / "process_harness.dir/support/process.cpp.o"),
                    str(objects / "abi_service_harness.dir/support/abi_services.cpp.o"),
                    str(build / "libforge_runtime.a")]
        linker = command[12:]
        flags = ["-fsanitize=address,undefined"] if preset == "sanitize" else []
        if (command[:12] != expected or not llvm.is_absolute()
                or setup[4:] != ["--mc", str(llvm / "llvm-mc"), "--link", str(llvm / "lld-link"),
                                 "--dlltool", str(llvm / "llvm-dlltool"), "--clang", str(llvm / "clang"),
                                 "--readobj", str(llvm / "llvm-readobj")]
                or executable[4:6] != [str(fixtures), command[4]] or executable[7:9] != command[6:8]
                or executable[11:12] != command[9:10] or executable[13:] != [command[11], linker[2], *linker[4:-2]]
                or (preset != "release" and by_name["native"]["command"][10:] != linker)
                or linker[:2] != ["xcrun", "--sdk"] or not linker[2] or not Path(linker[3]).is_absolute()
                or linker[4:-2] not in (flags, flags + ["-mmacosx-version-min=15.0"])
                or linker[-2:] != ["-arch", "arm64"]):
            raise ValueError(f"{name}: wrong native CTest command")
        commands[group] = command
    if "managed" in commands and commands["managed"][4:] != commands["process"][4:]:
        raise ValueError("different native process products")
    return commands


def validate_output(case, group, *, command=None, run=None, preset=None):
    name = case.get("name")
    duration = float(case.get("time", "nan"))
    if not math.isfinite(duration) or not 0 < duration <= WATCHDOG[group]:
        raise ValueError(f"{name}: invalid CTest duration")
    output = case.findtext("system-out") or ""
    if len(case.findall("system-out")) != 1 or len(case.findall("system-err")) > 1:
        raise ValueError(f"{name}: ambiguous CTest streams")
    if not output.endswith("\n"):
        raise ValueError(f"{name}: interrupted terminal record")
    rows = [json.loads(line[len(PREFIX):], object_pairs_hook=unique)
            for line in output.splitlines() if line.startswith(PREFIX)]
    expected = inventory()[group]
    if (len(rows) != len(expected) + 2 or rows[0] != ["selected", group, list(expected)]
            or digest(rows[1:-1]) != digest([["passed", key, value] for key, value in expected.items()])):
        raise ValueError(f"{name}: incomplete or changed process methods, cases or operations")
    terminal = rows[-1]
    if (not isinstance(terminal, list) or len(terminal) != 4 or terminal[:3] != ["complete", group, digest(expected)]
            or not isinstance(terminal[3], dict)):
        raise ValueError(f"{name}: missing process completion")
    receipt = terminal[3]
    if (set(receipt) != {"start_ns", "end_ns", "run", "preset", "command", "artifact"}
            or any(type(receipt[key]) is not int for key in ("start_ns", "end_ns"))
            or not 0 < receipt["start_ns"] < receipt["end_ns"]
            or (receipt["end_ns"] - receipt["start_ns"]) / 1e9 > duration + 0.01
            or not isinstance(receipt["run"], str) or not receipt["run"]
            or receipt["preset"] not in ("dev", "sanitize", "release")
            or any(not isinstance(receipt[key], str) or not re.fullmatch("[a-f0-9]{64}", receipt[key])
                   for key in ("command", "artifact"))
            or (command is not None and receipt["command"] != digest(command))
            or (run is not None and receipt["run"] != run)
            or (preset is not None and receipt["preset"] != preset)):
        raise ValueError(f"{name}: wrong process producer, command or interval")
    return duration, receipt


def results(cases, *, release=False, commands=None, run=None, preset=None):
    selected = {"guest_process": "process"} if release else GROUPS
    rows = unique([(case.get("name"), case) for case in cases if case.get("name", "").startswith("guest_process")])
    if set(rows) != set(selected):
        raise ValueError("missing or unexpected guest_process CTest")
    seconds, receipts = {}, {}
    for name, group in selected.items():
        case = rows[name]
        if case.get("status") != "run" or any(case.find(k) is not None for k in ("failure", "skipped", "error")):
            raise ValueError(f"{name}: unsuccessful CTest")
        seconds[group], receipts[group] = validate_output(
            case, group, command=commands[group] if commands else None, run=run, preset=preset)
    check_budget(seconds)
    intervals = sorted((row["start_ns"], row["end_ns"]) for row in receipts.values())
    if (len({(row["run"], row["preset"]) for row in receipts.values()}) != 1
            or (receipts["process"]["preset"] == "release") != release
            or (len(intervals) == 2 and intervals[0][1] > intervals[1][0])):
        raise ValueError("overlapping or mixed process results")
    return seconds, receipts


def check_budget(seconds):
    if sum(seconds.values()) > 160:
        raise ValueError("cumulative guest_process watchdog exceeded")
    for group, value in seconds.items():
        if not math.isfinite(value) or not 0 < value <= WATCHDOG[group]:
            raise ValueError(f"{group}: invalid CTest duration")
