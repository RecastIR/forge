"""Authoritative FS.1 capture inventory and retained hosted-provenance binding.

This module checks the ledger before a receipt can contribute historical or
native-profile qualification. It never executes a fixture, contacts GitHub, or
rewrites a receipt. Command/semantic validation remains a separate layer.
"""

import copy
import json
from pathlib import Path, PurePosixPath
import re
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from evidence_revisions import MissingEvidence, MissingHistory, require_commit, sha256  # noqa: E402
from revision import BASELINE  # noqa: E402

SCHEMA = "forge-fs-captures-v1"
HOSTED_FIELDS = {
    "GITHUB_JOB", "GITHUB_REPOSITORY", "GITHUB_RUN_ATTEMPT", "GITHUB_RUN_ID",
    "GITHUB_SHA", "ImageOS", "ImageVersion", "RUNNER_ARCH", "RUNNER_OS",
}
HOSTED_LINKS = {
    "job_id", "artifact_id", "artifact_sha256", "run_url", "workflow",
    "workflow_source_revision", "workflow_sha256",
}
SETUP_FIELDS = {"image_setup_log", "image_setup_log_sha256", "image_setup_outcome"}
ENTRY_FIELDS = {
    "name", "receipt", "receipt_sha256", "source_revision", "kind", "platform", "profile", "status",
}
PROFILES = {
    "normal": ("model", "model", False),
    "lifecycle-causality-v2": ("model", "model", False),
    "windows-ntfs": ("native", "windows", False),
    "linux-portability": ("native", "linux", False),
    "linux-portability-sanitize": ("native", "linux", True),
    "darwin-apfs-default": ("native", "darwin", False),
    "darwin-apfs-sanitize": ("native", "darwin", True),
    "darwin-apfs-case-sensitive": ("native", "darwin", False),
}
OFFLINE_SCOPE = (
    "Retained receipt/run/job/artifact/workflow consistency only. This does not independently "
    "authenticate hosted execution or verify unavailable historical artifact or executable bytes."
)


class InventoryError(ValueError):
    """Contradiction with an explicit rejection layer for corruption controls."""

    def __init__(self, layer, reason):
        self.layer = layer
        super().__init__(f"{layer}: {reason}")


class InventoryMissing(MissingEvidence):
    """A ledger-registered file is missing, rather than successfully qualified."""

    layer = "inventory-membership"


def check(condition, layer, reason):
    if not condition:
        raise InventoryError(layer, reason)


def same(left, right):
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(same(left[k], right[k]) for k in left)
    if isinstance(left, (list, tuple)):
        return len(left) == len(right) and all(same(a, b) for a, b in zip(left, right))
    return left == right


def parse(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            check(key not in result, "inventory-format", f"duplicate JSON key: {key}")
            result[key] = value
        return result

    def invalid(value):
        raise InventoryError("inventory-format", f"non-JSON constant: {value}")

    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)


def digest(value, label):
    check(isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value),
          "inventory-format", f"invalid SHA-256: {label}")
    return value


def evidence_path(value):
    check(isinstance(value, str) and value and "\\" not in value and ":" not in value and "\0" not in value,
          "inventory-path", f"invalid evidence path: {value!r}")
    path = PurePosixPath(value)
    check(not path.is_absolute() and ".." not in path.parts and path.as_posix() == value and
          len(path.parts) >= 3 and path.parts[0] == "evidence",
          "inventory-path", f"path must be canonical and remain inside evidence/: {value!r}")
    return path


def load_files(directory):
    """Read one bounded research inventory; symlinks cannot hide outside evidence."""
    directory = Path(directory).resolve()
    evidence = directory / "evidence"
    if not evidence.is_dir():
        raise InventoryMissing(f"missing evidence directory: {evidence}")
    check(not evidence.is_symlink(), "inventory-path", "evidence directory is a symlink")
    result = {}
    for path in sorted(evidence.rglob("*")):
        check(not path.is_symlink(), "inventory-path", f"symlink in evidence inventory: {path}")
        if path.is_file():
            name = path.relative_to(directory).as_posix()
            evidence_path(name)
            check(path.resolve().is_relative_to(evidence.resolve()), "inventory-path",
                  f"evidence path escapes intended directory: {name}")
            result[name] = path.read_bytes()
    return result


