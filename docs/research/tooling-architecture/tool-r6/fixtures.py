"""R6 disposable registration and execution controls. No guest or qualification runs.

Use the independent main checkout for stage(). Every command below is either
the real build workflow or a small, explicitly synthetic CTest child. The
process records describe test data. Only launcher identity, execution, run,
timing and the digest of the fixture input are observed here.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

PRESETS = ("dev", "sanitize", "release")
VARIANTS = ("ok", "missing_mandatory", "missing_extra", "unexpected", "duplicate",
            "wrong_command", "fixture", "watchdog", "fail", "reject", "block")
INPUTS = (
    "Makefile", "CMakePresets.json", "cmake/workflow.py", "cmake/dependencies.cmake",
    "cmake/llvm.cmake", "conanfile.py", "conan.lock", "requirements-build.txt",
    "tools/test-forge.sh", "tools/native_oracles.py",
    "tests/integration/lift_inventory.py", "tests/integration/lift-inventory.json",
    "tests/integration/lift_evidence_fixtures.py", "tests/integration/process_inventory.py",
    "tests/integration/process-inventory.json", "tests/integration/process_execution.py",
    "tests/integration/process_evidence_fixtures.py",
)

# Keep Forge's actual toolchain, dependency and sanitizer checks. Replace the
# application targets with one executable exercised by ordinary CTest rows.
TARGETS = """
find_package(Python3 3.12 EXACT REQUIRED COMPONENTS Interpreter)
include(CTest)
add_executable(fixture fixture.cpp)
configure_forge_cxx(fixture)
target_link_options(fixture PRIVATE ${sanitizer_link_flags})
add_subdirectory(tests)
"""
PROGRAM = r"""#include <fcntl.h>
#include <unistd.h>

#include <string>

