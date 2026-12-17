"""Build and verify Forge's job-local CTest JUnit reader."""

import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time

REPO = Path(__file__).resolve().parents[1]
MODULE = "github.com/RecastIR/forge/tools"
PACKAGE = MODULE + "/ctest-junit"
SELECTION = "tools/ctest-junit/selections.json"
LOADER = "tests/integration/ctest_selections.py"
CROSS_LANGUAGE = (LOADER, "tests/integration/lift_inventory.py", "tools/native_oracles.py")
PINS = "tools/ctest-junit-go-distributions.json"
IMPLEMENTATION = ("tools/build-ctest-junit.sh", PINS, "tools/provision_ctest_junit.py")
FLAGS = ("-mod=readonly", "-trimpath", "-buildvcs=false")
ISOLATION = dict(GOTOOLCHAIN="local", GOWORK="off", GOENV="off", GOPROXY="off",
                 GOSUMDB="off", GOFLAGS="", CGO_ENABLED="0")
DIGEST = re.compile(r"[0-9a-f]{64}")
PATH_ENV = {"PATH": os.defpath + ":/usr/sbin:/sbin", "LC_ALL": "C"}


class ProvisionError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def command(argv, code, *, cwd=REPO, env=PATH_ENV, capture=True):
    try:
        return subprocess.run(argv, cwd=cwd, env=env, check=True, text=True,
                              stdout=subprocess.PIPE if capture else sys.stderr).stdout
    except (OSError, subprocess.CalledProcessError) as error:
        raise ProvisionError(code, f"{argv[0]} {argv[1]} failed: {error}") from error


def git(*args, cwd=REPO):
    return command(["git", *args], "checkout", cwd=cwd).rstrip("\n")


