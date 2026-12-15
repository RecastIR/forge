"""Version dispatch and historic custody. No observation is a schedule input."""
from origins import BUILD, CRT, NEXT, PARENT, PINS, STOP, TOOL, check

DEV_RUN = "diagnostic-d2006c58-dbe4-47c7-baca-e375cc877c54"
RELEASE_RUN = "D3F98532-DC8B-4814-B6F0-B36143ADD245"
NEGATIVE_RUN = "8D5DB8EA-D402-4EE1-8E79-B6030470F8DC"
FIXTURE = "arithmetic/memory_or32rm"
FIXTURE_ID = "16685765070"
FOLLOW = PARENT + "follow-up/"
WATCH = PARENT + "watchdog-investigation/"
STAGES = FOLLOW + "differential/"
TRIAL = TOOL + "tool-r7-q1a/evidence/"
Q2 = TOOL + "tool-r7-q2a1/evidence/"
QUALIFICATION = "denied"
TRIAL_FILES = ("input.json", "retirement.json", "resources.json", "processes.jsonl.gz")
OBSERVERS = ("first", "cohort")
PROFILE_ROLES = {"console": "products", "corrected": "products", "reviewed": "prior"}


def history(catalogue):
    """Bind each record to an explicit historical context and original byte commitments.

    A missing attempt is never interpreted as attempt 1. 'producer' denotes
    the owner of the measurement, separate from the repository publication.
    """
    records = {}
    roles = catalogue["roles"]

    def identity(role):
        return dict(revision=PINS[role], tree=roles[role]["tree"])

    def binding(role, path):
        return dict(source=role + ":" + path, sha256=catalogue["sha256"][roles[role]["files"][path]])

    def record(key, published, subject, producer, generation, raw, disposition, *, run=None, attempt=None,
               others=(), gaps=()):
        check(key not in records and raw, key)
        records[key] = dict(publication=identity(published), subject=identity(subject), producer=identity(producer),
                            generation=generation, run=run, attempt=attempt, expected=disposition, gaps=list(gaps),
                            qualification=QUALIFICATION, files=[binding(published, path) for path in raw] +
                            [binding(role, path) for role, path in others])

    for n in (2, 3):
        role = "trial" + str(n)
        record(role, "trials", role, role, [f"forge-ctest-trial-v{n}"],
               [TRIAL + "checks.tar.gz", TRIAL + f"v{n}-replay.json"], "partial",
               attempt={"round": 1, "workers": 1}, gaps=["guest unconfirmed", "isolated miniature only"])
    record("q1", "q1publication", "trial2", "trial2", ["forge-ctest-trial-v2"],
           [TOOL + "tool-r7-q1/evidence/controls.json"], "partial",
           gaps=["original process stream discarded", "owner observations only"])
    for n, directory in ((4, "retirement"), (5, "retirement-f1")):
        role = "build" + str(n)
        record(role, role + "record", role, role, [f"forge-build1-native-mechanism-v{n}",
               f"forge-build1-runner-build-v{n-2}"], [BUILD + directory + "/" + name for name in
               ("evidence.tar.gz", "SHA256SUMS", "review.json")], "blocked",
               gaps=["Go verifier not run", "all nine BUILD obligations remain open"])
    record("regression", "q2publication", "q2a1", "q2a1", ["Q2a.1"],
           [Q2 + "regression.json", Q2 + "checks.json", Q2 + "preflight.json"], "failed",
           gaps=["retained nine coverage and four evidence failures", "no rerun or disposition change"])
    record("crt", "crtpublication", "crtlocal", "crtprobe", ["forge.stricmp.native.v1"],
           [CRT + "native/receipts.json", CRT + "native/observations.bin.gz", CRT + "stage1/windows.zip"],
           "reference-only", run="49121648299", attempt=1, gaps=["independent Windows run ID only"])
    record("controls", "controlrecord", "products", "products", ["saved-controls", "omissions"],
           [FOLLOW + "controls.json", FOLLOW + "omissions.json"], "observed",
           gaps=["raw tools and non-published mutant outputs absent"])
    for name, role in PROFILE_ROLES.items():
        record(name, "release", role, role, ["profile-native"], [FOLLOW + name + tail for tail in
               (".jsonl.gz", ".profile.json.gz")] + [FOLLOW + "attribution.json"], "observed",
               gaps=["no full argv, JUnit bytes or settlement chain", "innermost active labels only"])
    record("release", "failurerecord", "release", "products", ["suite-v1", "case-v2"],
           [STAGES + "windows-x64/release/" + path for path in ("suite.json", FIXTURE + "/result.json")] +
           [STAGES + "release.log.txt"], "failed", run=RELEASE_RUN, others=[("watch", WATCH + "original.json")],
           gaps=["private archive and input ZIP not opened", "only one retained result", "no raw retirement stream"])
    record("negative", "failurerecord", "release", "products", ["negative-v1"],
           [STAGES + "negative-tests/suite.json"], "passed", run=NEGATIVE_RUN,
           gaps=["legacy aggregate only", "no Q2a.1 invocation chain"])
    record("pairs", "watch", "products", "watch", ["suite-v1", "case-v2", "serial-control"],
           [WATCH + name for name in ("pairs.jsonl", "plan.json", "summary.json", "static.json")],
           "observed", run="441c3337-03e2-4ebd-a388-9eb5d36ce126",
           gaps=["distinct base, reviewed and corrected subjects", "no replacement credit"])
    record("early", "prior", "early", "early", ["dispatch-summary", "forge.stricmp.native.v1"],
           [PARENT + "dispatch.json", PARENT + "crt.json", PARENT + "validation.md"], "failed",
           gaps=["no original JUnits", "Release and Xcode are not Dev or Sanitize"])
    record("prior-progress", "release", "early", "early", ["progress-summary"], [FOLLOW + "old-progress.json"],
           "incomplete", gaps=["pending occurrence", "no release or root reuse"])
    for i, role in enumerate(OBSERVERS):
        record("focus-" + role, "investigation", "parent", role, ["diagnostic-focus"],
               [STOP + name for name in ("SHA256SUMS", "plan.json", "timings.csv")], "observed",
               others=[(role, STOP + "observe.py")],
               gaps=["producer-specific slots only", "main comparison at main" if i else "first slot only"])
    record("cohort", "investigation", "parent", "cohort", ["diagnostic-ctest"],
           [STOP + path for path in ("SHA256SUMS", "context.json", "plan.json", "evidence/dev.xml.gz",
            "evidence/dev.ctest.log.gz", "evidence/dev.LastTest.log.gz", "evidence/dev.inventory.json.gz",
            "evidence/end.json", "evidence/halted", "evidence/watchdog")], "failed", run=DEV_RUN,
           gaps=["prefix only", "descendants UNCONFIRMED", "treatment, combined and pairs unstarted"])
    record("successor", "acceptance", "jump", "jump_source", ["development"],
           [NEXT + "README.md"], "deferred", others=[("jump", NEXT + path) for path in
           ("tables.csv", "integration.md", "validation.md", "cost.md")],
           gaps=["private inputs not reopened", "comparison and all qualification deferred"])
    return dict(version=1, generations=records)
