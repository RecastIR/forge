"""Run clang-tidy with LLVM 23's co-allocated IR operand storage annotated."""
from collections import defaultdict
from contextlib import suppress
from dataclasses import dataclass
import json
import os
from pathlib import Path
import platform
import re
import shlex
import signal
import subprocess
import sys
import tempfile
import time

from build_guard import reject_unowned
from lint_scope import (expected_variants, first_party_units, owned_units, ownership, phases,
                        qualified_portable, unique_keys, verify_variants)
from style import changed_sources, comparison_base, git, native, sources


CHANGED_LINE_CHECKS = ("readability-identifier-naming", "readability-avoid-nested-conditional-operator")
WORKER_MEMORY = 1536 * 1024**2
DEFAULT_WORKERS = {"Darwin": 3, "Linux": 4}
stop_requested = False

# LLVM User::operator new reserves storage immediately before the object.
# ArrayBound models the C++ object as its own allocation and diagnoses valid
# negative offsets into that prefix. Match the upstream expressions exactly so
# changes to the implementation receive normal analysis.
OPERAND_ACCESS = {
    "User.h": {
        ": OperandTraits<U>::op_begin(const_cast<U*>(that))[Idx];",
        "return *(reinterpret_cast<const Use *const *>(this) - 1);",
        "Use *&getHungOffOperands() { return *(reinterpret_cast<Use **>(this) - 1); }",
        "getOperandList()[i] = Val;",
    },
    "InstrTypes.h": {
        "DEFINE_TRANSPARENT_OPERAND_ACCESSORS(CmpInst, Value)",
        "DEFINE_TRANSPARENT_OPERAND_ACCESSORS(UnaryInstruction, Value)",
    },
    "Operator.h": {"DEFINE_TRANSPARENT_OPERAND_ACCESSORS(GEPOperator, Value)"},
}


