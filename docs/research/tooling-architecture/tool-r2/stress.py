"""Bounded stress matrix and authenticated input maxima on Linux amd64."""

import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from xml.etree import ElementTree as ET
from lab import module, reports, GO, HERE, R1, save, current


def shape(path):
    tree = ET.parse(path)
    cases = tree.findall(".//testcase")
    nodes = list(tree.iter())
    streams = [[s for s in c if s.tag in ("system-out", "system-err")] for c in cases]

    def depth(n):
        return 1 + max((depth(child) for child in n), default=0)

    return dict(
        document=path.stat().st_size,
        depth=depth(tree.getroot()),
        cases=len(cases),
        attributes=max(len(n.attrib) for n in nodes),
        value=max(len(v.encode()) for n in nodes for v in n.attrib.values()),
        streams=max(map(len, streams)),
        text=max(len((s.text or "").encode()) for a in streams for s in a),
    )


def trials():
    n = (16 << 20) + 1
    yield "attribute", b"<r><testcase x='" + b"a" * n + b"'/></r>", dict(cases=1, values=n)
    yield "attributes", b"<r><testcase" + b"".join(b" a%d=''" % i for i in range(4096)) + b"/></r>", dict(
        attrs=4096
    )
    yield "depth", b"<a>" * 32768 + b"<testcase/>" + b"</a>" * 32768, dict(cases=1)
    yield "occurrences", b"<r>" + b"<testcase/>" * 100000 + b"</r>", dict(cases=100000)
    yield "empty", b"<r><testcase>" + b"<system-out/>" * 100000 + b"</testcase></r>", dict(
        streams=100000, text=0
    )
    for label, head, end in (("large", b"", b""), ("cdata", b"<![CDATA[", b"]]>")):
        raw = b"<r><testcase><system-out>" + head + b"a" * n + end + b"</system-out></testcase></r>"
        yield label, raw, dict(cases=1, text=n)
        yield label + "_late", raw + b"<", dict(code="malformed_xml", offset=len(raw))
    yield "broken_text", b"<r><testcase><system-out>" + b"a" * n + b"&bad;", dict(
        code="malformed_xml", offset=25
    )


def run(work):
    _, paths = reports(work)
    root = module(work / "module").parent
    shutil.copy(HERE / "testdata/stress.go", root)
    for name, src in (("rss", R1 / "xml/rss.go"), ("stress", "stress.go")):
        subprocess.run(["go", "build", *GO, "-o", name, src], cwd=root, check=True)
    results = {}
    for name, data, expected in trials():
        path = work / "stress.xml"
        path.write_bytes(data)
        row = json.loads(subprocess.check_output([root / "stress", path], timeout=15))
        for k, v in expected.items():
            current.same(row[k], v)
        row["small_parent_rss_KiB"] = int(
            subprocess.check_output([root / "rss", "0", root / "stress", path], timeout=15)
        )
        results[name] = row
    save("resources", dict(authenticated={k: shape(p) for k, p in paths.items()}, stress=results))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as d:
        run(Path(d))
