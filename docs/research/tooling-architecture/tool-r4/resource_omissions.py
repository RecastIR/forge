"""Compile each omitted reader or acquisition check against its original assertions."""
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[3] / "tools"
READER = "internal/ctestreport"
INPUT = "internal/ctestinput"
GO = ["go", "test", "-mod=vendor", "-trimpath", "-buildvcs=false", "-count=1"]


def mutations():
    # Extract the original literal list without importing the R2 replay
    # environment. The three policy controls belong to the admission package.
    raw = (HERE.parent / "tool-r2/omissions.py").read_bytes()
    if hashlib.sha256(raw).hexdigest() != "9b3d95b0f2282eb917f4ba085307bc5b973b6be6172982f8447b5b0293eae3f0":
        raise ValueError("R2 omission source changed")
    table, = (node.value for node in ast.parse(raw).body
              if isinstance(node, ast.Assign) and node.targets[0].id == "MUTANTS")
    for name, stem, test, old, new in ast.literal_eval(table):
        if stem != "policy":
            yield "r2-" + name, READER, stem, test, old, new

    for name, test, old, new in [
        ("acquisition", "TestRead", "size > limit", "size > limit+1"),
        ("probe", "TestIncompleteOrOverlong", "if n != 0 {", "if false && n != 0 {"),
        ("replacement", "TestReplacedFile", "if !os.SameFile(before, after) || before.Size() != after.Size() || "
         "!before.ModTime().Equal(after.ModTime()) {", "if false && !os.SameFile(before,after) {"),
    ]:
        yield name, INPUT, "read", test, old, new
    for field in ("maxDepth", "maxAttributes", "maxAttributeBytes", "maxMarkupBytes",
                  "maxStreamBytes", "maxCases", "maxStreams", "maxRetainedBytes"):
        source = (TOOLS / READER / "admission.go").read_text()
        declaration, = (line for line in source.splitlines() if line.strip().startswith(field + " "))
        yield field, READER, "admission", "TestAdmissionBounds", declaration, declaration + " + 1"
    for name, old, new in [
        ("namespace-expansion", 'if name.Space != ""', 'if false && name.Space != ""'),
        ("attribute-values", "return b.charge(valueBytes, start)", "return nil"),
        ("stream-charge", "budget.charge(len(text), start)", "budget.charge(0, start)"),
    ]:
        yield name, READER, "admission", "TestAdmissionBounds", old, new
    yield ("split-copy", READER, "admission", "TestAdmissionSplitOwnership",
           "text, budget.partial = budget.partial, budget.partial[:0]", "budget.partial = budget.partial[:0]")


def run(work):
    env = dict(os.environ, CGO_ENABLED="0", GOENV="off", GOFLAGS="", GOEXPERIMENT="", GOWORK="off",
               GOTOOLCHAIN="local", GOPROXY="off", GOSUMDB="off", GOMAXPROCS="2", GOMODCACHE=str(work / "modules"))
    subprocess.run([*GO, "./" + INPUT, "./" + READER], cwd=TOOLS, env=env, stdout=subprocess.PIPE, check=True)
    observed = []
    for label, package, stem, test, old, new in mutations():
        path = TOOLS / package / (stem + ".go")
        source = path.read_text()
        if source.count(old) != 1:
            raise ValueError(label)
        if label == "r2-borrow":
            source = source.replace("import (", 'import (\n"unsafe"')
        override = work / "override.go"
        override.write_text(source.replace(old, new))
        overlay = work / "overlay.json"
        overlay.write_text(json.dumps({"Replace": {str(path): str(override)}}))
        child = subprocess.run([*GO, "-run", f"^{test}$", "-overlay", overlay, "./" + package],
                               cwd=TOOLS, env=env, timeout=60, capture_output=True, text=True)
        if child.returncode != 1 or "--- FAIL: " + test not in child.stdout or "panic:" in child.stdout:
            raise ValueError((label, child.returncode, child.stdout[:500], child.stderr[:500]))
        errors = [s.strip() for s in child.stdout.splitlines() if "_test.go:" in s]
        if not errors:
            raise ValueError((label, child.stdout[:500]))
        # TestIncompleteOrOverlong prints the sentinel pointer in its case
        # struct. Only its address varies between launches.
        excerpt = re.sub(r"0x[0-9a-f]+", "<address>", errors[0]) if label == "probe" else errors[0]
        observed.append(dict(omission=label, test=test, assertion=excerpt[:180]))
    return observed


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        print(json.dumps(run(Path(tmp).resolve()), indent=1))
