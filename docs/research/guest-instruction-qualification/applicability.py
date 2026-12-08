"""Applicability of the retained CPU.3a pilot, independent of identity digests.

This is a frozen research profile, not the current project's toolchain policy.
Source integrity and historical producer validation belong to the caller;
execution-stage and artifact relationships belong to execution_evidence.py.
"""

from pathlib import PurePosixPath
import re

from pilot import require


# The audited baseline's cmake/ci_host.py pins this LLVM release/archive. Keeping
# the historical requirement here prevents today's CI policy or a rehashed
# receipt from silently changing the profile being validated.
LLVM_VERSION = "23.1.5"
LLVM_ARCHIVE_SHA256 = "503de30ef90311e0b143623801b19af2250adac6d69faed65ad0051170202e3b"
UNICORN_VERSION = "2.1.4"
UNICORN_CORE_VERSION = [2, 1, 33621247]
UNICORN_MODEL_POLICY = "Unicorn 2.1.4 x86-64 default; no explicit CPU model override"
LLVM_TOOLS = {"llvm-mc", "lld-link", "opt", "llc"}
PLATFORMS = {
    "darwin": ("Darwin", {"arm64"}, "unicorn-and-independent-formulas"),
    "windows-reference": ("Windows", {"amd64", "x86_64"}, "native-windows-x64"),
    "linux-reference": ("Linux", {"x86_64"}, "native-linux-x64"),
}


def command_identity(receipt, label):
    """Read a successful identity query without treating its output as policy."""
    commands = receipt.get("commands")
    require(isinstance(commands, list) and all(isinstance(row, dict) for row in commands),
            "applicability: missing command identity records")
    matches = [row for row in commands if row.get("label") == label]
    require(len(matches) == 1, f"applicability: expected one {label} identity command")
    row = matches[0]
    require(type(row.get("exit_code")) is int and row["exit_code"] == 0 and
            row.get("status", "completed") == "completed" and row.get("stdin") is None and
            isinstance(row.get("stdout"), str) and row["stdout"] and row.get("stderr") == "",
            f"applicability: unsuccessful {label} identity command")
    require(isinstance(row.get("argv"), list) and
            all(isinstance(value, str) and value for value in row["argv"]),
            f"applicability: invalid {label} identity command")
    return row


def validate_platform(receipt):
    mode = receipt.get("mode")
    require(isinstance(mode, str) and mode in PLATFORMS, "applicability: unsupported pilot mode")
    system, machines, backend = PLATFORMS[mode]
    host, reference = receipt.get("host"), receipt.get("reference_identity")
    require(isinstance(host, dict) and isinstance(reference, dict),
            "applicability: missing host or reference identity")
    require(reference.get("backend") == backend, "applicability: reference backend differs")
    reference_host = reference.get("host")
    require(isinstance(reference_host, dict), "applicability: missing reference host identity")
    for recorded in (host, reference_host):
        require(recorded.get("system") == system and
                isinstance(recorded.get("machine"), str) and
                recorded["machine"].lower() in machines,
                "applicability: native platform differs")
    # Repetition within one receipt must agree. Values are never compared across
    # captures or pinned to an OS build, CPU model, or microcode revision.
    require(reference_host == host, "applicability: reference and capture host identities differ")


