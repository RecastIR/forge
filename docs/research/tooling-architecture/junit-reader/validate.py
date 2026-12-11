"""Compare the experimental Go reader with the frozen Python reader and policy."""

import argparse
from contextlib import chdir, contextmanager
import importlib.util
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tarfile
import tempfile
from types import SimpleNamespace
from unittest.mock import patch
from xml.etree import ElementTree

from reference_facts import MARKERS, STREAMS, document, elementtree_facts

HERE = Path(__file__).resolve().parent
CORPUS = HERE.parent / "junit-corpus"
SPEC = importlib.util.spec_from_file_location("frozen_junit_replay", CORPUS / "replay.py")
REPLAY = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(REPLAY)
CLI_ONLY = {"native_regex", "release_regex", "cli_no_report", "cli_invalid_suite", "cli_regex_with_report"}
FAILURES = {"missing_file": "input_access", "unreadable_directory": "input_access",
            "malformed_xml": "xml", "incomplete_xml": "xml", "invalid_encoding": "xml"}


def unique_fields(pairs):
    fields = {}
    for key, value in pairs:
        if key in fields:
            raise ValueError(f"duplicate JSON field {key!r}")
        fields[key] = value
    return fields


def read_json(raw):
    def reject_constant(value):
        raise ValueError(f"non-JSON constant {value}")
    return json.loads(raw, object_pairs_hook=unique_fields, parse_constant=reject_constant)


def assert_equal(actual, expected):
    differences = REPLAY.typed_differences(actual, expected)
    if differences:
        raise ValueError("\n".join(differences[:12]))


class ParsedCase:
    """The three Element methods and attribute access used by pinned policy."""

    def __init__(self, record):
        self.record = record
        self.attrib = record["attributes"]

    def get(self, name, default=None):
        return self.attrib.get(name, default)

    def find(self, name):
        if name in MARKERS:
            present = self.record[name]
        else:
            present = self.record[STREAMS[name]] is not None
        return True if present else None

    def findtext(self, name):
        return self.record[STREAMS[name]]


class ParsedReport:
    def __init__(self, expected_input, facts):
        self.input = expected_input.resolve()
        self.cases = [ParsedCase(record) for record in facts["cases"]]
        self.reads = 0

    def parse(self, path):
        if Path(path).resolve() != self.input:
            raise ValueError(f"unexpected adapter input {path}")
        self.reads += 1
        return self

    def findall(self, selector):
        if selector != ".//testcase":
            raise ValueError(f"unexpected adapter selector {selector!r}")
        return self.cases


@contextmanager
def frozen_sources(folder):
    folder = folder.resolve()
    with patch.object(REPLAY, "ROOT", folder), patch.dict(sys.modules):
        REPLAY.materialize_frozen_sources(folder)
        REPLAY.verify_sources()
        with patch.object(sys, "path", [str(folder / "tools"), *sys.path]):
            import host_evidence
            import native_oracles
        if Path(native_oracles.__file__).parent != folder / "tools":
            raise ValueError("reader import escaped the frozen source directory")
        if Path(host_evidence.__file__).parent != folder / "tools":
            raise ValueError("producer import escaped the frozen source directory")
        if Path(native_oracles.validate_output.__code__.co_filename).parent != folder / "tests/integration":
            raise ValueError("lift validator import escaped the frozen source directory")
        yield native_oracles, host_evidence


def candidate(binary, path, *, expected_offset=None):
    run = subprocess.run([binary, "--", path], timeout=30, capture_output=True, check=False)
    if run.returncode == 0:
        if run.stderr:
            raise ValueError("successful reader emitted a diagnostic")
        return read_json(run.stdout), None
    if run.stdout:
        raise ValueError("rejected input emitted a partial result")
    diagnostic = read_json(run.stderr)
    schema = diagnostic.pop("schema_version")
    kind = diagnostic.pop("kind")
    code = diagnostic.pop("code")
    message = diagnostic.pop("message")
    diagnostic_path = diagnostic.pop("path")
    assert_equal(schema, 1)
    assert_equal(diagnostic_path, str(path))
    if type(message) is not str or not message:
        raise ValueError("missing diagnostic message")
    if kind == "xml":
        offset = diagnostic.pop("byte_offset")
        if type(offset) is not int or not 0 <= offset <= path.stat().st_size:
            raise ValueError(f"invalid diagnostic offset {offset!r}")
        assert_equal(run.returncode, 4)
        if expected_offset is not None:
            assert_equal(offset, expected_offset)
        if code not in {"malformed_xml", "unsupported_encoding", "unsupported_version", "unsupported_dtd"}:
            raise ValueError(f"unexpected XML diagnostic {code!r}")
    else:
        assert_equal([run.returncode, kind, code], [3, "input_access", "read_report"])
    assert_equal(diagnostic, {})
    return None, {"kind": kind, "code": code}


