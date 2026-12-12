"""Local, disposable R1 adapters for checking and measuring R2. No provisioner."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
R1 = HERE.parent / "tool-r1"
sys.path[:0] = [str(R1), str(HERE.parent / "junit-reader")]
from inputs import C, M, current, cases, frozen, python, bench
from stage import admission, replace
from check import compare
import validate

GO = ["-trimpath", "-buildvcs=false", "-mod=vendor"]


def save(name, obj):
    (HERE / "results" / (name + ".json")).write_text(json.dumps(obj, indent=1, sort_keys=True) + "\n")


def module(dest):
    dest.mkdir()
    for name in ("go.mod", "go.sum"):
        shutil.copy(ROOT / "tools" / name, dest)
    for name in ("vendor", "internal/ctestreport", "ctest-junit"):
        shutil.copytree(ROOT / "tools" / name, dest / name)
    return dest / "ctest-junit"


def stage(work):
    # The original R1 overlay extends #112 with all streams and its offline gate.
    old = work / "extended"
    admission(C, old, "original")
    new = module(work / "r2")
    replace(new / "main.go", "func main()", "func legacyMain()")
    for name in ("admit.go", "process.go", "config.go", "contract.json"):
        shutil.copy(old / name, new)
    for name in ("admit.go", "process.go"):
        replace(new / name, "import (", 'import (\n"github.com/RecastIR/forge/tools/internal/ctestreport"')
    # Only bridge the typed facts and existing generic checks. Receipt and
    # configuration rules remain the independently pinned R1 prototype.
    gate = new / "admit.go"
    s = gate.read_text()
    start = s.index("for _, element :=")
    end = s.index("if len(missing) > 0", start)
    s = (
        s[:start]
        + """for _, channel := range []string{"system-out","system-err"} {
        if _, p:=s.streams(cases,channel); p!=nil {return reject(p.message)}
    }
    """
        + s[end:]
    )
    for before, after in [
        ("[]testcase", "*ctestreport.Report"),
        ("range cases {", "range cases.Cases() {"),
        ("len(cases)", "cases.Len()"),
        ("t.executionProblem()", "executionProblem(t)"),
        ('name := t.Attributes["name"]', 'name,_ := t.Attribute("name")'),
        ('fixture = t.Attributes["time"]', 'fixture,_ = t.Attribute("time")'),
        ('value, ok := t.Attributes["time"]', 'value, ok := t.Attribute("time")'),
        ("scanReport(data, true)", "ctestreport.Parse(data)"),
        ("p.code, p.offset, p.message", "p.Code, p.Offset, p.Message"),
    ]:
        if before not in s:
            raise ValueError(before)
        s = s.replace(before, after)
    gate.write_text(s)
    proc = new / "process.go"
    replace(proc, "t testcase,", "t ctestreport.Case,")
    replace(
        proc,
        'seconds, err := strconv.ParseFloat(t.Attributes["time"], 64)',
        """
        var out string
        var stdout, stderr int
        for stream:=range t.Streams(){
            if stream.Channel==ctestreport.Stdout{out=stream.Text;stdout++}else{stderr++}
        }
        elapsed,_:=t.Attribute("time")
        seconds, err := strconv.ParseFloat(elapsed,64)""",
    )
    replace(proc, "len(t.Out) != 1 || len(t.Err) > 1", "stdout != 1 || stderr > 1")
    proc.write_text(proc.read_text().replace("t.Out[0]", "out"))
    shutil.copy(HERE / "testdata/ordered_test.go", new)
    subprocess.run(["gofmt", "-w", gate, proc], check=True)
    for d in (old, new):
        subprocess.run(["go", "build", *GO, "-o", "gate", "."], cwd=d, check=True)
    return {"extended": old, "r2": new}


def reports(work):
    prepared = list(cases(work))
    current.same(len(prepared), 54)
    current.same(
        current.git("rev-parse", frozen["producer"]["tested_revision"] + "^{tree}").decode().strip(),
        frozen["producer"]["tested_tree"],
    )
    paths = {r["preset"]: p for r, p in prepared if r["case"] == "original"}
    for record, data in validate.cpu2_reports():
        path = work / record["id"]
        path.write_bytes(data)
        paths[record["id"]] = path
    return prepared, paths


def verify(work, reader):
    variants = stage(work)
    prepared, paths = reports(work)
    ledger, checks = [], []
    for row, path in prepared:
        data = path.read_bytes()
        current.same(current.parser_facts([reader], path.parent, data), row["repeated_streams"])
        root = ET.fromstring(data)
        expected = [
            [
                dict(Channel=x.tag, Hash=current.digest((x.text or "").encode()))
                for x in c
                if x.tag in ("system-out", "system-err")
            ]
            for c in root.findall(".//testcase")
        ]
        ledger.append(dict(Path=str(path), Digest=row["xml_sha256"], Cases=expected))
        suite = "release" if row["preset"] == "release" else "native"
        policy = subprocess.run(
            [reader, "--policy", "--suite", suite, "--root", ROOT, path], capture_output=True
        )
        correction = row["case"] in ("late_truncation", "split_truncation")
        current.same(policy.returncode, 1 if correction else row["shadow_exit"])
        if correction:
            evidence = subprocess.run([reader, "--evidence", "--root", ROOT, path], capture_output=True)
            current.same(
                (evidence.returncode, evidence.stdout, json.loads(evidence.stderr)["code"]),
                (1, b"", "truncated"),
            )
            current.same(b"cli: truncated CTest system-out" in policy.stderr, True)
        live = subprocess.run(python(row["preset"], path), capture_output=True)
        current.same(
            (live.returncode, live.stdout, live.stderr),
            (row["python_exit"], b"", row["python_stderr"].encode()),
        )
        check = compare(work, [variants["r2"] / "gate"], row, path)
        checks.append(
            dict(
                check,
                old=row["shadow_exit"],
                standalone=policy.returncode,
                xml=row["xml_sha256"],
                streams=current.digest(json.dumps(expected).encode()),
            )
        )
    current.same(sum(r["old"] == 0 and r["status"] != 0 for r in checks), 38)
    record = work / "streams.json"
    record.write_text(json.dumps(ledger))
    subprocess.run(
        ["go", "test", *GO, "-count=1", "."],
        cwd=variants["r2"],
        check=True,
        env=os.environ | {"EXPECT_STREAMS": str(record)},
    )
    pinned = work / "pinned"
    for name in (
        current.ORACLE,
        "tests/integration/lift_inventory.py",
        "tests/integration/lift-inventory.json",
        "tests/integration/process_inventory.py",
        "tests/integration/process-inventory.json",
    ):
        (pinned / name).parent.mkdir(parents=True, exist_ok=True)
        (pinned / name).write_bytes((M / name).read_bytes())
    lazy = current.lazy_checks(
        work, pinned, [reader], {k: (p.read_bytes(),) for k, p in paths.items()}, os.environ
    )
    current.same(len(lazy), 14)
    save("current", dict(checks=checks, lazy=lazy, archive=frozen["archive_sha256"]))
    print("54 V1, ordered streams and composed admissions, 38 former discrepancies rejected, 14 lazy checks")


if __name__ == "__main__":
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        verify(Path(tmp), Path(sys.argv[1]).resolve())