class _HistoricalSources:
    """Cache immutable Git reads within one validation/control run."""

    def __init__(self, history):
        self.history = history
        self._workflows = {}
        self._events = {}

    def workflow(self, revision, path):
        key = (revision, path)
        if key not in self._workflows:
            self._workflows[key] = self.history.read(revision, path)
        return self._workflows[key]

    def event_graph(self, event, producer, workflow, workflow_digest):
        key = (event, producer, workflow, workflow_digest)
        if key in self._events:
            return self._events[key]
        try:
            self.history.commit(event)
        except MissingHistory:
            result = "unavailable historical event object; graph relationship not independently checked"
            self._events[key] = result
            return result
        if event == producer:
            relationship = "event directly names producer"
        else:
            parents = self.history._git("show", "-s", "--format=%P", event).stdout.decode().strip().split()
            check(len(parents) == 2 and parents[1] == producer, "hosted-binding",
                  "synthetic merge event does not have recorded producer as its second parent")
            relationship = "synthetic merge directly retains producer as its second parent"
        check(sha256(self.workflow(event, workflow)) == workflow_digest, "hosted-binding",
              "event workflow bytes disagree with recorded producer workflow")
        result = relationship + "; event workflow bytes verified"
        self._events[key] = result
        return result


def _profile(entry, receipt):
    label = entry["profile"]
    check(label in PROFILES, "inventory-binding", f"unknown qualification profile: {label}")
    expected = PROFILES[label]
    actual = (receipt.get("kind"), receipt.get("platform"), receipt.get("sanitized"))
    check(same(actual, expected), "inventory-binding", "profile disagrees with capture kind/platform/instrumentation")
    if receipt["status"] != "passed":
        return
    observations = receipt.get("observations")
    check(isinstance(observations, dict), "inventory-binding", "passed profile lacks observations")
    if entry["kind"] == "model":
        schema = "forge-fs-model-v2" if label == "lifecycle-causality-v2" else "forge-fs-model-v1"
        check(observations.get("schema") == schema, "inventory-binding", "model profile does not match observation schema")
        return
    env = observations.get("environment", {})
    check(isinstance(env, dict) and isinstance(env.get("filesystem"), str),
          "inventory-binding", "native profile lacks filesystem environment")
    if entry["platform"] == "windows":
        check(env["filesystem"].upper() == "NTFS", "inventory-binding", "Windows NTFS profile names another filesystem")
    elif entry["platform"] == "darwin":
        check(env["filesystem"].lower() == "apfs", "inventory-binding", "Darwin APFS profile names another filesystem")
        scenarios = observations.get("scenarios")
        check(isinstance(scenarios, list) and all(isinstance(row, dict) for row in scenarios),
              "inventory-binding", "APFS profile lacks scenario inventory")
        rows = [row for row in scenarios if row.get("id") == "FS-Q05"]
        check(len(rows) == 1, "inventory-binding", "APFS profile lacks unique case characterization")
        facts = rows[0].get("observations")
        check(isinstance(facts, dict) and isinstance(facts.get("case_lookup"), dict),
              "inventory-binding", "APFS profile lacks case lookup observations")
        value = facts["case_lookup"].get("return")
        check(type(value) is int, "inventory-binding", "APFS profile lacks case lookup result")
        check((value < 0) == (label == "darwin-apfs-case-sensitive"), "inventory-binding",
              "APFS named case profile contradicts observed lookup")


