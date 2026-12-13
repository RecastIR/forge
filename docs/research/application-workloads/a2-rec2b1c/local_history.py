"""Additional read-only checks when the original private builds and A2.CRT archives are available."""
import gzip
import json
from pathlib import Path
import subprocess
import sys
from xml.etree import ElementTree
import zipfile

from history import HERE, ROOT, read, require, sha


def results(raw):
    cases = ElementTree.fromstring(raw).findall(".//testcase")
    require(len({c.get("name") for c in cases}) == len(cases), "duplicates")
    return dict(sha256=sha(raw), tests={c.get("name"): [c.get("status"), float(c.get("time"))] for c in cases})


def original(root, reviewed):
    d = root / "docs/research/application-workloads/a2-rec2b1"
    watch = d / "watchdog-investigation"
    require(subprocess.check_output([sys.executable, "-B", watch / "original.py"]) ==
            (watch / "original.json").read_bytes(), "1b private inputs")
    suites = [root / "build" / p / "required-tests.xml" for p in ("dev", "sanitize", "release")]
    require(json.loads(subprocess.check_output([sys.executable, "-B", d / "receipts.py", *suites]))
            == read(d / "dispatch.json"), "saved dispatch")
    data = {"original": {p.parent.name: results(p.read_bytes()) for p in suites}}
    temp = Path("build/tmp/rec2b1a")
    profiles = read(d / "follow-up/attribution.json")
    data["focused"] = {}
    for key, meta in profiles.items():
        build = (reviewed if key == "reviewed" else root) / temp / "focus" / ("dev" if key == "console" else "sanitize")
        for path, digest in meta["tools"].items():
            require(sha((build / path).read_bytes()) == digest, key + "/" + path)
        raw = (root / temp / (key + ".xml")).read_bytes()
        require(sha(raw) == meta["junit"], key)
        data["focused"][key] = results(raw)
        log = (d / "follow-up" / (key + ".jsonl.gz")).read_bytes()
        require(gzip.decompress(log) == gzip.decompress((root / temp / (key + ".jsonl.gz")).read_bytes()), key)
    evidence = root / "build/tmp/rec2b1/history/a2-crt1/evidence/archives"
    hosted = ROOT / "docs/research/application-workloads/a2-crt1/hosted"
    data["crt1c"] = {}
    for key in ("native-timings-dev-a1", "native-timings-sanitize-a1", "diagnostics-presets-a1"):
        record = read(hosted / "artifact-producers.json")[key]
        path = evidence / (str(record["id"]) + ".zip")
        require(sha(path.read_bytes()) == record["sha256"], key)
        with zipfile.ZipFile(path) as z:
            junit, = [name for name in z.namelist() if name.endswith("required-tests.xml")]
            data["crt1c"][key] = dict(artifact=record, **results(z.read(junit)))
    return data


if __name__ == "__main__":
    print(json.dumps(original(*[Path(v).resolve() for v in sys.argv[1:]]), indent=2))
