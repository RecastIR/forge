"""Disposable instrumentation for the reviewed and candidate Python launchers."""
import json
import os
import runpy
import sys
import time

# This script replaces only the Python entry in a temporary copy of the shell command.
# All paths, including the physical verifier and its receipt bindings, stay original.
sys.argv.pop(0)
scope = runpy.run_path(sys.argv[0])["main"].__globals__
now = time.monotonic_ns
times = {"startup": now() - int(os.environ["PROFILE_START"])}
stack = []


def instrument(owner, name, classify):
    original = owner[name]

    def timed(*args, **kwargs):
        field = classify(*args, **kwargs) if callable(classify) else classify
        stack.append([now(), 0])
        try:
            return original(*args, **kwargs)
        finally:
            start, children = stack.pop()
            elapsed = now() - start
            times[field] = times.get(field, 0) + elapsed - children
            if stack:
                stack[-1][1] += elapsed

    owner[name] = timed


def process(argv, *args, **kwargs):
    return {"git": "git", "go": "go_" + argv[1]}.get(os.path.basename(argv[0]), "host_probe")


def hashing(path):
    return {"go": "driver_hash", "ctest-junit": "binary_hash"}.get(path.name, "source_hash")


for name, field in {
    "checkout": "ownership", "protect_root": "ownership", "resolve_build_root": "ownership",
    "native_target": "host", "release": "pin", "read_receipt": "receipt",
    "inputs": "manifest", "sha256": hashing, "file_manifest": "manifest",
    "verify_driver": "driver", "verify_go": "driver", "quick_inputs": "manifest",
}.items():
    if name in scope:
        instrument(scope, name, field)
instrument(vars(scope["subprocess"]), "run", process)
instrument(vars(scope["fcntl"]), "flock", "lock")
launch = os.execv


def run(path, args):
    times["pre_exec"] = now() - int(os.environ["PROFILE_START"])
    print(json.dumps(times), file=sys.stderr, flush=True)
    launch(path, args)


os.execv = run
sys.exit(scope["main"]())
