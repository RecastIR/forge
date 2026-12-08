"""CPU.3a.1 controls over retained structures, never new semantic observations.

The original v1 controls remain in the unmodified receipts and producer. These
controls exercise the supplemental validation policy independently for every
recorded backend. Every rejection must name the invariant the mutation targets;
a different failure is reported separately instead of counted as a success.
"""

import copy
import json

from pilot import canonical, sha256


OBSERVATION_CONTROLS = (
    "incorrect-arithmetic-result", "incorrect-defined-flag",
    "incorrect-register-preservation", "incorrect-memory-readback",
    "missing-probe-execution", "skipped-execution", "incomplete-execution",
    "incorrect-case-association",
)
UNICORN_EXECUTION_CONTROLS = (
    "missing-unicorn-completion", "invalid-unicorn-completion", "invalid-unicorn-instruction-limit",
)


def command(receipt, label):
    return next(row for row in receipt["commands"] if row["label"] == label)


def remove_command(receipt, label):
    receipt["commands"] = [row for row in receipt["commands"] if row["label"] != label]


def flipped_output(text, bit):
    values = text.splitlines()
    values[0] = f"{int(values[0], 16) ^ bit:x}"
    return "\n".join(values) + "\n"


def corrupt_projection(receipt, backend, probe, bit):
    row = receipt["runs"][backend][probe]
    row["stdout"] = flipped_output(row["stdout"], bit)
    if backend != "unicorn":
        # Keep the command/observation relationship valid: this control must
        # exercise the semantic comparator, not merely their stream binding.
        command(receipt, f"{backend}/{probe}")["stdout"] = row["stdout"]


def reference_digest(receipt):
    receipt["reference_identity_sha256"] = sha256(canonical(receipt["reference_identity"]))


def producer_digest(receipt):
    receipt["forge_producer_sha256"] = sha256(
        (json.dumps(receipt["forge_producer"], indent=2) + "\n").encode())


def incompatible_platform(receipt):
    architecture = "x86_64" if receipt["mode"] == "darwin" else "arm64"
    receipt["host"]["machine"] = architecture
    receipt["reference_identity"]["host"]["machine"] = architecture
    if "forge_producer" in receipt:
        receipt["forge_producer"]["host"]["architecture"] = architecture
        for product in receipt["forge_producer"]["products"].values():
            product["arch"] = architecture
        producer_digest(receipt)
    reference_digest(receipt)


def incompatible_llvm(receipt):
    receipt["reference_identity"]["llvm"] = receipt["reference_identity"]["llvm"].replace("23.1.5", "22.1.0")
    command(receipt, "llvm-version")["stdout"] = receipt["reference_identity"]["llvm"]
    receipt["forge_producer"]["llvm_version"] = "22.1.0"
    reference_digest(receipt)
    producer_digest(receipt)


def incompatible_unicorn(receipt):
    receipt["reference_identity"]["version"] = "2.0.1"
    receipt["forge_producer"]["build_tools"]["unicorn"] = "2.0.1"
    reference_digest(receipt)
    producer_digest(receipt)