def validate_darwin(receipt):
    reference = receipt["reference_identity"]
    producer = receipt.get("forge_producer")
    require(isinstance(producer, dict), "applicability: missing Forge Dev producer")
    llvm_command = command_identity(receipt, "llvm-version")
    reported_versions = [reference.get("llvm"), llvm_command["stdout"]]
    require(producer.get("llvm_version") == LLVM_VERSION and
            all(isinstance(value, str) and
                re.findall(r"^\s*LLVM version (\S+)\s*$", value, re.MULTILINE) == [LLVM_VERSION]
                for value in reported_versions),
            "applicability: LLVM version requires 23.1.5")
    require(reference["llvm"] == llvm_command["stdout"],
            "applicability: LLVM identity differs from its recorded version command")
    llvm_argv = llvm_command["argv"]
    require(len(llvm_argv) == 2 and PurePosixPath(llvm_argv[0]).name == "llvm-mc" and
            llvm_argv[1] == "--version", "applicability: LLVM identity command differs")
    require(producer.get("llvm") == LLVM_ARCHIVE_SHA256,
            "applicability: LLVM archive differs from the retained 23.1.5 profile")
    tools = receipt.get("tool_sha256")
    require(isinstance(tools, dict) and set(tools) == LLVM_TOOLS and
            all(isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value)
                for value in tools.values()), "applicability: incomplete LLVM tool identities")

    revision = receipt.get("source_revision")
    require(isinstance(revision, str) and re.fullmatch(r"[0-9a-f]{40}", revision) and
            producer.get("revision") == revision and producer.get("role") == "dev",
            "applicability: Forge Dev producer revision or role differs")
    require(isinstance(producer.get("run_id"), str) and
            re.fullmatch(r"[1-9][0-9]*-[1-9][0-9]*-" + re.escape(revision), producer["run_id"]),
            "applicability: Forge Dev producer run identity differs")
    host, products = producer.get("host"), producer.get("products")
    require(isinstance(host, dict) and isinstance(products, dict) and
            isinstance(products.get("forge"), dict), "applicability: missing Forge native product identity")
    product = products["forge"]
    require(host.get("system") == "Darwin" and host.get("architecture") == "arm64" and
            product.get("arch") == "arm64", "applicability: native platform differs")
    require(isinstance(receipt.get("forge_sha256"), str) and
            re.fullmatch(r"[0-9a-f]{64}", receipt["forge_sha256"]) and
            product.get("sha256") == receipt["forge_sha256"],
            "applicability: Forge native product identity differs")
    versions = [host.get("os"), host.get("sdk"), product.get("minos"), product.get("sdk")]
    require(all(isinstance(value, str) and re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,2}", value)
                for value in versions), "applicability: incomplete native deployment identity")
    os_version, _, minimum, _ = [tuple(map(int, value.split("."))) for value in versions]
    require(minimum + (0,) * (3 - len(minimum)) <= os_version + (0,) * (3 - len(os_version)) and
            product["sdk"] == host["sdk"], "applicability: incompatible native deployment identity")
    compiler = command_identity(receipt, "host-cxx-version")
    sdk = command_identity(receipt, "host-sdk-version")
    require(compiler["argv"] == ["xcrun", "clang++", "--version"] and
            compiler["stdout"].strip() == host.get("compiler") and
            re.search(r"^Target: arm64-apple-darwin[^\s]*$", compiler["stdout"], re.MULTILINE),
            "applicability: native compiler target or identity differs")
    require(sdk["argv"] == ["xcrun", "--sdk", "macosx", "--show-sdk-version"] and
            sdk["stdout"].strip() == host["sdk"], "applicability: native SDK identity differs")

    runs = receipt.get("runs")
    require(isinstance(runs, dict), "applicability: invalid execution configuration inventory")
    rows = runs.get("unicorn", {})
    require(isinstance(rows, dict), "applicability: invalid Unicorn execution identity")
    if rows.get("status") == "unavailable":
        require(set(rows) == {"status", "reason"} and isinstance(rows.get("reason"), str) and rows["reason"],
                "applicability: unavailable Unicorn evidence lacks a reason")
        require(reference.get("version") is None and
                "unicorn_core_version" not in reference and "unicorn_cpu_model_policy" not in reference,
                "applicability: unavailable Unicorn has contradictory execution identity")
        return ["unicorn"]

    require(reference.get("version") == UNICORN_VERSION,
            "applicability: Unicorn version requires 2.1.4")
    core = reference.get("unicorn_core_version")
    require(isinstance(core, list) and all(type(value) is int for value in core) and
            core == UNICORN_CORE_VERSION and reference.get("unicorn_cpu_model_policy") == UNICORN_MODEL_POLICY,
            "applicability: Unicorn core/model policy differs")
    build_tools = producer.get("build_tools")
    require(isinstance(build_tools, dict) and build_tools.get("unicorn") == UNICORN_VERSION,
            "applicability: Unicorn producer package identity differs")
    return []


