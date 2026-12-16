"""Workflow projections for two frozen push/PR diffs and the all-success branch."""
from contextlib import chdir
from hashlib import sha256
import json
from pathlib import Path
import re

import claims
import references
from obligations import logical
from origins import CRT, DIFF, PREFLIGHT, check, encode, imports, sha

CI = ".github/workflows/ci.yml"
WORKFLOW = "parent:" + CI
GATE = "regression-gate"
MAC = ("macos-dev", "macos-sanitize", "macos-presets")
CAPTURE = ("legacy-windows-capture", "wine-query-capture")
FAILURE_ONLY = ("cpu3c-preparation-diagnostics-a1", "windows-diagnostics-a1",
                "native-diagnostics-dev-a1", "native-diagnostics-sanitize-a1")


def analysis(w, folder):
    # The lint owner normally consults the working index. At these pins all
    # paths are regular Git files. Rebuild its input set from the object map.
    root = folder / w.subject
    with imports(root), chdir(root):
        import lint_scope as lint
        import style
        paths = {Path(p) for p in w.sources[w.subject]["files"]}
        units = {p for p in paths if style.native(p) and style.owned(p) and p.suffix in (".c", ".cpp")}
        owners = lint.ownership(units)
        definitions = {p for p in paths if str(p) in lint.DEFINITION_PATHS or p.name == "CMakeLists.txt"
                       or str(p).startswith("conan/profiles/")
                       or (str(p).startswith("cmake/") and p.suffix == ".cmake")}
        inventory = sha256()
        for p in sorted(str(p) for p in paths if any(Path(r) in p.parents for r in style.NATIVE_ROOTS)):
            inventory.update(b"file\0" + p.encode() + b"\0")
        portable = []
        for path, rule in owners.items():
            if isinstance(rule, dict) and rule["classification"] == "portable":
                if lint.input_fingerprint(path, rule["headers"], definitions, inventory.digest()) == rule["sha256"]:
                    portable.append(str(path))
        check(len(owners) == 157 and not portable, "lint scope")
        return dict(units=sorted(map(str, units)), linux=portable, inventory=inventory.hexdigest())


def uploads(text, **variables):
    for block in text.split("uses: actions/upload-artifact@v4")[1:]:
        name = re.search(r"^\s*name:\s*(.+)$", block, re.M)[1]
        name = re.sub(r"\$\{\{ env.FORGE_ARTIFACT_PREFIX }}", "", name)
        name = re.sub(r"\$\{\{ github.run_attempt }}", "1", name)
        for key, value in variables.items():
            name = re.sub(r"\$\{\{ inputs\." + key + " }}", value, name)
        check("$" not in name, name)
        yield name


def workflow(root):
    text = (root / CI).read_text()
    parts = re.split(r"^  ([a-z0-9-]+):\n", text.split("\njobs:\n")[1], flags=re.M)[1:]
    jobs = {}
    artifacts = {}
    for name, body in zip(parts[::2], parts[1::2], strict=True):
        needs = re.search(r"^    needs: (.+)$", body, re.M)
        jobs[name] = dict(needs=needs[1].strip("[]").split(", ") if needs else [],
                          definition=sha(body.encode()), stages=re.findall(r"^ +id: (\S+)", body, re.M))
        sources = [(body, {})]
        for action in ("native-test", "presets-quality", "differential-test"):
            owner = ".github/actions/" + action
            for step in body.split("uses: ./" + owner)[1:]:
                options = dict(re.findall(r"^\s*(preset|stage): (\w+)$", step.split("      - ")[0], re.M))
                sources.append(((root / owner / "action.yml").read_text(), options))
        for script, variables in sources:
            for key in uploads(script, **variables):
                if key in FAILURE_ONLY or key == "quality-analysis-linux":
                    continue
                check(key not in artifacts, key)
                artifacts[key] = name
    check(len(jobs) == 16 and list(jobs) == json.loads((root / PREFLIGHT).read_bytes())["mandatory_jobs"]
          and sorted(jobs[GATE]["needs"]) == sorted(set(jobs) - {GATE}), "jobs")
    # Cross-check a different historical inventory only after the projection.
    prior = json.loads((root / CRT / "hosted/artifact-producers.json").read_bytes())
    check({k: v["job"] for k, v in prior.items()} == artifacts and len(artifacts) == 37, "upload owners")
    claims_order = re.findall(r"--require-qualified (\S+)", text)
    check(claims_order == json.loads((root / PREFLIGHT).read_bytes())["mandatory_selections"], "claim order")
    return jobs, artifacts, claims_order