def call_original(function, *args):
    try:
        value = function(*args)
    except (KeyError, OSError, ValueError, ElementTree.ParseError) as error:
        return {"ok": False, "error_type": type(error).__name__, "error": str(error)}
    if value is None:
        return {"ok": True}
    return {"ok": True, "value": value}


def policy_results(case, folder, facts, reader, producer):
    result = {}
    for interface in case["expect"]:
        if interface.startswith("cli_"):
            argv = ["--suite", "release"] if interface == "cli_release" else []
            run = subprocess.run(
                [sys.executable, "-B", __file__, "--policy-cli", reader.__file__, *argv, "report.xml"],
                input=json.dumps(facts, ensure_ascii=False).encode(), cwd=folder, timeout=30,
                capture_output=True, check=False,
            )
            result[interface] = {"exit": run.returncode, "stdout": run.stdout.decode("utf-8", "replace"),
                                 "stderr": run.stderr.decode("utf-8", "replace"),
                                 "stdout_hex": run.stdout.hex(), "stderr_hex": run.stderr.hex()}
        else:
            module, name, path, argument = {
                "projection": (reader, "junit_evidence", "report.xml", Path("report.xml")),
                "producer": (producer, "native_tests", "required-tests.xml", folder),
            }[interface]
            adapter = ParsedReport(folder / path, facts)
            with chdir(folder), patch.object(module, "ElementTree",
                                            SimpleNamespace(parse=adapter.parse, ParseError=ElementTree.ParseError)):
                result[interface] = call_original(getattr(module, name), argument)
            # Producer inventory checks can reject before reading XML.
            allowed = {0, 1} if interface == "producer" and not result[interface]["ok"] else {1}
            if adapter.reads not in allowed:
                raise ValueError(f"{interface}: read count {adapter.reads}")
    return result


def policy_cli(authority, args):
    facts = read_json(sys.stdin.buffer.read())
    adapter = ParsedReport(Path("report.xml"), facts)
    with patch.object(ElementTree, "parse", adapter.parse), patch.object(sys, "argv", [authority, *args]):
        try:
            runpy.run_path(authority, run_name="__main__")
        finally:
            if adapter.reads != 1:
                raise ValueError(f"frozen CLI parse count {adapter.reads}")


def compare_frozen(case, folder, binary, frozen, reader, producer):
    name = case["id"]
    if name in CLI_ONLY:
        return {"id": name, "responsibilities": ["cli"], "interfaces": list(case["expect"]),
                "disposition": "frozen_cli_replay_only"}
    path = REPLAY.prepare(case, folder)
    facts, diagnostic = candidate(binary, path)
    if name in FAILURES:
        kind = FAILURES[name]
        assert_equal(diagnostic, {"kind": kind, "code": "malformed_xml" if kind == "xml" else "read_report"})
        return {"id": name, "responsibilities": ["input_or_decode", "cli"], "diagnostic": diagnostic,
                "interfaces": list(case["expect"]), "disposition": "diagnostic_matches_contract"}
    assert_equal(facts, elementtree_facts(ElementTree.parse(path)))
    combined = policy_results(case, folder, facts, reader, producer)
    assert_equal(combined, frozen)
    responsibilities = ["parsed_facts", "python_policy"]
    if any(interface.startswith("cli_") for interface in combined):
        responsibilities.append("cli")
    if "producer" in combined:
        responsibilities.append("producer_admission")
    return {"id": name, "responsibilities": responsibilities, "testcases": len(facts["cases"]),
            "interfaces": list(combined), "disposition": "facts_and_combined_outcomes_match"}


