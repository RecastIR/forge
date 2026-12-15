"""V.0 command construction and recording. There is no live dispatch backend."""
import csv
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from bindings import (SUBJECT, TREE, TOOLS, PRIOR, ROOT, FREEZE, load, require,
                      save, sha, digest, verify_pins)

MIB = 1 << 20
NAMES = {"shared": "shared", "build": "BUILD", "ctest": "R7"}


def table(name):
    with (HERE/name).open() as source:
        return list(csv.DictReader((s for s in source if not s.startswith("#")), delimiter="\t"))


def inventory():
    frozen = load(HERE/"vectors.json")
    rows = table("cases.tsv")
    specs = table("expect.tsv")
    rules = {r["key"]: r for r in specs}
    require(len(specs) == len(rules), "duplicate rule")
    expected = [f"{p}{i:02}.{r}" for p, n, repeats in (("S", 12, 2), ("C", 17, 1), ("T", 10, 2))
                for i in range(1, n+1) for r in range(1, repeats+1)]
    require([r["id"] for r in rows] == expected, "case order")
    planned = {k: [] for k in NAMES}
    charge = dict.fromkeys(NAMES, 0)
    for row in rows:
        phase, case = row["phase"], row["id"]
        require(case == row["case"]+"."+row["repetition"] and row["inputs"] == "inputs.sha256",
                "case binding")
        keys = row["invocations"].split()
        if row["companion"] != "-":
            keys.append(row["companion"])
        for key in keys:
            rule = rules[key]
            name = case+"/"+key
            vec = frozen[name]
            charge[phase] += int(rule["outer_s"])
            planned[phase].append(dict(ID=name, Key=key, Script=rule["script"],
                                       Samples=rule["samples"], Groups=rule["groups"],
                                       Wait=rule["wait"], Seconds=int(rule["outer_s"]),
                                       Cwd=vec["cwd"], Argv=vec["argv"]))
    require([v["ID"] for group in planned.values() for v in group] == list(frozen), "invocations")
    require({v["Key"] for group in planned.values() for v in group} == rules.keys(), "unused rule")
    limits = load(HERE/"oracle.json")["phases"]
    require(sum(limits.values()) == 2700 and limits["custody"] == 300 and
            all(charge[p] <= limits[p] for p in planned), "phase budget")
    return planned, charge


def preparation():
    """Expand nested commands for audit. Never execute a nested command twice."""
    flags = ("-X main.builtSourceDigest="+load(PRIOR/"impact.json")["build_sha256"]+
             " -X main.builtRevision="+SUBJECT+" -X main.builtTree="+TREE+
             " -X main.builtSchemas=forge-build1-native-mechanism-v5/forge-build1-runner-build-v3")
    rows = []

    def add(key, cwd, argv, parent=None):
        rows.append(dict(id=key, cwd=cwd, argv=argv, parent=parent))

    src, prod = "$SRC", "$JOB/producer"
    go, compiler = "$GOROOT/bin/go", "$SEALED/go/bin/go"
    add("bootstrap", src+"/tools/compilation-units",
        [go, "build", "-mod=vendor", "-buildvcs=false", "-o", "$JOB/bootstrap", "."])
    add("prepare", src, ["$JOB/bootstrap", "-root", src, "-prepare-build", prod])
    for name, argv in (("build-revision", ["git", "rev-parse", "HEAD"]),
                       ("build-tree", ["git", "rev-parse", "HEAD^{tree}"]),
                       ("build-source-state", ["git", "status", "--porcelain=v1", "--untracked-files=all"]),
                       ("tool-go", [go, "version"])):
        add(name, src, argv, "prepare")
    add("build-runner", prod+"/inputs/tools/compilation-units",
        ["$ENV", "CGO_ENABLED=0", "GOARCH=arm64", "GOENV=off", "GOFLAGS=", "GOOS=darwin",
         "GOPROXY=off", "GOROOT=$GOROOT", "GOSUMDB=off", "GOTOOLCHAIN=local", "GOWORK=off",
         go, "build", "-buildvcs=false", "-mod=readonly", "-ldflags", flags,
         "-o", prod+"/runner", "."], "prepare")
    add("runner-metadata", src, [go, "version", "-m", prod+"/runner"])
    add("sealed", src, ["$ENTRY", "bootstrap", SUBJECT, "$ARCHIVE"])
    owner = "$SEALED/src/tools"
    boot = ["-mod=readonly", "-trimpath", "-buildvcs=false", "-pgo=off"]
    worker = ["-mod=vendor", "-trimpath", "-buildvcs=false"]
    add("go-version", owner, [compiler, "version"], "sealed")
    add("launcher-list", owner, [compiler, "list", "-deps", *boot, "-f",
        "{{if not .Standard}}{{.ImportPath}}{{end}}", "./ctest-session"], "sealed")
    add("launcher-build", owner, [compiler, "build", *boot, "-ldflags", "-X main.revision="+SUBJECT,
                                  "-o", "$SEALED/owner", "./ctest-session"], "sealed")
    add("launcher-metadata", owner, [compiler, "version", "-m", "$SEALED/owner"], "sealed")
    add("establish", src, ["$ENTRY", "establish", "$SEALED", "$OWNER_SHA"])
    add("version", owner, [compiler, "version"], "establish")
    module = "github.com/RecastIR/forge/tools/"
    for when in ("before", "after"):
        add("bootstrap-"+when, owner, [compiler, "list", "-deps", "-json", *boot,
                                      module+"ctest-session"], "establish")
        add("worker-"+when, src+"/tools", [compiler, "list", "-deps", "-json", *worker,
                                          module+"ctest-junit"], "establish")
        if when == "before":
            add("worker-build", src+"/tools", [compiler, "build", *worker, "-o",
                                               "$STAGE/worker", module+"ctest-junit"], "establish")
            add("selection", src, ["$STAGE/worker", "--provisioning-selection-sha256"], "establish")
    add("worker-metadata", src, [compiler, "version", "-m", "$SEALED/$SESSION/worker"])
    return rows


