"""Offline recovery review. Synthetic facts never replace the published assessment."""
from dataclasses import dataclass, replace
import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("q30", HERE.parent / "tool-r7-q3-0/controls.py")
original = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = original
spec.loader.exec_module(original)
PENDING = "Withhold heavy work pending clearance acceptance."


@dataclass(frozen=True)
class Recovery:
    # Synthetic ordered instants, independent of the host clock.
    target: str = "affected"
    event: str = "host restart"
    authorized_report: bool = True
    platform_record: bool = True
    prior_session: str = "before"
    session: str = "after"
    incident_end: int = 10
    observed_before: int = 20
    new_boot: int = 30
    observed_after: int = 40
    allocation_covered: bool = True
    guest_covered: bool = True
    external_clear: bool = True
    reservations: str = "clear"
    resumed: bool = False
    originals_match: bool = True
    copies_match: bool = True
    markers_intact: bool = True
    excluded: bool = True
    workspace_separate: bool = True
    reviewed: bool = False
    accepted: bool = False


def assess(incident, facts):
    matched = incident.matched and facts.target == "affected"
    boundary = (incident.accessible and matched and facts.authorized_report and
                facts.event == "host restart" and facts.platform_record and
                bool(facts.prior_session and facts.session) and facts.session != facts.prior_session and
                facts.incident_end < facts.observed_before < facts.new_boot < facts.observed_after)
    covered = boundary and facts.allocation_covered and facts.guest_covered
    clear = facts.external_clear and facts.reservations == "clear" and not facts.resumed
    preserved = facts.originals_match and facts.copies_match and facts.markers_intact
    quarantine = covered and clear and preserved and facts.excluded
    ready = quarantine and facts.workspace_separate
    approved = ready and facts.reviewed and facts.accepted
    current = replace(incident, matched=matched, fresh_verified=covered,
                      reservations="clear" if clear else "unresolved", preserved=preserved,
                      quarantine_excluded=facts.excluded and facts.workspace_separate,
                      accepted=approved)
    history, recovery, integrity, admission = original.decide(current)
    if covered and clear and not ready:
        # The older model can establish integrity independently of custody.
        # Q3.0a requires a verified resource disposition as well.
        recovery, integrity = original.UNKNOWN, "NOT ESTABLISHED"
    return dict(H=history, R=recovery, E=integrity, A=admission if approved else PENDING,
                historical_quarantine=quarantine, eligible_for_review=ready)


def check(bundle):
    original.require(original.check(bundle) == json.loads(
        (original.HERE / "evidence/decisions.json").read_bytes()), "original decisions")
    incident = original.retained(bundle)
    good = Recovery()
    accepted = replace(good, reviewed=True, accepted=True)
    held = dict(H="UNCONFIRMED", R=original.UNKNOWN, E="NOT ESTABLISHED", A=PENDING,
                historical_quarantine=False, eligible_for_review=False)
    restart = dict(held, R=original.RECOVER)
    review = dict(held, R=original.NONE, E="ESTABLISHED", historical_quarantine=True,
                  eligible_for_review=True)
    eligible = dict(review, A=original.ELIGIBLE)
    cases = {
        "C01": (good, review),
        "C02": (replace(good, platform_record=False), restart),
        "C03": (replace(good, session="before"), restart),
        "C04": (replace(good, target="other"), held),
        "C05": (replace(good, event="terminal restart"), restart),
        "C06": (replace(good, originals_match=False), held),
        "C07": (replace(good, external_clear=False), held),
        "C08": (replace(good, resumed=True), held),
        "C09": (replace(good, reviewed=True), review),
        "C10": (replace(good, markers_intact=False), held),
        "C11": (replace(accepted, workspace_separate=False), dict(held, historical_quarantine=True)),
        "C12": (replace(good, reviewed=True, accepted=False), review),
        "C13": (accepted, eligible),
        "C14": (replace(accepted, session="another-new-session"), eligible),
    }
    results = {}
    for label, (facts, expected) in cases.items():
        actual = assess(incident, facts)
        original.require(actual == expected, label)
        results[label] = actual
    for change in (dict(new_boot=20), dict(new_boot=9), dict(new_boot=41), dict(session=""),
                   dict(prior_session=""), dict(authorized_report=False), dict(event="application restart"),
                   dict(allocation_covered=False), dict(guest_covered=False)):
        original.require(assess(incident, replace(accepted, **change)) == restart, str(change))
    for change in (dict(copies_match=False), dict(excluded=False), dict(reservations="unknown"),
                   dict(reservations="conflict"), dict(markers_intact=False)):
        original.require(assess(incident, replace(accepted, **change)) == held, str(change))
    original.require(assess(incident, replace(accepted, reviewed=False)) == review, "acceptance alone")
    missing = assess(replace(incident, accessible=False), accepted)
    original.require(missing == dict(held, E="UNAVAILABLE FOR INSPECTION"), "unavailable")
    return results


if __name__ == "__main__":
    print(json.dumps(check(Path(sys.argv[1])), indent=2))
