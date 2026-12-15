"""Read the v3 inputs with the pinned owners. Never load submitted code or invoke a capture."""
from contextlib import chdir, contextmanager, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys

import claims
from origins import HERE, MIB, PILOT, PINS, check, encode, imports, sha
import pilot_detail
from strict import equal, require


class PinnedHistory:
    """Serve exactly the Git queries bound during hydration, including the real checkout ID."""
    def __init__(self, folder, role):
        self.root = folder/"parent"
        self.subject = PINS[role]
        self.head = (folder/"reader-head").read_text().strip()
        self.index = json.loads((HERE/"pilot-sources.json").read_bytes())
        self.objects = self.index["objects"][role]
        check(self.head != self.subject, "pilot must be a historical subject")

    def commit(self, revision):
        if revision == "HEAD":
            return self.head
        check(revision in (self.subject, self.index["baseline"]), "unexpected pilot revision")
        return revision

    def is_ancestor(self, older, newer):
        check((older, newer) == (self.index["baseline"], self.subject), "unexpected pilot ancestry request")
        return True  # Bound by merge-base at both pins before disabling Git.

    def object_id(self, revision, path):
        check(revision == self.subject, "other pilot object revision")
        return self.objects[path]

    def read(self, revision, path):
        check(revision == self.subject and path in self.index["sources"], "unknown pilot source")
        data = (self.root/path).read_bytes()
        check(sha(data) == self.index["sources"][path], path)
        return data

    def read_many(self, revision, paths, *, allow_missing=False):
        return {path: self.read(revision, path) for path in paths}


@contextmanager
def owners(folder, role):
    with imports(folder/"parent", PILOT):
        import qualification as q
        import qualification_evidence as evidence
        import pilot
        prior = pilot.History, evidence.History
        history = PinnedHistory(folder, role)

        def local(repository):
            check(Path(repository) == history.root, "unexpected pilot checkout")
            return history

        pilot.History = evidence.History = local
        try:
            yield q, pilot
        finally:
            pilot.History, evidence.History = prior


def invoke(q, subject, arm):
    args = ["qualification.py", "--format", "json", "--require-independent-contract", "v3",
            "--target", subject, "--base-ref", "", "--independent-inputs", "pilot/inputs",
            "--independent-receipt", f"pilot/{arm}/receipt.json", "--independent-receipt", "pilot/windows/receipt.json"]
    previous = sys.argv
    sys.argv = args
    try:
        with redirect_stdout(StringIO()) as stdout:
            status = q.main()
        text = stdout.getvalue()
        check(len(text) < 16*MIB, "pilot output size")
        return status, json.loads(text)
    finally:
        sys.argv = previous


def decision(report, status, subject, arm, prepared, receipts):
    control = arm == "control"
    rid = "pilot/"+arm
    equal(2 if control else 0, status, "pilot.exit", rid)
    equal([], report["validation_failures"], "pilot.validation", rid)
    equal([], report["contract_changes_requiring_review"], "pilot.contract", rid)
    metadata = report["evidence"]
    equal([subject, "v3", "v3", prepared, [], control],
          [metadata[key] for key in ("target_revision", "required_independent_contract", "independent_contract",
                                     "independent_inputs_sha256", "missing_independent_configurations", "incomplete")],
          "pilot.provenance", rid)
    captures = metadata["independent_captures"]
    expected = [(receipts[arm], "darwin"), (receipts["windows"], "windows-reference")]
    equal(expected, [(c["receipt_sha256"], c["mode"]) for c in captures], "pilot.captures", rid)
    for record in captures:
        equal("unchanged", record["source_applicability"]["status"], "pilot.sources", rid)
    forms = pilot_detail.projection(report)
    require(len(forms) == 7, "pilot.forms", rid)
    for form in forms:
        cells = form["outcomes"]
        equal("passed", cells["native-windows-x64"]["status"], "pilot.windows", form["case"])
        equal("missing", cells["native-linux-x64"]["status"], "pilot.linux", form["case"])
        for backend in ("unicorn", "forge-baseline", "forge-o2"):
            failed = control and backend == "forge-baseline" and form["case"] == claims.ALIAS
            execution = "failed" if failed else "passed"
            credit = "missing" if control and not failed else execution
            actual = cells[backend]
            equal([execution, credit], [actual["execution_status"], actual["status"]], "pilot.credit", form["case"])
    return dict(synthetic=True, contract="v3", exit=status, incomplete=control, forms=forms)


def delivery(work, pilot):
    data = Path("pilot/inputs/input.json").read_bytes()
    summary = json.loads(Path("pilot/inputs/receipt.json").read_bytes())
    equal([sha(data), "prepared"], [summary["input_sha256"], summary["status"]], "pilot.inputs", "pilot/inputs")
    inputs = json.loads(data)
    equal(inputs["commands"], summary["commands"], "pilot.setup", "pilot/inputs")
    equal({**inputs["artifact_sha256"], "input.json": sha(data)}, summary["artifact_sha256"],
          "pilot.files", "pilot/inputs")
    digests = {}
    for role in (*pilot_detail.ARMS, "windows"):
        lane = "pilot/"+role
        raw = Path(lane+"/receipt.json").read_bytes()
        receipt = json.loads(raw)
        if role != "windows":
            equal(sha(Path("dev/products/forge").read_bytes()), receipt["forge_sha256"], "pilot.forge", lane)
        if role == "control":
            pilot.validate_independence_control(receipt)
        spec = work.tallies["pilot"]["captures"][role]
        equal(spec["receipt"], sha(raw), "pilot.receipt", lane)
        digests[role] = sha(raw)
    return sha(data), digests


def validate(work, folder, snapshot, reports):
    """Run the original Python entry point, including the real exit-2 decision, on reopened data."""
    with owners(folder, work.subject) as (q, pilot), chdir(snapshot):
        inputs, digests = delivery(work, pilot)
        results = {}
        for arm, name in zip(pilot_detail.ARMS, claims.REPORTS[:2], strict=True):
            subject = PINS[work.subject]
            status, report = invoke(q, subject, arm)
            actual = decision(report, status, subject, arm, inputs, digests)
            equal(actual, json.loads((Path("gate")/name).read_bytes()), "pilot.report", arm)
            raw = encode(report)+b"\n"
            reports[name] = raw
            results[arm] = dict(exit=status, bytes=len(raw), sha256=sha(raw), incomplete=actual["incomplete"],
                                forms={f["id"]: f["status"] for f in actual["forms"]})
        return dict(results, inputs=inputs, receipts=digests, authority="none", source="controlled v3")