def comparator_controls(facts):
    out = [
        ("boolean_to_integer", {"value": True}, {"value": 1}),
        ("integer_to_float", {"value": 1}, {"value": 1.0}),
        ("integer_to_string", {"value": 1}, {"value": "1"}),
        ("absent_to_null", {}, {"value": None}),
        ("absent_to_empty", {}, {"value": ""}),
        ("unexpected_field", {"value": True}, {"value": True, "extra": 1}),
    ]
    cases = facts["cases"]
    first = cases[0]
    shifted_attr = dict(first["attributes"])
    shifted_attr["key"] = shifted_attr.pop("{urn:p}key")
    out.extend([
        ("ordered_array", facts, document([cases[1], first, *cases[2:]])),
        ("collapsed_duplicate", facts, document([first, *cases[2:]])),
        ("namespace_change", facts, document([{**first, "attributes": shifted_attr}, *cases[1:]])),
        ("normalized_stream", facts, document([{**first, "system_out": first["system_out"].replace("\r", "")}, *cases[1:]])),
        ("missing_field", facts, document([{key: value for key, value in first.items() if key != "system_err"}, *cases[1:]])),
    ])
    for label, expected, actual in out:
        if not REPLAY.typed_differences(actual, expected):
            raise ValueError(f"mutant reached acceptance: {label}")
    try:
        read_json(b'{"schema_version":1,"schema_version":1,"cases":[]}')
    except ValueError:
        return [label for label, _, _ in out] + ["duplicate_object_field"]
    raise ValueError("duplicate object field reached acceptance")


def compare_xml_controls(binary, folder, declared):
    results = []
    identifiers = [item["id"] for item in declared]
    if len(identifiers) != len(set(identifiers)):
        raise ValueError("duplicate supplemental control ID")
    for item in declared:
        path = folder / (item["id"] + ".xml")
        path.write_bytes(item["xml"].encode(item.get("encoding", "utf-8")))
        try:
            facts, diagnostic = candidate(binary, path, expected_offset=item.get("byte_offset"))
            if "cases" in item:
                want = document(item["cases"])
                assert_equal(elementtree_facts(ElementTree.parse(path)), want)
                assert_equal(facts, want)
                assert_equal(diagnostic, None)
            else:
                assert_equal(diagnostic, {"kind": "xml", "code": item["diagnostic"]})
                incumbent = call_original(ElementTree.parse, path)
                assert_equal(incumbent["ok"], item["python_accepts"])
        except (ElementTree.ParseError, ValueError) as error:
            raise ValueError(f"{item['id']}: {error}") from error
        results.append({"id": item["id"], "disposition": "checked"})
    return results


def controls(binary, folder, reader, producer):
    declared = read_json((HERE / "controls.json").read_bytes())
    results = compare_xml_controls(binary, folder, declared)

    path = folder / "unreadable.xml"
    path.write_bytes(b"<testsuite/>")
    path.chmod(0)
    try:
        try:
            ElementTree.parse(path)
        except PermissionError:
            assert_equal(list(candidate(binary, path)), [None, {"kind": "input_access", "code": "read_report"}])
            results.append({"id": "permission_denied", "disposition": "checked"})
        else:
            results.append({"id": "permission_denied", "disposition": "not reproducible for this account"})
    finally:
        path.chmod(0o600)

    case = dict(next(item for item in REPLAY.MANIFEST["cases"] if item["id"] == "ci5_complete_native"))
    path = REPLAY.prepare(case, folder)
    tree = ElementTree.parse(path)
    ElementTree.SubElement(tree.getroot(), "testcase", {"status": "run"})
    tree.write(path, encoding="utf-8")
    (folder / "required-tests.xml").write_bytes(path.read_bytes())
    facts, diagnostic = candidate(binary, path)
    assert_equal(diagnostic, None)
    anonymous = facts["cases"][-1]
    assert_equal(anonymous["attributes"], {"status": "run"})
    assert_equal(facts, elementtree_facts(tree))
    combined = policy_results(case, folder, facts, reader, producer)
    failure = {"ok": False, "error_type": "KeyError", "error": "'name'"}
    assert_equal(combined["projection"], failure)
    assert_equal(combined["producer"], failure)
    if combined["cli_native"]["exit"] != 1 or "KeyError: 'name'" not in combined["cli_native"]["stderr"]:
        raise ValueError("anonymous testcase passed the pinned policy CLI")
    results.append({"id": "anonymous_in_otherwise_admitted_report", "disposition": "checked",
                    "projection": "KeyError", "producer": "KeyError", "cli_exit": 1})
    return results, comparator_controls(document(declared[0]["cases"]))


EVIDENCE = "docs/research/application-workloads/a1-cpu2/evidence"
ARCHIVE = "hosted-third-receipts.tar.xz"
PATHS = {
    "a1_cpu2_dev": ("artifacts/native-timings-dev-a1/required-tests.xml", 86),
    "a1_cpu2_sanitize": ("artifacts/native-timings-sanitize-a1/required-tests.xml", 86),
    "a1_cpu2_release": ("artifacts/diagnostics-presets-a1/forge/forge/build/release/required-tests.xml", 7),
}


