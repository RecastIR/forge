"""Historical readback is a separate product. A valid failure record still means failure."""
import json
from pathlib import Path
import tempfile

import application_history
from assessment import verdict
from generations import FIXTURE, STAGES, WATCH, history
from investigation import cohort
from origins import HERE, PINS, check, encode, sha
from strict import Rejected, bundle, digest, equal, fields, parse, require
import tooling_history


def replay(folder, catalogue, parent, scratch):
    check(parent.name == "parent", "historical obligations")
    decisions, samples = tooling_history.trials(folder, scratch)
    for number in (4, 5):
        role = "build"+str(number)
        decisions[role], samples[role] = tooling_history.build(folder, catalogue, number)
    decisions["regression"] = tooling_history.regression(folder)
    decisions["controls"] = application_history.controls(folder)
    decisions.update(application_history.early(folder, parent))
    decisions.update(application_history.stages(folder))
    decisions.update(cohort(folder, catalogue, parent))
    decisions["successor"] = application_history.successor(folder)
    release = folder / "parent" / STAGES / "windows-x64/release" / FIXTURE / "result.json"
    samples["release"] = release.read_bytes()
    later = list(map(json.loads, (folder / "parent" / WATCH / "pairs.jsonl").read_bytes().splitlines()))[2]
    check(later["revision"] == PINS["products"] and later["arm"] == "corrected" and
          later["case"]["fixture_id"] == FIXTURE and later["case"]["status"] == "passed", "later witness")
    samples["pairs"] = encode(later["case"]) + b"\n"
    return decisions, samples


def bindings(catalogue):
    source = history(catalogue)
    check(encode(source) == encode(json.loads((HERE / "historical.json").read_bytes())), "historical freeze")
    return source["generations"]


class History:
    """The trusted role selects the source reader. The archive cannot dispatch code."""
    def __init__(self, folder, catalogue, parent, guard):
        self.folder = folder
        self.catalogue = catalogue
        self.parent = parent
        self.guard = guard
        self.records = bindings(catalogue)

    def read(self, root, scratch):
        raw = root.read("history.json", "history")
        require(raw.endswith(b"\n"), "json.tail", "history")
        data = parse(raw[:-1], "history")
        fields(data, ("version", "records", "sha256"), "historical.keys", "history")
        equal(1, data["version"], "historical.version", "history")
        records = data["records"]
        fields(records, self.records, "historical.roles", "history")
        equal(sha(encode(records)), digest(data["sha256"], "history"), "historical.seal", "history")
        for role, expected in self.records.items():
            item = records[role]
            fields(item, set(expected) | {"sample"}, "historical.fields", role)
            for key in ("generation", "publication", "subject", "producer", "run", "attempt", "files",
                        "expected", "gaps", "qualification"):
                rule = {"files": "source", "expected": "verdict"}.get(key, key)
                equal(expected[key], item[key], "historical."+rule, role)
            for bound in expected["files"]:
                owner, path = bound["source"].split(":", 1)
                equal(bound["sha256"], sha((self.folder / owner / path).read_bytes()), "historical.source", role)
        # Reopen the observations at their owning pins for every admission.
        decisions, samples = replay(self.folder, self.catalogue, self.parent, scratch)
        check(self.records.keys() == decisions.keys(), "missing historical decision")
        views = {}
        for role, item in records.items():
            desc = item["sample"]
            if role in samples:
                fields(desc, ("size", "sha256"), "historical.sample", role)
                sample = root.read(role+".json", role)
                equal(len(sample), desc["size"], "file.size", role)
                equal(sha(sample), digest(desc["sha256"], role), "file.digest", role)
                equal(samples[role], sample, "historical.source", role)
            else:
                equal(None, desc, "historical.sample", role)
            views[role] = dict(verdict=item["expected"], generation=item["generation"], gaps=item["gaps"],
                               observations=decisions[role], qualification="denied")
        root.finish()
        return verdict("history", accepted=True, semantic="failed", settlement="UNCONFIRMED",
                       integrity="verified", historical=views, receipts=sha(raw))

    def verify(self, path):
        try:
            with bundle(path) as root:
                return self.read(root, Path(tempfile.mkdtemp(dir=self.guard.root, prefix="archive-")))
        except Rejected as error:
            return verdict("history", discrepancies=[error.record])
