"""Private Make endpoint for a sealed CTest operation. Never chooses a test."""
import array
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import stat
import sys

from build_guard import reject_unowned


MARK = ".forge-ctest-managed"
CLAIM = ".ctest-unsettled"
GUEST = "guest-process.active"


def vacant(path):
    try:
        path.lstat()
    except FileNotFoundError:
        return
    raise ValueError(f"Unsettled operation at {path}. Preserve this build and select a fresh root.")


def identity(path):
    info = path.lstat()
    if (not stat.S_ISDIR(info.st_mode) or path.resolve(strict=True) != path
            or info.st_uid != os.geteuid() or info.st_mode & 0o022):
        raise ValueError(f"Expected an owned physical directory at {path}")
    return [str(path), info.st_dev, info.st_ino]


def binding(directory, source, revision, key):
    if not re.fullmatch("[a-f0-9]{40}", revision) or not re.fullmatch("[a-f0-9]{64}", key):
        raise ValueError("Missing managed revision or private root key")
    return dict(directory=identity(directory), source=identity(source), revision=revision,
                owner=hashlib.sha256(key.encode()).hexdigest())


def reserve(path, record):
    with (path / MARK).open("x") as stream:
        json.dump(record, stream, sort_keys=True)


def check(path, expected):
    marker = path / MARK
    info = marker.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > 16384
            or info.st_uid != os.geteuid() or info.st_mode & 0o022
            or json.loads(marker.read_bytes()) != expected):
        raise ValueError(f"Foreign managed configuration {path}")


def initialize(source, root, directory, revision):
    # Create only new configurations, never adopt an ordinary build or resume
    # a failed install. The caller keeps the key outside both source trees.
    key = sys.stdin.buffer.readline(66).decode("ascii").removesuffix("\n")
    # Reject incomplete provisioning requests before reserving a pathname.
    binding(source, source, revision, key)
    if root != source / "build" and (root == source or source in root.parents or root in source.parents):
        raise ValueError("Managed root overlaps source")
    reject_unowned(root.parent)
    if not root.exists():
        root.mkdir(mode=0o700)
        reserve(root, binding(root, source, revision, key))
    check(root, binding(root, source, revision, key))
    for name in (CLAIM, GUEST):
        vacant(root / name)
    directory.mkdir(mode=0o700)
    reserve(directory, binding(directory, source, revision, key))


class Handoff:
    def __init__(self, token):
        self.token = token
        self.channel = socket.socket(fileno=3)
        self.channel.set_inheritable(False)
        # Only the worker knows the private key. Consume it before spawning
        # any process. It never enters argv, the build environment or receipts.
        with self.channel.makefile("rb", buffering=0) as stream:
            line = stream.readline(107)
        if len(line) != 106 or line[40:41] != b" " or not line.endswith(b"\n"):
            raise ValueError("Missing managed request")
        self.revision, self.key = line[:-1].decode("ascii").split(" ")

    def authorize(self, source, directory, descriptor):
        root = directory.parent
        reject_unowned(root.parent)
        for path in (root, directory):
            check(path, binding(path, source, self.revision, self.key))
            for name in (CLAIM, GUEST):
                vacant(path / name)
        if not os.path.samestat(directory.stat(), os.fstat(descriptor)):
            raise ValueError("Changed configuration directory")
        with (directory / CLAIM).open("x") as claim:
            claim.write(self.token)
        self.claim = (directory / CLAIM).lstat()

    def transfer(self, source, descriptor, directory, preset, config, argv, timings, interpreter):
        check(directory.parent, binding(directory.parent, source, self.revision, self.key))
        check(directory, binding(directory, source, self.revision, self.key))
        vacant(directory / GUEST)
        if (not os.path.samestat(directory.stat(), os.fstat(descriptor))
                or not os.path.samestat((directory / CLAIM).lstat(), self.claim)
                or len(timings) != 2):
            raise ValueError("Missing successful configure or build, or changed ownership")
        data = json.dumps(dict(PID=os.getpid(), Token=self.token, Directory=str(directory),
                               Preset=preset, Config=config, Argv=list(map(str, argv)),
                               Environment=dict(os.environ), BuildNS=timings, Interpreter=interpreter)).encode()
        if len(data) > 1 << 20:
            raise ValueError("Oversized managed request")
        with self.channel as link:
            link.sendmsg([b"D"], [(socket.SOL_SOCKET, socket.SCM_RIGHTS, array.array("i", [descriptor]))])
            link.sendall(len(data).to_bytes(4, "big") + data)
            with link.makefile("rb") as stream:
                status = stream.readline(16)
            if not re.fullmatch(rb"-?[0-9]+\n", status):
                raise ValueError("Incomplete CTest handoff. Preserve this build.")
            sys.exit(int(status))
