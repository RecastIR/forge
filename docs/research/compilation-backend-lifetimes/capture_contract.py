"""Identity contract of the retained BUILD.1a paired object capture.

The exact committed capture.py below selects these inventory and scheduling
semantics. Git supplies the files under its original scopes, never the manifest
under validation. This contract does not select compiler observation semantics;
that remains the ordinary compilation contract resolver's responsibility.
"""
import hashlib
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "docs/research"))
from evidence_revisions import History, MissingEvidence


CONTRACT_ID = "forge.backend-lifetimes-capture.22702b8"
REVISIONS = {"baseline": "7cfd438fa77baa7feff14261b03a206b8738ffe5",
             "candidate": "22702b812bb3fee7601e657c45c53b39d4786cc5"}
PUBLISHED_REVISION = "115051746dd08de4f651d7d1724171ae62a23fac"
IMPLEMENTATION_TREE = "7bbc62270a88f4a4e79303768480ca7084d52e9d"
DIRECTORY = "docs/research/compilation-backend-lifetimes"
BUNDLE = ROOT / DIRECTORY / "measured-source-22702b8.bundle"
BUNDLE_SHA256 = "82ee34e660128fe899cd8f3ab3a66e4985df63ab7273b8ab810abe46dd12ea61"
BUNDLE_BYTES = 55353
SOURCE_SCOPE = ("compiler", "cli", "cmake", "runtime/include",
                "tests/benchmarks/compilation", "tests/CMakeLists.txt",
                "CMakeLists.txt", "CMakePresets.json")
PRODUCERS = {
    DIRECTORY + "/capture.py": "85fe8d6dfbdb40935c2e192dd62982177ec5edd5bbcf87c46f5b6cfed806b073",
    "tests/benchmarks/compilation/measure.py": "3a43ecea983afa5da9741a8ac269e56a9407bd0a492f20537051582cafc61a6c",
    "tests/benchmarks/compilation/workloads.py": "07aceb591562206615127484d330c5676174e645a5c473c68f0e0258759601c1",
    "tests/benchmarks/compilation/run.py": "b85d86bd6219f60a6074e04602ad9a0d480fc76339ef7077b6bbe45dd4c57122",
}
TOOLS = ("llvm-config", "clang", "llvm-mc", "lld-link", "opt", "llc")
LLVM_VERSION = "23.1.5"
WORKLOADS = ("large-body-1000", "wide-3000", "dense-1000", "deep-3000", "large-body-10000")
CONFIGURATION = {"mode": "object", "interval": 0.02, "timeout": 30,
                 "memory_limit_mib": 4096, "build_configuration": "Release"}
BUILD_KEYS = ("CMAKE_C_COMPILER", "CMAKE_CXX_COMPILER", "CMAKE_CXX_FLAGS",
              "CMAKE_CXX_FLAGS_RELEASE", "FORGE_ENABLE_SANITIZERS", "LLVM_DIR",
              "CMAKE_COMMAND", "CMAKE_BUILD_TYPE")
LIMITATIONS = (
    "Driver, LLVM tool, CMake executable and unused archive bytes were not retained. Replay validates "
    "their SHA-256 declarations and available cross-record relationships, not their executable bytes.",
    "The original source inventory omitted runtime implementation/build files and other paths outside "
    "its pinned scopes. Tree availability does not retroactively establish their measured bytes.",
    "The C++ compiler path is bound to the selected LLVM installation, but the original producer "
    "recorded no separate clang++ executable hash or version observation.",
    "The retained post-capture boolean reports successful source, driver, LLVM tool and producer-script "
    "rehashes under the pinned capture implementation. It retains no individual post-capture receipts "
    "and does not establish post-capture CMake executable, cache, Git status or archive identity.",
    "Startup/runtime archive declarations are unused common-driver arguments in this object-only "
    "experiment; they do not establish native linkage inputs or native execution qualification.",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def valid_digest(value, label):
    require(isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value),
            "invalid SHA-256 declaration: " + label)


