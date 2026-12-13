"""Reapply R6.1 compatibility cases at an independently pinned R7 implementation."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tool-r6-1"))
import registration as probe

assert __debug__ and sys.executable == probe.PIN and sys.version_info[:2] == (3, 12)
assert probe.platform.system() == "Darwin" and probe.platform.machine() == "arm64"
probe.TESTED = os.environ["WORKER_REV"]
assert probe.git("rev-parse", "HEAD").decode().strip() == probe.TESTED
assert not probe.git("status", "--porcelain", "--", "tests", "cmake", "tools")
# Recover the exact probe-only omission while preserving R7 nested test paths.
git = probe.git
target = ":tests/CMakeLists.txt"
prior = git("show", probe.BASE + target)
corrected = git("show", "5f4b7e0113c5ec768c197cf4f1af12dcf8af851d" + target)
start = corrected.index(b"    # Only grouped tests")
end = corrected.index(b"    add_test(NAME guest_process ", start)
block = corrected[start:end]
assert corrected.replace(block, b"") == prior
applied = git("show", probe.TESTED + target)
assert applied.count(block) == 1


def view(*args):
    if args == ("show", probe.BASE + target):
        return applied.replace(block, b"")
    return git(*args)


probe.git = view
print(probe.WORK, file=sys.stderr)
for preset in ("dev", "sanitize", "release"):
    root = probe.OUT / "recheck"
    env = probe.ENV | dict(BUILD_ROOT=str(root))
    proc = probe.configure(probe.SOURCE, env, preset, probe.PIN, provision=True)
    assert proc.returncode == 0, proc.stdout
    raw, *_ = probe.inventory(root / preset, env)
    (probe.OUT / f"{preset}.before.json").write_bytes(raw)
data = dict(revision=probe.TESTED, baseline=probe.BASE, observer_sha256=sha256(probe.OBSERVER).hexdigest(),
            cached=probe.cached(), matrix=probe.matrix())
text = json.dumps(data, indent=1, ensure_ascii=False)
for path, marker in ((probe.SOURCE, "$SOURCE"), (probe.WORK, "$WORK"), (probe.VENV, "$VENV"),
                     (probe.LLVM.parents[1], "$LLVM")):
    text = text.replace(str(path), marker)
assert "/Users/" not in text
print(text)