def _hosted(entry, receipt, sources, files):
    recorded = receipt.get("hosted")
    check(isinstance(recorded, dict) and recorded.keys() == HOSTED_FIELDS and
          all(isinstance(value, str) for value in recorded.values()), "hosted-binding",
          "receipt hosted environment does not match the recorded producer contract")
    hosted = entry.get("hosted", {})
    check(isinstance(hosted, dict), "hosted-binding", "ledger hosted metadata must be an object")
    if not recorded["GITHUB_RUN_ID"]:
        check(not any(recorded.values()), "hosted-binding", "partial hosted identity cannot qualify as a local capture")
        check(not hosted or same(hosted, recorded), "hosted-binding", "local capture carries unsupported hosted claims")
        return {"execution": "local", "scope": "Local committed capture; no hosted execution attestation."}, set()

    keys = hosted.keys()
    check(HOSTED_FIELDS | HOSTED_LINKS <= keys <= HOSTED_FIELDS | HOSTED_LINKS | SETUP_FIELDS,
          "hosted-binding", "missing or unsupported hosted ledger metadata")
    check(not (keys & SETUP_FIELDS) or SETUP_FIELDS <= keys, "hosted-binding", "incomplete image-setup metadata")
    for key in HOSTED_FIELDS:
        check(hosted.get(key) == recorded[key] and recorded[key], "hosted-binding",
              f"ledger and receipt hosted identity disagree: {key}")
    check(recorded["GITHUB_REPOSITORY"] == "RecastIR/forge", "hosted-binding", "unexpected hosted repository")
    for key in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT"):
        check(re.fullmatch(r"[1-9][0-9]*", recorded[key]), "hosted-binding", f"invalid hosted identifier: {key}")
    for key in ("job_id", "artifact_id"):
        check(type(hosted[key]) is int and hosted[key] > 0, "hosted-binding", f"invalid hosted identifier: {key}")
    artifact_digest = digest(hosted["artifact_sha256"], "artifact")
    event = require_commit(recorded["GITHUB_SHA"], "workflow event revision")
    check(hosted["run_url"] == f"https://github.com/RecastIR/forge/actions/runs/{recorded['GITHUB_RUN_ID']}",
          "hosted-binding", "run URL does not bind recorded repository/run")
    check(hosted["workflow_source_revision"] == entry["source_revision"], "hosted-binding",
          "workflow source revision differs from recorded producer")
    workflow = hosted["workflow"]
    check(isinstance(workflow, str) and re.fullmatch(r"\.github/workflows/[a-zA-Z0-9_.-]+\.ya?ml", workflow),
          "hosted-binding", "invalid workflow source path")
    workflow_digest = digest(hosted["workflow_sha256"], "workflow")
    source = sources.workflow(entry["source_revision"], workflow)
    check(sha256(source) == workflow_digest, "hosted-binding", "historical workflow source SHA-256 differs")
    text = source.decode()
    job = recorded["GITHUB_JOB"]
    check(re.fullmatch(r"[a-zA-Z0-9_-]+", job), "hosted-binding", "invalid workflow job name")
    # These retained recipes use ordinary two-space job mappings, not YAML
    # anchors or generated workflows. Unknown layouts need a reviewed contract.
    block = re.search(r"(?ms)^  " + re.escape(job) + r":[ \t]*\n(.*?)(?=^  [a-zA-Z0-9_-]+:[ \t]*(?:\n|$)|\Z)", text)
    check(block is not None, "hosted-binding", "recorded job does not occur in historical workflow")
    job_source = block.group(1)
    check("--profile " + entry["profile"] in job_source and
          "docs/research/guest-filesystem-qualification/capture/main.go" in job_source,
          "hosted-binding", "selected workflow job does not invoke the recorded capture profile")
    check("github.event.pull_request.head.sha" in job_source,
          "hosted-binding", "selected workflow job lacks exact producer checkout contract")
    artifact_name = {"windows": "fs1-windows", "darwin": "fs1-darwin"}.get(entry["platform"])
    check(artifact_name and len(re.findall(r"(?m)^          name: " + re.escape(artifact_name) + r"[ \t]*$", job_source)) == 1,
          "hosted-binding", "selected workflow job lacks its unique FS.1 capture artifact")
    check((recorded["RUNNER_OS"], recorded["RUNNER_ARCH"]) ==
          ({"windows": ("Windows", "X64"), "darwin": ("macOS", "ARM64")}.get(entry["platform"])),
          "hosted-binding", "hosted runner disagrees with native platform/profile")
    graph = sources.event_graph(event, entry["source_revision"], workflow, workflow_digest)
    binding = {"execution": "hosted", "workflow_source": "verified against historical Git bytes",
               "event_graph": graph, "artifact_sha256": artifact_digest,
               "artifact_name_from_workflow": artifact_name, "scope": OFFLINE_SCOPE}
    setup_paths = set()
    if SETUP_FIELDS <= keys:
        name = hosted["image_setup_log"]
        evidence_path(name)
        check(name.endswith("/apfs-image.log") and entry["platform"] == "darwin", "hosted-binding", "invalid image-setup log association")
        if name not in files:
            raise InventoryMissing(f"missing registered image-setup log: {name}")
        raw = files[name]
        check(sha256(raw) == digest(hosted["image_setup_log_sha256"], name), "inventory-digest", f"image-setup log SHA-256 differs: {name}")
        outcome = hosted["image_setup_outcome"]
        check(isinstance(outcome, str) and outcome, "hosted-binding", "image-setup outcome is missing")
        failed = b"hdiutil: create failed - Invalid argument" in raw
        if failed:
            check(b"+ hdiutil attach " not in raw and "no image attached" in outcome,
                  "hosted-binding", "failed image setup incorrectly claims an attached image")
            classification = "failed setup; no completed case-sensitive capture"
        else:
            check(b"ejected." in raw and "detach" in outcome, "hosted-binding", "successful image setup lacks retained detach outcome")
            classification = "successful setup and detach; separate from fixture qualification"
        check(not (entry["profile"] == "darwin-apfs-case-sensitive" and failed), "hosted-binding",
              "case-sensitive capture is bound to failed image setup")
        binding["image_setup"] = {"path": name, "classification": classification}
        setup_paths.add(name)
    return binding, setup_paths