def admit(manifest, approval, now):
    require(approval is not None, "missing approval")
    require(approval.get("manifest") == digest(manifest), "wrong manifest")
    require(approval.get("from", now+1) <= now < approval.get("until", now), "stale approval")
    require(approval.get("authority") == "recording-only", "invalid authority")
    require(manifest.get("kind") == "synthetic", "unbound physical allocation")
    require(0 <= manifest["developers"] <= 2 and manifest["heavy"] == 1, "capacity")
    require(manifest["isolated"] and manifest["exclusive"], "isolation")
    require(manifest["enforced"], "sampling only")


class Recorder:
    """Elapsed wall and reservations use seconds. All memory is in bytes."""
    def __init__(self):
        self.rows = []
        self.stopped = None

    def offer(self, row, elapsed, phase_left, window, rss=0, scratch=0,
              extra=(0, 0), incident=None):
        require(self.stopped is None, "already stopped")
        reason = incident
        if elapsed >= 2400 or rss >= 1536*MIB or scratch >= 1536*MIB:
            reason = "containment margin"
        elif rss+extra[0] >= 1536*MIB or scratch+extra[1] >= 1536*MIB:
            reason = "insufficient resource reserve"
        elif window > min(phase_left, 2400-elapsed):
            reason = "insufficient time reserve"
        if reason:
            self.stopped = reason
            raise ValueError(reason)
        self.rows.append(row)


def sequence(manifest, approval, recorder, *, split=False):
    admit(manifest, approval, 0)
    for row in preparation():
        if row["id"] == "prepare" and split:
            continue
        if row["parent"] and not (split and row["parent"] == "prepare"):
            continue
        # This is a refusal model. The indivisible five-command operation
        # requires at least 605 seconds even with all other costs set to zero.
        spent = sum(r.get("parent") == "prepare" for r in recorder.rows)*121
        window = 605 if row["id"] == "prepare" else 121 if row["parent"] == "prepare" else 1
        admit(manifest, approval, spent)
        recorder.offer(row, spent, 600-spent, window)