def validate_applicability(receipt):
    """Check only the compatibility obligations of this original bounded pilot.

    Unavailable Unicorn remains readable and explicitly unqualified; the cohort
    selector must reject it. No identity hash can waive a requirement here.
    """
    validate_platform(receipt)
    mode, reference = receipt["mode"], receipt["reference_identity"]
    unavailable = []
    if mode == "darwin":
        unavailable = validate_darwin(receipt)
    elif mode == "windows-reference":
        version, host = reference.get("version"), receipt["host"]
        require(isinstance(version, list) and len(version) == 4 and
                all(isinstance(value, str) for value in version) and
                version[:2] == [host.get("release"), host.get("version")],
                "applicability: Windows version identity differs")
    else:
        compiler = command_identity(receipt, "reference-compiler")
        require(compiler["argv"] == ["g++", "--version"] and
                reference.get("version") == compiler["stdout"],
                "applicability: Linux compiler identity differs")

    if mode != "linux-reference":
        require(receipt.get("container_profile") == "exe-forge-dll-reference",
                "applicability: required EXE/DLL reference profile differs")
    return {"profile": "cpu3a-retained-pilot.v1",
            "status": "unavailable-reference" if unavailable else "applicable",
            "unavailable_backends": unavailable}


# CPU.3c.1 keeps the functions above frozen. These requirements belong only to
# the explicit v3 capture contract; they never invent queries for v1/v2 evidence.
INDEPENDENT_LLVM_DISTRIBUTION = {
    "archive": "LLVM-23.1.5-macOS-ARM64.tar.zst",
    "sha256": LLVM_ARCHIVE_SHA256,
    "version": LLVM_VERSION,
    "source": "FORGE_LLVM_SHA256",
}


# Reviewed producer identities, not receipt-selected compatibility. Each v2
# entry binds the entire eleven-file source inventory and its contract emitter.
# These are the unchanged run405, run410 and run415 producers, respectively.
# Recognition is independent of Git topology and remains available for hermetic
# retained-record checks. Full source/Git verification is a separate mandatory
# step in the public input validator's default mode and qualification adapter.
_INDEPENDENT_V2_PRODUCERS = {
    "12475c874cb38c1989eff7e08ff950d0c7394bb40586cb0cfa7169f5a21ea27a":
        "bc91555f8031294d2ad91f1f3808c125e5c23b032bd5f25cb9e29c2d72d33b8d",
    "d3759ae9ced7e81331213c1a6e067ad33ce4526c033342e1cb07138ee652c07d":
        "d9db509904242b535e86147a5ba4bb9e7767d40b1a669d659fca078de3025936",
    "472835775d226a4beb4c0f64c557ec3ac88ddb28bf83ce29d5e4afa4b96dabbd":
        "af3d4ef980563fcaf1f40e271438c77a238874a83aed6d3141aa84d056c8573f",
}
# V3 requires the stronger policy regardless of changes in its other verified
# dependencies. The complete pilot emitter is pinned: an unknown changed pilot
# needs an explicit applicability review, never a fallback to either version.
# The entries retain CPU.3c.1 94b5903, CPU.3c.2 and CPU.3c.3's diagnostic emitter.
# Keeping these anchors outside pilot.py avoids a self-referential file digest.
_INDEPENDENT_V3_PILOTS = {
    "8d8a4159ef49625be0a6212135d7692b42074a9f6a8dc90d2259ef4e8a923f14",
    "9982c0fb39eed0828570fe1f59c63efd5910b383380411a29d10b83c8a6b5524",
    "bae048b13c32ecb7e7ad7bd51bc81ae15129d3879e6a70b4a11f950aba3abf0f",
}


