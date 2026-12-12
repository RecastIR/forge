"""Prospective associations only. No successor IDs or baseline updates."""

import json
from pathlib import Path
import subprocess
import sys

from offline import ROOT, HERE, BASE, inventory, CONTRACT

sys.path.insert(0, str(HERE.parent / "junit-integration"))
import proposal as p
from differential import native
from qualification_evidence import load_catalog, managed_owner
from qualification_observations import assess_many
from validate import REPLAY, assert_equal

MAIN = "1cc33fb916ac36853261f6abcadfb2fb3136cd81"
D = HERE.relative_to(ROOT).as_posix() + "/"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def paths(ref):
    return set(git("ls-tree", "-r", "--name-only", "-z", ref).decode().split("\0"))


def sha(ref, path):
    return REPLAY.digest(git("show", ref + ":" + path)) if ref else REPLAY.digest((ROOT / path).read_bytes())


def inventories(footprint):
    groups = {
        "shared_scalar": set(footprint["shared_scalar_inputs"]),
        "native_differential": {
            x.relative_to(ROOT).as_posix() for x in native.shared_sources() if x.is_file()
        },
    }
    manifest = "docs/research/block-recovery/fixtures/manifest-v2.json"
    specimens = json.loads((ROOT / manifest).read_bytes())["fixtures"]
    for tool in ("block-recovery", "compilation-units"):
        groups[tool] = {"tools/go.mod"} | {
            x.relative_to(ROOT).as_posix()
            for pattern in ("tools/internal/research/*.go", "tools/" + tool + "/*.go")
            for x in ROOT.glob(pattern)
        }
    groups["compilation-units"].update(
        x.relative_to(ROOT).as_posix() for x in ROOT.glob("docs/research/compilation-units/*.ll")
    )
    groups["block-recovery"].update(
        [manifest] + [i["specimen"]["path"] for i in specimens if i.get("specimen")]
    )
    result = {}
    for key, group in groups.items():
        old = {x: sha(MAIN, x) for x in sorted(group)}
        new = {x: sha(None, x) for x in sorted(group)}

        def digest(data):
            return REPLAY.digest(json.dumps(data, sort_keys=True, separators=(",", ":")).encode())

        if key == "shared_scalar":
            assert_equal(old, footprint["shared_scalar_inputs"])
        else:
            assert_equal(digest(old), footprint["dynamic_inputs"][key]["paths_and_sha256_digest"])
        result[key] = dict(
            count=len(new),
            integrated=digest(old),
            candidate=digest(new),
            changes={k: [old[k], new[k]] for k in new if old[k] != new[k]},
        )
    return result


def assess(checkout):
    footprint = p.baseline_footprint(MAIN, checkout)
    for path, value in footprint["other_preserved_sha256"].items():
        assert_equal(sha(None, path), value)
    associations = json.loads(git("show", MAIN + ":tests/differential/qualification-associations.json"))
    active = {row["id"]: row for row in footprint["selected"]}
    selected = [row for row in associations["observation_contracts"] if row["id"] in active]
    cases, _ = load_catalog()
    actual = assess_many(selected, cases)
    main, common = paths(MAIN), paths(BASE)
    closures = {}
    owner = managed_owner()
    for attr in (
        "LEGACY_SOURCE_PATHS",
        "PRE_HOST_SOURCE_PATHS",
        "PRE_EXEC_SOURCE_PATHS",
        "PRE_SPLIT_SOURCE_PATHS",
        "SOURCE_PATHS",
    ):
        items = sorted(set(getattr(owner, attr)))
        closures[attr] = {path: p.prior["verify_path"](MAIN, path) for path in items}
    # Preserve #112's reviewed proposed consuming edges, then add actual R2
    # compilation, vendor, tests, control and handoff inputs. Rehash all paths.
    inherited = set(
        json.loads(git("show", BASE + ":" + p.INTEGRATION + "transitions.json"))["current_bindings"]
    )
    contract = json.loads(CONTRACT.read_bytes())
    assert_equal(inventory(), contract["files"])
    review = {f.relative_to(ROOT).as_posix() for f in HERE.rglob("*") if f.suffix in (".go", ".py")}
    review.add(D + "contract.json")
    scope = set(footprint["active_source_sha256"]) | inherited | set(contract["files"]) | review
    now = {}
    for path in sorted(scope):
        now[path] = dict(
            main=sha(MAIN, path) if path in main else None,
            common=sha(BASE, path) if path in common else None,
            r2=sha(None, path) if (ROOT / path).is_file() else None,
        )
    rows = []
    for c in selected:
        name = c["id"]
        expected = [
            dict(identity="source:" + k, reviewed=v, current=now[k]["r2"])
            for k, v in sorted(c["sources"].items())
            if v != now[k]["r2"]
        ]
        assert_equal(expected, actual[name]["changed_identities"])
        assert_equal(active[name]["contract_sha256"], actual[name]["contract_sha256"])
        forms = sorted(
            f["id"]
            for f in associations["forms"]
            if any(a.get("observation_contract") == name for a in f["associations"])
        )
        rows.append(dict(active[name], forms=forms, changes=expected))
    forms = sorted({n for r in rows for n in r["forms"]})
    assert_equal(forms, footprint["forms_to_review_at_authority_cutover"])
    return dict(
        main=MAIN,
        common=BASE,
        authority="Python",
        successors=[],
        contracts=rows,
        affected_forms=forms,
        observations=footprint["historical_observation_objects"],
        form_digests=footprint["form_digests"],
        inventories=inventories(footprint),
        managed=closures,
        integrated_paths=len(footprint["active_source_sha256"]),
        proposed_paths=sum(bool(r["r2"]) for r in now.values()),
        inherited_changes=[k for k, r in now.items() if r["main"] != r["common"]],
        r2_changes=[k for k, r in now.items() if r["common"] != r["r2"]],
        bindings=now,
    )


if __name__ == "__main__":
    data = assess(Path(sys.argv[1]).resolve())
    (HERE / "results/impact.json").write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")
    print(len(data["contracts"]), len(data["affected_forms"]), data["proposed_paths"])
