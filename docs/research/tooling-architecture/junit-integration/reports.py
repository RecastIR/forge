"""Reopen only named research archive members. Inspect JUnit and retain input identities."""
from pathlib import Path
import subprocess
import sys
import tarfile
from xml.etree import ElementTree as ET
from xml.parsers import expat

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "junit-reader"))
import measure
from validate import EVIDENCE, PATHS, assert_equal, candidate, elementtree_facts, read_json
from validate import REPLAY

ROOT = REPLAY.CHECKOUT

digest = REPLAY.digest


def cpu2(prefix, work):
    directory = ROOT / EVIDENCE
    archive = prefix + "-receipts.tar.xz"
    receipt = prefix + "-run.json"
    pins = dict(row.split()[::-1] for row in (directory / (prefix + "-receipts.sha256")).read_text().splitlines())
    for name in (archive, receipt):
        assert_equal(digest((directory / name).read_bytes()), pins[name])
    data = read_json((directory / receipt).read_bytes())
    members = {"SHA256SUMS"}
    for report, _ in PATHS.values():
        members.add(report)
        if "native-timings" in report:
            members.update(str(Path(report).with_name(field)) for field in ("producer.json", "inventory.json"))
    saved = {}
    with tarfile.open(directory / archive, "r|xz") as stream:
        for item in stream:
            if item.name in members:
                if item.name in saved or not item.isfile():
                    raise ValueError(item.name)
                saved[item.name] = stream.extractfile(item).read()
    hashes = dict(row.split(maxsplit=1)[::-1] for row in saved.pop("SHA256SUMS").decode().splitlines())
    for name, content in saved.items():
        assert_equal(digest(content), hashes[name])
    for key, (name, _) in PATHS.items():
        role = key.split("_")[-1]
        if name not in saved:
            assert_equal([prefix, role], ["hosted", "sanitize"])
            continue
        label = prefix + "-" + role
        folder = work / label
        folder.mkdir()
        files = {Path(p).name: v for p, v in saved.items() if Path(p).parent == Path(name).parent}
        for field, content in files.items():
            (folder / field).write_bytes(content)
        host = data["hosts"].get("presets" if role == "release" else role, {})
        yield dict(id=label, archive=EVIDENCE + "/" + archive, archive_sha256=pins[archive],
                   member=name, member_sha256=hashes[name], tested_producer=data["tested_producer"],
                   run=data["run"]["id"], attempt=data["run"]["run_attempt"],
                   cmake=host.get("cmake", "").split("\n")[0] or None,
                   siblings={f: digest(v) for f, v in files.items() if f != "required-tests.xml"}), saved[name]


def inspect(binary, work, meta, raw):
    path = work / meta["id"] / "required-tests.xml"
    if not path.exists():
        path.parent.mkdir()
        path.write_bytes(raw)
    assert_equal(digest(path.read_bytes()), meta["member_sha256"])
    raw.decode("utf8")
    decl, namespaces = [], []
    parser = expat.ParserCreate(namespace_separator=" ")
    parser.XmlDeclHandler = lambda v, e, s: decl.append([v, e, s])
    parser.StartNamespaceDeclHandler = lambda p, u: namespaces.append([p, u])
    parser.Parse(raw, True)
    tree = ET.parse(path)
    facts, error = candidate(binary, path)
    assert_equal(error, None)
    assert_equal(facts, elementtree_facts(tree))
    failed = [t.get("name") for t in tree.findall(".//testcase")
              if t.get("status") != "run" or any(t.find(k) is not None for k in ("failure", "error", "skipped"))]
    suite = "release" if meta["id"].endswith("release") else "native"
    gate = subprocess.run([binary, "--policy", "--suite", suite, "--root", ROOT, "--", path],
                          capture_output=True, timeout=15)
    incumbent = subprocess.run([sys.executable, "-B", ROOT / "tools/native_oracles.py", "--suite", suite, path],
                               capture_output=True, timeout=15)
    assert_equal([gate.returncode, gate.stdout.hex(), gate.stderr.hex()],
                 [incumbent.returncode, incumbent.stdout.hex(), incumbent.stderr.hex()])
    return dict(**meta, bytes=len(raw), declaration=decl, bom=raw.startswith(b"\xef\xbb\xbf"),
                namespaces=namespaces, cases=len(facts["cases"]), unsuccessful=failed,
                facts="exact", suite=suite, gate=gate.returncode, stderr=gate.stderr.decode())


def prepare(binary, work):
    results = []
    for meta, raw in measure.reports(work):
        if not meta["id"].startswith("a1_cpu2_"):
            results.append(inspect(binary, work, meta, raw))
    for prefix in ("hosted", "hosted-second", "hosted-third"):
        for meta, raw in cpu2(prefix, work):
            results.append(inspect(binary, work, meta, raw))
    assert_equal(len(results), 14)
    return results