def _bind_group(groups, key, value, reason):
    if key in groups:
        check(same(groups[key], value), "hosted-binding", reason)
    else:
        groups[key] = value


def _validate(directory, history, ledger, files, sources):
    check(isinstance(ledger, dict) and ledger.keys() == {"schema", "audited_baseline", "captures"},
          "inventory-format", "ledger requires the supported versioned envelope")
    check(ledger["schema"] == SCHEMA and ledger["audited_baseline"] == BASELINE,
          "inventory-format", "unknown ledger schema or changed production audit baseline")
    history.commit(BASELINE)
    entries = ledger["captures"]
    check(isinstance(entries, list) and entries, "inventory-format", "capture inventory must be a nonempty list")
    names, receipts, receipt_digests, raws, setup_paths = set(), set(), set(), set(), set()
    runs, jobs, job_names, artifacts, job_artifacts, setups = {}, {}, {}, {}, {}, {}
    output = []
    for entry in entries:
        check(isinstance(entry, dict) and ENTRY_FIELDS <= entry.keys() <=
              ENTRY_FIELDS | {"raw", "raw_sha256", "hosted", "reason"},
              "inventory-format", "invalid capture entry fields")
        name = entry["name"]
        check(isinstance(name, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", name),
              "inventory-format", "invalid capture name")
        check(name not in names, "inventory-membership", f"duplicate capture identity: {name}")
        names.add(name)
        path = entry["receipt"]
        evidence_path(path)
        check(path not in receipts, "inventory-membership", f"duplicate receipt path: {path}")
        check(path == f"evidence/{name}/receipt.json", "inventory-binding", "receipt path is not bound to capture identity")
        receipts.add(path)
        if path not in files:
            raise InventoryMissing(f"missing registered receipt: {path}")
        raw_receipt = files[path]
        receipt_digest = digest(entry["receipt_sha256"], path)
        check(sha256(raw_receipt) == receipt_digest, "inventory-digest", f"receipt SHA-256 differs: {path}")
        check(receipt_digest not in receipt_digests, "inventory-membership", "same receipt registered under multiple capture identities")
        receipt_digests.add(receipt_digest)
        receipt = parse(raw_receipt)
        check(isinstance(receipt, dict), "inventory-format", "receipt must be an object")
        for field in ("kind", "platform", "profile", "status"):
            check(same(entry[field], receipt.get(field)), "inventory-binding", f"ledger/receipt {field} disagree: {name}")
        revision = require_commit(entry["source_revision"], "ledger producer")
        check(revision == receipt.get("expected_source_revision"), "inventory-binding", "ledger/receipt producer revision disagree")
        check(history.is_ancestor(BASELINE, revision), "inventory-binding", "producer does not descend from audit baseline")
        identity = receipt.get("identity")
        if identity is not None:
            check(isinstance(identity, dict) and identity.get("source_revision") == revision,
                  "inventory-binding", "receipt actual source identity disagrees with ledger producer")
        check(entry["status"] in ("passed", "failed"), "inventory-binding", "unknown recorded capture outcome")
        if entry["status"] == "failed":
            check(isinstance(entry.get("reason"), str) and entry["reason"] == receipt.get("failure") and entry["reason"],
                  "inventory-binding", "failed capture reason differs or is missing")
        else:
            check("reason" not in entry and "failure" not in receipt, "inventory-binding", "passed capture carries a failure outcome")
        has_raw = "raw" in entry
        check(has_raw == ("raw_sha256" in entry) == ("raw_sha256" in receipt),
              "inventory-binding", "raw inventory and receipt identity disagree")
        check(has_raw or entry["status"] == "failed", "inventory-binding", "successful capture lacks raw observations")
        if has_raw:
            raw_path = entry["raw"]
            evidence_path(raw_path)
            check(raw_path not in raws, "inventory-membership", f"duplicate raw observation path: {raw_path}")
            check(raw_path == f"evidence/{name}/raw.json", "inventory-binding", "raw path is not bound to capture identity")
            raws.add(raw_path)
            if raw_path not in files:
                raise InventoryMissing(f"missing registered raw observations: {raw_path}")
            raw_digest = digest(entry["raw_sha256"], raw_path)
            check(sha256(files[raw_path]) == raw_digest, "inventory-digest", f"raw SHA-256 differs: {raw_path}")
            check(raw_digest == receipt["raw_sha256"], "inventory-binding", "ledger/receipt raw SHA-256 disagree")
        _profile(entry, receipt)
        binding, associated_logs = _hosted(entry, receipt, sources, files)
        setup_paths |= associated_logs
        if binding["execution"] == "hosted":
            hosted = entry["hosted"]
            run = (hosted["GITHUB_REPOSITORY"], hosted["GITHUB_RUN_ID"], hosted["GITHUB_RUN_ATTEMPT"])
            run_value = tuple(hosted[key] for key in ("GITHUB_SHA", "workflow", "workflow_source_revision", "workflow_sha256"))
            _bind_group(runs, run, run_value, "same run/attempt has contradictory event/workflow/producer identities")
            job = run + (hosted["GITHUB_JOB"],)
            _bind_group(job_names, job, hosted["job_id"], "same workflow job/attempt has contradictory job IDs")
            _bind_group(jobs, hosted["job_id"], job, "one job ID is attributed to different workflow runs/jobs")
            artifact = run + (hosted["job_id"], hosted["artifact_sha256"])
            _bind_group(artifacts, hosted["artifact_id"], artifact, "one artifact ID has contradictory run/job/digest identities")
            artifact_key = run + (hosted["job_id"], binding["artifact_name_from_workflow"])
            _bind_group(job_artifacts, artifact_key, (hosted["artifact_id"], hosted["artifact_sha256"]),
                        "same workflow job/capture artifact has contradictory artifact IDs/digests")
            for log in associated_logs:
                value = (run, hosted["image_setup_log_sha256"], hosted["image_setup_outcome"])
                _bind_group(setups, log, value, "one setup log has contradictory run/digest/outcome identities")
        output.append({"entry": entry, "path": Path(directory) / path, "receipt": receipt, "binding": binding})
    registered = receipts | raws | setup_paths
    extras = sorted(set(files) - registered)
    check(not extras, "inventory-membership", f"unregistered committed evidence files: {extras}")
    return output


def validate_inventory(directory, history, ledger=None, file_overrides=None):
    """Return all ledger-bound captures; no standalone receipt can enter here.

    Optional in-memory inputs are for focused corruption controls. They are never
    persisted and still pass the full ledger validation path.
    """
    directory = Path(directory).resolve()
    if ledger is None:
        ledger_path = directory / "captures.json"
        check(not ledger_path.is_symlink(), "inventory-path", "authoritative ledger is a symlink")
        if not ledger_path.is_file():
            raise InventoryMissing(f"missing authoritative capture ledger: {ledger_path}")
        ledger = parse(ledger_path.read_bytes())
    files = load_files(directory)
    for path, raw in (file_overrides or {}).items():
        evidence_path(path)
        if raw is None:
            files.pop(path, None)
        else:
            check(isinstance(raw, bytes), "inventory-format", "file override must contain bytes")
            files[path] = raw
    return _validate(directory, history, ledger, files, _HistoricalSources(history))


def inventory_self_check(directory, history):
    """Exercise inventory/provenance failures, checking their intended layer."""
    directory = Path(directory).resolve()
    ledger = parse((directory / "captures.json").read_bytes())
    files = load_files(directory)
    sources = _HistoricalSources(history)
    original = _validate(directory, history, ledger, files, sources)
    results = []

    def negative(name, layer, mutate, envelope=None):
        changed, changed_files = copy.deepcopy(ledger), dict(files)
        mutate(changed["captures"], changed_files)
        if envelope is not None:
            envelope(changed)
        try:
            _validate(directory, history, changed, changed_files, sources)
        except (InventoryError, InventoryMissing) as error:
            check(error.layer == layer, "control", f"{name} rejected by {error.layer}, wanted {layer}")
            results.append({"control": name, "layer": error.layer, "reason": str(error)})
        else:
            raise InventoryError("control", f"corruption accepted: {name}")

    def selected(entries, name):
        return next(entry for entry in entries if entry["name"] == name)

    def receipt_mutation(entry, changed_files, mutate):
        receipt = parse(changed_files[entry["receipt"]])
        mutate(receipt)
        raw = (json.dumps(receipt, indent=2) + "\n").encode()
        changed_files[entry["receipt"]] = raw
        entry["receipt_sha256"] = sha256(raw)

    successful = next(item["entry"]["name"] for item in original if item["receipt"]["status"] == "passed")
    failed = next(item["entry"]["name"] for item in original if item["receipt"]["status"] == "failed")
    for name in (successful, failed):
        negative("FS-N09-missing-" + name, "inventory-membership",
                 lambda entries, data, name=name: data.pop(selected(entries, name)["receipt"]))
    negative("FS-N09-missing-raw-observations", "inventory-membership",
             lambda entries, data: data.pop(selected(entries, successful)["raw"]))
    negative("FS-N10-unregistered-receipt", "inventory-membership",
             lambda entries, data: data.update({"evidence/unregistered/receipt.json": data[entries[0]["receipt"]]}))

    def substitute(entries, data):
        destination, source = entries[:2]
        data[destination["receipt"]] = data[source["receipt"]]
        destination["receipt_sha256"] = sha256(data[destination["receipt"]])

    negative("FS-N11-substituted-capture-coordinated-digest", "inventory-binding", substitute)
    negative("FS-N12-receipt-bytes-with-stale-ledger-digest", "inventory-digest",
             lambda entries, data: data.update({entries[0]["receipt"]: data[entries[0]["receipt"]] + b"\n"}))
    for key, value in (("status", "failed"), ("source_revision", BASELINE), ("platform", "windows")):
        negative("FS-N13-ledger-" + key, "inventory-binding",
                 lambda entries, data, key=key, value=value: selected(entries, successful).update({key: value}))
    negative("FS-N14-duplicate-identity", "inventory-membership",
             lambda entries, data: entries.append(copy.deepcopy(entries[0])))
    negative("FS-N14-duplicate-receipt-path", "inventory-membership",
             lambda entries, data: entries[1].update(receipt=entries[0]["receipt"]))
    negative("FS-N14-duplicate-raw-path", "inventory-membership",
             lambda entries, data: entries[1].update(raw=entries[0]["raw"]))
    negative("FS-N14-unknown-ledger-schema", "inventory-format", lambda entries, data: None,
             envelope=lambda value: value.update(schema="unknown-schema"))
    for path in ("../outside/receipt.json", "/tmp/receipt.json", "evidence/../receipt.json",
                 "evidence\\escape\\receipt.json", "evidence//escape/receipt.json"):
        negative("FS-N14-escaping-or-noncanonical-path-" + path, "inventory-path",
                 lambda entries, data, path=path: entries[0].update(receipt=path))
    native = "darwin-default-5cddc7f"
    for key, value in (("GITHUB_RUN_ID", "123456789"), ("GITHUB_RUN_ATTEMPT", "2"),
                       ("GITHUB_REPOSITORY", "unrelated/repository"), ("GITHUB_JOB", "unrelated"),
                       ("workflow_source_revision", BASELINE), ("workflow_sha256", "0" * 64)):
        negative("FS-N15-hosted-" + key, "hosted-binding",
                 lambda entries, data, key=key, value=value: selected(entries, native)["hosted"].update({key: value}))
    negative("FS-N15-hosted-job-group", "hosted-binding",
             lambda entries, data: selected(entries, native)["hosted"].update(job_id=999999999))
    negative("FS-N15-hosted-artifact-group", "hosted-binding",
             lambda entries, data: selected(entries, native)["hosted"].update(artifact_sha256="0" * 64))
    negative("FS-N15-hosted-artifact-ID-group", "hosted-binding",
             lambda entries, data: selected(entries, native)["hosted"].update(artifact_id=999999999))
    negative("FS-N15-hosted-run-url", "hosted-binding",
             lambda entries, data: selected(entries, native)["hosted"].update(run_url="https://github.com/RecastIR/forge/actions/runs/1"))

    def event_graph(entries, data):
        entry = selected(entries, native)
        entry["hosted"]["GITHUB_SHA"] = BASELINE
        receipt_mutation(entry, data, lambda receipt: receipt["hosted"].update(GITHUB_SHA=BASELINE))

    negative("FS-N15-event-producer-graph-coordinated-digest", "hosted-binding", event_graph)

    def wrong_existing_job(entries, data):
        entry = selected(entries, native)
        entry["hosted"]["GITHUB_JOB"] = "regression-gate"
        receipt_mutation(entry, data, lambda receipt: receipt["hosted"].update(GITHUB_JOB="regression-gate"))

    negative("FS-N15-existing-unrelated-workflow-job-coordinated-digest", "hosted-binding", wrong_existing_job)
    negative("FS-N15-setup-bytes-with-stale-ledger-digest", "inventory-digest",
             lambda entries, data: data.update({selected(entries, native)["hosted"]["image_setup_log"]: b"unrelated setup\n"}))
    with tempfile.TemporaryDirectory(prefix="fs1a-inventory-symlink-") as temporary:
        temporary = Path(temporary)
        (temporary / "evidence").symlink_to(directory / "evidence", target_is_directory=True)
        try:
            load_files(temporary)
        except InventoryError as error:
            check(error.layer == "inventory-path", "control", "symlink rejected by unexpected layer")
            results.append({"control": "FS-N14-escaping-evidence-symlink", "layer": error.layer, "reason": str(error)})
        else:
            raise InventoryError("control", "escaping evidence directory symlink accepted")
    return {"negative_controls": results,
            "positive_controls": ["all-original-success-and-failure-captures", "local-hosted-distinction",
                                  "shared-job-artifact-and-setup-log-identities", "historical-workflow-bytes"],
            "validated_captures": len(original), "offline_scope": OFFLINE_SCOPE}