def run_controls(receipt, validator=None):
    """Return all outcomes, including accepted mutations and wrong rejections.

    ``validator`` accepts one receipt and must perform the supplemental policy.
    The default validates retained structures without fetching or substituting
    historical source objects. The ledger validates provenance separately before
    calling these controls. An invalid starting receipt is never a control pass.
    """
    if validator is None:
        from validate_evidence import validate_completed_receipt
        validator = lambda value: validate_completed_receipt(value, check_sources=False)
    validator(receipt)
    results = []

    def exercise(name, mutate, expected, backend=None):
        altered = copy.deepcopy(receipt)
        mutate(altered)
        row = {"name": name, "scope": "backend" if backend else "capture",
               "expected_reason": expected}
        if backend:
            row["backend"] = backend
        try:
            validator(altered)
        except ValueError as error:
            row["reason"] = str(error)
            row["status"] = "rejected" if expected in str(error) else "rejected-for-unexpected-reason"
        else:
            row.update(status="accepted", reason="mutation unexpectedly satisfied the validation policy")
        results.append(row)

    def not_executed(name, backend, status, reason):
        results.append({"name": name, "scope": "backend", "backend": backend,
                        "status": status, "reason": reason})

    for backend, rows in receipt["runs"].items():
        if rows.get("status") == "unavailable":
            for name in OBSERVATION_CONTROLS:
                not_executed(name, backend, "unavailable", rows["reason"])
            if backend == "unicorn":
                for name in UNICORN_EXECUTION_CONTROLS:
                    not_executed(name, backend, "unavailable", rows["reason"])
            continue
        for name, probe, bit in (
                ("incorrect-arithmetic-result", "cpuq_add8", 1 << 16),
                ("incorrect-defined-flag", "cpuq_add8", 1 << 8),
                ("incorrect-register-preservation", "cpuq_alias8", 1 << 63),
                ("incorrect-memory-readback", "cpuq_memory", 1 << 16)):
            exercise(name, lambda r, p=probe, b=bit: corrupt_projection(r, backend, p, b),
                     "semantic/stream mismatch", backend)
        exercise("missing-probe-execution", lambda r: r["runs"][backend].pop("cpuq_sequence"),
                 "missing or extra executed probe", backend)
        exercise("skipped-execution", lambda r: r["runs"][backend]["cpuq_add8"].update(status="skipped"),
                 "incomplete or skipped execution", backend)
        exercise("incomplete-execution", lambda r: r["runs"][backend]["cpuq_add8"].update(observations=63),
                 "incomplete observation count", backend)
        exercise("incorrect-case-association", lambda r: r["runs"][backend]["cpuq_add8"].update(
            case_sha256=sha256(canonical(next(case for case in r["catalog"] if case["name"] == "cpuq_alias8")))),
            "stale input/case identity", backend)

        if backend == "unicorn":
            exercise("missing-unicorn-completion", lambda r: r["runs"][backend]["cpuq_add8"].pop("boundary_checks"),
                     "execution-binding: Unicorn completion evidence differs", backend)
            exercise("invalid-unicorn-completion", lambda r: r["runs"][backend]["cpuq_add8"].update(
                boundary_checks="RIP unchecked; RSP unchecked"),
                "execution-binding: Unicorn completion evidence differs", backend)
            exercise("invalid-unicorn-instruction-limit", lambda r: r["runs"][backend]["cpuq_add8"].update(
                instruction_limit=99), "execution-binding: Unicorn instruction limit differs", backend)
            continue

        label = f"{backend}/cpuq_add8"
        exercise("missing-execution-command", lambda r: remove_command(r, label),
                 f"execution-binding: missing command: {label}", backend)
        exercise("duplicate-execution-command", lambda r: r["commands"].append(copy.deepcopy(command(r, label))),
                 f"execution-binding: duplicate command: {label}", backend)
        exercise("failed-execution-command", lambda r: command(r, label).update(exit_code=1),
                 f"execution-binding: command did not complete successfully: {label}", backend)
        exercise("skipped-execution-command", lambda r: command(r, label).update(status="timeout"),
                 f"execution-binding: command did not complete successfully: {label}", backend)
        exercise("incomplete-execution-command", lambda r: command(r, label).pop("exit_code"),
                 f"execution-binding: command did not complete successfully: {label}", backend)
        exercise("incorrect-command-input", lambda r: command(r, label).update(
            stdin=command(r, label)["stdin"].replace("0 0\n", "0 1\n", 1)),
            f"execution-binding: command input differs: {label}", backend)
        exercise("contradictory-command-stdout", lambda r: command(r, label).update(
            stdout=flipped_output(command(r, label)["stdout"], 1)),
            f"execution-binding: command output differs: {label}", backend)
        exercise("contradictory-command-stderr", lambda r: command(r, label).update(stderr="unexpected stderr\n"),
                 f"execution-binding: command output differs: {label}", backend)

        if backend == "native-windows-x64":
            reason = "Windows executes the paired DLL through a Python worker; no executable is built in this capture."
            for name in ("missing-generated-artifact-identity", "missing-build-stage", "failed-build-stage"):
                not_executed(name, backend, "non-applicable", reason)
            exercise("missing-paired-dll-identity", lambda r: r.pop("image_sha256"),
                     "missing paired-container image identity", backend)
            continue

        if backend.startswith("forge-"):
            artifact = "cpuq_add8" + backend
            build = f"codegen/{backend}/cpuq_add8"
        else:
            artifact = "cpuq_add8"
            build = "link-reference/cpuq_add8"
        exercise("missing-generated-artifact-identity", lambda r: r["artifact_sha256"].pop(artifact),
                 f"execution-binding: missing or invalid artifact identity: {artifact}", backend)
        exercise("missing-build-stage", lambda r: remove_command(r, build),
                 f"execution-binding: missing command: {build}", backend)
        exercise("failed-build-stage", lambda r: command(r, build).update(exit_code=1),
                 f"execution-binding: command did not complete successfully: {build}", backend)
        if backend.startswith("forge-"):
            other = "forge-o2" if backend == "forge-baseline" else "forge-baseline"
            exercise("optimization-execution-substitution", lambda r: command(r, label).update(
                argv=copy.deepcopy(command(r, f"{other}/cpuq_add8")["argv"])),
                f"execution-binding: command arguments differ: {label}", backend)

    def change_definedness(value):
        value["catalog"][0]["architectural_flags_observed"] = "0x0"
        value["catalog_sha256"] = sha256(canonical(value["catalog"]))

    exercise("incorrect-definedness-mask", change_definedness, "case definitions or definedness mask changed")
    exercise("stale-reference-digest", lambda r: r["reference_identity"].update(control_note="unrecomputed"),
             "stale reference identity")
    exercise("stale-producer-digest", lambda r: r["source_files"].update(
        {"docs/research/guest-instruction-qualification/pilot.py": "0" * 64}), "stale producer identity")

    def change_backend(value):
        value["reference_identity"]["backend"] = "incompatible-reference-backend"
        reference_digest(value)

    exercise("incompatible-reference-backend", change_backend, "applicability: reference backend differs")
    exercise("incompatible-native-platform", incompatible_platform, "applicability: native platform differs")
    if receipt["mode"] == "darwin":
        exercise("incorrect-generated-source-digest", lambda r: r["artifact_sha256"].update({"coff.s": "1" * 64}),
                 "execution-binding: generated COFF assembly differs from producer source")
        exercise("digest-consistent-incompatible-llvm", incompatible_llvm,
                 "applicability: LLVM version requires 23.1.5")

        def change_model(value):
            value["reference_identity"]["unicorn_cpu_model_policy"] = "explicit incompatible model"
            reference_digest(value)

        if receipt["runs"]["unicorn"].get("status") == "unavailable":
            for name in ("digest-consistent-incompatible-unicorn", "digest-consistent-incompatible-unicorn-model"):
                results.append({"name": name, "scope": "capture", "status": "unavailable",
                                "reason": receipt["runs"]["unicorn"]["reason"]})
        else:
            exercise("digest-consistent-incompatible-unicorn", incompatible_unicorn,
                     "applicability: Unicorn version requires 2.1.4")
            exercise("digest-consistent-incompatible-unicorn-model", change_model,
                     "applicability: Unicorn core/model policy differs")

        def change_optimization(value):
            row = command(value, "verify-and-O2/cpuq_add8")
            row["argv"] = [arg.replace("default<O2>", "default<O1>") for arg in row["argv"]]

        exercise("inconsistent-optimization-profile", change_optimization,
                 "optimization-profile: command arguments differ: verify-and-O2/cpuq_add8")
    return results


def summarize_controls(records):
    """Count mutation executions separately from control types and observations."""
    executed = [row for row in records if row["status"] not in ("unavailable", "non-applicable")]
    return {
        "unique_control_types": len({row["name"] for row in records}),
        "backend_control_executions": sum(row["scope"] == "backend" for row in executed),
        "capture_control_executions": sum(row["scope"] == "capture" for row in executed),
        "rejected_mutations": sum(row["status"] == "rejected" for row in executed),
        "unexpectedly_accepted_mutations": sum(row["status"] == "accepted" for row in executed),
        "unexpected_rejections": sum(row["status"] == "rejected-for-unexpected-reason" for row in executed),
        "unavailable_controls": sum(row["status"] == "unavailable" for row in records),
        "non_applicable_controls": sum(row["status"] == "non-applicable" for row in records),
        "additional_semantic_observations": 0,
    }