class Workflow:
    def __init__(self, w, folder, catalogue):
        self.w, self.root = w, folder / "parent"
        self.jobs, artifacts, self.claims = workflow(self.root)
        self.analysis = analysis(w, folder)
        self.active = {k: bool(v["matches"][w.subject]) for k, v in catalogue["filters"].items()}
        on = w.subject == "parent"
        check(self.active == {"legacy": on, "query": on, "scalar": False}, "capture decision")
        self.skips = set() if on else set(CAPTURE)
        self.artifacts = {k: v for k, v in artifacts.items() if on or
                          (v not in CAPTURE and k not in ("termination-inputs", "query-inputs", "abort-inputs"))}
        check(len(self.artifacts) == (37 if on else 30), "selected uploads")
        self.done = {}
        self.uploads = {}
        w.tallies["workflow"] = dict(jobs=list(self.jobs), skipped=sorted(self.skips), selections=self.active,
                                     uploads=self.artifacts, macos_lint=len(self.analysis["units"]), linux_lint=0)

    def begin(self, job):
        w = self.w
        lane = w.lane("workflow", job, producer=job)
        definition = self.jobs[job]
        dependencies = definition["needs"]
        files = {key: value for key, value in self.uploads.items() if self.artifacts[key] in dependencies}
        w.add(lane, "job", job, WORKFLOW, after=[self.done[k] for k in dependencies],
              inputs=dict(definition=definition, upstream=files, conditions=self.active),
              branch="filtered" if job in self.skips else "selected", reviewed=True,
              want=logical(outcome="not-started" if job in self.skips else "observed"))
        return lane

    def finish(self, job, after=()):
        w = self.w
        lane = "workflow/" + job
        if job in self.skips:
            self.done[job] = w.last[lane]
            return
        if after:
            w.add(lane, "job-dependencies", job, WORKFLOW, after=after)
        for name, owner in self.artifacts.items():
            if owner != job:
                continue
            # Synthetic stand-ins bind identity, job, attempt and local products.
            # They do not stand in for an actual hosted archive or GitHub ID.
            body = dict(name=name, producer=w.lanes[lane], id="local/" + name,
                        job=job, head=w.subject, generation="simulated", stage=w.last[lane])
            rid = w.add(lane, "upload", name, WORKFLOW, files=[
                w.file("uploads/" + name + ".json", encode(body) + b"\n")])
            self.uploads[name] = dict(id=rid, sha256=w.rows[rid]["artifacts"][0]["sha256"])
        self.done[job] = w.add(lane, "job-result", job, WORKFLOW, want=logical(dict(outcome="success")))

    def prepare(self, refs):
        w, root = self.w, self.root
        for job in self.jobs:
            if job in (*MAC, *CAPTURE, "windows-integer-reference", "windows-executable-reference", GATE):
                continue
            lane = self.begin(job)
            after = []
            if job == "windows-fixtures":
                after = [list(group.values())[-1] for group in refs.values()]
            elif job == "quality-linux":
                w.add(lane, "lint", "linux", "parent:cmake/lint_scope.py", inputs=self.analysis,
                      branch="no-qualified-units", want=logical(outcome="not-started"))
            elif job.endswith(("-wine", "-windows")):
                if job.startswith("critical-section-"):
                    reference = "critical-section-observations"
                else:
                    reference = "dynamic-tls-windows" if job.startswith("dynamic-") else job
                path = DIFF + "reference/" + reference + ".json"
                doc = json.loads((root / path).read_bytes())
                if reference.startswith("dynamic-"):
                    with imports(root, DIFF + "reference"):
                        import dynamic_tls
                        doc = dynamic_tls.expected_contract(job.split("-")[-1])
                if reference.startswith("critical"):
                    doc = doc[job.split("-")[-1]]
                w.add(lane, "platform-reference", job, "parent:" + path, reference="parent:" + path,
                      want=logical(dict(oracle=sha(encode(doc)), matched=True)))
            self.finish(job, after)
        for job in MAC:
            self.begin(job)

    def complete(self, refs):
        w, root = self.w, self.root
        for job, consumers in zip(MAC, (["release/differential-suite", "negative/controls"],
                                        ["debug/differential-suite"], ["release/ctest", "xcode-release/ctest"]), strict=True):
            lane = "workflow/" + job
            if job == "macos-dev":
                w.add(lane, "capture-selection", job, WORKFLOW, after=[w.last["dev/ctest"]], inputs=self.active)
                references.packages(w, root, lane, self.active)
            elif job == "macos-presets":
                w.add(lane, "lint", "macos", "parent:cmake/lint_scope.py", inputs=self.analysis,
                      after=[w.last["xcode-release/ctest"]], want=logical(dict(full=True, changed_lines=True)))
            self.finish(job, [w.last[x] for x in consumers])

        for job, host in zip(CAPTURE, ("windows", "wine"), strict=True):
            lane = self.begin(job)
            if job not in self.skips:
                if host == "windows":
                    w.add(lane, "sdk-layout", "query", WORKFLOW, want=logical(dict(checked=True)))
                references.capture(w, root, lane, host, self.active["legacy"], self.active["query"])
            self.finish(job)
        for job, host in (("windows-integer-reference", "windows"), ("windows-executable-reference", "wine")):
            lane = self.begin(job)
            if host == "windows":
                references.integer(w, root, lane, refs)
            else:
                references.capture(w, root, lane, host, False, False)
                path = DIFF + "reference/matherr-wine.json"
                w.add(lane, "platform-reference", "matherr-wine", "parent:" + path,
                      want=logical(dict(oracle=sha((root / path).read_bytes()), matched=True)))
            references.standalone(w, root, lane, host)
            references.streams(w, root, lane, host)
            self.finish(job)
        lane = self.begin(GATE)
        claims.reconcile(w, root, lane, self.claims, WORKFLOW)
        self.finish(GATE)
        check(self.uploads.keys() == self.artifacts.keys() and self.done.keys() == self.jobs.keys(), "job coverage")
