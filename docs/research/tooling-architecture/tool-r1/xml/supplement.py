"""Check all ordered direct texts against ElementTree, including empty streams."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from xml.etree import ElementTree

from experiment import C, HERE, VARIANTS, current, inputs, stage
from inputs import frozen


def streams(case, name):
    return [current.digest((node.text or "").encode()) for node in case.findall(name)] or None


def verify(root, saved=None):
    if saved:
        reports = [(row, saved / (row["preset"] + "-" + row["case"]) / current.REPORT)
                   for row in frozen["observations"]]
    else:
        reports, _ = inputs(root)
    current.same(len(reports), 54)
    expected = root / "streams.json"
    ledger = []
    for row, path in reports:
        data = path.read_bytes()
        current.same(current.digest(data), row["xml_sha256"])
        cases = [dict(Out=streams(c, "system-out"), Err=streams(c, "system-err"))
                 for c in ElementTree.fromstring(data).findall(".//testcase")]
        ledger.append(dict(Path=str(path), Digest=row["xml_sha256"], Cases=cases))
    expected.write_text(json.dumps(ledger))
    for variant in VARIANTS:
        path = root / variant
        stage(C, path, variant)
        shutil.copy(HERE / "testdata" / "streams_test.go", path)
        for operation in (["vet"], ["test", "-run=^TestOrderedStreams$", "-count=1"]):
            subprocess.run(["go", *operation, "-buildvcs=false", "-mod=readonly", "."],
                           cwd=path, check=True, env=dict(os.environ, EXPECT_STREAMS=str(expected)))
        print(variant, "vet and 54 ordered-stream comparisons passed", flush=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        verify(Path(tmp), Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else None)
