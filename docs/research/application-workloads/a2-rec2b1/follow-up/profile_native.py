"""Add input identities to the optional integration profiler and replay recovery separately."""
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from bench import digest, measure

HOOK = '''
        fields_input = {}
        if script == "test_executable.py" and name in ("forge", "executable_contract"):
            if name == "executable_contract" or ("lift" in words and "--executable" in words):
                from hashlib import sha256
                for word in words[1:]:
                    path = Path(word)
                    if word.endswith(".exe") and path.is_file():
                        raw = path.read_bytes()
                        if raw.startswith(b"MZ"):
                            key = sha256(raw).hexdigest()
                            saved = Path(directory) / (key + ".pe")
                            if not saved.exists():
                                saved.write_bytes(raw)
                            fields_input["input_hash"] = key
                            if "--guest-base" in words:
                                fields_input["base"] = words[words.index("--guest-base") + 1]
                            break
'''


def prepare(root):
    hook = Path("tools/ctest_profile/sitecustomize.py").read_text()
    anchor = "        before = time.monotonic()\n        completed = None"
    if hook.count(anchor) != 1 or hook.count('fields = {"exit":') != 1:
        raise ValueError("review profiler")
    hook = hook.replace(anchor, HOOK + anchor).replace('fields = {"exit":', 'fields = {**fields_input, "exit":')
    root.mkdir()
    (root / "sitecustomize.py").write_text(hook)


def replay(folder, reviewed, corrected):
    counts = Counter()
    commands = []
    for path in folder.glob("test_executable.py-*.jsonl"):
        for line in path.read_text().splitlines():
            row = json.loads(line)
            if "input_hash" in row:
                counts[(row["input_hash"], row.get("base"), row["case"].split(".")[-1])] += 1
            if row["kind"] in ("process", "test", "command"):
                commands.append({k: row[k] for k in ("kind", "name", "case", "seconds", "exit", "cpu_seconds",
                                                      "input_hash", "base") if k in row})
    if not counts:
        raise ValueError("no PE inputs profiled")
    result = dict(commands=commands, observers={}, groups=[])
    with tempfile.TemporaryDirectory() as work:
        binaries = {}
        for name, build in (("reviewed", reviewed), ("corrected", corrected)):
            binary = Path(work) / name
            result["observers"][name] = measure.observer(build, binary)[0]
            binaries[name] = binary
        for i, ((key, base, case), count) in enumerate(counts.items()):
            pe = folder / (key + ".pe")
            if digest(pe) != key:
                raise ValueError(key)
            # Preferred image base when no explicit override was passed.
            data = pe.read_bytes()
            offset = int.from_bytes(data[60:64], "little") + 24 + 24
            base = base or hex(int.from_bytes(data[offset:offset+8], "little"))
            group = dict(input=key, base=base, case=case, count=count)
            items = list(binaries.items())
            for name, binary in items[::-1] if i % 2 else items:
                child = subprocess.run([binary, pe, base], text=True, capture_output=True, timeout=30)
                if child.returncode not in (0, 1):
                    raise ValueError(child.stderr)
                stages = json.loads(child.stdout)["stages"]
                group[name] = [child.returncode, stages[0]["wall_seconds"] if stages else None,
                               stages[0]["parent_cpu_seconds"] if stages else None]
            if group["reviewed"][0] != group["corrected"][0]:
                raise ValueError(group)
            result["groups"].append(group)
    return result


if __name__ == "__main__":
    if len(sys.argv) == 2:
        prepare(Path(sys.argv[1]))
    else:
        print(json.dumps(replay(*map(Path, sys.argv[1:])), separators=(",", ":")))
