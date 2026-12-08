"""Focused IO.1b receipt corruption controls; never mutate retained evidence."""

from copy import deepcopy


def negative_controls(receipt, entry, rewrite):
    controls = []

    def changed(name, expected, mutate, alter_entry=None):
        item, ledger = deepcopy(receipt), deepcopy(entry)
        mutate(item)
        if alter_entry is not None:
            alter_entry(ledger)
        controls.append((name, expected, item, ledger))

    def command(item, label):
        return next(row for row in item["commands"] if row["label"] == label)

    changed("host-bool-integer-confusion", "host:",
            lambda item: item["host"].update(pointer_bytes=True))
    changed("unqualified-race-claim", "commands:",
            lambda item: item["instrumentation"].update(race_detector=True))
    changed("different-executed-binary", "commands:",
            lambda item: command(item, "execute")["argv"].append("--unrelated"))
    changed("normalized-only-corruption", "raw-observations:",
            lambda item: item.update(observations=[]))
    changed("producer-digest-corruption", "historical source identity mismatch",
            lambda item: item["source_files"].update({
                next(path for path in item["source_files"] if path.endswith((".c", ".cpp"))): "0" * 64}))
    changed("runtime-diagnostic-with-zero-exit", "commands:",
            lambda item: command(item, "execute").update(stderr="AddressSanitizer: diagnostic\n"))
    if receipt["profile"] == "sanitize":
        def sanitizer_override(item):
            item["instrumentation"]["environment"]["ASAN_OPTIONS"] = "exitcode=0"
            command(item, "execute")["environment"]["ASAN_OPTIONS"] = "exitcode=0"
        changed("sanitizer-zero-exit-override", "commands:", sanitizer_override)
    if receipt["kind"] == "darwin":
        changed("substituted-sdk-probe", "commands:",
                lambda item: command(item, "darwin-sdk").update(argv=["echo", "unverified"]))
    if receipt.get("hosted", {}).get("GITHUB_RUN_ID"):
        changed("unrelated-workflow-event", "workflow:",
                lambda item: item["hosted"].update(GITHUB_SHA="1" * 40))

    changed("IO-EN18-historical-timeout-changed", "commands:",
            lambda item: command(item, "build").update(timeout_seconds=59))
    for value, name in [(0, "numeric-zero"), ("false", "string-false"), (None, "null")]:
        changed("IO-EN19-malformed-timed-out-" + name, "commands:",
                lambda item, value=value: command(item, "execute").update(timed_out=value))
    changed("IO-EN19-bool-timeout-policy", "commands:",
            lambda item: command(item, "build").update(timeout_seconds=True))
    for value, name in [(-1, "negative"), (True, "boolean"), ("0", "string")]:
        changed("IO-EN20-invalid-elapsed-" + name, "commands:",
                lambda item, value=value: command(item, "execute").update(elapsed_seconds=value))
    changed("IO-EN21-broadened-instrumentation", "commands:",
            lambda item: item["instrumentation"].update(scope="Forge, system libraries, and all paths"))
    for label in ("compiler", "build"):
        changed("IO-EN22-unsupported-environment-" + label, "commands:",
                lambda item, label=label: command(item, label).update(environment={"CXXFLAGS": "-O0"}))
    changed("compiler-probe-nonsense", "commands:",
            lambda item: command(item, "compiler").update(stdout="unrelated executable output",
                                                          stderr=""))
    def substitute_compiler(item):
        item["compiler"] = "unrelated-compiler"
        command(item, "compiler")["argv"][0] = "unrelated-compiler"
        command(item, "build")["argv"][0] = "unrelated-compiler"
    changed("coordinated-compiler-executable-substitution", "commands:", substitute_compiler)
    if receipt["kind"] == "darwin":
        changed("darwin-os-observation-nonsense", "commands:",
                lambda item: command(item, "darwin-os").update(stdout="unrelated OS"))
        changed("darwin-sdk-observation-nonsense", "commands:",
                lambda item: command(item, "darwin-sdk").update(stdout="0.0"))
    changed("IO-EN23-native-model-scope", "receipt-scope:",
            lambda item: item.update(scope="production Forge"))

    if receipt["status"] != "failed":
        return controls

    def raw_only(item):
        observations = deepcopy(item["observations"])
        observations[5]["facts"]["packet_error"] = 995
        replacement = rewrite(item, observations)
        command(item, "execute")["stdout"] = command(replacement, "execute")["stdout"]
        item["stdout_sha256"] = replacement["stdout_sha256"]
    changed("IO-EN01-raw-only", "raw-observations:", raw_only)
    changed("IO-EN01-normalized-only", "raw-observations:",
            lambda item: item["observations"][5]["facts"].update(packet_error=995))
    coordinated = deepcopy(receipt["observations"])
    coordinated[5]["facts"]["packet_error"] = 995
    controls.append(("IO-EN02-coordinated-closure-error", "closure-observation:",
                     rewrite(receipt, coordinated), deepcopy(entry)))
    changed("IO-EN03-raw-digest", "raw-observations:",
            lambda item: item.update(stdout_sha256="0" * 64))
    for field, value in (("system", "Linux"), ("machine", "arm64")):
        changed("IO-EN04-incompatible-" + field, "host:",
                lambda item, field=field, value=value: item["host"].update({field: value}))
    for label in ("build", "execute"):
        changed("IO-EN05-unrelated-target-" + label, "commands:",
                lambda item, label=label: command(item, label)["argv"].append("unrelated-target"))
    changed("IO-EN06-command-outcome", "commands:",
            lambda item: command(item, "execute").update(exit_code=1))
    changed("IO-EN07-wrong-failure-stage", "failure-contract:",
            lambda item: item.update(failure_stage="build"))
    changed("IO-EN08-unrelated-failure-reason", "failure-contract:",
            lambda item: item.update(failure="ValueError: unrelated failure"))
    changed("IO-EN09-promoted-receipt", "capture status differs from ledger",
            lambda item: item.update(status="passed"))
    changed("IO-EN09-coordinated-promotion", "failure-contract:",
            lambda item: item.update(status="passed"),
            lambda ledger: ledger.update(status="passed"))
    renamed = rewrite(receipt, coordinated)
    renamed["status"] = "passed"
    renamed.pop("failure", None)
    renamed.pop("failure_stage", None)
    renamed_entry = {**entry, "name": "renamed-original-predicate-pass",
                     "receipt": "evidence/renamed-original-predicate-pass.json", "status": "passed"}
    controls.append(("IO-EN09-renamed-coordinated-promotion", "failure-contract:",
                     renamed, renamed_entry))
    for stage in ("source-admission", "host-admission", "build", "execute",
                  "output-decoding", "semantic-validation", "unrecognized-stage"):
        changed("unsupported-failure-contract-" + stage, "unsupported historical failure contract",
                lambda item, stage=stage: item.update(failure_stage=stage),
                lambda ledger: ledger.update(name="unregistered-failed-capture",
                                             receipt="evidence/unregistered-failed-capture.json"))
    return controls


def positive_controls(receipt):
    omitted = deepcopy(receipt)
    explicit = deepcopy(receipt)
    for command in omitted["commands"]:
        command.pop("timed_out", None)
    for command in explicit["commands"]:
        command["timed_out"] = False
    controls = [("completed-timeout-omitted", omitted), ("completed-timeout-explicit-false", explicit)]
    if receipt["kind"] == "model":
        varied = deepcopy(receipt)
        compiler = next(row for row in varied["commands"] if row["label"] == "compiler")
        if "(Debian 14.2.0-19)" in compiler["stdout"]:
            replacement = "g++" if varied["compiler"] == "c++" else "c++"
            compiler["stdout"] = compiler["stdout"].replace(varied["compiler"], replacement, 1)
            varied["compiler"] = replacement
            compiler["argv"][0] = replacement
            next(row for row in varied["commands"] if row["label"] == "build")["argv"][0] = replacement
            controls.append(("audited-debian-compiler-alias", varied))
    return controls