def source_path(value):
    require(isinstance(value, str) and value and "\\" not in value and "\0" not in value,
            "invalid source inventory path")
    path = PurePosixPath(value)
    require(not path.is_absolute() and all(part not in {"", ".", ".."} for part in value.split("/")),
            "invalid source inventory path: " + value)
    return path


def absolute_path(value, label):
    require(isinstance(value, str) and value.startswith("/") and not value.startswith("//") and "\\" not in value
            and "\0" not in value and str(PurePosixPath(value)) == value
            and ".." not in PurePosixPath(value).parts, "invalid absolute path: " + label)
    return PurePosixPath(value)


def git(history, *args):
    result = subprocess.run(["git", "-C", str(history.repository), *args], capture_output=True)
    require(result.returncode == 0, "historical Git verification failed: "
            + result.stderr.decode(errors="replace").strip())
    return result.stdout


def verify_history(history, bundle=BUNDLE):
    if not Path(bundle).is_file():
        raise MissingEvidence("missing measured-source bundle: " + str(bundle))
    raw = Path(bundle).read_bytes()
    require(len(raw) == BUNDLE_BYTES and sha256(raw) == BUNDLE_SHA256,
            "measured-source bundle identity mismatch")
    for revision in (*REVISIONS.values(), PUBLISHED_REVISION):
        require(history.commit(revision) == revision, "recorded commit identity mismatch")
    git(history, "bundle", "verify", str(bundle))
    require(git(history, "bundle", "list-heads", str(bundle)).decode().strip()
            == REVISIONS["candidate"] + " refs/qualifications/build-1a-measured-source",
            "measured-source bundle has a different advertised commit")
    trees = {}
    for name, revision in (("measured", REVISIONS["candidate"]), ("published", PUBLISHED_REVISION)):
        trees[name] = git(history, "rev-parse", revision + "^{tree}").decode().strip()
        require(trees[name] == IMPLEMENTATION_TREE, name + " implementation tree differs")
        require(git(history, "show", "-s", "--format=%P", revision).decode().strip()
                == REVISIONS["baseline"], name + " implementation parent differs")
    return {"measured_revision": REVISIONS["candidate"], "published_revision": PUBLISHED_REVISION,
            "measured_tree": trees["measured"], "published_tree": trees["published"],
            "complete_trees_equal": True, "bundle_sha256": sha256(raw), "bundle_bytes": len(raw)}


def source_inventory(history, revision):
    """Match the pinned producer's git ls-files scopes against committed Git."""
    names = git(history, "ls-tree", "-r", "-z", "--name-only", revision, "--", *SOURCE_SCOPE)
    return {name.decode() for name in names.split(b"\0") if name}


def validate_inventory(actual, expected, label):
    require(isinstance(actual, dict), label + " must be an identity mapping")
    for name, value in actual.items():
        source_path(name)
        valid_digest(value, label + ": " + name)
    require(set(actual) == set(expected), label + " inventory differs; missing="
            + repr(sorted(set(expected) - set(actual))) + "; unexpected="
            + repr(sorted(set(actual) - set(expected))))


def verify_inventory(actual, expected, history, revision, label):
    validate_inventory(actual, expected, label)
    for name, expected_digest in actual.items():
        require(sha256(history.read(revision, name)) == expected_digest,
                label + " does not match its recorded revision: " + name)


def command_record(record, argv, label, *, empty=False):
    require(isinstance(record, dict) and set(record) == {"argv", "returncode", "stdout", "stderr"}
            and record["argv"] == argv and type(record["returncode"]) is int
            and record["returncode"] == 0 and isinstance(record["stdout"], str)
            and isinstance(record["stderr"], str), "invalid successful " + label + " receipt")
    if empty:
        require(not record["stdout"] and not record["stderr"], label + " is not clean")


