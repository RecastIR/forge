"""Package the spent local allocation without publishing build paths or any executables."""
import gzip
import json
from pathlib import Path
import re
import sys

from history import HERE, read, require, sha

work, app, tools, dest = (Path(s).resolve() for s in sys.argv[1:])
require((work / "active").read_bytes() == (work / "start.json").read_bytes(), "reservation")
require((work / "halted").read_bytes() == (work / "watchdog").read_bytes() == b"dev 8\n", "stop")
dest.mkdir()
originals, auxiliary = {}, {}


def save(path, name, compress=False):
    data = path.read_bytes()
    originals[name] = sha(data)
    for prefix, placeholder in ((work, "$WORK"), (app, "$APP"), (tools, "$TOOLS"), (HERE.parents[3], "$RESEARCH")):
        data = data.replace(str(prefix).encode(), placeholder.encode())
    data = re.sub(rb"/(?:private/)?var/folders/[^/]+/[^/]+/T/", b"$TMP/", data)
    data = re.sub(rb'hostname="[^"]+"', b'hostname="redacted"', data)
    if name.endswith((".pre", ".post", ".samples", ".prepare")):
        data = re.sub(rb"[ \t]+(?=\n)", b"", data)
    require(b"/Users/" not in data and b"/private/" not in data, "private path in " + name)
    if name.endswith((".stdout", ".stderr")):
        auxiliary[name] = data.decode()
        return
    if compress:
        data = gzip.compress(data, mtime=0)
        name += ".gz"
    (dest / name).write_bytes(data)


def write(name, data):
    (dest / name).write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


bindings, executables = {}, {}
for slot in read(HERE / "plan.json")["focus"]:
    folder = work / slot
    save(folder / "trace.jsonl", slot + ".jsonl")
    trace = list(map(json.loads, (folder / "trace.jsonl").read_bytes().splitlines()))
    group = slot.split("-")[0]
    keys = ("interpreter", "products", "inputs", "python_sha256", "subprocess_sha256", "registration_sha256",
            "readobj_sha256")
    bound = {key: trace[0][key] for key in keys}
    require(bindings.setdefault(group, bound) == bound, "different producer")
    executables[slot] = []
    for row in trace[2:-1:2]:
        if "executable_sha256" in row:
            executables[slot].append(row["executable_sha256"])
        for stream in ("stdout", "stderr"):
            p = folder / f"{row['index']}.{stream}"
            require(sha(p.read_bytes()) == row[stream + "_hash"], p)
            if not row["native"]:
                save(p, f"{slot}-{p.name}")
    for ext in (".log", ".pre", ".post"):
        name = ("" if slot == "dev-minimal" else "next-") + slot + ext
        save(work / name, name)
(dest / "preparation.json.gz").write_bytes(gzip.compress(json.dumps(auxiliary, sort_keys=True).encode(), mtime=0))
write("bindings.json", bindings)
write("executables.json", executables)
for name in ("dev-probe.log", "dev-probe.pre", "stopped", "start.json", "end.json"):
    save(work / name, name)
for name in ("halted", "watchdog"):
    if (work / name).exists():
        save(work / name, name)
for preset in ("dev", "sanitize"):
    if not (work / (preset + ".ctest.time")).exists():
        continue
    for ext in ("prepare", "pre", "post", "samples", "ctest.time", "ctest.log", "inventory.json", "xml",
                "products.json", "configure.log"):
        name = preset + "." + ext
        if ext == "configure.log":
            originals[name] = sha((work / name).read_bytes())
        else:
            save(work / name, name, ext in ("inventory.json", "ctest.log", "xml"))
    root = work / "cohorts" / preset
    save(root / "Testing/Temporary/LastTest.log", preset + ".LastTest.log", True)
    for name, digest in read(work / (preset + ".products.json")).items():
        require(sha((root / name).read_bytes()) == digest, name)
    fixtures = root / "fixtures/Debug"
    generated = {p.name: sha(p.read_bytes()) for p in fixtures.glob("*.exe")}
    previous = app / "build/tmp/rec2b1a/focus" / preset / "fixtures/Debug"
    require(generated == {p.name: sha(p.read_bytes()) for p in previous.glob("*.exe")}, "fixture set")
    write(preset + ".fixtures.json", generated)
write("local-hashes.json", originals)
