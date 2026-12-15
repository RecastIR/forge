"""Reconcile recovery_contract on the parent, and at the two successor insertions."""
import re

from obligations import logical
from origins import check, sha

UNIT = "tests/unit/recovery.cpp"


def saved(w, lane, method, source):
    owner = w.subject + ":" + UNIT
    tests = source.split("void checkSavedProofLimits(")[1].split("\n    }")[0]
    paths = re.findall(r"fixture\.(\w+)\((\w*)\);", tests)
    for scenario, argument in paths:
        w.add(lane, "saved-frame", scenario, owner, variant=argument, parent=method,
              want=logical(dict(checked=True)))
    limits = re.findall(r'expect\(\{([^}]+)\}(?:, "([^"]+)")?\);', tests)
    for parameters, reason in limits:
        fields = {name: True if value == "true" else int(value)
                  for name, value in re.findall(r"\.(\w+) = (\w+)", parameters)}
        expected = dict(failure=reason, target=None) if reason else dict(
            failure=None, target=dict(slot=0x2000, frameOffset=None if fields.get("direct") else -16))
        w.add(lane, "proof-limit", parameters, owner, inputs=fields, parent=method, want=logical(expected))
    check(len(limits) == 12 and len(paths) == 6, lane)
    if w.subject == "jump":
        edges = re.findall(r"BytePath::(\w+)", re.search(r"for \(auto path : \{(BytePath::[^}]+)", tests)[1])
        check(len(edges) == 5, "byte edge attempts")
        for path in edges:
            w.add(lane, "edge-attempt", path, owner + ":375-434", parent=method, want=logical(dict(
                provisional=True, before_bypassed=path in ("Restore", "Conflict"), after_bypassed=path != "Complete",
                published=path == "Complete", successors=3 if path == "Complete" else None)))


def reconcile(w, folder, preset):
    lane = preset + "/recovery_contract"
    owner = w.subject + ":" + UNIT
    source = (folder / w.subject / UNIT).read_text()
    main = source.split("int main(")[1].split("check(argc == 12,")[1].split("return 0;")[0]
    calls = re.findall(r"^\s+(check\w*)\((.*?);", main, re.DOTALL | re.MULTILINE)
    for name, args in calls:
        detail = " ".join(args.split())
        method = w.add(lane, "recovery", name, owner, inputs=dict(expression=detail),
                       want=logical(dict(all_checks_returned=True)))
        if name == "checkSavedProofLimits":
            saved(w, lane, method, source)
        if name == "checkJumpTable" and '"byte_switch"' in detail:
            groups = [int(n) for n in re.findall(r'\{(\d+), \d+, "MOVSX64rm32"}', detail)]
            check(w.subject == "jump" and sum(groups) == 427, "byte switch unit shape")
            for i in range(2):
                w.add(lane, "recovered", "byte_switch", owner, parent=method, variant=str(i),
                      want=logical(dict(entries=groups)))
    check(sum(name == "checkJumpTable" for name, _ in calls) == 4 + (w.subject == "jump"), lane)
    w.tallies[lane] = dict(main_calls=len(calls), saved_frames=6, proof_limits=12, source=sha(source.encode()))
