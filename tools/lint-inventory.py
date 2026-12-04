#!/usr/bin/env python3
"""Record the native compilation variants, includes and preprocessed Forge code for lint qualification."""

import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess
import sys

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT / "cmake"))
from lint_scope import unique_keys
from style import git, native, sources


LINE = re.compile(rb'^# \d+ "([^"]+)"(?: (.*))?$')


def preprocess(entry, first_party):
    cwd = Path(entry["directory"])
    args = entry.get("arguments") or shlex.split(entry["command"])
    output = args.index("-o")
    compiler = [*args[:output], *args[output + 2:]]
    compiler.remove("-c")
    result = subprocess.run([*compiler, "-E"], cwd=cwd, capture_output=True)
    files = {}
    includes = set()
    current = None
    for line in result.stdout.splitlines():
        if match := LINE.fullmatch(line):
            name = match[1].decode(errors="surrogateescape")
            path = cwd / name
            current = first_party.get(path.resolve()) if not name.startswith("<") else None
            if current is not None:
                files.setdefault(current, hashlib.sha256())
            elif " 1 " in f" {(match[2] or b'').decode()} " and not name.startswith("<"):
                includes.add(name)
        elif current is not None and line.strip():
            files[current].update(line.replace(str(ROOT).encode() + b"/", b"") + b"\n")
    return dict(command=args, preprocessing_exit=result.returncode,
                first_party={name: digest.hexdigest() for name, digest in sorted(files.items())},
                other_includes=sorted(includes), diagnostics=result.stderr.decode(errors="replace"))


def main(database):
    paths = sources()
    files = git("ls-files", "-z", "--cached", "--others", "--exclude-standard")
    owned = {Path(name).absolute(): name for name in files.decode(errors="surrogateescape").split("\0") if name}
    units = {str(path): [] for path in paths if native(path) and path.suffix != ".h"}
    entries = json.loads(database.read_text(), object_pairs_hook=unique_keys)
    for entry in entries:
        path = (Path(entry["directory"]) / entry["file"]).resolve()
        name = owned.get(path)
        if name in units:
            units[name].append(preprocess(entry, owned))
    print(json.dumps(dict(sources=[str(path) for path in paths], units=units), indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
