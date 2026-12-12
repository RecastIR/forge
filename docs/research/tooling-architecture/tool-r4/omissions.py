"""One compiled omission per independent counterexample. Never edit the checkout."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from corpus import ROOT, prepare, commands, current, invoke

# First sixteen reproduce R1's obligations. Disabling multiplicity also
# projects the first stdout, as in the original standalone policy.
ADMISSION = [
    ("second_stdout", "process", "stdout != 1", "stdout == 0"),
    ("second_stderr", "process", "stderr > 1", "false"),
    ("receipt_tail", "process", '!strings.HasSuffix(out, "\\n")', "false"),
    ("managed_watchdog", "process", "v <= float64(watchdog)", "true"),
    ("overlap", "process", "a.End.compare(&b.Start) <= 0", "true"),
    ("interval", "process", "r.End.compare(&r.Start) <= 0", "false"),
    ("method", "process", 'kind != "passed"', "false"),
    ("terminal", "process", 'kind != "complete"', "false"),
    ("terminal-artifact-" + "A"*64, "process", "!sha256Text.MatchString(r.Artifact)", "false"),
    ("configured_lock", "config_process", '!props.singleton("RESOURCE_LOCK", "guest_process")', "false"),
    ("fixture", "config_process", "!slices.Equal(setup[4:], tools)", "len(tools) == 0"),
    ("wrong_command", "admit", "r.Command != commands[name]", "len(commands) == 0"),
    ("split_truncation", "policy", "text := stream.Text", "matched=0; text := stream.Text"),
    ("nonmandatory_failure", "admit", "!pending[name] || ExecutionProblem(c) != \"\"", "!pending[name]"),
    ("nonmandatory_duplicate", "admit", "!complete(report, expected)", "len(expected) == 0"),
    ("lift", "policy", "!ok || validateLift(", "!ok || false && validateLift("),
    ("foreign-run", "admit", "r.Run != req.RunID", "false"),
    ("summary-digest", "process", "got.SHA256 != want.SHA256", "false"),
    ("dependency", "config_process", '!props.singleton("DEPENDS", "fixtures")', "false"),
    ("skip-code", "config_process", '!props.number("SKIP_RETURN_CODE", 77)', "false"),
]
POLICY = [
    ("split", "text := stream.Text", "matched=0; text := stream.Text"),
    ("channel", "if stream.Channel != channel {", "if false {"),
    ("stderr", "if stream.Channel != channel {", "if stream.Channel != channel || channel==ctestreport.Stderr {"),
]


def overlay(tmp, stem, before, after, first=False):
    path = ROOT / "tools/internal/ctestadmission" / (stem + ".go")
    src = path.read_text()
    assert src.count(before) == 1, (stem, before)
    src = src.replace(before, after)
    if first:
        assert src.count("out = s.Text") == 1
        src = src.replace("out = s.Text", "if stdout==1 {out=s.Text}")
    override = tmp / "override.go"
    override.write_text(src)
    manifest = tmp / "overlay.json"
    manifest.write_text(json.dumps({"Replace": {str(path): str(override)}}))
    return ["-overlay", manifest]


def verify(tmp):
    inputs = {r["case"]: (r, p) for r, p in prepare(tmp) if r["preset"] == "dev"}
    base, mutant = tmp / "base", tmp / "mutant"
    tools = ROOT / "tools"
    flags = ["-mod=vendor", "-trimpath", "-buildvcs=false"]

    def build(dest, opts):
        subprocess.run(["go", "build", *flags, *opts, "-o", dest, "./ctest-junit"], check=True,
                       cwd=tools, env=os.environ | {"CGO_ENABLED": "0"})

    build(base, [])
    outcomes = {}
    for case, stem, before, after in ADMISSION:
        row, report = inputs[case]
        py, go = commands([base], row, report)
        expected = invoke(py, tmp / "note", ROOT)
        assert expected[0] == 1 and expected == invoke(go, tmp / "note", ROOT), case
        build(mutant, overlay(tmp, stem, before, after, case == "second_stdout"))
        weakened = invoke([mutant, *go[1:]], tmp / "note", ROOT)
        assert weakened[:2] == (0, b"") and weakened[2].startswith(b"- guest_process "), (case, weakened)
        outcomes[case] = dict(normal=1, weakened=0, executable=current.digest(mutant.read_bytes()),
                              xml=current.digest(report.read_bytes()), inventory=current.digest(report.with_name("inventory.json").read_bytes()))
        print(case, flush=True)
    for name, before, after in POLICY:
        p = subprocess.run(["go", "test", *flags, *overlay(tmp, "policy", before, after),
                            "-run", "^TestOrderedTruncation$", "-count=1", "./ctest-junit"],
                           cwd=tools, capture_output=True, text=True)
        assert p.returncode == 1 and "--- FAIL: TestOrderedTruncation" in p.stdout and "panic:" not in p.stdout, p
        outcomes["r2-" + name] = "TestOrderedTruncation rejected the compiled omission"
    return outcomes


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        Path(sys.argv[1]).write_text(json.dumps(verify(Path(directory)), indent=1) + "\n")