def independent_producer_contract(record):
    """Recognize a reviewed source identity; do not infer source authenticity.

    The caller still owns complete source/Git verification. Skipping that replay
    for hermetic controls does not skip these immutable compatibility anchors.
    Schema strings, current files, commit ancestry and recomputed arbitrary
    producer digests cannot choose a contract here.
    """
    from evidence_revisions import MissingEvidence
    from pilot import INDEPENDENT_PRODUCERS, canonical, sha256
    sources = record.get("source_files") if isinstance(record, dict) else None
    require(isinstance(sources, dict) and set(sources) == set(INDEPENDENT_PRODUCERS) and
            all(isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) for value in sources.values()),
            "independent producer contract has an incomplete source identity")
    digest = sha256(canonical(sources))
    require(record.get("producer_sha256") == digest, "independent producer digest differs from contract source identity")
    pilot = sources["docs/research/guest-instruction-qualification/pilot.py"]
    if _INDEPENDENT_V2_PRODUCERS.get(digest) == pilot:
        return "v2"
    if pilot in _INDEPENDENT_V3_PILOTS:
        return "v3"
    raise MissingEvidence("independent producer contract is unavailable: unrecognized reviewed producer source identity")


def validate_independent_contract(provenance, receipt=None, required=None):
    """Bind schemas to the applicable producer before choosing a validator."""
    contract = independent_producer_contract(provenance)
    expected_input = "forge.cpu3a-input." + contract
    require(provenance.get("schema") == expected_input,
            f"independent producer contract {contract} requires prepared schema {expected_input}")
    if receipt is not None:
        execution_contract = independent_producer_contract(receipt)
        require(execution_contract == contract, "independent input and execution producer contracts differ")
        expected_receipt = "forge.cpu3a-pilot." + execution_contract
        require(receipt.get("schema") == expected_receipt,
                f"independent producer contract {execution_contract} requires execution schema {expected_receipt}")
    if required is not None:
        require(required in ("v2", "v3"), "unknown required independent producer contract")
        require(contract == required, f"required independent producer contract {required}; recorded producer is {contract}")
    return contract


def independent_tool_version(name, command):
    """Read this executable's successful query, with an exact release match."""
    require(name in LLVM_TOOLS and isinstance(command, dict), "v3 applicability: unknown LLVM tool")
    argv = command.get("argv")
    require(isinstance(argv, list) and len(argv) == 2 and isinstance(argv[0], str) and
            PurePosixPath(argv[0]).is_absolute() and PurePosixPath(argv[0]).name == name and
            argv[1] == "--version", "v3 applicability: LLVM tool version command differs")
    require(command.get("status") == "completed" and type(command.get("exit_code")) is int and
            command["exit_code"] == 0 and command.get("stdin") is None and
            isinstance(command.get("stdout"), str) and command.get("stderr") == "",
            "v3 applicability: LLVM tool identity query did not complete")
    if name == "lld-link":
        # The pinned Mach-O contains this upstream repository/revision form.
        # Match the complete identity so another version cannot hide beside it.
        pattern = (r"LLD (\S+)(?: \((?:compatible with GNU linkers|"
                   r"https://github\.com/llvm/llvm-project [0-9a-f]{40})\))?")
        match = re.fullmatch(pattern, command["stdout"].strip())
    else:
        lines = [line.strip() for line in command["stdout"].splitlines()
                 if re.search(r"\bLLVM[ \t]+version\b", line, re.IGNORECASE)]
        match = re.fullmatch(r"LLVM version (\S+)", lines[0]) if len(lines) == 1 else None
    require(match is not None and match.group(1) == LLVM_VERSION,
            f"v3 applicability: {name} version requires {LLVM_VERSION}")
    return LLVM_VERSION


def validate_independent_tool(name, command, digest, distribution, producer=None):
    independent_tool_version(name, command)
    require(isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest),
            "v3 applicability: missing actual LLVM tool content identity")
    require(distribution == INDEPENDENT_LLVM_DISTRIBUTION,
            "v3 applicability: provisioned LLVM distribution differs")
    if producer is not None:
        require(producer.get("llvm") == distribution["sha256"] and
                producer.get("llvm_version") == distribution["version"],
                "v3 applicability: selected tool and tested Forge LLVM profile differ")


