"""Canonical transport and pinned data access. No admission decisions."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess

HERE = Path(__file__).resolve().parent
BASE = Path("docs/research/tooling-architecture")
Q4 = BASE / "tool-r7-q4a"
Q5 = BASE / "tool-r7-q5a"
SELF = BASE / "tool-r7-q5b"
FREEZE = "03046439a0b041c718ba04105a21599c006f083f"
MIB = 1 << 20
SECOND = 10**9


def need(condition, why):
    if not condition:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def unique(pairs):
    result = dict(pairs)
    need(len(result) == len(pairs), "repeated field")
    return result


def parse(raw, canonical=False):
    value = json.loads(raw, object_pairs_hook=unique)
    if canonical:
        need(encode(value) + b"\n" == raw, "noncanonical line")
    return value


def file(path, maximum=4*MIB):
    s = path.lstat()
    need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_size <= maximum, path.name)
    with path.open("rb") as stream:
        need(os.path.samestat(s, os.fstat(stream.fileno())), "file identity")
        raw = stream.read(maximum+1)
    need(len(raw) == s.st_size and os.path.samestat(s, path.lstat()), "changed during read")
    return raw


def load(path):
    return parse(file(path))


def write(path, value):
    with path.open("xb") as stream:
        stream.write(encode(value)+b"\n")


def lines(stream, *, count=40001, limit=128*MIB, width=3*MIB):
    for _ in range(count):
        raw = stream.readline(width+1)
        if not raw:
            return
        limit -= len(raw)
        need(raw.endswith(b"\n") and len(raw) <= width and limit >= 0, "line or byte bound")
        yield raw
    need(not stream.read(1), "too many records")


def compressed(path, digest):
    h = hashlib.sha256()
    with gzip.open(path, "rb") as stream:
        for raw in lines(stream):
            h.update(raw)
            yield parse(raw)
    need(h.hexdigest() == digest, "decompressed commitment " + path.name)


def trusted_root(path):
    need(path.is_absolute() and path.resolve(strict=True) == path, "root path")
    info = path.lstat()
    need(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid() and not info.st_mode & 0o022,
         "untrusted directory")
    return path


def git(*args, cwd=None):
    need(os.environ.get("GIT_ALLOW_PROTOCOL") == "", "local Git only")
    return subprocess.check_output(["git", "--no-replace-objects", "--no-lazy-fetch",
                                    "--no-optional-locks", *args], cwd=cwd)


def blob(role, name):
    spec = SOURCES["roles"][role]
    commitment = spec["files"][name]
    object_name = spec["commit"] + ":" + name
    need(int(git("cat-file", "-s", object_name)) < 12*MIB, "object bound")
    raw = git("show", object_name)
    need(sha(raw) == commitment, "source drift " + name)
    return raw


SOURCES = load(HERE/"sources.json")
LIMITS = load(HERE/"limits.json")
CASES = load(HERE/"cases.json")
WAVES = load(HERE/"waves.json")

AMENDMENT = "8dd8858c40e13d6fe9aedba5f70aad861b0d7ee3"
AMEND = load(HERE/"amendment.json")

OWNERSHIP_FREEZE = "ada75459b9bb0b07406d4dec1719f4125872cc4c"
OWNERSHIP = load(HERE/"ownership.json")

CLAIMS_FREEZE = "196b9016b39436b07191eb08e452e1999edae547"
CLAIMS = load(HERE/"claims.json")