def cpu2_reports():
    checkout = REPLAY.CHECKOUT / EVIDENCE
    checksums = dict(line.split()[::-1] for line in (checkout / "hosted-third-receipts.sha256").read_text().splitlines())
    provenance = (checkout / "hosted-third-run.json").read_bytes()
    assert_equal(REPLAY.digest(provenance), checksums["hosted-third-run.json"])
    run = read_json(provenance)
    path = checkout / ARCHIVE
    assert_equal(REPLAY.digest(path.read_bytes()), checksums[ARCHIVE])
    members = {member for member, _ in PATHS.values()} | {"SHA256SUMS"}
    data = {}
    with tarfile.open(path, "r|xz") as archive:
        for item in archive:
            if item.name in members:
                if item.name in data or not item.isfile():
                    raise ValueError(f"duplicate or invalid A1.CPU.2 member {item.name}")
                data[item.name] = archive.extractfile(item).read()
    assert_equal(sorted(data), sorted(members))
    manifest = dict(line.split(maxsplit=1)[::-1] for line in data["SHA256SUMS"].decode().splitlines())
    for key, (member, count) in PATHS.items():
        digest = REPLAY.digest(data[member])
        assert_equal(digest, manifest[member])
        yield {
            "id": key, "testcases": count, "archive": EVIDENCE + "/" + ARCHIVE,
            "archive_sha256": checksums[ARCHIVE], "member": member, "member_sha256": digest,
            "tested_producer": run["tested_producer"], "run": run["run"]["id"], "attempt": run["run"]["run_attempt"],
        }, data[member]


def compare_supplemental(binary, folder):
    results = []
    for item, data in cpu2_reports():
        path = folder / (item["id"] + ".xml")
        path.write_bytes(data)
        facts, diagnostic = candidate(binary, path)
        assert_equal(diagnostic, None)
        assert_equal(facts, elementtree_facts(ElementTree.parse(path)))
        assert_equal(len(facts["cases"]), item["testcases"])
        results.append({**item, "disposition": "parsed_facts_match"})
    return results


def compare_all(binary):
    frozen = read_json((CORPUS / "observations.json").read_bytes())
    cases = REPLAY.MANIFEST["cases"]
    REPLAY.check_case_ids(cases)
    results = []
    failures = []
    with tempfile.TemporaryDirectory(prefix="forge-tool2b-") as temp:
        root = Path(temp)
        with frozen_sources(root / "authority") as (reader, producer):
            for case in cases:
                folder = root / case["id"]
                folder.mkdir()
                try:
                    results.append(compare_frozen(case, folder, binary, frozen[case["id"]], reader, producer))
                except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
                    failures.append(f"{case['id']}: {error}")
            for failure in failures:
                print(failure, file=sys.stderr)
            if failures:
                raise SystemExit(f"{len(results)}/{len(cases)} applicable dispositions completed")
            folder = root / "supplemental"
            folder.mkdir()
            synthetic, mutants = controls(binary, folder, reader, producer)
            supplemental = compare_supplemental(binary, folder)
        folder = root / "xml-compatibility"
        folder.mkdir()
        xml_compatibility = compare_xml_controls(
            binary, folder, read_json((HERE / "xml-compatibility-controls.json").read_bytes())
        )

    return {
        "frozen_authority": REPLAY.MANIFEST["baseline_commit"],
        "frozen_cases": results,
        "synthetic_controls": synthetic,
        "rejected_comparator_mutants": mutants,
        "a1_cpu2_retained_reports": supplemental,
        "xml_compatibility_controls": xml_compatibility,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--record", type=Path)
    args = parser.parse_args()
    if sys.version_info[:2] != (3, 12):
        parser.error("validation requires Python 3.12")
    binary = args.binary.resolve()
    # CLI-only behavior and original error prose are verified by the original
    # replay, including its integrity and accounting controls.
    subprocess.run([sys.executable, "-B", CORPUS / "replay.py", "--check-raw", "--self-test"], check=True)
    result = compare_all(binary)
    if args.record:
        args.record.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(f"{len(result['frozen_cases'])} frozen dispositions, {len(result['synthetic_controls'])} synthetic dispositions, "
          f"{len(result['rejected_comparator_mutants'])} rejected comparator mutants, "
          f"{len(result['a1_cpu2_retained_reports'])} A1.CPU.2 reports, "
          f"{len(result['xml_compatibility_controls'])} XML compatibility controls")


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "--policy-cli":
        policy_cli(sys.argv[2], sys.argv[3:])
    else:
        main()
