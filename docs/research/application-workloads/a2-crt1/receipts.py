"""Check retained observations against Stage 1 and reconcile Dev and Sanitize receipts."""
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys
from xml.etree import ElementTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3] / "tests/integration"))
import stricmp_comparison as native

check = native.verify.check


def receipt(path):
    tests = ElementTree.parse(path).findall(".//testcase")
    case, = [test for test in tests if test.get("name") == "guest_service_abi"]
    check(case.get("status") == "run" and case.find("failure") is None and
          case.find("skipped") is None and case.find("error") is None, "service ABI test")
    stream = case.findtext("system-out")
    check("removed since it exceeds" not in stream, "truncated service ABI output")
    line, = [line for line in stream.splitlines() if "forge.stricmp.native.v1" in line]
    return json.loads(line[line.index("{"):])


def verify(reports):
    groups, corpus = native.reference()
    raw = gzip.decompress((HERE / "native/observations.bin.gz").read_bytes())
    counts = native.compare(groups, raw)
    expected = dict(schema="forge.stricmp.native.v1", run=native.verify.RUN, attempt=1,
                    artifact=16679198058, archive=native.verify.ARCHIVE, producer=native.verify.PROBE,
                    corpus=sha256(corpus.header().encode()).hexdigest(), driver=native.digest(native.DRIVER),
                    comparison=native.digest(native.__file__), verifier=native.digest(native.STAGE / "verify.py"),
                    observations=sha256(raw).hexdigest(), groups=counts, exact_returns=4120, checked_faults=4)
    check(set(reports) == {"dev", "sanitize"}, "missing preset")
    for preset, report in reports.items():
        for field in ("binary", "runtime"):
            value = report[field]
            check(len(value) == 64 and bytes.fromhex(value).hex() == value, field)
            check(value != reports["sanitize" if preset == "dev" else "dev"][field], "duplicate " + field)
        check(report == dict(expected, binary=report["binary"], runtime=report["runtime"]), preset)
    return reports


if __name__ == "__main__":
    if len(sys.argv) == 1:
        reports = json.loads((HERE / "native/receipts.json").read_bytes())
    else:
        dev, sanitize = sys.argv[1:]
        reports = dict(dev=receipt(dev), sanitize=receipt(sanitize))
    print(json.dumps(verify(reports), indent=2, sort_keys=True))
