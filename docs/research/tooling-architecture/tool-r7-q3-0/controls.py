"""Offline Q3.0 review cases. No process, owner, reservation or host access."""
from dataclasses import dataclass, replace
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
MANIFEST = "b124d0baef3918884120c1c5aec4ba0d33282bcd3600b9aa5aad8fd7a548bc16"
SUBJECT = "7f29434e5780cad7e36ef69deb12dcde00f3ceba"
ORIGINAL = frozenset({"ctest", "direct", "descendants", "cleanup", "release"})
NONE = "No additional recovery required."
OWNER = "Original owner settlement required."
RECOVER = "Supported operational recovery required."
UNKNOWN = "Recovery unavailable or unsupported."
ELIGIBLE = "Eligible for separate heavy-work authorization."
HOLD = "Withhold heavy work pending recovery."
EVIDENCE = "Withhold heavy work pending additional evidence."


@dataclass(frozen=True)
class Case:
    # Only independently supported, scope-matched observations enter these fields.
    original: frozenset[str] = frozenset()
    original_bound: bool = True
    retained_claim: bool = False
    accessible: bool = True
    matched: bool = True
    owner_route: bool = False
    current_settled: bool = False
    fresh_verified: bool = False
    reservations: str = "unresolved"
    preserved: bool = True
    quarantine_excluded: bool = True
    accepted: bool = False
    # Context is deliberately outside the set of supporting evidence.
    context: str = ""


def decide(case):
    complete = case.original_bound and case.original == ORIGINAL and not case.retained_claim
    historical = "CONFIRMED" if complete else "UNCONFIRMED"
    if not case.accessible:
        return historical, UNKNOWN, "UNAVAILABLE FOR INSPECTION", EVIDENCE
    if not case.matched:
        return historical, UNKNOWN, "NOT ESTABLISHED", EVIDENCE
    if not (case.current_settled or case.fresh_verified):
        return historical, OWNER if case.owner_route else RECOVER, "NOT ESTABLISHED", HOLD
    if case.reservations != "clear":
        return historical, UNKNOWN, "NOT ESTABLISHED", EVIDENCE
    admission = case.preserved and case.quarantine_excluded and case.accepted
    return historical, NONE, "ESTABLISHED", ELIGIBLE if admission else EVIDENCE


def require(condition, label):
    if not condition:
        raise ValueError(label)


def retained(bundle):
    manifest = (bundle / "SHA256SUMS").read_bytes()
    require(sha256(manifest).hexdigest() == MANIFEST, "foreign #132 manifest")
    for row in manifest.decode().splitlines():
        digest, name = row.split("  ", 1)
        require(sha256((bundle / name).read_bytes()).hexdigest() == digest, name)
    context = json.loads((bundle / "context.json").read_bytes())
    end = json.loads((bundle / "evidence/end.json").read_bytes())
    dev = context["dev"]
    require(context["application"] == SUBJECT and not dev["complete"] and
            dev["exit"] == end["ctest_exit"] == 8 and end["owner"] == "preserved" and
            dev["descendant_retirement"] == end["descendants"] == "unconfirmed", "incident")
    observed = json.loads((HERE / "evidence/inspection.json").read_bytes())
    root, host = observed["allocation"], observed["environment"]
    old = observed["other_owners"]["earlier_dev"]
    require(root["active_equals_original_start"] and old["guest_process_active"] and
            not old["operation_return_observed"] and host["boot_relation"] == "before acquisition",
            "private observation summary")
    return Case(original=frozenset({"ctest"}), retained_claim=root["active_equals_original_start"],
                accessible=host["inspectable"],
                matched=all((root["physical_worktree_and_configuration_match"],
                             host["same_local_execution_context"], host["private_junit_hostname_matches"],
                             host["platform_matches"])),
                owner_route=host["original_owner_settlement_route_found"],
                current_settled=host["all_current_obligations_settled"],
                fresh_verified=host["independent_fresh_environment_record"],
                reservations=host["reservations"],
                preserved=host["quarantine_preserved"] and root["preservation_snapshot_equal"],
                accepted=host["maintainer_clearance"])


def check(bundle):
    incident = retained(bundle)
    held = ("UNCONFIRMED", RECOVER, "NOT ESTABLISHED", HOLD)
    incomplete = ("UNCONFIRMED", UNKNOWN, "NOT ESTABLISHED", EVIDENCE)
    review = ("UNCONFIRMED", NONE, "ESTABLISHED", EVIDENCE)
    eligible = ("UNCONFIRMED", NONE, "ESTABLISHED", ELIGIBLE)
    recovered = Case(current_settled=True, reservations="clear")
    complete = replace(recovered, original=ORIGINAL, accepted=True)
    fresh = replace(incident, fresh_verified=True, reservations="clear", accepted=True)
    cases = {
        "C01": (complete, ("CONFIRMED", NONE, "ESTABLISHED", ELIGIBLE)),
        "C02": (Case(original=frozenset({"ctest"})), held),
        "C03": (Case(original=ORIGINAL - {"descendants"}), held),
        "C04": (replace(incident, context="lock available", quarantine_excluded=False), held),
        "C05": (replace(incident, context="numeric PID missing"), held),
        "C06": (replace(incident, context="idle host"), held),
        "C07": (recovered, review),
        "C08": (fresh, eligible),
        "C09": (replace(incident, context="fresh directory"), held),
        "C10": (Case(accessible=False), ("UNCONFIRMED", UNKNOWN, "UNAVAILABLE FOR INSPECTION", EVIDENCE)),
        "C11": (replace(fresh, reservations="unknown"), incomplete),
        "C12": (replace(incident, original=ORIGINAL, original_bound=False, retained_claim=False,
                        context="another producer passed"), held),
        "incident": (incident, held),
    }
    results = {}
    for label, (case, expected) in cases.items():
        actual = decide(case)
        require(actual == expected, label)
        results[label] = dict(zip(("H", "R", "E", "A"), actual, strict=True))
    for obligation in sorted(ORIGINAL):
        require(decide(Case(original=ORIGINAL - {obligation}))[0] == "UNCONFIRMED", obligation)
    require(decide(replace(incident, original=ORIGINAL)) == held, "claim contradicts release")
    require(decide(replace(fresh, quarantine_excluded=False, retained_claim=True,
                           context="lock available")) == review, "quarantined path after recovery")
    require(decide(Case(original=ORIGINAL))[3] == HOLD, "history alone")
    require(decide(Case(owner_route=True))[1] == OWNER, "original authority")
    require(decide(replace(recovered, accepted=True)) == eligible, "accepted owner settlement")
    require(decide(replace(fresh, matched=False)) == incomplete, "unmatched environment")
    require(decide(replace(fresh, reservations="conflict")) == incomplete, "conflicting reservation")
    for field in ("accepted", "preserved", "quarantine_excluded"):
        require(decide(replace(fresh, **{field: False})) == review, field)
    return results


if __name__ == "__main__":
    print(json.dumps(check(Path(sys.argv[1])), indent=2))
