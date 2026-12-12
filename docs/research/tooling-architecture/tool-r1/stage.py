"""Materialize the pinned package in an empty disposable module. No worktree edits."""
import ast
import json
from pathlib import Path
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
PIN = "3e7fca9a113c5dadccb4b7405dcc48244a5f7440"
BASE = "8ad875fa00ec1c9030191f0a828325993e09a683"


def replace(path, old, new):
    data = path.read_text()
    if data.count(old) != 1:
        raise ValueError(old)
    path.write_text(data.replace(old, new))


def stage(candidate, dest, adapter):
    if subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=candidate).decode().strip() != PIN:
        raise ValueError("wrong candidate")
    subprocess.run(["git", "diff", "--exit-code", "HEAD", "--", "tools", "tests/integration"],
                   cwd=candidate, check=True)
    source = candidate / "tools/ctest-junit"
    dest.mkdir(parents=True, exist_ok=True)
    for path in source.glob("*.go"):
        shutil.copy(path, dest)
    shutil.copy(source / "selections.json", dest)
    shutil.copytree(source / "testdata", dest / "testdata")
    replace(dest / "main.go", "type testcase struct {", 'type testcase struct {\n Out, Err []string `json:"-"`')
    parser = dest / "parse.go"
    # Finish all direct streams before taking the first-element projection.
    replace(parser, "if value != nil && *value == nil {", """if value != nil {
    if *value != nil { var later *string; value = &later }""")
    end = "*current.stream.value = current.stream.text.String()"
    replace(parser, end, end + """
            parent := &cases[elements[len(elements)-2].caseID]
            if current.name.Local == "system-out" {
                parent.Out = append(parent.Out, *current.stream.value)
            } else {
                parent.Err = append(parent.Err, *current.stream.value)
            }""")
    if adapter != "original":
        replace(parser, "func scanReport(", "func baselineScan(")
        for name in ("facts", adapter):
            shutil.copy(HERE / f"xml/adapters/{name}.go", dest)
    if adapter in ("original", "stdlib"):
        (dest / "go.mod").write_text("module forge.invalid/experiment\n\ngo 1.27.4\n")
    else:
        for name in ("go.mod", "go.sum"):
            shutil.copy(HERE / "xml" / name, dest)


def admission(candidate, dest, adapter):
    stage(candidate, dest, adapter)
    replace(dest / "main.go", "func main()", "func legacyMain()")
    for path in (HERE / "gate").glob("*.go"):
        shutil.copy(path, dest)
    tree = ast.parse((candidate / "tools/native_oracles.py").read_bytes())
    extra, = [ast.literal_eval(n.value.right) for n in tree.body
              if isinstance(n, ast.Assign) and n.targets[0].id == "NATIVE_TESTS"]
    groups = json.loads((candidate / "tests/integration/process-inventory.json").read_bytes())
    # Preserve reviewed method order separately from canonical sorted object digests.
    definition = dict(extra=extra, groups=groups, order={k: list(v) for k, v in groups.items()})
    (dest / "contract.json").write_text(json.dumps(definition))
    subprocess.run(["gofmt", "-w", "main.go", "parse.go"], cwd=dest, check=True)
    tests = dest / "parse_test.go"
    replace(tests, "if problem != nil || !reflect.DeepEqual(got, want)", """
    want[0].Out = []string{text, "second stream"}
    want[0].Err = []string{""}
    want[1].Out = []string{""}
    if problem != nil || !reflect.DeepEqual(got, want)""")
    replace(tests, "value := report{schemaVersion, cases}", """
    // The version-one JSON round trip covers the public projection only.
    for i := range cases { cases[i].Out = nil; cases[i].Err = nil }
    value := report{schemaVersion, cases}""")
