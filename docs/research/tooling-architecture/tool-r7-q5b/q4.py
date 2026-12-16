"""Reopen unchanged Q4a traces using the candidate reader and challenge suite."""
import gzip
import hashlib
from pathlib import Path
import shutil
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from guard import Q4, PY, Run, require


def copy(output):
    directory = output / "bundle"
    directory.mkdir()
    for line in (Q4/"SHA256SUMS").read_text().splitlines():
        digest, relative = line.split(maxsplit=1)
        path = Q4 / relative
        require(path.is_file() and not path.is_symlink() and path.stat().st_size < 8*1024**2, relative)
        with path.open("rb") as stream:
            require(hashlib.file_digest(stream, "sha256").hexdigest() == digest, relative)
    for name in ("inputs.gz", "expected.gz", "manifest.json", "traces.gz", "writer.gz"):
        source = Q4 if name in ("inputs.gz", "expected.gz") else Q4/"evidence"
        shutil.copyfile(source/name, directory/name)


def compare(output):
    raw = output/"verdicts.jsonl"
    require(raw.stat().st_size < 8*1024**2, "output bound")
    text = raw.read_bytes()
    with gzip.open(Q4/"evidence/verdicts.jsonl.gz") as reference:
        require(reference.read(len(text)+1) == text and text.count(b"\n") == 2737, "Q4a verdicts")
    results = (output/"controls/adverse.json").read_bytes()
    require(results == (Q4/"evidence/adverse.json").read_bytes(), "Q4a challenges")
    print(hashlib.sha256(text).hexdigest(), hashlib.sha256(results).hexdigest())


def check(run):
    root = run.root
    run.run("copy", [*PY, __file__, "copy", root])
    run.run("reader", [*PY, Q4/"reader.py", "verify", root/"bundle", root/"verdicts.jsonl"])
    run.run("adverse", [*PY, Q4/"adverse.py", root/"bundle", root/"controls"])
    log = run.run("compare", [*PY, __file__, "compare", root])
    print(log.read_text().strip())


if __name__ == "__main__":
    if len(sys.argv) == 1:
        with Run("q4a") as run:
            check(run)
    elif sys.argv[1] == "copy":
        copy(Path(sys.argv[2]))
    elif sys.argv[1] == "compare":
        compare(Path(sys.argv[2]))
    else:
        raise SystemExit(1)
