"""Independent admission resource controls. Generate files outside the measured worker."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[3] / "tools"
MIB = 1 << 20
sys.path.insert(0, str(HERE.parent / "junit-integration"))
import current


def shapes(work):
    frozen = json.loads((current.HERE / "current.json").read_bytes())
    checksum, inputs = current.archive(work)
    current.same(checksum, frozen["archive_sha256"])
    result = {}
    for preset, (xml, inventory) in inputs.items():
        row, = (r for r in frozen["observations"] if r["case"] == "original" and r["preset"] == preset)
        current.same(current.digest(xml), row["xml_sha256"])
        current.same(current.digest(inventory), row["inventory_sha256"])
        cases = ET.fromstring(xml).findall(".//testcase")
        attributes = sum(len(k.encode()) + len(v.encode()) for c in cases for k, v in c.attrib.items())
        streams = [(s.text or "").encode() for c in cases for s in c if s.tag in ("system-out", "system-err")]
        records = [line.removeprefix(b"process record ") for s in streams for line in s.splitlines()
                   if line.startswith(b"process record ")]
        result[preset] = dict(document_bytes=len(xml), cases=len(cases), expanded_attr_bytes=attributes,
                              text_bytes=sum(map(len, streams)), inventory_bytes=len(inventory),
                              max_process_record_bytes=max(map(len, records)))
    return result


def repeat(file, size):
    block = b"x" * MIB
    for _ in range(size // MIB):
        file.write(block)
    file.write(block[:size % MIB])


def document(file, size):
    file.write(b"<r>")
    repeat(file, size - 7)
    file.write(b"</r>")


def raw(file, data):
    file.write(data)


def retained(file, size):
    file.write(b"<r><testcase>")
    # All 25 streams are individually below the ceiling, including at +1.
    for i in range(25):
        count = size // 25 + int(i < size % 25)
        file.write(b"<system-out>")
        repeat(file, count)
        file.write(b"</system-out>")
    file.write(b"</testcase></r>")


def fragments(file, size):
    # Each CDATA section fits in a single decoder token. Repeated small
    # writes grow the retained builders without sharing split-run scratch.
    file.write(b"<r><testcase>")
    for _ in range(24):
        file.write(b"<system-err>")
        block = b"<![CDATA[" + b"x" * 16384 + b"]]>"
        for _ in range(size // (24 * 16384)):
            file.write(block)
        file.write(b"</system-err>")
    file.write(b"</testcase></r>")


def dense(file, delta):
    # Hit simultaneous file, depth, testcase, attribute-count, stream-count
    # and combined byte limits. Change only retained text for the rejection.
    file.write(b"<r>" * 254)
    tag = b"<testcase" + b"".join(b" a%04d=''" % i for i in range(1024)) + b">"
    text = 192 * MIB - 4096 * 1024 * 5 + delta
    file.write(tag)
    for i in range(24):
        file.write(b"<system-out>")
        repeat(file, text // 24 + int(i < text % 24))
        file.write(b"</system-out>")
    file.write(b"<system-err/>" * 40 + b"</testcase>")
    case = tag + b"<system-out/>" * 64 + b"</testcase>"
    for _ in range(4095):
        file.write(case)
    tail = b"</r>" * 254
    repeat(file, 256 * MIB - file.tell() - len(tail))
    file.write(tail)
    if file.tell() != 256 * MIB:
        raise ValueError(file.tell())


def suite():
    for delta in (-1, 0, 1):
        code = "resource_limit" if delta > 0 else "parsed"
        yield "document", delta, "acquisition_limit" if delta > 0 else "parsed", 0, document, 256 * MIB + delta
        yield "retained", delta, code, 1, retained, 192 * MIB + delta
        n = 256 + delta
        yield "depth", delta, code, 0, raw, b"<a>" * n + b"</a>" * n
        attrs = b"".join(b" a%d=''" % i for i in range(1023 + delta))
        yield "attributes", delta, code, 0, raw, b"<r xmlns:p='urn:x'" + attrs + b"/>"
        value = b"x" * (MIB + delta - 1) + b"&amp;"
        yield "value", delta, code, 1, raw, b"<r><testcase a='" + value + b"'/></r>"
        comment = b"<!--" + b"x" * (16 * MIB + delta - 7) + b"-->"
        yield "markup", delta, code, 0, raw, b"<r>" + comment + b"</r>"
        stream = b"&amp;<![CDATA[xy]]>" + b"x" * (8 * MIB + delta - 3)
        yield "stream", delta, code, 1, raw, b"<r><testcase><system-out>" + stream + b"</system-out></testcase></r>"
        n = 4096 + delta
        yield "cases", delta, code, n, raw, b"<r>" + b"<testcase/>" * n + b"</r>"
        streams = b"<system-err/>" + b"<system-out/>" * (63 + delta)
        yield "streams", delta, code, 1, raw, b"<r><testcase>" + streams + b"</testcase></r>"
    yield "dense", 0, "parsed", 4096, dense, 0
    yield "dense", 1, "resource_limit", 0, dense, 1
    yield "fragments", 0, "parsed", 1, fragments, 192 * MIB
    yield "late", 0, "malformed_xml", 0, raw, b"<r><testcase/></r><"


def run(work):
    probe = work / "probe"
    overlay = work / "overlay.json"
    path = TOOLS / "internal/ctestreport/resourceprobe/main.go"
    overlay.write_text(json.dumps({"Replace": {str(path): str(HERE / "resource_probe.go")}}))
    env = dict(os.environ, CGO_ENABLED="0", GOENV="off", GOFLAGS="", GOEXPERIMENT="", GOWORK="off",
               GOTOOLCHAIN="local", GOPROXY="off", GOSUMDB="off", GOMAXPROCS="2", GOMODCACHE=str(work / "modules"))
    version = subprocess.check_output(["go", "version"], cwd=TOOLS, env=env, text=True).strip()
    if not version.startswith("go version go1.27.4 ") or version.split()[-1].split("/")[0] not in ("linux", "darwin"):
        raise ValueError(version)
    subprocess.run(["go", "build", "-mod=vendor", "-trimpath", "-buildvcs=false", "-overlay", overlay,
                    "-o", probe, "./internal/ctestreport/resourceprobe"], cwd=TOOLS, env=env, check=True)
    inputs = work / "input.xml"
    samples = []
    for resource, delta, expected, cases, writer, argument in suite():
        with inputs.open("wb") as file:
            writer(file, argument)
        row = json.loads(subprocess.check_output([probe, inputs], env=env, timeout=90))
        streams, text = {
            "stream": (1, 8 * MIB + delta),
            "streams": (64 + delta, 0),
            "retained": (25, 192 * MIB + delta),
            "dense": (4096 * 64, 172 * MIB),
            "fragments": (24, 192 * MIB),
        }.get(resource, (0, 0))
        want = (cases, streams, text) if expected == "parsed" else (0, 0, 0)
        if row["code"] != expected or tuple(row.get(key, 0) for key in ("cases", "streams", "text_bytes")) != want:
            raise ValueError((resource, delta, expected, row))
        samples.append(dict(resource=resource, delta=delta, document_bytes=inputs.stat().st_size, **row))
    return dict(go=version, gomaxprocs=2, probe_sha256=hashlib.sha256(probe.read_bytes()).hexdigest(),
                samples=samples, authenticated=shapes(work))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        print(json.dumps(run(Path(tmp).resolve()), indent=1))
