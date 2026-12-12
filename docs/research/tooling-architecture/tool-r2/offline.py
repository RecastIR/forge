"""One-off R2 Linux build check. No v2 receipt, installation or session."""

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
TOOLS = ROOT / "tools"
sys.path.insert(0, str(TOOLS))
import provision_ctest_junit as v2

BASE = "5dd4d5718283af9f5621ff8b6ad5a69cc523ca77"
MODULE = "github.com/go-xml-experiment/xml"
VERSION = "v0.0.0-20261108153755-5b6beafd8ca9"
REVISION = "5b6beafd8ca94efda9d0e4961792d42877fc7c71"
SUM = "h1:9+FPiFAyHWG8F+F6GFlPzWaZBGTeQj5xa2XP4vaFWsw="
MODSUM = "h1:yhxw2O5pisnNqm2W8SYzDz/om9Pw0LyfMj+ZtgKalPQ="
FLAGS = ["-mod=vendor", "-trimpath", "-buildvcs=false"]
EXTERNAL = {MODULE + "/" + p for p in ("internal/xmlname", "internal/xmlopts", "xmltext")}
LOCAL = {v2.PACKAGE, v2.MODULE + "/internal/ctestreport"}
CONTRACT = HERE / "contract.json"
FIELDS = (
    "GoFiles",
    "CgoFiles",
    "CFiles",
    "CXXFiles",
    "MFiles",
    "HFiles",
    "FFiles",
    "SFiles",
    "SwigFiles",
    "SwigCXXFiles",
    "SysoFiles",
    "EmbedFiles",
)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def inventory(root=ROOT):
    TOOLS = root / "tools"
    paths = [TOOLS / "go.mod", TOOLS / "go.sum"]
    for scope in ("ctest-junit", "internal/ctestreport", "vendor"):
        folder = TOOLS / scope
        require(not folder.is_symlink() and folder.is_dir(), scope)
        for p in folder.rglob("*"):
            require(not p.is_symlink(), p)
            if not p.is_dir():
                paths.append(p)
    for p in paths:
        require(stat.S_ISREG(p.lstat().st_mode), p)
    return {p.relative_to(root).as_posix(): v2.sha256(p) for p in sorted(paths)}


def check_files(root, expected):
    require(inventory(root) == expected, "source, vendor or directory inventory drift")


def h1(entries):
    lines = "".join(f"{digest}  {name}\n" for name, digest in sorted(entries.items()))
    return "h1:" + base64.b64encode(hashlib.sha256(lines.encode()).digest()).decode()


def authenticate(cache, files):
    # Only required to reproduce the reviewed record, never for a build.
    prefix = cache / "cache/download" / MODULE / "@v" / VERSION
    info = json.loads(Path(str(prefix) + ".info").read_bytes())
    require(
        info["Version"] == VERSION
        and info["Origin"]["Hash"] == REVISION
        and info["Origin"]["URL"] == "https://" + MODULE,
        info,
    )
    archive = Path(str(prefix) + ".zip")
    with zipfile.ZipFile(archive) as z:
        hashes = {name: hashlib.sha256(z.read(name)).hexdigest() for name in z.namelist()}
        require(len(hashes) == len(z.namelist()) and h1(hashes) == SUM, "module zip")
        root = MODULE + "@" + VERSION + "/"
        require(h1({"go.mod": hashes[root + "go.mod"]}) == MODSUM, "go.mod")
        require(
            z.read(root + "go.mod") == b"module github.com/go-xml-experiment/xml\n\ngo 1.25\n", "dependencies"
        )
        source = "tools/vendor/" + MODULE + "/"
        for path, digest in files.items():
            if path.startswith(source):
                require(hashes[root + path.removeprefix(source)] == digest, path)
        require(files[source + "LICENSE"] == hashes[root + "LICENSE"], "notice")
    require(
        (TOOLS / "go.sum").read_text().splitlines()
        == [f"{MODULE} {VERSION} {SUM}", f"{MODULE} {VERSION}/go.mod {MODSUM}"],
        "go.sum",
    )
    return v2.sha256(archive)


