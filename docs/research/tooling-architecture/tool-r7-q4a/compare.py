"""Compare the two standalone inspections and exercise both local reader paths."""
import copy
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reader
from model import Invalid, canonical, digest, inspect, require, same, sha


def ordinary(view, request, reason):
    snapshot = copy.deepcopy(view)
    actual = reader.transition(snapshot, request, reader.CLEAN, reason)
    same(actual, dict(Ack="", Actions=[], Delivered=False, Issued=False, Read="", Reason=reason,
                      Request=request, Snapshot=sha(view), Witness=""), "ordinary-attempt")
    same(snapshot, view, "ordinary-mutation")


def falsify(trial, trace, plan, where, field, value, diagnostic):
    altered = copy.deepcopy(trace)
    altered[where][-1][field] = value
    try:
        reader.check(trial, altered, plan)
    except Invalid as exc:
        require(str(exc) == diagnostic, "wrong-diagnostic/"+str(exc))
        return
    raise Invalid("accepted-"+field)


def compare(root):
    results = {}
    failures = []
    export = root/"first"
    reader.manifest(export)
    rows = zip(reader.planned(export), reader.rows(export/"traces.gz"),
               reader.rows(export/"writer.gz"), reader.rows(root/"go-inspection.gz"), strict=True)
    for n, ((trial, plan), trace, summary, go) in enumerate(rows, 1):
        identity = trial["Id"]
        view = trace["Recovery"]["Captured"]
        require(go["Id"] == trace["Id"] == identity and go["Digest"] == sha(view), "inspection-input")
        if n <= 2681 and not trial["Follow"]:
            continue
        row = results[identity] = {}

        def check(name, function):
            try:
                function()
                row[name] = "pass"
            except Invalid as exc:
                row[name] = str(exc)
                failures.append([identity, name])

        if n > 2681:
            prefix, why = inspect(view)
            expected = plan["Reason"] if plan["Class"] == "U" else ""
            count = len(trial["Requests"]) - int(bool(expected))
            if identity.startswith("C02-local-"):
                count -= 1
            head = digest(view["Media"]["History"][count])
            row.update(Expected=[expected, count, head], Snapshot=go["Digest"],
                       Go=[go["Reason"], go["Generation"], go["Head"]],
                       Python=[why, len(prefix.decisions), prefix.head])
            for language in ("Go", "Python"):
                if row[language] != row["Expected"]:
                    failures.append([identity, language])
            if identity.startswith("C01-continue-") and identity.endswith(("-84", "-85")):
                check("Deadline", lambda: require(prefix.state["Deadline"] == 84, "resized-window"))

        check("Trace", lambda: same(reader.check(trial, trace, plan), summary, "writer-verdict"))
        if trial["Follow"]:
            req, = trial["Follow"]
            refusal, = plan["Follow"]
            check("Ordinary", lambda: ordinary(view, req, refusal))
        if trial["Follow"] or identity.startswith("C02-local-"):
            where = "Follow" if trial["Follow"] else "Attempts"
            diagnostic = "follow-up-decision" if trial["Follow"] else "publication-or-delivery/"+trial["Requests"][-1]["Tx"]
            for key, value in [("Reason", "busy"), ("Issued", True), ("Delivered", True), ("Actions", ["P/before"])]:
                check("Altered"+key, lambda: falsify(trial, trace, plan, where, key, value, diagnostic))
    require(n == 2737 and len(results) == 61, "correction-inventory")
    (root/"comparisons.json").write_text(canonical(dict(Cases=results, Failures=failures))+"\n")
    print(canonical(dict(Compared=len(results), Failures=failures)))
    require(not failures, "correction-discrepancies")


if __name__ == "__main__":
    compare(Path(sys.argv[1]))
