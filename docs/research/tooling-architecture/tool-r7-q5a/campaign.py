"""Orchestrate same-context positive twins, resealed controls and portable witnesses."""
from collections import Counter
from io import BytesIO
import json
import shutil
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from mutations import Mutation, WATCHDOG, audit_seals
from origins import HERE, check, encode, sha


def check_control(case, good, verdict):
    check(good["accepted"] and not verdict["accepted"] and verdict["discrepancies"], case["id"]+" outcome")
    failure = verdict["discrepancies"][0]
    check(all(failure[k] == case[k] for k in ("occurrence", "rule")), (case["id"], failure))
    if case["id"] == "C08.watchdog-clean":
        check(verdict["semantic"] == "failed" and verdict["completeness"] == "complete" and
              verdict["settlement"] == "simulated-confirmed", "failure lost after successful cleanup")
        result = verdict["owners"]["junit"]["dev"]
        check(result["watchdogs"] == {"native_console": 180} and result["exit"] == 8, "watchdog report")
        check(not verdict["owners"]["differential"] and verdict["occurrences"] == good["occurrences"] == 730
              and verdict["distinct_files"] == 231 and len(verdict["discrepancies"]) == 1, "blocked credit")
    elif case["id"].split(".")[1] in WATCHDOG | {"fabricated-block", "omitted-call"}:
        check((verdict["completeness"], verdict["semantic"], verdict["settlement"]) ==
              ("incomplete", "unassessed", "unknown"), "unverified failure branch")
    if case["id"] in ("C08.green-make", "C08.stale-make-retirement", "C08.false-make-failure"):
        check((verdict["completeness"], verdict["semantic"], verdict["settlement"]) ==
              ("incomplete", "unassessed", "unknown"), "contradictory command credited")
    if case["id"] == "C10.joint-omission":
        check(verdict["missing"] == 1 and failure["expected"]["label"] ==
              "saved-import qualified repeated 0x143210000 baseline.o2.ll exit 42", "lost or wrong omission")
    if case["id"] in ("C10.fixture-close", "C10.outside-producer", "C10.before-packages",
                      "C10.premature-close", "C10.premature-consumer"):
        check(failure["expected"] == case["other"], "wrong unsatisfied prerequisite")
    if case["id"] == "C10.duplicate-replaces":
        check(verdict["missing"] == 1 and any(r["rule"] == "plan.missing" and r["occurrence"] == case["other"]
                                             for r in verdict["discrepancies"]), "wrong replacement")
    check(not verdict["claim_clearance"] and verdict["qualification"] == "denied", "authority")
    return dict(id=case["id"], profile=case["profile"], intact=sha(encode(good)), rejected=sha(encode(verdict)),
                first=failure, findings=len(verdict["discrepancies"]), semantic=verdict["semantic"],
                completeness=verdict["completeness"], settlement=verdict["settlement"])


def excerpts(wire, files, target):
    """Take the producer's own raw rows and XML at the missing edge."""
    lane, ordinal = target.rsplit("#", 1)
    keep = {lane+"#"+str(int(ordinal)+i) for i in range(-3, 2)}
    report = files["dev/junit.xml"]
    with ZipFile(BytesIO(wire)) as archive:
        sample = dict(zip_sha256=sha(wire), summary=json.loads(archive.read("summary.json")),
                      xml_sha256=sha(report), saved_lines=[line.decode() for line in report.splitlines()
                                                          if line.startswith(b"saved-import ")])
        for section in ("plan", "execution", "manifest"):
            with archive.open(section + ".jsonl") as stream:
                sample[section] = [line.decode() for line in stream if any(
                    b'"id":"'+rid.encode()+b'"' in line for rid in keep) and json.loads(line)["id"] in keep]
        return sample


def omission(intact, original, mutant, wire, verdict):
    target = mutant.target
    before = excerpts(original, intact.files, target)
    after = excerpts(wire, mutant.files, target)
    check(len(before["saved_lines"]) == 64 and before["saved_lines"][:-1] == after["saved_lines"],
          "wrong last saved line")
    check(before["saved_lines"][-1] == intact.work.rows[target]["identity"]["label"], target)
    check(all(len(before[k]) == 5 and len(after[k]) == 4 for k in ("plan", "execution", "manifest")), target)
    return dict(target=target, expected=intact.work.rows[target], intact=before, reduced=after,
                reduced_audit="passed for every edge, slice, command, terminal count, row hash, member and product",
                first=verdict["discrepancies"][0], missing=verdict["missing"],
                secondary=dict(Counter(r["rule"] for r in verdict["discrepancies"][1:])))


