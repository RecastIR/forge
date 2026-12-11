"""Check that this research reader leaves Forge's qualification identities in place."""

import argparse
from pathlib import Path
import subprocess
import sys
import json

from validate import REPLAY, assert_equal

ROOT = REPLAY.CHECKOUT
DIFFERENTIAL = Path("tests/differential")
sys.path.insert(0, str(ROOT / DIFFERENTIAL))
import qualification
from qualification_evidence import load_catalog
from qualification_observations import assess_many

SHARED_SCALAR_DIRS = ("tools/shared-scalar", "tools/internal/research", "docs/research/shared-scalar-memory/fixtures")
SHARED_SCALAR_FILES = ("tools/go.mod", "cmake/ci_host.py", ".github/actions/llvm/action.yml")
FROZEN_CORPUS = "docs/research/tooling-architecture/junit-corpus"
READER_INPUTS = ("tools/native_oracles.py", "tools/host_evidence.py",
                 "tests/integration/lift_inventory.py", "tests/integration/lift-inventory.json")


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def base_file(base, path):
    return git("show", f"{base}:{path}")


def shared_scalar(base):
    tracked = git("ls-tree", "-r", "--name-only", "-z", base, "--", *SHARED_SCALAR_DIRS).decode().split("\0")
    before = set(SHARED_SCALAR_FILES) | {path for path in tracked if path and not path.endswith(".md")}
    after = set(SHARED_SCALAR_FILES) | {
        path.relative_to(ROOT).as_posix() for parent in SHARED_SCALAR_DIRS for path in (ROOT / parent).rglob("*")
        if path.is_file() and path.suffix != ".md"
    }
    assert_equal(sorted(after), sorted(before))
    return {path: verify_path(base, path) for path in sorted(before)}


def verify_path(base, path):
    actual = REPLAY.digest((ROOT / path).read_bytes())
    assert_equal(actual, REPLAY.digest(base_file(base, path)))
    return actual


def inspect(base):
    association_path = (DIFFERENTIAL / "qualification-associations.json").as_posix()
    baseline_path = (DIFFERENTIAL / "qualification-baseline.json").as_posix()
    protected = {path: verify_path(base, path) for path in (association_path, baseline_path)}
    before = json.loads(base_file(base, association_path))
    after = qualification.read_json(ROOT / association_path)
    old_observations = qualification.observation_projection(before)
    new_observations = qualification.observation_projection(after)
    assert_equal(new_observations, old_observations)
    before_forms = qualification.contract_projection(before)
    after_forms = qualification.contract_projection(after)
    assert_equal(after_forms, before_forms)

    active_ids = {row["id"] for row in new_observations if row["active"]}
    active = [row for row in after["observation_contracts"] if row["id"] in active_ids]
    cases, _ = load_catalog()
    assessments = assess_many(active, cases)
    assert_equal({name: row["changed_identities"] for name, row in assessments.items()},
                 {name: [] for name in assessments})
    paths = sorted({path for row in active for path in row["sources"]})
    sources = {path: verify_path(base, path) for path in paths}
    bindings = {path: sorted(row["id"] for row in active if path in row["sources"]) for path in READER_INPUTS}
    affected_forms = sorted(form["id"] for form in after["forms"] if any(
        link.get("observation_contract") in active_ids for link in form["associations"]
    ))

    frozen = git("ls-tree", "-r", "--name-only", "-z", base, "--", FROZEN_CORPUS).decode().split("\0")
    protected.update({path: verify_path(base, path) for path in frozen if path})
    protected.update({path: verify_path(base, path) for path in REPLAY.MANIFEST["archives"]})
    return {"base": git("rev-parse", base).decode().strip(), "historical_observation_objects": len(new_observations),
            "selected": [row for row in new_observations if row["active"]],
            "paths_bound_to_reader_and_producer": bindings, "active_source_sha256": sources,
            "form_digests": after_forms, "forms_to_review_at_authority_cutover": affected_forms,
            "shared_scalar_inputs": shared_scalar(base), "other_preserved_sha256": protected,
            "changed_selected_observation_digests": 0, "changed_form_digests": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--record", type=Path)
    args = parser.parse_args()
    result = inspect(args.base)
    if args.record:
        args.record.write_text(json.dumps(result, indent=2) + "\n")
    print(f"{len(result['selected'])} selected contracts, {len(result['active_source_sha256'])} active source files, "
          f"{len(result['form_digests'])} form digests, {len(result['shared_scalar_inputs'])} shared-scalar inputs unchanged")


if __name__ == "__main__":
    main()