def platform_plan(planned):
    """Record each bounded invocation, including nested writers and Make owners."""
    by_id = load(HERE/"vectors.json")
    output = []
    owners = set()
    for phase, records in planned.items():
        for row in records:
            key, cwd, identity = row["Key"], row["Cwd"], row["ID"]
            # JOB is scoped per owner. A refused operation and its timing
            # companion never borrow the same claim, even with equal templates.
            owner = identity if key in ("acquire", "exit-race") else identity.split("/")[0]
            if phase == "ctest" and owner not in owners:
                owners.add(owner)
                preset = "release" if key == "full" else "dev"
                flags = ('--test-output-size-passed 1048576 --test-output-size-failed 1048576 '
                         f'--output-junit "{cwd}/build/{preset}/required-tests.xml"')
                flags += ' -R "^(cli)$$"' if preset == "release" else " --timeout 900"
                output.append(dict(id=owner+"/make", role="Make", cwd=cwd, executable="/usr/bin/make",
                                   argv=["make","test","PRESET="+preset,"BUILD_TESTING=ON","CTEST_ARGS="+flags],
                                   wait="makeProcess", owner=identity))
            output.append(dict(id=identity, role=phase, cwd=cwd, argv=row["Argv"],
                               mode=by_id[identity]["mode"], limit=row["Seconds"],
                               wait="reservedwait", expected=by_id[identity]["witness"]))
            if key in ("writer","child","survivor","denied-stop"):
                output.append(dict(id=identity+"/writer", role="writer", cwd=cwd,
                                   argv=["$PY","-I","-B","-S","$FIXTURE","writer"],
                                   owner=identity, limit=4))
    return output


def model(manifest, approval, recorder, planned):
    """Only the recorder can receive these descriptors. This is independent of
    the preparation refusal so a blocked allocation cannot erase test coverage.
    """
    limits = load(HERE/"oracle.json")["phases"]
    elapsed = limits["prepare"]
    for phase, rows in planned.items():
        started = elapsed
        for row in rows:
            admit(manifest, approval, elapsed)
            recorder.offer(row, elapsed, limits[phase]-(elapsed-started), row["Seconds"])
            elapsed += row["Seconds"]
        elapsed = started+limits[phase]
    admit(manifest, approval, elapsed)
    recorder.offer({"id":"replay"}, elapsed, limits["replay"], limits["replay"])
    require(elapsed+limits["replay"] == 2400, "custody reserve")


def price(components):
    # Inputs must be independently bounded upper estimates, never RSS samples.
    required = {"owner","monitors","family","compiler","checkout","cache","copies","evidence","replay"}
    require(set(components) == required and
            all(len(pair)==2 and all(type(n) is int and n>=0 for n in pair)
                for pair in components.values()), "incomplete resource envelope")
    rss, scratch = map(sum, zip(*components.values()))
    require(rss <= 2048*MIB and scratch <= 2048*MIB, "hard resource limit")
    require(rss < 1536*MIB and scratch < 1536*MIB, "resource margin")
    return [rss, scratch]


def record(bundle):
    impact = verify_pins()
    allocation = load(HERE/"allocation.json")
    require(allocation["kind"] == "proposal" and allocation["state"] == "blocked" and
            allocation["distribution"] == load(ROOT/"tools/ctest-junit-go-distributions.json") and
            [allocation[k] for k in ("subject","tree","tools","freeze")] == [SUBJECT,TREE,TOOLS,FREEZE]
            and all(v is None for v in allocation["approvals"].values()), "allocation binding")
    planned, charge = inventory()
    maps = load(bundle.parent/"maps.json")
    for k, v in maps.items():
        require(digest(v) == impact["selections"][k]["after_sha256"], "source map")
    inputs = {k: sha((HERE/k).read_bytes()) for k in
              ("inputs.sha256", "fixture.py", "vectors.json", "oracle.json", "cases.tsv",
               "expect.tsv", "platform.go.txt", "build.go.txt", "ctest.go.txt",
               "preparation.go.txt", "preparation.json", "fixture_ctest.py", "controls.py", "observer.py", "driver.py", "verify.py", "bindings.py", "reader.py", "allocation.json")}
    save(bundle/"sources.json", dict(subject=SUBJECT, tree=TREE, tools=TOOLS, freeze=FREEZE,
                                     inputs=inputs, maps=maps, kind="synthetic"))
    manifest = dict(kind="synthetic", developers=2, heavy=1, isolated=True, exclusive=True,
                    enforced=True, inputs=inputs, selection=digest(maps))
    approval = {"manifest":digest(manifest), "from":0, "until":2400, "authority":"recording-only"}
    simulation = Recorder()
    model(manifest, approval, simulation, planned)
    require(len(simulation.rows) == 88, "incomplete recording")
    for phase, rows in planned.items():
        save(bundle/(NAMES[phase]+".in"), rows)
    from observer import witness
    save(bundle/"outside.json", [witness(r["ID"]) for group in planned.values() for r in group])
    save(bundle/"schedule.json", dict(prepare=preparation(), platform=platform_plan(planned), seconds=charge, synthetic=True,
                                      scheduled=61, dispatched=0))


if __name__ == "__main__":
    record(Path(sys.argv[1]))