def discover(driver, env):
    listing = subprocess.check_output(
        [driver, "list", "-deps", "-json", *FLAGS, "./ctest-junit"], env=env, cwd=TOOLS, text=True
    )
    packages, std = {}, []
    for item in v2.package_objects(listing):
        name = item["ImportPath"]
        if item.get("Standard"):
            std.append(name)
            continue
        directory = Path(item["Dir"])
        module = item.get("Module", {})
        if name in EXTERNAL:
            require(
                module.get("Path") == MODULE
                and module.get("Version") == VERSION
                and directory == TOOLS / "vendor" / name
                and not module.get("Replace"),
                name,
            )
        else:
            require(
                name in LOCAL
                and module.get("Main")
                and module["Path"] == v2.MODULE
                and directory == TOOLS / name.removeprefix(v2.MODULE + "/"),
                name,
            )
        selected = {f: item[f] for f in FIELDS if item.get(f)}
        require(set(selected) <= {"GoFiles", "EmbedFiles"}, selected)
        packages[name] = dict(
            directory=directory.relative_to(ROOT).as_posix(),
            selected=selected,
            imports=sorted(item.get("Imports", [])),
            ignored=item.get("IgnoredGoFiles", []),
        )
    require(set(packages) == LOCAL | EXTERNAL, packages.keys())
    require(packages[v2.PACKAGE]["selected"].get("EmbedFiles") == ["selections.json"], "embedded inputs")
    return dict(standard=sorted(std), packages=packages)


def build(record, output):
    driver = v2.selected_go()
    target = v2.native_target()
    require(target == ("linux", "amd64"), "local measurements require linux/amd64")
    pin, distribution = v2.release(*target)
    require(pin == "go1.27.4", pin)
    v2.verify_go(driver, pin, distribution, *target)
    expected = None if record else json.loads(CONTRACT.read_bytes())
    files = inventory()
    if expected:
        check_files(ROOT, expected["files"])
    archive = authenticate(record, files) if record else expected["module"]["archive_sha256"]
    with tempfile.TemporaryDirectory() as tmp:
        cache = Path(tmp) / "cache"
        env = v2.go_environment(driver, *target, cache, Path(tmp))
        metadata = json.loads(subprocess.check_output([driver, "mod", "edit", "-json"], cwd=TOOLS, env=env))
        require(
            metadata["Require"] == [{"Path": MODULE, "Version": VERSION}]
            and not any(metadata.get(k) for k in ("Exclude", "Replace", "Tool")),
            "unexpected module graph",
        )
        try:
            v2.inputs(driver, env)
        except v2.ProvisionError as exc:
            require(exc.code == "unexpected_dependency", exc)
        else:
            raise ValueError("v2 unexpectedly accepted xmltext")
        targets = {}
        for os_name, arch in (target, ("linux", "arm64"), ("darwin", "amd64"), ("darwin", "arm64")):
            settings = v2.go_environment(driver, os_name, arch, cache, Path(tmp))
            targets[os_name + "/" + arch] = dict(
                settings={
                    k: v
                    for k, v in settings.items()
                    if k.startswith("GO") and k not in ("GOROOT", "GOCACHE", "GOTMPDIR")
                },
                discovery=discover(driver, settings),
            )
        actual = dict(
            base=BASE,
            driver=distribution,
            toolchain=pin,
            flags=FLAGS,
            CGO_ENABLED="0",
            GOEXPERIMENT="",
            command="./ctest-junit",
            interfaces=[
                "[--] REPORT",
                "--help",
                "--provisioning-selection-sha256",
                "--policy [--suite native|release] [--root DIR] ([--] REPORT | --ctest-regex)",
                "--evidence [--root DIR] [--] REPORT",
            ],
            files=files,
            targets=targets,
            module=dict(
                path=MODULE,
                version=VERSION,
                revision=REVISION,
                sum=SUM,
                modsum=MODSUM,
                archive_sha256=archive,
                transitive_modules=[],
            ),
        )
        if expected:
            require(actual == expected, "build contract drift")
        previous = None
        for name in ("cold", "cached"):
            binary = Path(tmp) / name
            subprocess.run(
                [driver, "build", *FLAGS, "-o", binary, "./ctest-junit"], cwd=TOOLS, env=env, check=True
            )
            details = subprocess.check_output([driver, "version", "-m", binary], env=env, text=True)
            require(f"dep\t{MODULE}\t{VERSION}" in details, details)
            require(
                all(
                    item in details
                    for item in (
                        "-trimpath=true",
                        "GOOS=linux",
                        "CGO_ENABLED=0",
                        "GOAMD64=v1",
                        "GOARCH=amd64",
                        "path\t" + v2.PACKAGE,
                    )
                ),
                details,
            )
            require(previous in (None, v2.sha256(binary)), "cache changed executable")
            previous = v2.sha256(binary)
            require(
                subprocess.check_output([binary, "--provisioning-selection-sha256"], env=env).decode()
                == files[v2.SELECTION] + "\n",
                "selection mismatch",
            )
        require(inventory() == files, "inputs changed during build")
        if record:
            CONTRACT.write_text(json.dumps(actual, sort_keys=True, indent=1) + "\n")
        if output:
            with output.open("xb") as dest:
                dest.write(binary.read_bytes())
            output.chmod(0o700)
        print(previous, "v2 rejected dependency, offline builds matched")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", type=Path, help="review only: authenticated prepared module cache")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    build(args.record, args.output)