def validate_independent_preparation(provenance):
    commands = {row["label"]: row for row in provenance["commands"]}
    for name, label in (("llvm-mc", "llvm-version"), ("lld-link", "lld-link-version")):
        require(label in commands, f"v3 applicability: missing {name} identity query")
        validate_independent_tool(name, commands[label], provenance.get("tool_sha256", {}).get(name),
                                  provenance.get("llvm_distribution"))
    require(provenance.get("llvm_version") == commands["llvm-version"]["stdout"],
            "v3 applicability: preparation LLVM identity differs from actual query")


def validate_independent_native_producer(producer, revision):
    """The native producer's own obligations, before reading target binaries."""
    require(isinstance(producer, dict), "v3 applicability: malformed native producer identity")
    require(isinstance(revision, str) and re.fullmatch(r"[0-9a-f]{40}", revision) and
            producer.get("revision") == revision and producer.get("role") == "dev",
            "v3 applicability: Forge Dev producer revision or role differs")
    require(isinstance(producer.get("run_id"), str) and
            re.fullmatch(r"[1-9][0-9]*-[1-9][0-9]*-" + re.escape(revision), producer["run_id"]),
            "v3 applicability: Forge Dev producer run identity differs")
    require(producer.get("llvm_version") == LLVM_VERSION and producer.get("llvm") == LLVM_ARCHIVE_SHA256,
            "v3 applicability: tested Forge LLVM profile differs")
    host, products = producer.get("host"), producer.get("products")
    require(isinstance(host, dict) and isinstance(products, dict) and isinstance(products.get("forge"), dict),
            "v3 applicability: missing Forge native product identity")
    product = products["forge"]
    require(host.get("system") == "Darwin" and host.get("architecture") == "arm64" and product.get("arch") == "arm64",
            "v3 applicability: native platform differs")
    require(isinstance(product.get("sha256"), str) and re.fullmatch(r"[0-9a-f]{64}", product["sha256"]),
            "v3 applicability: missing tested Forge content identity")
    versions = [host.get("os"), host.get("sdk"), product.get("minos"), product.get("sdk")]
    require(all(isinstance(value, str) and re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,2}", value) for value in versions),
            "v3 applicability: incomplete native deployment identity")
    os_version, _, minimum, _ = [tuple(map(int, value.split("."))) for value in versions]
    require(minimum + (0,) * (3 - len(minimum)) <= os_version + (0,) * (3 - len(os_version)) and
            product["sdk"] == host["sdk"], "v3 applicability: incompatible native deployment identity")
    require(isinstance(host.get("compiler"), str) and host["compiler"] and
            isinstance(producer.get("build_tools"), dict) and producer["build_tools"].get("unicorn") == UNICORN_VERSION,
            "v3 applicability: native producer build identity differs")


def validate_independent_forge(producer, digest):
    require(isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest) and
            producer["products"]["forge"]["sha256"] == digest,
            "v3 applicability: Forge differs from the tested native product")


def validate_independent_host_compiler(producer, command):
    require(command.get("argv") == ["xcrun", "clang++", "--version"] and
            command.get("status") == "completed" and command.get("exit_code") == 0 and
            command.get("stderr") == "" and isinstance(command.get("stdout"), str) and
            command["stdout"].strip() == producer["host"]["compiler"] and
            re.search(r"^Target: arm64-apple-darwin[^\s]*$", command["stdout"], re.MULTILINE),
            "v3 applicability: native compiler target or identity differs")


def validate_independent_host_sdk(producer, command):
    require(command.get("argv") == ["xcrun", "--sdk", "macosx", "--show-sdk-version"] and
            command.get("status") == "completed" and command.get("exit_code") == 0 and
            command.get("stderr") == "" and isinstance(command.get("stdout"), str) and
            command["stdout"].strip() == producer["host"]["sdk"],
            "v3 applicability: native SDK identity differs")
