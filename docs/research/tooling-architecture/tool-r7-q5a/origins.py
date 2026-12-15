"""Read only immutable local Git objects. No checkout, fetch, or producer discovery."""
from contextlib import contextmanager
from hashlib import sha256
import importlib.util
import io
import json
import re
import shlex
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
TOOL = "docs/research/tooling-architecture/"
APP = "docs/research/application-workloads/"
PARENT = APP + "a2-rec2b1/"
STOP = APP + "a2-rec2b1c/"
NEXT = APP + "a2-rec2c/"
CRT = APP + "a2-crt1/"
INT = "tests/integration/"
DIFF = "tests/differential/"
BUILD = "docs/research/compilation-units/"
PILOT = "docs/research/guest-instruction-qualification/"
PREFLIGHT = "docs/research/compilation-validation/ci6c3/preflight.json"
MIB = 1 << 20
# These names describe roles. Identical tree contents cannot transfer roles.
PINS = {
    "candidate": "482f269d84f4a676a0ca1b2a531c671f6e13fdec",
    "design": "d631527753f1c3b1f5802366b5d93568787e38d0",
    "main": "827e96d753a96bbbc25a75735c802431c7b38947",
    "parent": "7f29434e5780cad7e36ef69deb12dcde00f3ceba",
    "investigation": "398bf64ac5d9f8dd2902647c8c1329d9bebeaa15",
    "acceptance": "828095c8554852159a90d307a2edf708375686f3",
    "jump": "8da7ecec4be7d65317f6ddd6ac00d7afc1a59e20",
    "prior": "3e6105148dd437e97d2b4304b1b361899e0b2557",
    "products": "fd30bef63792dcf47bac99bc71c45b9edc634d2d",
    "release": "c5dfdf15f276c0c7bf4a5075b4a23e0ea56c683d",
    "first": "bc379034dca8ce6e45dbbe01b93f5bc7ba9d69a1",
    "cohort": "692949060ef95684ef43ea135b6b54df1bd62ab6",
    "q1publication": "478aa9966a6b72d4386ff12b324983ebaa7403b6",
    "trials": "f8845b7091416f3847f3f69785edf51ef4d439de",
    "build4record": "d04c48292d173587a19da757d519af5b62e1b801",
    "build5record": "516efc832c220bebbe49f684df12c36d5f1afda8",
    "crtprobe": "c28e877e53770114f81e2dd5fdd49dfa15fbe90d",
    "crtlocal": "ab378a5b5571addd0bbc3ffbfe381c7401556a75",
    "crtpublication": "7c949ee04479f457a87716c8d2975cf1d6be36f3",
    "fixture": "c85788f7a2f16b909932153f09c5f0c56c07cc8b",
    "early": "b03f906a72a9ff3a88a61bc03363995ef9c6e0f7",
    "controlrecord": "840b54ce1503d635f5fb0e830c3f2d8363b98b0e",
    "failurerecord": "5cd85b9f5ebd4dad0e244af62c20c7fdd8c3eaba",
    "watch": "729656860676ddc6c75814702d81cbc95a3cef77",
    "jump_source": "a817bc39d2e330c7cfe92597a4bc3ecafc861b8d",
    "build4": "afe5209af0896f266e1ddb78521cb753bddf045d",
    "build5": "9d714ca5143b59d6401995bb652bb3b427136dd6",
    "q2a1": "8605686101f33480c2cfcef4ef530fef8f260eca",
    "q2publication": "34a43514a4b8d774e028652659b0795d902029e2",
    "trial2": "b9b3e34d7f3163df70af11668155b84691cb4193",
    "trial3": "9fc59a8f18ccfa56177639c173a68cb4b4faac10",
}
MERGE = "58cb82a6ef83806f4605e01aff624c53b8fa6950"

LINT = ["cli", "compiler", "runtime", "tests/benchmarks", "tests/unit", "tests/support", INT, DIFF,
        "cmake", ".clang-tidy", "Makefile", "CMakeLists.txt", "CMakePresets.json", "conan/profiles",
        "conanfile.py", "conan.lock", "requirements-build.txt", ".github/workflows/ci.yml",
        ".github/actions/llvm/action.yml", ".github/actions/native-setup/action.yml",
        ".github/actions/presets-quality/action.yml", "tests/CMakeLists.txt"]

