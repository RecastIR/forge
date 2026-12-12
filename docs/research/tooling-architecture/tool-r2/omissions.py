"""Each omission must compile and fail the indicated independent assertion."""

import json
from pathlib import Path
import subprocess
import tempfile

from lab import ROOT, GO, save

OWNER = "internal/ctestreport"
MUTANTS = [
    (
        "later",
        "parse",
        "TestOwnershipAndOrder",
        "c.streams = append(c.streams,",
        "c.streams = append(c.streams[:0],",
    ),
    ("namespace", "parse", "TestOwnershipAndOrder", 'if n.Space == "" {', "if true {"),
    ("empty", "report", "TestOwnershipAndOrder", "return a.value, true", 'return a.value, a.value!=""'),
    (
        "tail",
        "parse",
        "TestOwnershipAndOrder",
        "parent.stream.stopped = true",
        "parent.stream.stopped = false",
    ),
    (
        "early",
        "parse",
        "TestDiagnostics",
        "if err == io.EOF {",
        "if err == io.EOF || err!=nil && r.Len()>0 {",
    ),
    ("offset", "parse", "TestDiagnostics", "start = d.InputOffset() + bom", "start = d.InputOffset()"),
    ("malformed", "parse", "TestDiagnostics", "x.SplitText(", "x.AllowFragments(true), x.SplitText("),
    (
        "name",
        "parse",
        "TestReviewedNameProfile",
        "if initial || !unicode.Is(second, r) {",
        "if false && (initial || !unicode.Is(second,r)) {",
    ),
    ("split", "policy", "TestOrderedTruncation", "text := stream.Text", "matched=0; text := stream.Text"),
    ("channel", "policy", "TestOrderedTruncation", "if stream.Channel != channel {", "if false {"),
    (
        "stderr",
        "policy",
        "TestOrderedTruncation",
        "if stream.Channel != channel {",
        "if stream.Channel != channel || channel==ctestreport.Stderr {",
    ),
    (
        "borrow",
        "parse",
        "TestOwnershipAndOrder",
        "string(a.Value())",
        "unsafe.String(unsafe.SliceData(a.Value()),len(a.Value()))",
    ),
]


def run(tmp):
    results = []
    for label, stem, test, old, new in MUTANTS:
        package = "ctest-junit" if stem == "policy" else OWNER
        path = ROOT / "tools" / package / (stem + ".go")
        source = path.read_text()
        if source.count(old) != 1:
            raise ValueError(label)
        if label == "borrow":
            # Force a borrowed *verbatim* value into the result. Clearing the
            # input must expose the bug. Only the disposable mutant uses unsafe.
            source = source.replace("import (", 'import (\n"unsafe"')
        override = tmp / "override.go"
        override.write_text(source.replace(old, new))
        overlay = tmp / "overlay.json"
        overlay.write_text(json.dumps({"Replace": {str(path): str(override)}}))
        command = [
            "go",
            "test",
            *GO,
            "-count=1",
            "-run",
            "^" + test + "$",
            "-overlay",
            overlay,
            "./" + package,
        ]
        result = subprocess.run(command, cwd=ROOT / "tools", capture_output=True, text=True, timeout=45)
        if result.returncode != 1 or "--- FAIL: " + test not in result.stdout or "panic:" in result.stdout:
            raise ValueError((label, result.stdout[:500], result.stderr[:500]))
        results.append(dict(mutant=label, test=test, first_error=result.stdout.splitlines()[1][:180]))
    save("omissions", results)
    print(len(results), "omissions detected")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as d:
        run(Path(d))