def cache_values(text):
    require(isinstance(text, str), "invalid retained CMake cache")
    values = {}
    for line in text.splitlines():
        match = re.fullmatch(r"([^#/:][^:]*):[^=]+=(.*)", line)
        if match:
            key, value = match.groups()
            require(key not in values, "duplicate CMake cache key: " + key)
            values[key] = value
    return values


def validate_build(source):
    root = absolute_path(source["root"], "source root")
    driver = absolute_path(source["driver"], "driver")
    require(driver == driver.parent.parent / "tests/compilation_scalability_driver",
            "recorded driver is not the rebuilt target path")
    valid_digest(source.get("driver_sha256"), "driver")
    command_record(source["git_status"], ["git", "-C", str(root), "status", "--porcelain=v1"],
                   "Git status", empty=True)
    text = source["cmake_cache"]
    require(isinstance(text, str), "invalid retained CMake cache")
    valid_digest(source["cmake_cache_sha256"], "CMake cache")
    require(sha256(text.encode()) == source["cmake_cache_sha256"], "retained CMake cache identity mismatch")
    cache = cache_values(text)
    require(all(key in cache for key in (*BUILD_KEYS, "CMAKE_HOME_DIRECTORY", "CMAKE_CACHEFILE_DIR",
                                        "Forge_BINARY_DIR")), "incomplete recorded CMake configuration")
    require(cache["CMAKE_HOME_DIRECTORY"] == str(root), "CMake source root mismatch")
    require(cache["CMAKE_CACHEFILE_DIR"] == cache["Forge_BINARY_DIR"] == str(driver.parent.parent),
            "CMake build directory differs from driver output")
    config = {key: cache[key] for key in BUILD_KEYS}
    require(config == source["compiler_configuration"] and config["CMAKE_BUILD_TYPE"] == "Release"
            and config["FORGE_ENABLE_SANITIZERS"] == "OFF", "recorded build configuration mismatch")
    cmake = str(absolute_path(config["CMAKE_COMMAND"], "CMake executable"))
    valid_digest(source["cmake_sha256"], "CMake executable")
    command_record(source["cmake_version"], [cmake, "--version"], "CMake version")
    version = re.findall(r"^cmake version ([0-9]+\.[0-9]+\.[0-9]+)$", source["cmake_version"]["stdout"], re.M)
    require(len(version) == 1 and version[0] == ".".join(cache.get("CMAKE_CACHE_" + part + "_VERSION", "")
            for part in ("MAJOR", "MINOR", "PATCH")), "CMake version contradicts retained cache")
    command_record(source["clean_build"], [cmake, "--build", str(driver.parent.parent), "--target",
                   "compilation_scalability_driver", "forge_startup", "--clean-first", "--parallel", "2"],
                   "clean build")
    return cache


def comparable_configuration(cache):
    # These retained cache fields supplement the producer's narrower selection.
    # Per-role source/build directories differ intentionally and are checked above.
    return {key: value for key, value in cache.items()
            if key in BUILD_KEYS or re.fullmatch(r"CMAKE_.*_FLAGS(?:_RELEASE)?", key)
            or key.startswith("CMAKE_GENERATOR") or key in {
                "BUILD_TESTING", "FORGE_BUILD_CLI", "FORGE_RUNTIME_ONLY", "LLVM_CONFIG",
                "CMAKE_TOOLCHAIN_FILE", "CMAKE_SYSROOT", "CMAKE_OSX_ARCHITECTURES", "CMAKE_OSX_SYSROOT"}}


def validate_pair_builds(sources, caches):
    require(comparable_configuration(caches["baseline"]) == comparable_configuration(caches["candidate"]),
            "mixed compiler configurations")
    require(sources["baseline"]["root"] != sources["candidate"]["root"]
            and sources["baseline"]["driver"] != sources["candidate"]["driver"],
            "comparison roles share a source checkout or driver")
    require(sources["baseline"]["cmake_sha256"] == sources["candidate"]["cmake_sha256"]
            and sources["baseline"]["cmake_version"] == sources["candidate"]["cmake_version"],
            "comparison roles declare different CMake identities")


