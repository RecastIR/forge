"""Read-only TOOL.R4 applicability projection. Never emit replacement contracts."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "junit-integration"))
import proposal
from differential import native
from validate import assert_equal

ROOT = proposal.ROOT
MAIN = "137e807786a8c94cd017415fd80c4fbf3cadbdb3"
COMMON = "5dd4d5718283af9f5621ff8b6ad5a69cc523ca77"
R2 = "90d22331b387d1d013e54bd738929e5f08fb7cd6"
DEPENDENCY = "docs/research/tooling-architecture/tool-r2/contract.json"
ASSOCIATIONS = "tests/differential/qualification-associations.json"
DIRECT = {"Makefile", proposal.COVERAGE_TEST, proposal.LIFT, proposal.ORACLE}
GUARD_FILES = {DEPENDENCY, proposal.LOADER, proposal.LIFT, proposal.INVENTORY, "tests/integration/process-inventory.json"}


def digest(data):
    return sha256(data).hexdigest()


def identity(mapping):
    return digest(json.dumps(mapping, sort_keys=True, separators=(",", ":")).encode())


def relative(p):
    return p.relative_to(ROOT).as_posix()


def hashes(paths):
    return {p: digest((ROOT / p).read_bytes()) for p in sorted(paths)}


def snapshot(ref, paths):
    # Use Git objects even for the comparison checkout. Missing files are
    # significant for moved policy sources and for forward-only controls.
    raw = proposal.prior["git"]("ls-tree", "-r", "--name-only", "-z", ref)
    members = set(raw.decode().split("\0")) & paths
    data = subprocess.check_output(["git", "cat-file", "--batch"], cwd=ROOT,
                                   input="".join(f"{ref}:{p}\n" for p in sorted(members)).encode())
    offset = 0
    out = {}
    for p in sorted(members):
        start = data.index(b"\n", offset)
        _, kind, size = data[offset:start].split()
        assert_equal(kind, b"blob")
        offset = start + 1 + int(size)
        out[p] = digest(data[start+1:offset])
        offset += 1
    assert_equal(offset, len(data))
    return out


def changes(a, b):
    return {k: [a.get(k), b.get(k)] for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)}


def ownership(baseline):
    # Match each existing producer's discovery boundary. The broader sealed
    # session guard is not an input to these independent research producers.
    groups = {"shared_scalar": set(proposal.prior["SHARED_SCALAR_FILES"]),
              "native_differential": {relative(p) for p in native.shared_sources() if p.is_file()}}
    for directory in proposal.prior["SHARED_SCALAR_DIRS"]:
        groups["shared_scalar"].update(relative(p) for p in (ROOT/directory).rglob("*")
                                       if p.is_file() and p.suffix != ".md")
    for tool in ("compilation-units", "block-recovery"):
        groups[tool] = {"tools/go.mod"} | {relative(p) for base in (tool, "internal/research")
                                           for p in (ROOT/"tools"/base).glob("*.go")}
    groups["compilation-units"].update(relative(p) for p in ROOT.glob("docs/research/compilation-units/*.ll"))
    manifest = "docs/research/block-recovery/fixtures/manifest-v2.json"
    specimens = json.loads((ROOT/manifest).read_bytes())["fixtures"]
    groups["block-recovery"].update([manifest, *(s["specimen"]["path"] for s in specimens if s.get("specimen"))])
    managed = proposal.managed_owner()
    for key in ("LEGACY_SOURCE_PATHS", "PRE_HOST_SOURCE_PATHS", "PRE_EXEC_SOURCE_PATHS",
                "PRE_SPLIT_SOURCE_PATHS", "SOURCE_PATHS"):
        groups[key] = set(getattr(managed, key))

    result = {}
    for key, group in groups.items():
        main, common, current = snapshot(MAIN, group), snapshot(COMMON, group), hashes(group)
        if key == "shared_scalar":
            assert_equal(main, baseline["shared_scalar_inputs"])
        elif key in baseline["dynamic_inputs"]:
            assert_equal(dict(count=len(group), paths_and_sha256_digest=identity(main)),
                         baseline["dynamic_inputs"][key])
        assert_equal(common, main)
        delta = changes(main, current)
        affected = key in ("shared_scalar", "block-recovery", "compilation-units")
        assert_equal(set(delta), {"tools/go.mod"} if affected else set())
        result[key] = dict(count=len(group), main=identity(main), common=identity(common),
                           combined=identity(current), changes=delta)
    return result


def controls():
    # Bind review and test code separately from observed results. Some
    # historical controls can only execute at an earlier source revision.
    folders = ("junit-corpus", "junit-reader", "junit-policy", "junit-integration",
               "tool-r1", "tool-r2", "tool-r3", "tool-r4")
    return {relative(p) for folder in folders for p in (HERE.parent/folder).rglob("*")
            if p.is_file() and (p.suffix in (".py", ".go", ".sh") or p.name in ("go.mod", "go.sum"))}


def worker(tested, guard, ledger=None):
    # Match the observed native discovery lists to the wider source scan.
    # The session-specific receipt is never a reusable input to this report.
    evidence = json.loads((ledger or HERE/"lifecycle-r4.json").read_bytes())
    assert_equal(evidence["head"], tested)
    observations = evidence["observations"]
    contract = observations["combined dependency contract"]
    result = dict(target=contract["Target"], executable_sha256=observations["valid"]["sha256"],
                  receipt_schema=2, bootstrap_module_sha256=contract["BootstrapModuleSHA"])
    for name in ("Bootstrap", "Compilation"):
        files = {path for group in contract[name]["Packages"].values() for path in group}
        assert_equal(files - guard, set())
        result[name] = dict(files=len(files), inputs_sha256=identity(hashes(files)),
                            standard_sha256=contract[name]["StandardSHA"])
    return result


def project(baseline, tested, *, ledger=None, review_inputs=()):
    for name, expected in baseline["other_preserved_sha256"].items():
        assert_equal(digest((ROOT/name).read_bytes()), expected)
    active = set(baseline["active_source_sha256"])
    declared = json.loads(proposal.prior["base_file"](COMMON, proposal.INTEGRATION + "transitions.json"))
    inherited = set(declared["stages"]["tool2d2"]["bind"])
    removed = {p for p in inherited if not (ROOT/p).is_file()}
    assert_equal(removed, {proposal.GO + f for f in ("policy.go", "lift.go", "lift_test.go", "xml_compat.go")})
    tools = {relative(p) for p in (ROOT/"tools").rglob("*") if p.is_file()}
    assert_equal(tools, set(proposal.prior["git"]("ls-files", "tools").decode().splitlines()))
    directories = sorted({relative(p)+"/" for p in (ROOT/"tools").rglob("*") if p.is_dir()} | {"tools/"})
    guard = tools | GUARD_FILES
    review = controls() | set(review_inputs)
    extra = guard | (inherited - removed) | review | {
        proposal.ACTIONS + "native-qualification-round/action.yml", proposal.ACTIONS + "native-setup/action.yml",
    }
    current = hashes(active | extra)
    assert_equal(snapshot(tested, active | guard), hashes(active | guard))
    assert_equal(current[DEPENDENCY], "5bb3ea884a6e20295ceacd4d89c17eae0299d6500446c75354186151c04b6465")
    approved = json.loads(proposal.prior["base_file"](R2, DEPENDENCY))
    external = {p: v for p, v in approved["files"].items() if p.startswith("tools/vendor/")}
    assert_equal(external, {p: current[p] for p in tools if p.startswith("tools/vendor/")})

    scope = set(current) | removed
    main = snapshot(MAIN, scope)
    common = snapshot(COMMON, scope)
    assert_equal({p: main[p] for p in active}, baseline["active_source_sha256"])
    assert_equal({p for p in active if current[p] != main[p]}, DIRECT)
    assert_equal({p for p in active if current[p] != common[p]}, set())

    catalog = json.loads(proposal.prior["base_file"](MAIN, ASSOCIATIONS))
    selected = {c["id"]: c for c in baseline["selected"]}
    contracts = [c for c in catalog["observation_contracts"] if c["id"] in selected]
    cases, _ = proposal.load_catalog()
    observed = proposal.assess_many(contracts, cases)
    records = []
    for contract in contracts:
        key = contract["id"]
        seen = observed[key]
        assert_equal(seen["contract_sha256"], selected[key]["contract_sha256"])
        delta = [dict(identity="source:"+p, reviewed=v, current=current[p])
                 for p, v in sorted(contract["sources"].items()) if v != current[p]]
        assert_equal(seen["changed_identities"], delta)
        assert_equal({item["identity"] for item in delta}, {"source:"+p for p in DIRECT})
        forms = sorted(f["id"] for f in catalog["forms"]
                       if any(a.get("observation_contract") == key for a in f["associations"]))
        paths = extra | set(contract["sources"])
        records.append(dict(selected[key], forms=forms, projected_count=len(paths),
                            projected_sha256=identity({p: current[p] for p in paths})))
    forms = sorted({form for row in records for form in row["forms"]})
    assert_equal(forms, baseline["forms_to_review_at_authority_cutover"])
    diff = proposal.prior["git"]("diff", "--name-only", "--no-renames", MAIN, tested).decode().splitlines()
    pilot = [p for p in diff if p in proposal.pilot.PRODUCERS or any(
        p == root or p.startswith(root+"/") for root in proposal.pilot.SOURCE_SCOPE)]
    # R5 integrates the QR tool into its guarded checkout.
    omitted = sorted(p for p in diff if p.startswith("tools/qr-inventory/"))
    assert_equal(omitted, [] if ledger else ["tools/qr-inventory/main.go", "tools/qr-inventory/main_test.go"])
    return dict(worker=worker(tested, guard, ledger), active_paths=len(active), direct=sorted(DIRECT), contracts=records,
                form_digests=baseline["form_digests"], forms=forms, contract_form_links=sum(len(r["forms"]) for r in records),
                retained_observations=baseline["historical_observation_objects"], protected=baseline["other_preserved_sha256"],
                pilot_paths_different_from_main=pilot, main_only_tools=omitted,
                guarded_files=len(guard), guarded_directories=directories,
                guarded_sha256=identity(hashes(guard) | dict.fromkeys(directories, "")),
                guard_hashed_python=sorted(p for p in guard if p.endswith(".py")),
                controls=sorted(review), projected_count=len(current), projected_sha256=identity(current), paths=current,
                main_to_common=changes(main,common), common_to_combined=changes(common,current),
                disposition="Prospective review only. Python remains authoritative.", successors=[])


def assertions(path):
    text = path.read_text()
    if re.search(r"^(ERROR:|.* \.\.\. skipped )", text, re.M):
        raise ValueError(f"error or skip in {path}")
    rows = []
    for section in text.split("\nFAIL: ")[1:]:
        lines = section.splitlines()
        failed = next(i for i, s in enumerate(lines) if s.startswith("AssertionError:"))
        rows.append(dict(case=lines[0], expression=lines[failed-1].strip(), result=lines[failed]))
    expected = f"FAILED (failures={len(rows)})" if rows else "OK"
    assert_equal(text.strip().splitlines()[-1], expected)
    tests = int(re.search(r"^Ran (\d+) tests in ", text, re.M).group(1))
    methods = len({r["case"].split(" ", 1)[0] for r in rows})
    return dict(tests=tests, failing_methods=methods, failing_assertions=len(rows), skips=0, failures=rows)


def regressions(out):
    archive = json.loads(proposal.prior["base_file"](COMMON, proposal.INTEGRATION + "reconciliation-results.json"))
    result = {}
    for suite in ("test_coverage", "test_qualification_evidence"):
        source = archive["python_regression"][suite]
        main, common, current = (assertions(out/f"tool-r4{prefix}.{suite}.log") for prefix in ("-i", "-b", ""))
        assert_equal(current, common)
        assert_equal(current["tests"], main["tests"])
        assert_equal(current["tests"], source["tests"])
        assert_equal(current["failures"], source["failures"])
        assert_equal(main["failures"], [])
        result[suite] = dict(integrated=main, common_and_combined=current, exact_archive_match=True)
    return result


def validation(report, scope):
    assert_equal(report["validation_failures"], [])
    assert_equal(report["contract_changes_requiring_review"], [])
    assert_equal(report["evidence"]["incomplete"], False)
    rows = report["observation_contracts"]
    assert_equal({row["id"]: row["contract_sha256"] for row in rows},
                 {row["id"]: row["contract_sha256"] for row in scope["contracts"]})
    for row in rows:
        assert_equal(sorted(c["identity"] for c in row["changed_identities"]), ["source:"+p for p in scope["direct"]])
    return dict(mode=report["mode"], validation_failures=report["validation_failures"],
                changes_requiring_review=report["contract_changes_requiring_review"],
                forms=Counter(r["status"] for r in report["forms"]), contracts=Counter(r["status"] for r in rows),
                pilot=report["evidence"]["pilot"]["status"])


def assess(integrated, out):
    baseline = proposal.baseline_footprint(MAIN, integrated)
    structural, historical = (json.loads((out/f"tool-r4.{mode}.json").read_bytes())
                              for mode in ("structural", "historical"))
    tested = historical["evidence"]["target_revision"]
    scope = project(baseline, tested)
    return dict(integrated=MAIN, common=COMMON, tested=tested, projection=scope,
                structural=validation(structural, scope), historical=validation(historical, scope),
                owner_inputs=ownership(baseline), regression=regressions(out))


if __name__ == "__main__":
    print(json.dumps(assess(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()), indent=1, sort_keys=True))