int main(int argc, char **argv) {
    if (argc < 2) {
        return 2;
    }

    const std::string line = std::string(argv[1]) + "\n";
    const int fd = open("../executed.txt", O_WRONLY | O_APPEND | O_CREAT, 0600);
    if (fd < 0) {
        return 3;
    }

    const auto count = write(fd, line.data(), line.size());
    if (close(fd) != 0 || count != static_cast<ssize_t>(line.size())) {
        return 4;
    }

    return argc == 3 && std::string(argv[2]) == "fail" ? 9 : 0;
}
"""


def stage(source: Path, repo: Path, variant: str = "ok"):
    repo.mkdir(parents=True, exist_ok=True)
    if any(repo.iterdir()):
        raise ValueError(f"expected empty disposable source at {repo}")
    for name in INPUTS:
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source / name, repo / name)
    shutil.copytree(source / "conan/profiles", repo / "conan/profiles")
    prefix, marker, _ = (source / "CMakeLists.txt").read_text().partition("include(cmake/native_target.cmake)")
    if not marker:
        raise ValueError("cannot identify the independent build preamble")
    (repo / "CMakeLists.txt").write_text(prefix + TARGETS)
    (repo / "fixture.cpp").write_text(PROGRAM)
    (repo / "tests/fixtures").mkdir()
    for child in ("fixtures/generate.py", "integration/test_process.py", "integration/test_functions.py"):
        shutil.copyfile(__file__, repo / "tests" / child)
    duplicate = repo / "tests/duplicate"
    duplicate.mkdir()
    (duplicate / "CMakeLists.txt").write_text("add_test(NAME cli COMMAND fixture cli)\n")
    (repo / "tests/CMakeLists.txt").write_text('include("${FORGE_PRESET}.cmake")\n')
    _prepare(repo, variant)


def variant(repo: Path, variant: str):
    """Change the next configuration of a private, idle fixture."""
    _prepare(repo, variant)


def _prepare(repo, choice):
    if choice not in VARIANTS:
        raise ValueError(choice)
    # Isolate main's module resolution from the harness and the candidate.
    subprocess.run([sys.executable, "-B", Path(__file__).resolve(), choice], cwd=repo, check=True)


def provision(repo, env, preset):
    if preset not in PRESETS or not env.get("CONAN_HOME"):
        raise ValueError("expected a test preset and a private Conan home")
    return subprocess.run(["make", "provision", f"PRESET={preset}", "CACHE_ONLY=1"],
                          cwd=repo, env=env, check=True)


def _register(choice):
    sys.path.insert(0, str(Path.cwd() / "tools"))
    import native_oracles as oracle
    from process_evidence_fixtures import configured

    if tuple(map(len, (oracle.REQUIRED, oracle.NATIVE_TESTS, oracle.RELEASE_REQUIRED))) != (57, 89, 7):
        raise ValueError("independent suites changed, review fixture coverage")
    for preset in PRESETS:
        names = list(oracle.NATIVE_TESTS)
        if preset == "release":
            names.remove("guest_process_managed")  # Real -R must still filter the other rows.
        if choice == "missing_mandatory":
            names.remove("cli")
        if choice == "missing_extra":
            names.remove("backend_lifetime")
        if choice == "unexpected":
            names.append("unexpected")

        lines = []
        for name in names:
            row = configured(name, preset)
            command = row.get("command", ["fixture", name])
            if name in ("native", "native_executable"):
                command[:2] = ["fixture", name]
            if name == "cli" and choice == "fail":
                command.append("fail")
            if name == "guest_process" and choice == "wrong_command":
                command[4] += ".wrong"
            args = " ".join(json.dumps(_relocate(arg)) for arg in command)
            lines.append(f"add_test(NAME {name} COMMAND {args})")
            for prop in row.get("properties", []):
                key, value = prop["name"], prop["value"]
                # Let CTest itself expand the fixture dependency and derive cwd.
                if key in ("DEPENDS", "WORKING_DIRECTORY"):
                    continue
                if name == "guest_process":
                    if choice == "fixture" and key == "FIXTURES_REQUIRED":
                        value = ["unknown"]
                    if choice == "watchdog" and key == "TIMEOUT":
                        value -= 1
                if isinstance(value, list):
                    value = ";".join(value)
                lines.append(f'set_tests_properties({name} PROPERTIES {key} "{value}")')
        if choice == "duplicate":
            lines.append("add_subdirectory(duplicate)")
        Path(f"tests/{preset}.cmake").write_text("\n".join(lines) + "\n")
    Path("variant.txt").write_text(choice)


def _relocate(word):
    if word == "python":
        return "${Python3_EXECUTABLE}"
    if word.startswith("/build/"):
        return "${PROJECT_BINARY_DIR}" + word.removeprefix("/build")
    if word.startswith("/tests/"):
        return "${PROJECT_SOURCE_DIR}" + word
    if word.startswith("/llvm/"):
        return "${llvm_bin}" + word.removeprefix("/llvm")
    return word


def _child():
    # The synthetic driver runs at the registered script's lexical path.
    tests = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(tests / "integration"))
    build = Path.cwd().parent
    choice = (tests.parent / "variant.txt").read_text()
    name = {"--group=process": "guest_process", "--group=managed": "guest_process_managed"}.get(
        sys.argv[1], sys.argv[1])
    if Path(__file__).name == "generate.py":
        name = "fixtures"
    with (build / "executed.txt").open("a") as log:
        print(name, file=log)
    print("Synthetic R6 control only")
    if name == "fixtures":
        if choice == "block":
            (build / "child.pid").write_text(str(os.getpid()))
            time.sleep(60)
        folder = Path(sys.argv[1])
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "setup").write_text(os.environ["FORGE_TEST_RUN_ID"])
        return

    run = os.environ["FORGE_TEST_RUN_ID"]
    if (Path(sys.argv[3]) / "setup").read_text() != run:
        raise ValueError("missing setup for this run")
    if name.startswith("lift_"):
        from xml.etree import ElementTree
        from lift_evidence_fixtures import add_lift_stream
        case = ElementTree.Element("testcase", name=name)
        add_lift_stream(case)
        print(case.findtext("system-out"))
        return

    import process_execution as owner
    import process_inventory as policy
    group = policy.GROUPS[name]
    start = time.monotonic_ns()
    command = owner.command_digest()
    expected = policy.inventory()[group]
    owner.record("selected", group, list(expected))
    for key, value in expected.items():
        owner.record("passed", key, value)
    if name == "guest_process" and choice == "reject":
        return  # CTest exits zero with a missing terminal record.
    preset, = [line.split("=", 1)[1] for line in (build / "CMakeCache.txt").read_text().splitlines()
               if line.startswith("FORGE_PRESET:")]
    artifact = sha256((tests / "integration/process-inventory.json").read_bytes()).hexdigest()
    owner.record("complete", group, policy.digest(expected),
                 dict(start_ns=start, end_ns=time.monotonic_ns(), run=run, preset=preset,
                      command=command, artifact=artifact))


if __name__ == "__main__":
    if Path(__file__).name == "fixtures.py":
        _register(sys.argv[1])
    else:
        _child()
