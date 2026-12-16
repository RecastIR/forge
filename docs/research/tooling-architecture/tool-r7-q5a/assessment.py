"""Single entry for verification of an already frozen profile, including all controls."""
from collections import Counter
from pathlib import Path
import shutil
import tempfile

import owners
from origins import check, encode, sha
from reader import Discrepancies, Verifier
from strict import Rejected, bundle


def verdict(profile, *, accepted=False, complete=False, semantic="unassessed", settlement="unknown",
            discrepancies=(), **details):
    return dict(schema="q5a-verdict-v1", profile=profile, accepted=accepted, semantic=semantic,
                completeness="complete" if complete else "incomplete", settlement=settlement,
                capacity="unassessed", qualification="denied", claim_clearance=False, authority="none",
                scope="retained generations" if profile == "history" else "declared synthetic obligations only",
                discrepancies=list(discrepancies), **details)


class Assessment:
    """Discard only a successful or test-verified private working copy."""
    def __init__(self, work, folder, guard):
        self.work, self.folder, self.guard = work, folder, guard
        self.index = work.index()

    def verify(self, path, *, export=None):
        # The test writer gets the projection to construct a controlled
        # submission. It cannot change our expectation between twins.
        check(self.work.index()["commitment"] == self.index["commitment"], "mutated expectation")
        for row in self.work.rows.values():
            for artifact in row["artifacts"]:
                raw = self.work.artifacts[artifact["path"]]
                check(len(raw) == artifact["size"] and sha(raw) == artifact["sha256"],
                      "mutated expected product "+row["id"])
        verifier = Verifier(self.work)
        snapshot = Path(tempfile.mkdtemp(dir=self.guard.root, prefix="readback-"))
        self.temporary = snapshot
        profile = self.work.name
        try:
            with bundle(path) as root:
                journal, sizes = verifier.read(root, snapshot)
            reports = {}
            decisions = owners.validate(self.work, self.folder, snapshot, verifier.watchdogs,
                                        verifier.lock_order, reports, verifier.blocked)
        except Rejected as error:
            return verdict(profile, discrepancies=[error.record])
        except Discrepancies as error:
            return verdict(profile, discrepancies=error.findings, missing=error.missing)
        if export:
            export(journal, sizes, reports, verifier.blocked)
        passed = not verifier.failures
        outcomes = Counter("not-started" if rid in verifier.blocked else r["expect"]["outcome"]
                           for rid, r in self.work.rows.items())
        for failure in verifier.failures:
            outcomes[failure["expected"]] -= 1
            outcomes[failure["observed"]] += 1
        return verdict(profile, accepted=passed, complete=True, semantic="passed" if passed else "failed",
                       settlement="simulated-confirmed", discrepancies=verifier.failures,
                       expectation=self.index["commitment"], occurrences=self.index["rows"],
                       outcomes=dict(outcomes), watchdogs=verifier.watchdogs, kinds=self.index["kinds"], distinct_files=len(sizes),
                       logical_bytes=sum(sizes.values()), file_sizes=sha(encode(sizes)),
                       observations=journal.hashes, bytes_by_section=journal.lengths,
                       archive=dict(size=len(journal.raw), sha256=sha(journal.raw)),
                       owners=decisions, unknowns=self.work.unknowns)

    def release(self):
        self.guard.sample()
        shutil.rmtree(self.temporary)
        self.temporary = None