# Read the current selection implementation separately from historical registrations.
PATHS = {
    "candidate": [
        BUILD + "README.md",
        "AGENTS.md", "docs/design-guide.md", TOOL + "roadmap.md", TOOL + "tool-r7/transition.md",
        TOOL + "tool-r7-q3", TOOL + "tool-r7-q2a1/README.md", TOOL + "tool-r7-q2a1/evidence/regression.json",
        TOOL + "tool-r7-q2a1/evidence/preflight.json", TOOL + "tool-r7-q2a1/evidence/prospective.json",
        DIFF.rstrip("/"), INT.rstrip("/"), "cmake", "tools/trial_owner.py", "tests/benchmarks/compilation/profile_ownership.py",
        "tools/ctest-junit/selections.json", "tools/native_oracles.py", "tools/host_evidence.py",
        "tools/internal/ctestsession/source.go", "tools/test-forge.sh", ".github/workflows/ci.yml",
    ],
    "q1publication": [TOOL + "tool-r7-q1/evidence/controls.json"],
    "trials": [TOOL + "tool-r7-q1a/capture.py",
               *[TOOL + "tool-r7-q1a/evidence/" + name for name in ("checks.tar.gz", "v2-replay.json", "v3-replay.json")]],
    **{role: [BUILD + d + "/" + f for f in ("README.md", "evidence.tar.gz", "SHA256SUMS", "review.json")]
       for role, d in (("build4record", "retirement"), ("build5record", "retirement-f1"))},
    "crtprobe": [DIFF + "reference/stricmp"],
    "crtlocal": [INT + "stricmp_comparison.py", INT + "test_service_abi.py"],
    "crtpublication": [CRT + "native/receipts.json", CRT + "native/observations.bin.gz",
                       CRT + "stage1/windows.zip", CRT + "stage1/github.json"],
    "fixture": [DIFF + "manifests/arithmetic_memory_or32rm.json"],
    "early": [INT + "test_executable.py", "tests/CMakeLists.txt"],
    "controlrecord": [PARENT + "follow-up/controls.json", PARENT + "follow-up/omissions.json"],
    "failurerecord": [PARENT + "follow-up/differential"],
    "watch": [PARENT + "watchdog-investigation"],
    "design": [TOOL + "tool-r7-q3/evidence.md", TOOL + "tool-r7-q3/integration.md"],
    "main": [INT + "test_executable.py", "tests/CMakeLists.txt", "tools/native_oracles.py"],
    "parent": [
        *LINT, "tests/fixtures", ".github/actions/shared-scalar-qualification/action.yml",
        "tools/native_oracles.py", "tools/host_evidence.py", "tools/test-forge.sh",
        ".github/actions/native-test/action.yml", ".github/actions/differential-test/action.yml",
        PREFLIGHT, PARENT, CRT + "stage1", CRT + "evidence",
        ".github/actions/package-reference-inputs.sh", CRT + "hosted/artifact-producers.json",
        CRT + "native/receipts.json", CRT + "receipts.py", CRT + "native/observations.bin.gz", CRT + "native/successors.json",
        APP + "a2-rec2b/evidence/controls.json",
        "tools/verify-windows-references.sh", "tools/run-windows-references.sh",
        "docs/research/cpu3e-memory-events/capture_linux.py", "docs/research/evidence_revisions.py",
        "tools/qualify-native-ctest.py",
        *[PILOT + f for f in ("applicability.py", "pilot.py", "execution_evidence.py", "inventory.py",
                               "supplemental_controls.py", "validate_evidence.py", "pilot.s")],
    ],
    "investigation": [STOP, "tools/native_oracles.py", "tools/host_evidence.py",
                      INT + "process_inventory.py", INT + "lift_inventory.py",
                      INT + "process-inventory.json", INT + "lift-inventory.json"],
    "jump": [*LINT, "tests/fixtures/jump.s", NEXT],
    "jump_source": [INT + "test_jump.py", "tests/fixtures/jump.s", "compiler/src/lift/jump_table.cpp",
                    "tests/unit/recovery.cpp"],
    **{r: ["tools/compilation-units"] for r in ("build4", "build5")},
    "q2a1": [DIFF + n for n in ("test_coverage.py", "test_qualification_evidence.py", "retirement.py",
                                 "invocation.py", "negative_plan.py", "coverage_report.py")],
    "q2publication": [TOOL + "tool-r7-q2a1"],
    "acceptance": [NEXT + "README.md", NEXT + "hosted.md", INT + "test_jump.py"],
    "prior": [INT + "test_executable.py", PARENT + "dispatch.json", PARENT + "crt.json", PARENT + "validation.md"],
    "products": [INT + "test_executable.py", INT + "test_imports.py", "tests/unit/recovery.cpp"],
    "release": [PARENT + "follow-up", DIFF + "differential.py", DIFF + "coverage_report.py", DIFF + "cases.json", DIFF + "native.py"],
    "first": [STOP + "observe.py"],
    "cohort": [STOP + "observe.py", STOP + "plan.json"],
    **{role: ["tools/trial_evidence.py", "tools/qualify-native-ctest.py"] for role in ("trial2", "trial3")},
}


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(data):
    return sha256(data).hexdigest()


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def git(*args, data=None):
    command = ["git", "--no-lazy-fetch", "--no-replace-objects", *args]
    return subprocess.check_output(command, input=data, env={
        "PATH": "/opt/homebrew/bin:/usr/bin:/bin", "LC_ALL": "C", "GIT_OPTIONAL_LOCKS": "0",
        "GIT_ALLOW_PROTOCOL": "", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
    })