def sha256(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate key {key!r}")
        result[key] = value
    return result


def parse_json(text):
    def reject_constant(value):
        raise ValueError(f"invalid JSON constant {value!r}")
    return json.loads(text, object_pairs_hook=unique_object, parse_constant=reject_constant)


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode() + b"\n"


def tree_digest(entries):
    # Paths are relative to GOROOT. Only executability and contents affect the identity.
    return hashlib.sha256(encoded(sorted(entries))).hexdigest()


def archive_identity(path):
    """Reproduce the tree identity directly from an already checksum-verified archive."""
    import tarfile

    entries = []
    driver = None
    with tarfile.open(path, "r|gz") as archive:
        for member in archive:
            if member.isdir():
                continue
            if not member.isreg() or not member.name.startswith("go/"):
                raise ValueError(f"unexpected Go archive entry {member.name}")
            name = member.name.removeprefix("go/")
            with archive.extractfile(member) as file:
                digest = hashlib.file_digest(file, "sha256").hexdigest()
            entries.append((name, bool(member.mode & 0o111), digest))
            if name == "bin/go":
                driver = digest
    if not driver or len({entry[0] for entry in entries}) != len(entries):
        raise ValueError("Go archive has no driver or contains duplicate paths")
    return dict(archive=path.name, archive_sha256=sha256(path),
                tree_sha256=tree_digest(entries), driver_sha256=driver)


def install_identity(root):
    entries = []
    for directory, dirs, files in os.walk(root, onerror=raise_error):
        for name in dirs + files:
            path = Path(directory) / name
            mode = path.lstat().st_mode
            if stat.S_ISDIR(mode):
                continue
            if not stat.S_ISREG(mode):
                raise ProvisionError("unverified_distribution", f"unexpected Go installation entry {path}")
            entries.append((path.relative_to(root).as_posix(), bool(mode & 0o111), sha256(path)))
    return tree_digest(entries)


def raise_error(error):
    raise error


def native_target():
    os_name = platform.system()
    arch = {"x86_64": "amd64", "amd64": "amd64", "aarch64": "arm64", "arm64": "arm64"}.get(
        platform.machine())
    if os_name not in {"Linux", "Darwin"} or arch is None:
        raise ProvisionError("unsupported_host", f"need native Linux or Darwin amd64/arm64, found {os_name} {platform.machine()}")
    if os_name == "Darwin":
        probe = subprocess.run(["/usr/sbin/sysctl", "-n", "sysctl.proc_translated"],
                               env=PATH_ENV, capture_output=True, text=True)
        if probe.returncode == 0 and probe.stdout.strip() == "1":
            raise ProvisionError("unsupported_host", "use a native terminal and Go installation outside Rosetta")
        if probe.returncode == 0 and probe.stdout.strip() != "0":
            raise ProvisionError("unsupported_host", "could not determine whether the Darwin process is translated")
        if probe.returncode != 0 and "unknown oid" not in probe.stderr.lower():
            raise ProvisionError("unsupported_host", f"Rosetta detection failed: {probe.stderr.strip()}")
    return os_name.lower(), arch


def release(os_name, arch):
    declaration = (REPO / "tools/go.mod").read_text(encoding="utf-8")
    pins = re.findall(r"(?m)^\s*toolchain[ \t]+(\S+)[ \t]*(?://[^\n]*)?$", declaration)
    modules = re.findall(r"(?m)^\s*module[ \t]+(\S+)[ \t]*(?://[^\n]*)?$", declaration)
    if len(pins) != 1 or not re.fullmatch(r"go\d+\.\d+\.\d+", pins[0]) or modules != [MODULE]:
        raise ProvisionError("invalid_module", "tools/go.mod must declare the Forge module and one exact toolchain")
    record = parse_json((REPO / PINS).read_text(encoding="utf-8")).get(pins[0], {}).get(f"{os_name}/{arch}")
    if not record:
        raise ProvisionError("unverified_distribution", f"no verified distribution for {pins[0]} {os_name}/{arch}")
    return pins[0], record


def selected_go(value=None):
    selected = value or os.environ.get("FORGE_CTEST_JUNIT_GO") or shutil.which("go")
    if not selected:
        raise ProvisionError("missing_toolchain", "install the official pinned Go distribution and set FORGE_CTEST_JUNIT_GO")
    path = Path(selected)
    if not path.is_absolute():
        raise ProvisionError("missing_toolchain", "FORGE_CTEST_JUNIT_GO must name an absolute Go executable")
    if not path.is_file() or not os.access(path, os.X_OK):
        raise ProvisionError("missing_toolchain", f"Go executable unavailable at {path}")
    return path.resolve(strict=True)


def go_environment(driver, os_name, arch, cache=None, temp=None):
    env = PATH_ENV | ISOLATION | {
        "GOROOT": str(driver.parent.parent), "GOOS": os_name, "GOARCH": arch,
        "GOPATH": "/dev/null", "GOMODCACHE": "/dev/null",
    }
    env.update({"GOAMD64": "v1"} if arch == "amd64" else {"GOARM64": "v8.0"})
    if cache is not None:
        env["GOCACHE"] = str(cache)
    if temp is not None:
        env["GOTMPDIR"] = str(temp)
    return env


def verify_driver(driver, pin, distribution):
    if driver.name != "go" or driver.parent.name != "bin" or sha256(driver) != distribution["driver_sha256"]:
        raise ProvisionError("unverified_distribution", f"{driver} does not match the official {pin} driver")


def verify_go(driver, pin, distribution, os_name, arch):
    verify_driver(driver, pin, distribution)
    if install_identity(driver.parent.parent) != distribution["tree_sha256"]:
        raise ProvisionError("unverified_distribution", f"Go installation at {driver.parent.parent} differs from the official release")
    env = go_environment(driver, os_name, arch)
    version = command([driver, "version"], "incorrect_toolchain", env=env).strip()
    expected = f"go version {pin} {os_name}/{arch}"
    if version != expected:
        raise ProvisionError("incorrect_toolchain", f"expected {expected!r}, found {version!r}")


def plain_directory(path, *, create=True):
    if create:
        path.mkdir(exist_ok=True)
    if not stat.S_ISDIR(path.lstat().st_mode):
        raise ProvisionError("invalid_build_root", f"expected a build-owned directory at {path}")


def resolve_build_root(requested):
    path = Path(requested)
    path = path if path.is_absolute() else REPO / path
    current = Path("/")
    for part in path.parts[1:]:
        if part == "..":
            current = current.parent
            continue
        child = current / part
        try:
            if child.is_symlink():
                child = child.resolve(strict=True)
            if child.exists() and not child.is_dir():
                raise ValueError(f"{child} is not a directory")
        except (OSError, RuntimeError, ValueError) as error:
            raise ProvisionError("invalid_build_root", str(error)) from error
        current = child
    return current


def checkout():
    root_info = REPO.stat()
    git_dir = Path(git("rev-parse", "--absolute-git-dir")).resolve()
    return dict(module=MODULE, root=str(REPO), git_dir=str(git_dir),
                device=root_info.st_dev, inode=root_info.st_ino)


def protect_root(root, owner):
    def same(left, right):
        return left == right or (left.exists() and right.exists() and left.samefile(right))

    git_common = Path(git("rev-parse", "--path-format=absolute", "--git-common-dir")).resolve()
    protected = (Path(owner["git_dir"]), git_common)
    if (any(part.casefold() == ".git" for part in root.parts)
            or any(same(root, path) for path in (REPO, *REPO.parents))
            or any(same(parent, path) for parent in (root, *root.parents) for path in protected)
            or os.path.lexists(root / ".git")):
        raise ProvisionError("invalid_build_root", f"BUILD_ROOT would write into a checkout or Git metadata: {root}")
    child = root
    while child != child.parent:
        parent = child.parent
        foreign = os.path.lexists(parent / ".git") and subprocess.run(
            ["git", "rev-parse", "--show-toplevel"], cwd=parent, env=PATH_ENV,
            capture_output=True, text=True).returncode == 0
        if same(parent, REPO) or foreign:
            tracked = git("ls-files", "--", f":(icase,literal){child.name}", cwd=parent)
            if tracked:
                raise ProvisionError("invalid_build_root", f"BUILD_ROOT would write into the tracked source tree: {root}")
        child = parent


def regular(path):
    return stat.S_ISREG(path.lstat().st_mode)


def new_temp(parent, prefix):
    descriptor, name = tempfile.mkstemp(dir=parent, prefix=prefix)
    os.close(descriptor)
    return Path(name)


def atomic_json(path, value, prefix):
    staged = new_temp(path.parent, prefix)
    try:
        with staged.open("wb") as output:
            output.write(encoded(value))
            output.flush()
            os.fsync(output.fileno())
        os.replace(staged, path)
    finally:
        staged.unlink(missing_ok=True)


class BuildRoot:
    def __init__(self, root):
        self.path = root
        self.owner = checkout()
        self.tools = root / "tools"
        self.bin = self.tools / "bin"
        self.product = self.bin / "ctest-junit"
        self.state = self.tools / "ctest-junit-provisioning"
        self.receipts = self.state / "receipts"
        self.temp = self.state / "tmp"
        protect_root(root, self.owner)

    @contextmanager
    def locked(self, *, build):
        try:
            if build:
                self.path.mkdir(parents=True, exist_ok=True)
            for path in (self.path, self.tools, self.state):
                plain_directory(path, create=build)
            lock = self.state / "lock"
            flags = os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK | (os.O_CREAT if build else 0)
            descriptor = os.open(lock, flags, 0o600)
        except OSError as error:
            raise ProvisionError("invalid_build_root", str(error)) from error
        try:
            if not stat.S_ISREG(os.fstat(descriptor).st_mode):
                raise ProvisionError("invalid_build_root", f"expected a regular lock at {lock}")
            fcntl.flock(descriptor, fcntl.LOCK_EX if build else fcntl.LOCK_SH)
            marker = self.state / "checkout.json"
            if build and not os.path.lexists(marker):
                if set(self.state.iterdir()) != {lock} or os.path.lexists(self.product):
                    raise ProvisionError("invalid_build_root", f"unowned provisioning state or destination at {self.path}")
                atomic_json(marker, self.owner, ".checkout-")
            if not regular(marker) or parse_json(marker.read_text(encoding="utf-8")) != self.owner:
                raise ProvisionError("incompatible_session", f"{self.path} belongs to a different checkout or has invalid ownership")
            for path in (self.bin, self.receipts, self.temp):
                plain_directory(path, create=build)
            yield descriptor
        finally:
            os.close(descriptor)

    def cache(self, pin, os_name, arch, distribution):
        cache = self.state / "cache"
        scope = cache / f"{pin}-{os_name}-{arch}-{distribution['tree_sha256']}"
        for path in (cache, scope):
            plain_directory(path)
        return scope


def go(driver, env, args, code, *, capture=True):
    return command([driver, *args], code, cwd=REPO / "tools", env=env, capture=capture)


def package_objects(stream):
    decoder = json.JSONDecoder(object_pairs_hook=unique_object)
    whitespace = re.compile(r"\s*")
    index = whitespace.match(stream).end()
    while index < len(stream):
        package, end = decoder.raw_decode(stream, index)
        yield package
        index = whitespace.match(stream, end).end()


def file_manifest(paths):
    result = {}
    for name in sorted(set(paths)):
        path = REPO / name
        if not regular(path) or path.resolve(strict=True) != path:
            raise ProvisionError("invalid_source", f"expected a regular physical source file at {path}")
        result[name] = sha256(path)
    return result


def module_files():
    paths = {"tools/go.mod"}
    if os.path.lexists(REPO / "tools/go.sum"):
        paths.add("tools/go.sum")
    return paths


def manifest(paths):
    compiled = file_manifest(paths)
    return dict(compilation=compiled, selection_sha256=compiled[SELECTION],
                cross_language=file_manifest(CROSS_LANGUAGE), provisioning=file_manifest(IMPLEMENTATION))


def quick_inputs():
    # Only for one package with a single literal embed. Re-enumerate independently
    # of the receipt. Let Go decide applicability for any ambiguous directory.
    paths = module_files()
    for path in (REPO / SELECTION).parent.iterdir():
        mode = path.lstat().st_mode
        if stat.S_ISDIR(mode) and path.name != "default.pgo":
            continue
        if not stat.S_ISREG(mode) or (path.suffix != ".go" and path != REPO / SELECTION):
            return None
        if not path.name.endswith("_test.go"):
            paths.add(path.relative_to(REPO).as_posix())
    return manifest(paths) if SELECTION in paths else None


def fingerprint(inputs):
    return hashlib.sha256(encoded(inputs)).hexdigest()


def inputs(driver, env):
    metadata = parse_json(go(driver, env, ["mod", "edit", "-json"], "invalid_module"))
    if any(metadata.get(key) for key in ("Require", "Exclude", "Replace", "Tool")):
        raise ProvisionError("unexpected_dependency", "the reader requires a dependency-free tools module")
    if not (REPO / SELECTION).is_file():
        raise ProvisionError("invalid_selection", f"missing canonical embed {SELECTION}")
    listing = go(driver, env, ["list", "-deps", "-json", *FLAGS, "./ctest-junit"], "source_discovery")
    paths = module_files()
    # The pinned driver selects this profile automatically outside GoFiles.
    profile = "tools/ctest-junit/default.pgo"
    if os.path.lexists(REPO / profile):
        paths.add(profile)
    literal_only = True
    embedded = set()
    for item in package_objects(listing):
        if item.get("Standard"):
            continue
        if item["ImportPath"] != PACKAGE or item.get("EmbedPatterns") != [Path(SELECTION).name]:
            literal_only = False
        module = item.get("Module", {})
        directory = Path(item["Dir"])
        if not module.get("Main") or module.get("Path") != MODULE or not directory.is_relative_to(REPO / "tools"):
            raise ProvisionError("unexpected_dependency", f"unexpected Go package {item['ImportPath']}")
        if any(item.get(field) for field in ("CgoFiles", "CFiles", "CXXFiles", "MFiles", "FFiles", "SwigFiles", "SwigCXXFiles")):
            raise ProvisionError("unexpected_dependency", f"non-Go compiler input in {item['ImportPath']}")
        # Go's package listing does not cover arbitrary assembler includes.
        if item.get("SFiles"):
            raise ProvisionError("unexpected_dependency",
                                 f"active local assembly in {item['ImportPath']}: {', '.join(item['SFiles'])}")
        for field in ("GoFiles", "HFiles", "SysoFiles", "EmbedFiles"):
            names = {(directory / name).relative_to(REPO).as_posix() for name in item.get(field, [])}
            paths.update(names)
            if field == "EmbedFiles" and item["ImportPath"] == PACKAGE:
                embedded.update(names)
    if SELECTION not in embedded:
        raise ProvisionError("invalid_selection", f"go list did not report {SELECTION} in {PACKAGE} EmbedFiles")
    current = manifest(paths)
    guard = fingerprint(current) if literal_only and quick_inputs() == current else None
    return current, guard


def executable_info(path, driver, env, pin, os_name, arch, *, destination=False):
    code = "invalid_destination" if destination else "invalid_executable"
    if not regular(path) or not os.access(path, os.X_OK):
        raise ProvisionError(code, f"expected a regular executable at {path}")
    info = go(driver, env, ["version", "-m", str(path)], code)
    lines = [line.split("\t") for line in info.splitlines() if line.startswith("\t")]
    if (["", "path", PACKAGE] not in lines or not any(line[:3] == ["", "mod", MODULE] for line in lines)):
        raise ProvisionError(code, f"{path} does not belong to {PACKAGE}; choose another BUILD_ROOT")
    if destination:
        return
    kind = command(["file", "-b", str(path)], code).strip()
    native = {
        ("linux", "amd64"): r"^ELF 64-bit .*executable, x86-64,",
        ("linux", "arm64"): r"^ELF 64-bit .*executable, ARM aarch64,",
        ("darwin", "amd64"): r"^Mach-O 64-bit (?:executable x86_64|x86_64 executable)\b",
        ("darwin", "arm64"): r"^Mach-O 64-bit (?:executable arm64|arm64 executable)\b",
    }
    settings = {line[2] for line in lines if len(line) == 3 and line[1] == "build"}
    expected = {"-trimpath=true", "-compiler=gc", "-buildmode=exe", "CGO_ENABLED=0",
                f"GOOS={os_name}", f"GOARCH={arch}", "GOAMD64=v1" if arch == "amd64" else "GOARM64=v8.0"}
    if (not re.search(native[os_name, arch], kind) or not info.splitlines()[0].endswith(": " + pin)
            or not expected <= settings or any(s.startswith("vcs") for s in settings)
            or any(line[1] == "dep" for line in lines)):
        raise ProvisionError(code, f"{path} has incompatible Go build metadata or executable format: {kind}")


def check_selection(path, digest):
    import runpy

    try:
        runpy.run_path(str(REPO / LOADER))
    except (OSError, ValueError) as error:
        raise ProvisionError("invalid_selection", str(error)) from error
    embedded = command([path, "--provisioning-selection-sha256"], "invalid_selection").strip()
    if embedded != digest:
        raise ProvisionError("invalid_selection", "built executable's embedded selection bytes differ from the canonical file")


@contextmanager
def phase(name):
    started = time.monotonic()
    try:
        yield
    finally:
        if os.environ.get("FORGE_CTEST_JUNIT_TIMINGS") == "1":
            print(f"ctest-junit timing {name} {time.monotonic() - started:.9f}", file=sys.stderr)


def provision(root):
    os_name, arch = native_target()
    pin, distribution = release(os_name, arch)
    driver = selected_go()
    with phase("toolchain"):
        verify_go(driver, pin, distribution, os_name, arch)
    with root.locked(build=True):
        cache = root.cache(pin, os_name, arch, distribution)
        env = go_environment(driver, os_name, arch, cache, root.temp)

        def destination():
            if os.path.lexists(root.product):
                executable_info(root.product, driver, env, pin, os_name, arch, destination=True)

        destination()
        with phase("manifest_before"):
            revision = git("rev-parse", "HEAD")
            before, guard = inputs(driver, env)
        staged = new_temp(root.bin, ".ctest-junit-")
        try:
            with phase("compile"):
                go(driver, env, ["build", *FLAGS, "-o", str(staged), "./ctest-junit"], "compilation", capture=False)
            with phase("manifest_after"):
                try:
                    after = inputs(driver, env)
                except (OSError, ProvisionError) as error:
                    raise ProvisionError("source_drift", f"inputs became unavailable during compilation: {error}") from error
                if (before, guard) != after or revision != git("rev-parse", "HEAD"):
                    raise ProvisionError("source_drift", "build inputs changed during compilation; restore stable sources and rebuild")
            with phase("validate_executable"):
                executable_info(staged, driver, env, pin, os_name, arch)
                binary_digest = sha256(staged)
                check_selection(staged, before["selection_sha256"])
                if binary_digest != sha256(staged):
                    raise ProvisionError("invalid_executable", "staged executable changed during selection probe")
            destination()
            try:
                with phase("publish_executable"):
                    os.replace(staged, root.product)
            except OSError as error:
                raise ProvisionError("executable_publication", str(error)) from error
        finally:
            staged.unlink(missing_ok=True)

        session = os.urandom(16).hex()
        receipt = root.receipts / f"{session}.json"
        host = {"os": os_name, "arch": arch}
        record = dict(schema_version=2, quick_sha256=guard, state="published", session=session, build_root=str(root.path),
                      checkout=root.owner | {"revision": revision}, host=host, target=host,
                      toolchain=dict(version=pin, go=str(driver), distribution=distribution),
                      flags=list(FLAGS), inputs=before, executable=dict(path=str(root.product), sha256=binary_digest))
        try:
            with phase("publish_receipt"):
                if os.path.lexists(receipt):
                    raise FileExistsError(f"session receipt already exists at {receipt}")
                atomic_json(receipt, record, ".receipt-")
        except OSError as error:
            raise ProvisionError("receipt_publication", str(error)) from error
    return receipt


def read_receipt(path):
    def fields(value, *names):
        return type(value) is dict and value.keys() == set(names)

    def hash_map(value):
        return type(value) is dict and bool(value) and all(
            key and not key.startswith("/") and all(part not in ("", ".", "..") for part in key.split("/"))
            and isinstance(digest, str) and DIGEST.fullmatch(digest)
            for key, digest in value.items()
        )

    if not os.path.lexists(path):
        raise ProvisionError("missing_receipt", f"no receipt at {path}; run make tools-ctest-junit")
    try:
        if not regular(path):
            raise ValueError("expected a regular receipt file")
        record = parse_json(path.read_text(encoding="utf-8"))
        if not fields(record, "schema_version", "quick_sha256", "state", "session", "build_root", "checkout",
                      "host", "target", "toolchain", "flags", "inputs", "executable"):
            raise ValueError("unexpected receipt fields")
        if type(record["schema_version"]) is not int or record["schema_version"] != 2 or record["state"] != "published":
            raise ValueError("unsupported receipt version or publication state")
        session = record["session"]
        if not isinstance(session, str) or not re.fullmatch(r"[0-9a-f]{32}", session) or path.name != f"{session}.json":
            raise ValueError("session identity does not match the receipt name")
        owner, host, target = (record[key] for key in ("checkout", "host", "target"))
        toolchain, manifest, executable = (record[key] for key in ("toolchain", "inputs", "executable"))
        if not (fields(owner, "module", "root", "git_dir", "device", "inode", "revision")
                and fields(host, "os", "arch") and fields(target, "os", "arch")
                and fields(toolchain, "version", "go", "distribution")
                and fields(toolchain["distribution"], "archive", "archive_sha256", "tree_sha256", "driver_sha256")
                and fields(manifest, "compilation", "selection_sha256", "cross_language", "provisioning")
                and fields(executable, "path", "sha256")):
            raise ValueError("unexpected identity fields")
        for key in ("device", "inode"):
            if type(owner[key]) is not int or owner[key] < 0:
                raise ValueError(f"invalid checkout {key}")
        if not isinstance(owner["revision"], str) or not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", owner["revision"]):
            raise ValueError("invalid Git revision")
        for value in (record["build_root"], owner["root"], owner["git_dir"], toolchain["go"], executable["path"]):
            if not isinstance(value, str) or not os.path.isabs(value) or os.path.normpath(value) != value or "\0" in value:
                raise ValueError("expected a canonical absolute path")
        for value in (owner["module"], *host.values(), *target.values(), toolchain["version"], toolchain["distribution"]["archive"]):
            if not isinstance(value, str) or not value:
                raise ValueError("expected a nonempty identity string")
        if type(record["flags"]) is not list or any(not isinstance(value, str) for value in record["flags"]):
            raise ValueError("expected an ordered array of build flags")
        if not all(hash_map(manifest[key]) for key in ("compilation", "cross_language", "provisioning")):
            raise ValueError("expected relative path to SHA-256 mappings")
        for digest in (manifest["selection_sha256"], executable["sha256"],
                       *(toolchain["distribution"][key] for key in ("archive_sha256", "tree_sha256", "driver_sha256"))):
            if not isinstance(digest, str) or not DIGEST.fullmatch(digest):
                raise ValueError("expected a lowercase SHA-256")
        if manifest["compilation"].get(SELECTION) != manifest["selection_sha256"]:
            raise ValueError("canonical selection and compiler manifest disagree")
        if record["quick_sha256"] is not None and record["quick_sha256"] != fingerprint(manifest):
            raise ValueError("directory fingerprint disagrees with input manifest")
        return record
    except (OSError, UnicodeError, ValueError) as error:
        raise ProvisionError("invalid_receipt", f"{path}: {error}") from error


def validate_session(root, executable, record, *, run):
    hint = "run make tools-ctest-junit and use the new executable and receipt"
    if record["build_root"] != str(root.path) or record["executable"]["path"] != str(executable):
        raise ProvisionError("incompatible_session", f"receipt does not bind the supplied executable; {hint}")
    revision = git("rev-parse", "HEAD")
    if record["checkout"] != root.owner | {"revision": revision}:
        raise ProvisionError("incompatible_session", f"checkout or revision changed; {hint}")
    os_name, arch = native_target()
    pin, distribution = release(os_name, arch)
    host = {"os": os_name, "arch": arch}
    if (record["target"] != host or record["host"] != host or record["flags"] != list(FLAGS)
            or record["toolchain"]["version"] != pin or record["toolchain"]["distribution"] != distribution):
        raise ProvisionError("incompatible_session", f"host, target, compiler or build settings changed; {hint}")
    try:
        with phase("verify_executable"):
            if not regular(executable) or not os.access(executable, os.X_OK) or sha256(executable) != record["executable"]["sha256"]:
                raise ProvisionError("stale_executable", f"executable differs from the provisioned bytes; {hint}")
    except FileNotFoundError as error:
        raise ProvisionError("stale_executable", f"the provisioned executable is missing; {hint}") from error
    with phase("verify_inputs"):
        driver = selected_go(record["toolchain"]["go"])
        if str(driver) != record["toolchain"]["go"]:
            raise ProvisionError("incompatible_session", f"selected Go installation moved; {hint}")
        verify_driver(driver, pin, distribution)
        cache = root.state / "cache" / f"{pin}-{os_name}-{arch}-{distribution['tree_sha256']}"
        if not all(stat.S_ISDIR(path.lstat().st_mode) for path in (cache.parent, cache)):
            raise ProvisionError("invalid_build_root", f"expected owned Go cache at {cache}")
        try:
            if run and record["quick_sha256"] is not None:
                current = quick_inputs()
                if current == record["inputs"]:
                    if quick_inputs() != current:
                        raise ProvisionError("source_drift", "inputs changed during session validation")
                    return
            current, _ = inputs(driver, go_environment(driver, os_name, arch, cache, root.temp))
        except (OSError, ProvisionError) as error:
            raise ProvisionError("stale_inputs", f"cannot rediscover current build inputs ({error}); {hint}") from error
        previous = record["inputs"]
        if previous["selection_sha256"] != current["selection_sha256"]:
            raise ProvisionError("selection_drift", f"canonical selection bytes changed; {hint}")
        if previous != current:
            changed = sorted({path for scope in ("compilation", "cross_language", "provisioning")
                              for path in previous[scope].keys() | current[scope].keys()
                              if previous[scope].get(path) != current[scope].get(path)})
            raise ProvisionError("stale_inputs", f"applicable inputs changed ({', '.join(changed)}); {hint}")


def interrupted(signum, _frame):
    raise ProvisionError("interrupted", f"received signal {signum}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action")
    for mode in ("verify", "run"):
        consumer = sub.add_parser(mode)
        consumer.add_argument("--receipt", type=Path, required=True)
        consumer.add_argument("--executable", type=Path, required=True)
        if mode == "run":
            consumer.add_argument("args", nargs=argparse.REMAINDER)
    archive = sub.add_parser("archive-identity")
    archive.add_argument("archive", type=Path)
    sub.add_parser("check-go")
    options = parser.parse_args()
    for signum in (signal.SIGHUP, signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, interrupted)
    try:
        if options.action == "archive-identity":
            print(json.dumps(archive_identity(options.archive), sort_keys=True))
        elif options.action == "check-go":
            os_name, arch = native_target()
            pin, distribution = release(os_name, arch)
            driver = selected_go()
            verify_go(driver, pin, distribution, os_name, arch)
            print(driver)
        elif options.action is None:
            root = BuildRoot(resolve_build_root(os.environ.get("BUILD_ROOT") or "build"))
            print(provision(root))
        else:
            receipt, executable = options.receipt, options.executable
            if not receipt.is_absolute() or not executable.is_absolute() or len(executable.parents) < 4:
                raise ProvisionError("incompatible_session", "supply the explicit absolute receipt and executable paths")
            if options.action == "run" and (not options.args or options.args[0] != "--"):
                parser.error("run requires -- before reader arguments")
            root = BuildRoot(resolve_build_root(executable.parents[2]))
            if receipt.parent != root.receipts or executable != root.product:
                raise ProvisionError("incompatible_session", "supply the original absolute receipt and executable paths")
            if not os.path.lexists(receipt):
                raise ProvisionError("missing_receipt", f"no receipt at {receipt}; run make tools-ctest-junit")
            with root.locked(build=False) as descriptor:
                validate_session(root, executable, read_receipt(receipt), run=options.action == "run")
                if options.action == "run":
                    os.set_inheritable(descriptor, True)
                    os.execv(executable, [str(executable), *options.args[1:]])
                print(executable)
        return 0
    except (OSError, ValueError, ProvisionError) as error:
        code = error.code if isinstance(error, ProvisionError) else "provisioning_io"
        print(f"tools-ctest-junit [{code}]: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