def collect(wire, targets):
    """Retain exact wire lines. A reader can also regenerate the entire archive."""
    rows = {}
    with ZipFile(BytesIO(wire)) as archive:
        for section in ("plan", "execution", "manifest"):
            with archive.open(section + ".jsonl") as stream:
                rows[section] = [raw.decode() for raw in stream if json.loads(raw)["id"] in targets]
    return rows


def record_example(output, case, original, mutant, wire, verdict):
    targets = [mutant.target]
    if mutant.other:
        targets.append(mutant.other)
    if mutant.key in WATCHDOG:
        targets.extend([mutant.driver, mutant.ctest, mutant.close, "dev/registration#0"])
        if mutant.key in ("watchdog-clean", "post-watchdog"):
            targets.extend(["release/inputs#0", "release/worker-1#1", "release/worker-1#9",
                            "negative/inputs#0", "negative/controls#1", "negative/controls#17"])
    record = dict(id=case["id"], intact=collect(original, targets), changed=collect(wire, targets),
                  first=verdict["discrepancies"][0])
    if mutant.key == "pilot-credit":
        path = mutant.row["artifacts"][0]["path"]
        record["altered_report"] = json.loads(mutant.files[path])
    if mutant.key in ("artifact-binding", "lock-clock"):
        document = ET.fromstring(mutant.files[mutant.reports[mutant.target]])
        record["markers"] = {case.get("name"): case.findtext("system-out").splitlines()[-1]
                             for case in document if case.get("name").startswith("guest_process")}
    if mutant.key in WATCHDOG:
        record["xml"] = mutant.files[mutant.reports[mutant.ctest]].decode()
        record["summary"] = mutant.summary
        record["disposition"] = verdict
    with (output / "samples.jsonl").open("ab") as stream:
        stream.write(encode(record) + b"\n")


def challenge(assessment, case, intact, expected, path, original, output):
    # No reuse of a previous pass, even for adjacent controls.
    good = assessment.verify(path)
    check(good["accepted"] and encode(good) == encode(expected), case["id"]+" intact twin")
    assessment.release()
    mutant = Mutation(assessment.work, assessment.folder, case)
    if mutant.blocked:
        # Use a fresh tree so no positive directories or mirrors survive.
        path = (path.parent/"watchdog" if mutant.key == "watchdog-clean"
                else assessment.guard.root/("challenge-" + mutant.key))
        mutant.write(path)
        wire = (path/"receipts.zip").read_bytes()
    else:
        wire = mutant.install(path, intact)
    if mutant.key == "post-watchdog":
        amendment = json.loads((HERE/"applicability.json").read_bytes())
        check(sha(wire) == amendment["original_watchdog_sha256"], "original watchdog changed")
    if mutant.key not in ("archive-truncation", "archive-tail"):
        audit_seals(wire, omission=mutant if mutant.key == "joint-omission" else None)
    verdict = assessment.verify(path)
    record = check_control(case, good, verdict)
    record.update(zip_sha256=sha(wire), summary_sha256=sha(encode(mutant.summary)))
    if mutant.key == "joint-omission":
        sample = omission(intact, original, mutant, wire, verdict)
        (output / "omission.json").write_bytes(encode(sample) + b"\n")
    if mutant.key in {"wrong-trap", "pipe-reader", "merged-route", "timeout-late", "watchdog-clean",
                      "post-watchdog", "blocked-release", "blocked-negative", "blocked-result", "blocked-product",
                      "green-make", "stale-make-retirement", "false-make-failure", "workspace-dispatch",
                      "inherited-assembly", "premature-close", "premature-consumer", "jump-slot",
                      "duplicate-replaces", "identical-bytes", "invalid-command-hash",
                      "zero-execution", "duplicate-case", "managed-product", "reference-observation",
                      "missing-trace", "missing-observed-ir", "lock-overlap", "lock-clock", "artifact-binding",
                      "fixture-close", "outside-producer", "before-packages", "pilot-primary", "pilot-launch",
                      "pilot-provenance", "pilot-credit"}:
        record_example(output, case, original, mutant, wire, verdict)
    if mutant.key == "wrong-interpreter":
        # A separate, intentionally invalid submission for the command-line
        # status check. Never alter or reuse the relocated submissions.
        mutant.write(assessment.guard.root / "invalid")
    assessment.release()
    if not mutant.blocked:
        mutant.restore(path, original)
    elif mutant.key != "watchdog-clean":
        shutil.rmtree(path)
    return record