def projection(folder):
    """Materialize a bounded, content-checked subset for original module-relative imports."""
    catalogue = {}
    files = {}
    for role, revision in PINS.items():
        commit, tree, *parents = git("show", "-s", "--format=%H %T %P", revision).decode().split()
        check(commit == revision, role)
        listing = git("ls-tree", "-rlz", revision, "--", *PATHS[role])
        paths = {}
        for row in listing.split(b"\0")[:-1]:
            prefix, name = row.decode().split("\t", 1)
            mode, kind, oid, length = prefix.split()
            check(mode in ("100644", "100755") and kind == "blob" and int(length) < 12*MIB, name)
            check(not Path(name).is_absolute() and ".." not in Path(name).parts, name)
            paths[name] = oid
            files.setdefault(oid, []).append((role, name, int(length)))
        for name in PATHS[role]:
            check(any(p == name or p.startswith(name.rstrip("/") + "/") for p in paths), (role, name))
        catalogue[role] = dict(revision=commit, tree=tree, parents=parents, files=paths)
    check(sum(n for items in files.values() for _, _, n in items) < 60*MIB, "source bytes")
    hashes = {}
    ids = sorted(files)
    for start in range(0, len(ids), 32):
        batch = ids[start:start + 32]
        stream = io.BytesIO(git("cat-file", "--batch", data=("\n".join(batch) + "\n").encode()))
        for oid in batch:
            size = files[oid][0][2]
            check(stream.readline() == f"{oid} blob {size}\n".encode(), oid)
            raw = stream.read(size)
            check(len(raw) == size and stream.read(1) == b"\n", oid)
            hashes[oid] = sha(raw)
            for role, name, _ in files[oid]:
                path = folder / role / name
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("xb") as target:
                    target.write(raw)
        check(not stream.read(1), "git batch tail")
    for a, b, common in (("design", "candidate", PINS["design"]), ("main", "parent", PINS["main"]),
                         ("parent", "jump", PINS["parent"]), ("parent", "investigation", PINS["main"]),
                         ("main", "candidate", "d162439b4e30b2feffe8c388c75e24e6527afcff")):
        check(git("merge-base", PINS[a], PINS[b]).decode().strip() == common, (a, b))
    for a, b in (("jump_source", "parent"), ("jump", "jump_source"), ("acceptance", "jump")):
        check(catalogue[a]["parents"] == [PINS[b]], "successor publication")
    for a, b in (("products", "parent"), ("jump_source", "jump"), ("jump", "acceptance")):
        check(not git("diff", "--name-only", PINS[a], PINS[b], "--", ":!docs"), (a, b, "source drift"))
    delta = git("diff", "--name-only", PINS["parent"], PINS["jump"], "--", ":!docs").decode().splitlines()
    check(delta == ["compiler/src/lift/jump_table.cpp", "tests/fixtures/jump.s", INT + "test_jump.py",
                    "tests/unit/recovery.cpp"], "jump delta")
    merge = dict(revision=MERGE, parents=[PINS["main"], PINS["parent"]], tree=catalogue["parent"]["tree"],
                 evidence="GitHub metadata and #132 context only, object absent at freeze")
    workflow = (folder / "parent/.github/workflows/ci.yml").read_text()
    selectors = re.findall(r'if git diff --quiet "\$BASE" HEAD -- (.*?); then', workflow.replace("\\\n", " "))
    check(len(selectors) == 2, "capture selectors")
    shared = (folder / "parent/.github/actions/shared-scalar-qualification/action.yml").read_text()
    selectors.append(re.search(r'git diff --name-only "\$base" HEAD -- ([^)]+)\)', shared.replace("\\\n", " "))[1])
    filters = {}
    for name, script in zip(("legacy", "query", "scalar"), selectors, strict=True):
        paths = shlex.split(script)
        decisions = {}
        for base, head in (("main", "parent"), ("parent", "jump")):
            decisions[head] = git("diff", "--no-ext-diff", "--name-only", PINS[base], PINS[head], "--",
                                  *paths).decode().splitlines()
        filters[name] = dict(paths=paths, matches=decisions)
    check(not git("diff", "--no-ext-diff", "--name-only", PINS["release"], PINS["parent"], "--", DIFF),
          "historical differential reader drift")
    return dict(version=1, roles=catalogue, test_merge=merge, filters=filters, sha256=hashes)


def sources(folder):
    current = projection(folder)
    check(encode(current) == encode(json.loads((HERE / "sources.json").read_bytes())), "source map changed")
    return current


@contextmanager
def imports(root, *extra):
    """Do not let an import at one generation satisfy another generation."""
    paths = sys.path[:]
    previous = sys.modules.copy()
    sys.path[:0] = [str(root / part) for part in (*extra, INT, DIFF, "tools", "cmake")]
    try:
        yield
    finally:
        sys.path[:] = paths
        for name, module in list(sys.modules.items()):
            file = getattr(module, "__file__", None)
            if file and Path(file).is_relative_to(root) and previous.get(name) is not module:
                if name in previous:
                    sys.modules[name] = previous[name]
                else:
                    del sys.modules[name]


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    entry = importlib.util.module_from_spec(spec)
    sys.modules[name] = entry
    spec.loader.exec_module(entry)
    return entry