def worker_limit(system):
    cpu = os.cpu_count() or 1
    try:
        memory = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
    except (OSError, ValueError):
        memory = WORKER_MEMORY

    if system == "Linux":
        cpu = min(cpu, len(os.sched_getaffinity(0)))
        cgroups = Path("/sys/fs/cgroup")
        relative = next((line[3:] for line in Path("/proc/self/cgroup").read_text().splitlines()
                         if line.startswith("0::")), "/")
        # Check the mount root and each ancestor of this process's cgroup.
        folder = cgroups
        for part in ("", *Path(relative).parts[1:]):
            folder /= part
            with suppress(FileNotFoundError):
                quota, period = (folder / "cpu.max").read_text().split()
                if quota != "max":
                    cpu = min(cpu, int(quota) // int(period))
            with suppress(FileNotFoundError):
                limit = (folder / "memory.max").read_text().strip()
                if limit != "max":
                    memory = min(memory, int(limit))
    return max(1, min(cpu, memory * 3 // 4 // WORKER_MEMORY))


def worker_count(system, value):
    limit = worker_limit(system)
    if not value:
        return min(limit, DEFAULT_WORKERS.get(system, 1))
    if not re.fullmatch(r"[1-9][0-9]{0,8}", value) or int(value) > limit:
        raise ValueError(f"FORGE_LINT_JOBS must be a decimal integer from 1 to {limit} "
                         "for this host's CPU and memory budget.")
    return int(value)


def compile_commands(database):
    path = Path(database) / "compile_commands.json"
    entries = json.loads(path.read_text(), object_pairs_hook=unique_keys)
    if not isinstance(entries, list):
        raise ValueError(f"Expected a compilation database array in {path}")
    commands = defaultdict(list)
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError(f"Invalid compile command in {path}")
        file = entry.get("file")
        directory = entry.get("directory")
        argv = entry.get("arguments")
        command = entry.get("command")
        valid_argv = (isinstance(argv, list) and bool(argv) and all(isinstance(arg, str) for arg in argv)
                      and bool(argv[0]))
        valid_command = isinstance(command, str) and bool(command.strip())
        if not (isinstance(file, str) and file and isinstance(directory, str)
                and Path(directory).is_absolute()
                and entry.keys() <= {"file", "directory", "arguments", "command", "output"}
                and isinstance(entry.get("output", ""), str)
                and (valid_argv or valid_command)
                and ("arguments" not in entry or valid_argv) and ("command" not in entry or valid_command)):
            raise ValueError(f"Invalid compile command for {file!r} in {path}")
        commands[(Path(directory) / file).resolve()].append(entry)
    return commands


def compile_variant(entry, names):
    # Inspect the argv clang-tidy consumes, including its actual object output.
    args = iter(entry.get("arguments") or shlex.split(entry["command"]))
    output = ""
    definitions = {}
    for arg in args:
        if arg == "-o":
            output = next(args, "")
        elif arg.startswith(("-D", "-U")):
            value = arg[2:] or next(args, "")
            name = value.partition("=")[0]
            if name in names:
                if arg.startswith("-D"):
                    definitions[name] = value
                else:
                    definitions.pop(name, None)
    target = re.search(r"(?:^|/)CMakeFiles/([^/]+)\.dir/", output)
    if not target:
        raise ValueError(f"{entry['file']}: missing CMake target in compile command output {output!r}")
    return target[1], sorted(definitions.values())


def observed_variants(commands, expected):
    observed = {}
    for unit, targets in expected.items():
        names = {d.partition("=")[0] for definitions in targets.values() for d in definitions}
        variants = {}
        for entry in commands[Path(unit).absolute()]:
            target, definitions = compile_variant(entry, names)
            if target in variants:
                raise ValueError(f"{unit}: duplicate compile command for target {target}")
            variants[target] = definitions
        observed[unit] = variants
    return observed


def analysis_units(system, scope, candidates, commands, base, changes, owners):
    if scope == "probe" and system == "Linux":
        units = {path for path in candidates if commands[path.absolute()]}
        missing = sorted(candidates - units)
        if missing:
            print("Linux probe has no native compile entries for:", *(str(path) for path in missing), sep="\n  ")
    elif scope == "owned":
        portable = qualified_portable(owners)
        if system == "Darwin" and os.getenv("FORGE_FULL_MACOS_LINT") == "1":
            portable = set()
        units = owned_units(owners, portable, system, base, changes)
    elif scope == "full":
        units = candidates
    else:
        raise ValueError(f"Unknown or unsupported FORGE_LINT_SCOPE={scope!r} on {system}")
    if not units:
        raise ValueError(f"No translation units selected for {system} ({scope})")
    missing = sorted(str(path.absolute()) for path in units if not commands[path.absolute()])
    if missing:
        raise ValueError("Missing first-party compile commands:\n  " + "\n  ".join(missing)
                         + "\nRegenerate the database or run make lint without LINT_DATABASE.")
    return units


def phase_options(changes):
    filters = []
    for path, ranges in sorted(changes.items()):
        if native(path):
            entry = {"name": str(path.absolute())}
            if ranges is not None:
                entry["lines"] = ranges
            filters.append(entry)
    disable = ",".join("-" + check for check in CHANGED_LINE_CHECKS)
    return {
        "whole": ["--checks=" + disable],
        "changed": ["--checks=-*," + ",".join(CHANGED_LINE_CHECKS),
                    "--line-filter=" + json.dumps(filters)],
    }


@dataclass
class Worker:
    source: Path
    started: float
    log: Path
    process: subprocess.Popen

    def kill(self):
        with suppress(ProcessLookupError):
            try:
                os.killpg(self.process.pid, signal.SIGKILL)
            except PermissionError:
                # Darwin can report EPERM when the group leader is exiting.
                with suppress(subprocess.TimeoutExpired):
                    self.process.wait(timeout=0.1)
                os.killpg(self.process.pid, signal.SIGKILL)


def run_phase(command, inputs, limit, logs, records):
    pending = iter(inputs)
    active = []
    finished = {}
    logs.mkdir(parents=True)
    try:
        while active or len(finished) < len(inputs):
            if stop_requested:
                raise KeyboardInterrupt
            for _ in range(limit - len(active)):
                source = next(pending, None)
                if source is None or stop_requested:
                    break
                log = (logs / source).with_suffix(source.suffix + ".log")
                log.parent.mkdir(parents=True, exist_ok=True)
                start = time.monotonic()
                with log.open("wb") as output:
                    try:
                        process = subprocess.Popen([*command, str(source.absolute())],
                                                   stdout=output, stderr=subprocess.STDOUT,
                                                   start_new_session=True)
                    except OSError as error:
                        output.write(f"{error}\n".encode())
                        finished[source] = (log, 1, time.monotonic() - start)
                        continue
                active.append(Worker(source, start, log, process))

            for worker in active[:]:
                status = worker.process.poll()
                if status is not None:
                    finished[worker.source] = (worker.log, status, time.monotonic() - worker.started)
                    active.remove(worker)
            if active:
                time.sleep(0.025)
    finally:
        errors = []
        for worker in active:
            try:
                worker.kill()
            except OSError as error:
                errors.append(error)
                with suppress(OSError):
                    worker.process.kill()
        for worker in active:
            try:
                worker.process.wait(timeout=5)
            except subprocess.TimeoutExpired as error:
                errors.append(error)
        for source in inputs:
            if source not in finished:
                continue
            log, status, elapsed = finished[source]
            output = log.read_text(errors="replace")
            if any(message in output for message in ("Compile command not found.",
                                                     "Error while trying to load a compilation database",
                                                     "Running without flags.")):
                status = status or 1
            records[source] = {"exit": status, "seconds": round(elapsed, 3)}
            if output or status:
                print(f"--- {logs.name} {source} (exit {status}) ---")
                print(output, end="" if output.endswith("\n") else "\n")
        if errors:
            raise OSError(f"clang-tidy worker cleanup failed: {errors[0]}")


def create_overlay(include, headers, folder):
    # clang-tidy filters the spelling used by the include, which can contain
    # "..". Give each owned header its canonical name without changing its contents.
    files = [{"type": "file", "name": path, "external-contents": path, "use-external-name": True}
             for path in headers]
    count = 0
    for name, expressions in OPERAND_ACCESS.items():
        header = Path(include) / "llvm/IR" / name
        lines = header.read_text().splitlines(keepends=True)
        count += sum(line.strip() in expressions for line in lines)
        amended = [line.rstrip() + " // NOLINT(clang-analyzer-security.ArrayBound)\n"
                   if line.strip() in expressions else line for line in lines]
        if amended != lines:
            copy = folder / name
            copy.write_text("".join(amended))
            files.append({"type": "file", "name": str(header), "external-contents": str(copy)})
    if count != sum(map(len, OPERAND_ACCESS.values())):
        raise ValueError("The pinned LLVM headers do not match the operand overlay")
    overlay = folder / "llvm-operands.json"
    overlay.write_text(json.dumps({"version": 0, "use-external-names": False, "roots": files}))
    return overlay


def main(include, tidy, database_flag, database, *translation_units):
    evidence = os.environ.get("FORGE_LINT_EVIDENCE")
    if evidence:
        reject_unowned(evidence)
    system = platform.system()
    limit = worker_count(system, os.environ.get("FORGE_LINT_JOBS"))
    scope = os.environ.get("FORGE_LINT_SCOPE") or ("owned" if system == "Linux" and not translation_units else "full")
    base = comparison_base()
    changes = changed_sources(base)
    candidates = {Path(path).absolute().relative_to(Path.cwd()) for path in translation_units}
    commands = compile_commands(database)
    candidates = candidates or first_party_units()
    owners = ownership(candidates) if scope == "owned" else {}
    units = analysis_units(system, scope, candidates, commands, base, changes, owners)
    counts = {str(path): len(commands[path.absolute()]) for path in sorted(units)}
    variants = {}
    if scope == "owned":
        expected = expected_variants(owners, units)
        variants = observed_variants(commands, expected)
        verify_variants({str(path) for path in units}, expected, counts, variants)
    plan = phases(units, changes)
    options = phase_options(changes)
    headers = [str(path.absolute()) for path in sources() if native(path) and path.suffix == ".h"]
    header_filter = "^(" + "|".join(map(re.escape, headers)) + ")$" if headers else "^$"
    print(f"clang-tidy {scope} analysis on {system}: {len(units)} translation units, {limit} worker(s)", flush=True)
    with tempfile.TemporaryDirectory(prefix="forge-lint-") as temp:
        folder = Path(temp)
        overlay = create_overlay(include, headers, folder)
        command = [tidy, database_flag, database, f"--config-file={Path.cwd() / '.clang-tidy'}",
                   f"--header-filter={header_filter}", f"--vfsoverlay={overlay}", "--use-color=false"]
        logs = Path(evidence) if evidence else folder / "results"
        if evidence:
            logs.mkdir(parents=True, exist_ok=False)
        records = {phase: {} for phase in plan}
        complete = False
        try:
            for phase, inputs in plan.items():
                run_phase([*command, *options[phase]], inputs, limit, logs / phase, records[phase])
            if stop_requested:
                raise KeyboardInterrupt
            complete = all(set(records[phase]) == set(inputs) for phase, inputs in plan.items())
        finally:
            if evidence:
                report = dict(platform=system, scope=scope, base=base, workers=limit, complete=complete,
                              revision=git("rev-parse", "HEAD").decode().strip(),
                              run_id=os.environ.get("FORGE_TEST_RUN_ID", ""),
                              commands=counts, variants=variants,
                              phases={phase: {str(path): item for path, item in results.items()}
                                      for phase, results in records.items()})
                (logs / "analysis.json").write_text(json.dumps(report, indent=2) + "\n")
    return int(not complete or any(result["exit"] for results in records.values() for result in results.values()))


def interrupted(number, frame):
    global stop_requested
    stop_requested = True


if __name__ == "__main__":
    signal.signal(signal.SIGINT, interrupted)
    signal.signal(signal.SIGTERM, interrupted)
    try:
        sys.exit(main(*sys.argv[1:]))
    except KeyboardInterrupt:
        sys.exit("clang-tidy analysis interrupted")
    except (ValueError, OSError) as error:
        sys.exit(str(error))
