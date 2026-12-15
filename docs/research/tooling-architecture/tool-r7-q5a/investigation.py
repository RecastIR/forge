"""Replay #132 at its two producer pins and keep the cohort failure visible."""
from collections import Counter
import csv
import gzip
import json
from pathlib import Path
import re
from xml.etree import ElementTree as ET

from generations import DEV_RUN, FOLLOW, OBSERVERS, PROFILE_ROLES
from origins import INT, MIB, PINS, STOP, check, encode, imports, module, sha


def expanded(path, limit=8*MIB):
    with gzip.open(path) as stream:
        raw = stream.read(limit+1)
    check(len(raw) <= limit, path.name)
    return raw


def transport(folder, catalogue):
    """Replace only an old reader's two Git lookups with prehydrated, checked objects."""
    def read(_root, operation, query):
        for role in OBSERVERS:
            revision = PINS[role]
            if operation == "show" and query == revision+":"+STOP+"observe.py":
                return (folder / role / STOP / "observe.py").read_bytes()
            if operation == "rev-parse" and query == revision+"^{tree}":
                return (catalogue["roles"][role]["tree"] + "\n").encode()
        raise ValueError("unexpected observer lookup")
    return read


def original(folder, catalogue, root):
    with imports(folder / "parent", FOLLOW):
        import profile_stats
        with imports(folder / "investigation", STOP):
            import history
            owner = module(root / "verify.py", "r132_replay")
            owner.git = transport(folder, catalogue)
            for name, text in owner.replay().items():
                check(text.encode() == (root / name).read_bytes(), "diagnostic replay "+name)
            profiles = {}
            for key, role in PROFILE_ROLES.items():
                inventory = history.methods((folder / role / INT / "test_executable.py").read_bytes())
                current = history.profile(folder / "parent" / FOLLOW, key, inventory, profile_stats)
                check(encode(current) == encode(owner.INVENTORY["profiles"][key]), "profile "+key)
                profiles[key] = dict(methods=len(current["methods"]), digest=sha(encode(current)))
            return profiles


def command_projection(work, folder, suite, key):
    # The old logger missed Popen. Keep those obligations in the new ledger.
    expected, absent = [], []
    for rid in work.commands["dev/"+suite][1:]:
        row = work.rows[rid]
        if row["identity"]["kind"] == "popen":
            absent.append(rid)
            continue
        argv = row["request"]["argv"]
        name = Path(argv[0]).name
        if name == "forge":
            name += " "+argv[1]
        elif name == "cmake":
            name = "cmake -P"
        elif name == "opt":
            name = "opt -passes=verify,default<O2>,verify"
        expected.append([name, row["expect"]["status"]])
    raw = expanded(folder / "parent" / FOLLOW / (key+".jsonl.gz"))
    observed = [[r["name"], r["exit"]] for r in map(json.loads, raw.splitlines())
                if r["script"] == "test_executable.py" and r["kind"] == "command"]
    check(expected == observed, "historical command projection "+key)
    return dict(ordered_commands=len(observed), projected_sha256=sha(encode(observed)), unobserved=absent)


def cohort(folder, catalogue, work):
    root = folder / "investigation" / STOP
    sums = {}
    for line in (root / "SHA256SUMS").read_text().splitlines():
        digest, path = line.split("  ", 1)
        check(STOP+path in catalogue["roles"]["investigation"]["files"] and path not in sums
              and sha((root / path).read_bytes()) == digest, "investigation checksum "+path)
        sums[path] = digest
    check(len(sums) == 67, "checksums")
    profiles = original(folder, catalogue, root)
    for suite, key in (("native_console", "console"), ("native_executable", "corrected")):
        profiles[key].update(command_projection(work, folder, suite, key))
    slots = Counter(r["slot"] for r in csv.DictReader((root / "timings.csv").read_text().splitlines()))
    check(len(slots) == 6 and slots.total() == 48, "diagnostic focus")
    evidence = root / "evidence"
    tests = json.loads(expanded(evidence / "dev.inventory.json.gz"))["tests"]
    check(sorted(r["name"] for r in tests) == sorted(work.tallies["dev/ctest"]["selected"]), "Dev inventory")
    raw = expanded(evidence / "dev.xml.gz")
    cases = ET.fromstring(raw).findall(".//testcase")
    selected = ["fixtures", "native_console", "guest_stack", "guest_image"]
    check([item.get("name") for item in cases] == selected, "subset")
    timeouts = {}
    for case in cases[1:]:
        check(case.get("status") == "fail" and case.find("failure").get("message") == "Timeout"
              and float(case.get("time")) == 180.104, "Cohort timeout")
        timeouts[case.get("name")] = 180104
    output = cases[1].findtext("system-out")
    # Parse completions, not starts. One method spans several diagnostic lines.
    headers = list(re.finditer(r"(?m)^(test_\w+) \(__main__\.Console\.\1\) \.\.\. ", output))
    complete = []
    for pos, header in enumerate(headers):
        stop = headers[pos+1].start() if pos+1 < len(headers) else len(output)
        tail = output[header.end():stop]
        check(tail.count("ok\n") == 1 and tail.rstrip().endswith("ok"), "incomplete method")
        complete.append("Console."+header[1])
    methods = [r["identity"]["label"] for r in work.rows.values() if
               r["identity"]["kind"] == "method" and r["identity"]["lane"] == "dev/native_console"]
    check(complete == methods[:25] and "Ran " not in output, "uncertified prefix")
    end = json.loads((evidence / "end.json").read_bytes())
    check(end["ctest_exit"] == 8 and end["descendants"] == "unconfirmed" and end["owner"] == "preserved"
          and not end["additional_experiments"] and DEV_RUN in (evidence / "dev.ctest.time").read_text(), "stop")
    result = dict(run=DEV_RUN, xml_sha256=sha(raw), registered=len(tests), selected=selected,
                  timeout_ms=timeouts, ctest_exit=end["ctest_exit"], completed_console=complete,
                  next_unproven=methods[len(complete)], unproven=len(methods)-len(complete),
                  completeness="incomplete", semantic="failed", settlement="UNCONFIRMED", qualification="denied",
                  stopped=True, unstarted=["treatment", "combined", "pairs"], verified_checksums=len(sums))
    return dict(profiles, cohort=result, **{"focus-first": {"dev-minimal": slots.pop("dev-minimal")},
                                          "focus-cohort": dict(slots)})