def verify_sources(manifest, history):
    require(isinstance(manifest.get("sources"), dict) and set(manifest["sources"]) == set(REVISIONS),
            "baseline/candidate source inventory differs")
    require({role: source["revision"] for role, source in manifest["sources"].items()} == REVISIONS,
            "source revision is assigned to the wrong comparison role")
    verify_inventory(manifest["producer_sha256"], PRODUCERS, history,
                     REVISIONS["candidate"], "capture producer")
    require(manifest["producer_sha256"] == PRODUCERS, "unqualified historical capture producer")
    caches, counts = {}, {}
    for role, source in manifest["sources"].items():
        expected = source_inventory(history, source["revision"])
        verify_inventory(source["source_sha256"], expected, history, source["revision"], role + " source")
        require(sha256(source["diagnostic_contract"].encode())
                == source["source_sha256"]["compiler/src/diagnostics.def"], "diagnostic source mismatch")
        caches[role] = validate_build(source)
        counts[role] = len(expected)
    validate_pair_builds(manifest["sources"], caches)
    require(manifest.get("identity_rechecked_after_capture") is True, "missing post-capture identity checks")
    return {"source_file_counts": counts, "producer_revision": REVISIONS["candidate"],
            "producer_sha256": dict(PRODUCERS), "source_scopes": list(SOURCE_SCOPE)}


def validate_tools(manifest):
    llvm = absolute_path(manifest["llvm_bin"], "LLVM bin directory")
    tools = manifest["tools"]
    require(isinstance(tools, list) and len(tools) == len(TOOLS)
            and [tool.get("path") for tool in tools] == [str(llvm / name) for name in TOOLS],
            "missing, duplicate, reordered or reassigned LLVM tool identity")
    for name, tool in zip(TOOLS, tools):
        require(set(tool) == {"path", "sha256", "argv", "returncode", "stdout", "stderr"},
                "invalid tool identity fields")
        valid_digest(tool["sha256"], name)
        command_record({key: tool[key] for key in ("argv", "returncode", "stdout", "stderr")},
                       [str(llvm / name), "--version"], name + " version")
        if name == "llvm-config":
            versions = [tool["stdout"].strip()]
        else:
            prefix = {"clang": "clang version", "lld-link": "LLD"}.get(name, "LLVM version")
            versions = re.findall(r"^\s*" + prefix + r" ([^\s]+)", tool["stdout"], re.M)
        require(versions == [LLVM_VERSION] and not tool["stderr"], "contradictory LLVM version: " + name)
    for source in manifest["sources"].values():
        config = source["compiler_configuration"]
        require(config["CMAKE_C_COMPILER"] == str(llvm / "clang")
                and config["CMAKE_CXX_COMPILER"] == str(llvm / "clang++")
                and config["LLVM_DIR"] == str(llvm.parent / "lib/cmake/llvm"),
                "compiler or LLVM configuration differs from selected tool identities")
        cache = cache_values(source["cmake_cache"])
        require(cache.get("LLVM_CONFIG") == str(llvm / "llvm-config"), "CMake LLVM_CONFIG tool mismatch")
    archives = manifest["archive_paths"]
    require(isinstance(archives, dict) and set(archives) == {"startup", "runtime"},
            "archive role inventory differs")
    for role, path in archives.items():
        absolute_path(path, role + " archive")
    require(len(set(archives.values())) == 2 and set(manifest["unused_object_mode_archives"]) == set(archives.values()),
            "unused archive identity inventory differs")
    for path, value in manifest["unused_object_mode_archives"].items():
        valid_digest(value, path)
    return {"llvm_version": LLVM_VERSION, "tool_names": list(TOOLS),
            "tool_bytes_independently_rehashed": False, "archive_usage": "unused object-mode arguments"}
