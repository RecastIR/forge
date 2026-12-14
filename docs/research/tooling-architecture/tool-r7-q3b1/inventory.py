"""Reconcile Go tests selected by the native BUILD workflow across extraction.

Reads git blobs only. Parses test declarations, file build constraints and
the workflow's go test and vet selections for the macOS ARM64 runner. No
test is executed. The optional toolchain listing at HEAD compiles the
selected test binaries and lists names, only to cross-check the parser.
"""
import difflib
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
BASE = "482f269d84f4a676a0ca1b2a531c671f6e13fdec"
EXTRACTED = "700b679a1907d79076ac0538fbeb7c4e20143a0f"
WORKFLOW = ".github/workflows/compilation-units-native.yml"
RUNNER = {"darwin", "arm64", "unix"}
SYSTEMS = {"aix", "android", "darwin", "dragonfly", "freebsd", "illumos", "ios", "js", "linux",
           "netbsd", "openbsd", "plan9", "solaris", "wasip1", "windows"}
DECL = re.compile(r"^func ((?:Test|Benchmark|Fuzz|Example)\w*)\(", re.M)
COMMAND = re.compile(r"^\s*go -C (\S+) (test|vet) ([^>\n]+?)\s*(?:\\|>|$)", re.M)


def check(ok, why):
    if not ok:
        raise ValueError(why)


def git(*args):
    return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=ROOT)


def satisfied(expression):
    tokens = re.findall(r"\|\||&&|!|\(|\)|[\w.]+", expression)
    check("".join(tokens) == expression.replace(" ", ""), "constraint syntax " + expression)
    words = {"||": " or ", "&&": " and ", "!": " not ", "(": "(", ")": ")"}
    text = "".join(words.get(t, " " + str(t in RUNNER) + " ") for t in tokens)
    return eval(text, {"__builtins__": {}}, {})


def applies(path, source):
    parts = Path(path).name.removesuffix("_test.go").split("_")
    if len(parts) > 1 and parts[-1] in SYSTEMS and parts[-1] not in RUNNER:
        return False
    for line in source.splitlines():
        if line.startswith("//go:build "):
            return satisfied(line.removeprefix("//go:build ").strip())
        if line.startswith("package "):
            break
    return True


def tests(rev):
    found = {}
    for path in git("ls-tree", "-r", "--name-only", rev, "--", "tools").decode().splitlines():
        if not path.endswith("_test.go") or "/vendor/" in path or "/testdata/" in path:
            continue
        source = git("show", f"{rev}:{path}").decode()
        for name in DECL.findall(source):
            key = (str(Path(path).parent), name)
            check(key not in found, "duplicate declaration " + str(key))
            found[key] = dict(file=path, runner=applies(path, source))
    return found


def selections(rev):
    text = git("show", f"{rev}:{WORKFLOW}").decode()
    chosen = {"test": [], "vet": []}
    for directory, verb, packages in COMMAND.findall(text):
        for package in packages.split():
            chosen[verb].append(str(Path(directory) / package))
    return chosen, text


def selected(package, patterns):
    for pattern in patterns:
        prefix = pattern.removesuffix("/...")
        if package == pattern or pattern.endswith("/...") and (package == prefix or package.startswith(prefix + "/")):
            return True
    return False


def runs(found, chosen):
    return {k for k, v in found.items() if v["runner"] and selected(k[0], chosen["test"])}


def reconcile(rev, before):
    chosen, _ = selections(rev)
    found = tests(rev)
    after = runs(found, chosen)
    names = {}
    for package, name in after:
        names.setdefault(name, []).append(package)
    result = dict(revision=rev, selections=chosen, declared=len(found), selected=len(after), missing=[], moved={})
    for package, name in sorted(before):
        if (package, name) in after:
            continue
        if len(names.get(name, [])) == 1:
            result["moved"][name] = [package, names[name][0]]
        else:
            result["missing"].append(f"{package}.{name}")
    result["unvetted"] = sorted({p for p, _ in after if not selected(p, chosen["vet"])})
    return result, after


def structure(rev):
    _, before = selections(BASE)
    _, current = selections(rev)
    diff = [line for line in difflib.unified_diff(before.splitlines(), current.splitlines(), lineterm="", n=0)
            if not line.startswith(("---", "+++", "@@"))]
    removed = [line for line in diff if line.startswith("-")]
    added = [line[1:] for line in diff if line.startswith("+")]
    check(not removed, "workflow lines removed")
    check(added[:1] == ["      - tools/internal/reservedwait/**"], "path filter")
    steps = "\n".join(added[1:])
    for verb in ("test", "vet"):
        check(f"go -C tools {verb} ./internal/reservedwait/... \\" in steps, verb + " step")
        for stream in ("stdout", "stderr", "exit"):
            check(steps.count(f'"$CAPTURE_ROOT/reservedwait-{verb}.{stream}"') == 1 + (stream != "exit"),
                  verb + " capture " + stream)
    check(steps.count('exit "$result"') == steps.count("set +e") == steps.count("shell: bash") == 2, "propagation")
    for line in ("    branches: [research/build-1-compilation-units]", "  workflow_dispatch:", "  contents: read",
                 "    runs-on: macos-26", "    timeout-minutes: 20", "          go-version: '1.27.4'",
                 "  cancel-in-progress: false", "      GOTOOLCHAIN: local"):
        check(current.splitlines().count(line) == 1, "unchanged " + line.strip())
    return dict(added_lines=len(added), removed_lines=0, added=added)


def listing(packages):
    out = subprocess.check_output(["go", "test", "-mod=vendor", "-buildvcs=false", "-p=1", "-count=1",
                                   "-list", ".", *packages], cwd=ROOT / "tools", text=True)
    return sorted(line for line in out.splitlines() if DECL.match("func " + line + "("))


def main(destination, cross_check):
    head = git("rev-parse", "HEAD").decode().strip()
    check(not git("status", "--porcelain", "--untracked-files=all", "--", "tools", ".github").strip(), "dirty inputs")
    git("merge-base", "--is-ancestor", EXTRACTED, "HEAD")
    base_chosen, _ = selections(BASE)
    before = runs(tests(BASE), base_chosen)
    report = dict(base=BASE, base_selections=base_chosen, base_selected=sorted(f"{p}.{n}" for p, n in before))
    report["extracted"], _ = reconcile(EXTRACTED, before)
    report["current"], after = reconcile(head, before)
    check(not report["current"]["missing"], "lost coverage " + str(report["current"]["missing"]))
    check(not report["current"]["unvetted"], "unvetted test package")
    moved = sorted(report["current"]["moved"])
    check(len(moved) == 5 and all(n.startswith("TestObserve") for n in moved), "moved observers")
    # Negative control: the reviewed extraction no longer selected them.
    check(report["extracted"]["missing"] == sorted("tools/compilation-units." + n for n in moved), "negative control")
    report["not_on_runner"] = sorted(f"{p}.{n}" for (p, n), v in tests(head).items()
                                     if not v["runner"] and (selected(p, selections(head)[0]["test"])))
    report["workflow"] = structure(head)
    if cross_check:
        packages = ["./" + p.removeprefix("tools/") for p in selections(head)[0]["test"]]
        listed = listing(packages)
        check(listed == sorted(n for _, n in after), "toolchain listing differs from parser")
        report["toolchain_listing"] = dict(packages=packages, names=len(listed))
    Path(destination).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    check(sys.argv[2:] in ([], ["--list"]) and len(sys.argv) >= 2, "usage: inventory.py OUT [--list]")
    main(sys.argv[1], sys.argv[2:] == ["--list"])
