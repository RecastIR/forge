"""Private TOOL.R7-Q5a entry point. Run from the top of a clean Forge checkout."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

import argparse
from collections import Counter
import gc
import json
import os
import shutil
import zlib

from assessment import Assessment
import stage_conditions
import corrections
import pilot_sources
import historical
from limits import monitored
from origins import HERE, PINS, TOOL, check, encode, git, sha, sources
import records
import schedule

FREEZE = "cac9b10406bc71181fb9e83f272198efaaf5ef3d"
SUPPLEMENT = "d201026c677d1915cd865ca2be6c3b1ddc772d7d"
LIFT = "1b8cf7598936a0706193cb20a24e57fc4dd05ae0"
LIFT_FILES = ("lift_requests.py", "lift_cases.py", "lift_decoder.py", "lift_tables.py", "lift-detail.json",
              "lift-detail.md")
PROCESS = "63cfe2f17927601176bbf9902e69d3f801c0d762"
PROCESS_FILES = ("managed_cases.py", "managed_fields.py", "process_detail.py", "retirement_cases.py",
                 "retirement_samples.py", "process-detail.json", "process-sources.json", "retirement-inputs.json",
                 "process-detail.md")
DELIVERY = "9a35f66614aed5c5a22c6d1dc175e06b157edbca"
PRECEDENCE = "d8b449a34377ff920a16d27739b26f10f7dd979c"
PILOT = "38c8be2a3bf32c788c0d5f4ee9aa1ebd027d3d19"
REVIEWED = "bf649a99745becc64e1d773bcfe7d8e3ccbe6ad5"
CORRECTIONS = "3cfe3c249a11693cb336160240619c7f21fab08e"
CORRECTION_FILES = ("corrections.py", "corrections.json", "corrections.md")
REVIEWED_Q5A1 = "908fc75f3eed8469b4fa70bcfb092639c72fefa7"
AMENDMENT = "c04c38a58c2d9f9795e96d8994918506f420bb7d"
PILOT_FILES = ("pilot_sources.py", "pilot_cases.py", "pilot_targets.py", "pilot_detail.py", "pilot-detail.json",
               "pilot-detail.md", "pilot-inputs.json", "pilot-sources.json")
DIRECTORY = TOOL + "tool-r7-q5a"
ALL = (*schedule.PROFILES, "history")


def pin():
    check(Path.cwd()/DIRECTORY == HERE, "run from repository root")
    check(not git("status", "--porcelain=v1", "--untracked-files=all"), "use a clean checkout")
    revision = git("log", "-1", "--format=%H", "--", DIRECTORY+"/*.py").decode().strip()
    check(git("rev-parse", SUPPLEMENT+"^").decode().strip() == FREEZE, "supplement ancestry")
    check(git("merge-base", SUPPLEMENT, LIFT).decode().strip() == SUPPLEMENT, "lift ancestry")
    check(git("merge-base", LIFT, PROCESS).decode().strip() == LIFT, "process ancestry")
    check(git("merge-base", PROCESS, DELIVERY).decode().strip() == PROCESS, "delivery ancestry")
    check(git("merge-base", DELIVERY, PRECEDENCE).decode().strip() == DELIVERY, "precedence ancestry")
    check(git("rev-parse", PILOT+"^").decode().strip() == PRECEDENCE, "pilot ancestry")
    check(git("merge-base", PILOT, REVIEWED).decode().strip() == PILOT, "review ancestry")
    check(git("rev-parse", CORRECTIONS+"^").decode().strip() == REVIEWED, "correction ancestry")
    check(git("merge-base", CORRECTIONS, revision).decode().strip() == CORRECTIONS and
          revision != CORRECTIONS, "reader must follow corrections")
    check(git("rev-parse", AMENDMENT+"^").decode().strip() == REVIEWED_Q5A1 and
          git("merge-base", AMENDMENT, revision).decode().strip() == AMENDMENT and
          revision != AMENDMENT, "reader must follow applicability freeze")
    previous = git("log", "-1", "--format=%H", REVIEWED_Q5A1, "--", DIRECTORY+"/*.py").decode().strip()
    amendment = json.loads((HERE/"applicability.json").read_bytes())
    check(amendment["version"] == 1 and amendment["reviewed"] == REVIEWED_Q5A1 and
          amendment["corrections"] == CORRECTIONS and amendment["reader"] == previous, "prior reader")
    for pin, count in ((FREEZE, 30), (SUPPLEMENT, 35)):
        files = git("ls-tree", "-r", "--name-only", pin, "--", DIRECTORY).decode().splitlines()
        check(len(files) == count and not git("diff", "--no-ext-diff", "--name-only", pin, "HEAD", "--", *files),
              "expectation freeze changed")
    for pin, required in ((LIFT, LIFT_FILES), (PROCESS, PROCESS_FILES),
                          (DELIVERY, ("delivery.json", "delivery.md")),
                          (PRECEDENCE, ("precedence.md", "precedence.json", "precedence.py")), (PILOT, PILOT_FILES),
                          (CORRECTIONS, CORRECTION_FILES),
                          (AMENDMENT, ("applicability.json", "applicability.md"))):
        extra = git("diff", "--no-ext-diff", "--name-only", pin+"^", pin).decode().splitlines()
        check(sorted(extra) == sorted(DIRECTORY+"/"+name for name in required) and
              not git("diff", "--no-ext-diff", "--name-only", pin, "HEAD", "--", *extra), "changed freeze "+pin)
        files.extend(extra)
    paths = git("ls-tree", "-r", "--name-only", revision, "--", DIRECTORY).decode().splitlines()
    python = {Path(path).name for path in paths if path.endswith(".py")}
    check(python == {path.name for path in HERE.glob("*.py")}, "reader source set changed")
    for name in sorted(python | {Path(p).name for p in files}):
        path = HERE / name
        check(not path.is_symlink() and path.read_bytes() == git("show", revision+":"+DIRECTORY+"/"+name), name)
    tree = git("rev-parse", revision+"^{tree}").decode().strip()
    return dict(reader=revision, tree=tree, freeze=FREEZE, supplement=SUPPLEMENT, lift_detail=LIFT,
                applicability=AMENDMENT, applicability_digest=sha((HERE/"applicability.json").read_bytes()),
                precedence=PRECEDENCE, precedence_digest=sha((HERE/"precedence.json").read_bytes()),
                corrections=CORRECTIONS, correction_digest=sha((HERE/"corrections.json").read_bytes()),
                pilot=PILOT, pilot_digest=sha((HERE/"pilot-detail.json").read_bytes()),
                delivery=DELIVERY, delivery_digest=sha((HERE/"delivery.json").read_bytes()),
                process_detail=PROCESS, process_digest=sha((HERE/"process-detail.json").read_bytes()),
                lift_digest=sha((HERE/"lift-detail.json").read_bytes()),
                freeze_digest=sha((HERE/"freeze.json").read_bytes()),
                supplement_digest=sha((HERE/"supplement.json").read_bytes()))


def prepare(guard):
    binding = pin()
    records.write(guard.root / "environment.json", dict(binding, python=sys.version, zlib=zlib.ZLIB_RUNTIME_VERSION,
                  git=git("version").decode().strip(), checkout=git("rev-parse", "HEAD").decode().strip()))
    frozen = json.loads((HERE/"freeze.json").read_bytes())
    for key, name in (("sources", "sources"), ("controls", "negative-controls"), ("historical", "historical")):
        check(sha((HERE / (name+".json")).read_bytes()) == frozen[key], "commitment "+key)
    folder = guard.root / "definitions"
    catalogue = sources(folder)
    pilot_sources.bind(folder)
    (folder/"reader-head").write_bytes(git("rev-parse", "HEAD"))
    trees = json.loads((HERE/"process-sources.json").read_bytes())
    check(set(trees) == {"parent", "jump"}, "process sources")
    for role, expected in trees.items():
        actual = {name: git("rev-parse", PINS[role]+":"+name).decode().strip() for name in ("compiler", "runtime")}
        check(expected == actual, "managed production source objects at "+role)
    guard.allow_git = False
    historical.bindings(catalogue)
    guard.sample()
    return binding, folder, catalogue


def expected_work(folder, catalogue, profile):
    work = corrections.frozen(folder, catalogue, profile)
    stage_conditions.bind(work, folder, json.loads((HERE/"applicability.json").read_bytes()))
    if profile == "witness":
        return work
    locks = {}
    cells = Counter()
    roles = {"differential": "ordinary", "managed": "managed", "cpu3a": "pilot"}
    for row in work.rows.values():
        key = row["identity"]
        if key["kind"] == "driver":
            preset, suite = key["lane"].split("/")
            for lock in row["request"]["inputs"]["properties"].get("RESOURCE_LOCK", []):
                locks.setdefault(preset, {}).setdefault(lock, []).append(suite)
        if key["kind"] == "qualification-cell" and row["expect"]["effects"]["status"] == "passed":
            cells[roles[key["label"].split("/")[0]]] += 1
    checks = json.loads((HERE/"delivery.json").read_bytes())["checks"]
    check(encode(dict(cells, locks=locks)) == encode(checks), "delivery commitments")
    return work


def controls():
    rows = json.loads((HERE/"negative-controls.json").read_bytes())["controls"]
    supplement = json.loads((HERE/"supplement.json").read_bytes())
    check(supplement["primary"] == FREEZE and supplement["version"] == 1, "supplement binding")
    rows.extend(supplement["controls"])
    lift = json.loads((HERE/"lift-detail.json").read_bytes())
    check(lift["supplement"] == SUPPLEMENT and lift["version"] == 1, "lift binding")
    rows.extend(lift["controls"])
    process = json.loads((HERE/"process-detail.json").read_bytes())
    check(process["lift"] == LIFT and process["version"] == 2, "process binding")
    rows.extend(process["controls"])
    delivery = json.loads((HERE/"delivery.json").read_bytes())
    check(delivery["process"] == PROCESS and delivery["version"] == 1, "delivery binding")
    rows.extend(delivery["controls"])
    precedence = json.loads((HERE/"precedence.json").read_bytes())
    check(precedence["delivery"] == DELIVERY and precedence["version"] == 1, "precedence binding")
    rows.extend(precedence["controls"])
    pilot = json.loads((HERE/"pilot-detail.json").read_bytes())
    check(pilot["precedence"] == PRECEDENCE and pilot["version"] == 3, "pilot binding")
    for name in ("sources", "inputs"):
        check(pilot[name] == sha((HERE/("pilot-"+name+".json")).read_bytes()), "pilot "+name)
    rows.extend(pilot["controls"])
    check(len(rows) == 107, "original catalogue")
    revision = json.loads((HERE/"corrections.json").read_bytes())
    check(revision["version"] == 1 and revision["pilot"] == PILOT and revision["reviewed"] == REVIEWED,
          "correction binding")
    rows.extend(revision["controls"])
    check(len({row["id"] for row in rows}) == len(rows) == 115, "case names")
    rows.extend(json.loads((HERE/"applicability.json").read_bytes())["controls"])
    check(len({row["id"] for row in rows}) == len(rows) == 132, "amended case names")
    return rows


def save_control(output, row):
    with (output / "controls.jsonl").open("ab") as stream:
        stream.write(encode(row)+b"\n")
    print(row["id"], row["first"]["rule"], row["first"]["occurrence"], file=sys.stderr, flush=True)


def exercise(assessment, path, output, cases):
    import campaign
    from synthetic import Submission
    work = assessment.work
    sub = Submission(work, assessment.folder)
    check(sub.ids != list(work.rows), "missing interleaving")
    sub.write(path)
    wire = (path/"receipts.zip").read_bytes()
    good = assessment.verify(path, export=records.export(work, output/work.name))
    check(good["accepted"], (work.name, good["discrepancies"][:2]))
    assessment.release()
    for case in cases:
        result = campaign.challenge(assessment, case, sub, good, path, wire, output)
        save_control(output, result)
    return good


def exercise_history(assessment, path, output, cases):
    import historical_fixtures
    source = assessment.guard.root / "historical-materialization"
    source.mkdir()
    _, samples = historical.replay(assessment.folder, assessment.catalogue, assessment.parent, source)
    historical_fixtures.write(path, samples)
    expected = assessment.verify(path)
    check(expected["accepted"], expected["discrepancies"])
    for case in cases:
        result = historical_fixtures.challenge(assessment, path, samples, expected, case)
        save_control(output, result)
    return expected


def verify_watchdog(assessment, path, output):
    target = output/"watchdog"
    target.mkdir()
    value = assessment.verify(path, export=records.export(assessment.work, target))
    expected = json.loads((HERE/"applicability.json").read_bytes())["complete_failure"]
    check(value["profile"] == expected["profile"] and not value["accepted"] and
          value["completeness"] == "complete" and value["semantic"] == "failed" and
          value["settlement"] == "simulated-confirmed" and not value["claim_clearance"] and
          value["qualification"] == "denied" and value["watchdogs"] == expected["watchdogs"] and
          value["distinct_files"] == expected["files"] and not value["owners"]["differential"] and
          [d["rule"] for d in value["discrepancies"]] == ["terminal.watchdog"], "watchdog replay")
    records.check_watchdog(assessment.work, target)
    records.write(output/"watchdog.json", value)
    assessment.release()


def relocated(supplied):
    check(supplied.is_absolute() and supplied.parts[-2:] == ("relocated", "bundles")
          and not os.path.lexists(supplied.parents[1]/"generated"), "original root still available")


def recheck(guard, folder, catalogue, supplied):
    """Re-exercise C12 on a private copy of the *observed* relocated files."""
    import campaign
    from synthetic import Submission
    relocated(supplied)
    output = guard.root / "records"
    output.mkdir()
    cases = [c for c in controls() if c["id"].startswith("C12.")]
    check({c["profile"] for c in cases} == set(schedule.PROFILES), "C12 profiles")
    for profile in schedule.PROFILES:
        work = expected_work(folder, catalogue, profile)
        reader = Assessment(work, folder, guard)
        path = guard.root / ("copy-"+profile)

        def journal_copy(journal, sizes, reports, blocked):
            check(not blocked, "expected successful C12 source")
            check(len(sizes) > 0, "empty relocated copy")
            (reader.temporary/"receipts.zip").write_bytes(journal.raw)

        positive = reader.verify(supplied/profile, export=journal_copy)
        check(positive["accepted"], (profile, positive["discrepancies"][:1]))
        reader.temporary.rename(path)
        reader.temporary = None
        wire = (path/"receipts.zip").read_bytes()
        sub = Submission(work, folder)
        check(wire == sub.journal() and all((path/p).read_bytes() == b for p, b in sub.files.items()),
              "fixture differs from relocated input")
        for case in cases:
            if case["profile"] == profile:
                result = campaign.challenge(reader, case, sub, positive, path, wire, output)
                save_control(output, result)
        check(encode(reader.verify(path)) == encode(positive), "restored copy differs")
        reader.release()
        shutil.rmtree(path)
        del reader, work, sub, wire
        gc.collect()
    relocated(supplied)
    check(len((output/"controls.jsonl").read_bytes().splitlines()) == len(cases), "C12 count")
    records.write(guard.root/"index.json", records.inventory(output))
    return 0


def reconcile(mode, guard, binding, folder, catalogue, supplied=None, profile=None):
    output = guard.root / "records"
    output.mkdir()
    full = mode == "exercise"
    generated = guard.root / "generated"
    if full:
        generated.mkdir()
    if mode == "replay":
        relocated(supplied)
    cases = controls() if full else []
    verdicts, positive = {}, {}
    for name in schedule.PROFILES:
        if profile and profile != name and not (profile == "history" and name == "parent"):
            continue
        work = expected_work(folder, catalogue, name)
        members = [name, "history"] if name == "parent" else [name]
        for member in members:
            if profile and profile != member:
                continue
            path = generated/member if full else supplied if profile else supplied/member
            pending = [c for c in cases if c["profile"] == member]
            if member == "history":
                assessment = historical.History(folder, catalogue, work, guard)
                value = exercise_history(assessment, path, output, pending) if full else assessment.verify(path)
            else:
                assessment = Assessment(work, folder, guard)
                records.expected(work, output/member, assessment.index)
                positive[member] = records.positives(work)
                if full:
                    value = exercise(assessment, path, output, pending)
                else:
                    value = assessment.verify(path, export=records.export(work, output/member))
                    if value["accepted"]:
                        assessment.release()
                if member == "witness" and mode != "check":
                    verify_watchdog(assessment, path.parent/"watchdog", output)
            verdicts[member] = value
            records.write(output / (member+".json"), value)
            print(member, value["semantic"], value["completeness"], value["settlement"], file=sys.stderr, flush=True)
            del assessment
        del work
        gc.collect()
        guard.sample()
    if full:
        results = list(map(json.loads, (output/"controls.jsonl").read_bytes().splitlines()))
        check(Counter(row["id"] for row in results) == Counter(row["id"] for row in cases), "control coverage")
        # Only rename this run's disposable simulations. A second interpreter
        # reads them from a deeper root with no access to the old path.
        alternate = guard.root / "relocated"
        alternate.mkdir()
        generated.rename(alternate/"bundles")
        check(not os.path.lexists(generated), "original root still exists")
    if not full:
        check(not {"campaign", "mutations", "synthetic", "historical_fixtures",
                   "retirement_samples", "test_execution_observation", "test_independent_reference"}.intersection(sys.modules),
              "fixture package loaded during independent verification")
    if mode != "check":
        check(set(verdicts) == set(ALL), "profile coverage")
    if mode == "replay":
        relocated(supplied)
    summary = dict(binding, profiles=verdicts, witnesses=positive)
    records.write(output/"verdict.json", summary)
    index = records.inventory(output)
    records.write(guard.root/"index.json", index)
    if mode == "check":
        print(encode(verdicts[profile]).decode())
    else:
        print(encode(dict(binding, verdict=index["verdict.json"], files=len(index))).decode())
    return 0 if all(v["accepted"] for v in verdicts.values()) else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    modes.add_parser("focused", help="small isolated tests")
    modes.add_parser("exercise", help="generate simulations and execute all positive and negative controls")
    modes.add_parser("replay", help="reopen a relocated set without the generator").add_argument("source", type=Path)
    modes.add_parser("recheck", help="repeat C12 on relocated bytes").add_argument("source", type=Path)
    compare = modes.add_parser("compare", help="compare two exercises, replay and recheck byte for byte")
    compare.add_argument("roots", type=Path, nargs=4, metavar="RUN")
    single = modes.add_parser("check", help="verify a submission against a trusted profile")
    single.add_argument("profile", choices=ALL)
    single.add_argument("source", type=Path)
    options = parser.parse_args()
    with monitored(options.mode) as guard:
        binding, folder, catalogue = prepare(guard)
        if options.mode == "recheck":
            return recheck(guard, folder, catalogue, options.source)
        if options.mode == "compare":
            import repeat
            return repeat.compare(guard, binding, options.roots, controls())
        if options.mode == "focused":
            import test_q5a
            return test_q5a.run(guard, binding, folder, catalogue)
        return reconcile(options.mode, guard, binding, folder, catalogue,
                         getattr(options, "source", None), getattr(options, "profile", None))


if __name__ == "__main__":
    sys.exit(main())
