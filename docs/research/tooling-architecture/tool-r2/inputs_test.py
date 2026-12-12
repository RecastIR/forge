"""Tamper with disposable copies, never with the candidate worktree."""

import json
from pathlib import Path
import tempfile
from offline import CONTRACT, check_files
from lab import module, save


def verify(tmp):
    tools = module(tmp / "tools").parent
    files = json.loads(CONTRACT.read_bytes())["files"]
    check_files(tmp, files)
    trials = []
    for action, name in (
        ("change", "go.mod"),
        ("change", "go.sum"),
        ("change", "vendor/modules.txt"),
        ("change", "vendor/github.com/go-xml-experiment/xml/LICENSE"),
        ("change", "vendor/github.com/go-xml-experiment/xml/xmltext/decoder.go"),
        ("change", "internal/ctestreport/profile.go"),
        ("change", "ctest-junit/selections.json"),
        ("remove", "ctest-junit/main.go"),
        ("add", "ctest-junit/default.pgo"),
        ("add", "vendor/github.com/go-xml-experiment/xml/xmltext/extra.s"),
        ("add", "internal/ctestreport/extra.go"),
        ("link", "internal/ctestreport/alias.go"),
    ):
        p = tools / name
        original = p.read_bytes() if p.exists() else None
        if action == "link":
            p.symlink_to("parse.go")
        elif action == "remove":
            p.unlink()
        else:
            p.write_bytes((original or b"") + b"\n")
        try:
            check_files(tmp, files)
        except ValueError:
            trials.append([action, name, "rejected"])
        else:
            raise ValueError("missed " + name)
        if original is None:
            p.unlink()
        else:
            p.write_bytes(original)
        check_files(tmp, files)
    save("inputs", trials)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as d:
        verify(Path(d))
