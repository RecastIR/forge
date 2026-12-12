"""One-use R6 handoff. Install only in an authenticated disposable build source."""
import array
import hashlib
import json
import os
from pathlib import Path
import socket
import sys

ORIGINAL = "b48596e949ac5f8efe6238868a4303cb91d338ef7f9b541d555fedac5b1b656e"
PATCH = (
    ('NATIVE_GATE = ENV.pop("FORGE_NATIVE_GATE", None)',
     '''NATIVE_GATE = ENV.pop("FORGE_NATIVE_GATE", None)
from handoff import channel, transfer
live = channel(ENV)'''),
    ('def workflow(action, name, configs, directory, identity):',
     'def workflow(action, name, configs, directory, identity, descriptor):'),
    ('        if action == "test" and NATIVE_GATE:',
     '''        if live:
            after, cache_values = read_identity(directory)
            validate_identity(directory, after, cache_values, name, identity["GENERATOR"], configs)
            if after != identity or cache_values.get("FORGE_CONFIGURED_PRESET") != name:
                raise ValueError("Changed or incomplete live build")
            if action != "test" or NATIVE_GATE != name or cache_values.get("BUILD_TESTING") != "ON":
                raise ValueError("Wrong live scope")
            return transfer(live, descriptor, directory, name, config, [*test, "-C", config, *args])
        if action == "test" and NATIVE_GATE:'''),
    ('        fcntl.flock(descriptor, fcntl.LOCK_EX)',
     '''        fcntl.flock(descriptor, fcntl.LOCK_EX | (fcntl.LOCK_NB if live else 0))
        marker = directory / ".ctest-unsettled"
        if os.path.lexists(marker) or os.path.lexists(directory / "guest-process.active"):
            raise ValueError("Unsettled operation. Preserve the build and select a fresh root.")'''),
    ('            workflow(action, name, configs, directory, identity)',
     '''            if live:
                with marker.open("x") as claim:
                    claim.write(live[1])
            workflow(action, name, configs, directory, identity, descriptor)'''),
)


def install(repo):
    path = repo / "cmake/workflow.py"
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != ORIGINAL:
        raise ValueError("unreviewed build owner")
    text = raw.decode()
    for before, after in PATCH:
        if text.count(before) != 1:
            raise ValueError("ambiguous workflow patch")
        text = text.replace(before, after)
    with (path.parent / "handoff.py").open("xb") as output:
        output.write(Path(__file__).read_bytes())
    path.write_text(text)


def channel(env):
    token = env.pop("FORGE_LIVE_HANDOFF", None)
    if not token:
        return None
    link = socket.socket(fileno=3)
    link.set_inheritable(False)
    return link, token


def transfer(live, descriptor, directory, name, config, argv):
    link, token = live
    data = json.dumps(dict(PID=os.getpid(), Token=token, Directory=str(directory),
                           Preset=name, Config=config, Argv=list(map(str, argv)),
                           Environment=dict(os.environ))).encode()
    with link:
        link.sendmsg([b"D"], [(socket.SOL_SOCKET, socket.SCM_RIGHTS, array.array("i", [descriptor]))])
        link.sendall(len(data).to_bytes(4, "big") + data)
        with link.makefile("rb") as stream:
            status = stream.readline(16)
        if not status.endswith(b"\n"):
            raise ValueError("Incomplete CTest handoff. Preserve this build.")
        sys.exit(int(status))
