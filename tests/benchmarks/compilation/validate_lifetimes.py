"""Validate BUILD owner-release observations under a selected producer contract.

The caller establishes producer applicability. This module only interprets the
known record and its relationship to the compiler/observer intervals. Destruction
is an explicit producer observation; RSS is neither an allocation ledger nor a
requirement that the allocator return pages to the operating system.
"""

BUILD0 = "forge.compilation-observations.build0"
BUILD1A = "forge.compilation-observations.build1a"
LIFETIME_SCHEMA = "forge.compilation-lifetimes.v1"
OWNERS = ("analyzed_image", "llvm_module", "llvm_context")
RELEASE_FIELDS = {"owner", "released_unix_ns", "parent_rss_bytes", "parent_lifetime_peak_rss_bytes"}
BACKEND_STAGES = {"optimization", "code_generation", "native_linking", "native_publication"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def integer(value, *, positive=False):
    return type(value) is int and value >= (1 if positive else 0)


def profile_contract(contract):
    # The original low-level consumers predate a profile-contract field. Their
    # strict BUILD.0 default cannot admit new observations. Real captures select
    # an explicit contract through contracts.resolve_contract.
    value = (contract or {}).get("profile_contract", BUILD0)
    require(value in {BUILD0, BUILD1A}, "unqualified compiler observation contract")
    return value


def stage_intervals(profile):
    stages = profile.get("stages")
    require(isinstance(stages, list) and stages, "lifetime observations require compiler intervals")
    result = {}
    for stage in stages:
        require(isinstance(stage, dict) and isinstance(stage.get("stage"), str),
                "invalid compiler interval for lifetime observation")
        name = stage["stage"]
        require(name not in result, "duplicate compiler interval for lifetime observation")
        start, end = stage.get("start_unix_ns"), stage.get("end_unix_ns")
        require(integer(start, positive=True) and integer(end, positive=True) and start <= end
                and stage.get("complete") is True and type(stage.get("failed")) is bool,
                "invalid or incomplete compiler interval for lifetime observation")
        result[name] = stage
    require("compilation" in result, "lifetime observations require total compilation interval")
    return result


def completed(stages, name):
    stage = stages.get(name)
    require(stage is not None and not stage["failed"], "release lacks completed " + name + " interval")
    return stage


def validate_release_resources(releases, stages, receipt):
    peaks = []
    for release in releases:
        for name in ("parent_rss_bytes", "parent_lifetime_peak_rss_bytes"):
            value = release[name]
            require(value is None or integer(value), "invalid lifetime resource observation: " + name)
        peak = release["parent_lifetime_peak_rss_bytes"]
        if peak is not None:
            peaks.append((release["released_unix_ns"], peak))
    for stage in stages.values():
        for edge in ("start", "end"):
            value = stage.get("parent_lifetime_peak_rss_" + edge + "_bytes")
            require(value is None or integer(value), "invalid compiler lifetime high-water observation")
            if value is not None:
                peaks.append((stage[edge + "_unix_ns"], value))
    values = [value for _, value in sorted(peaks)]
    require(values == sorted(values), "parent lifetime high-water observation decreased across release")
    wait = receipt.get("wait4")
    if wait is not None and values:
        require(isinstance(wait, dict) and integer(wait.get("maxrss_raw"))
                and wait.get("maxrss_raw_unit") in {"bytes", "KiB"},
                "invalid wait4 lifetime high-water observation")
        maximum = wait["maxrss_raw"] * (1024 if wait["maxrss_raw_unit"] == "KiB" else 1)
        require(max(values) <= maximum, "release high-water observation exceeds parent wait4 maximum")


def validate_lifetimes(records, profile, receipt, *, contract, execution="driver",
                       mode, optimization, profiling=True, allow_unmeasured=False):
    """Return record, completed-path status and explicit observation limitations.

    ``records`` contains only lifetime records parsed from the raw compiler
    stream. ``receipt`` is the independent observer's process receipt. The
    supplemental historical IR comparison retained only subprocess exit/argv;
    that caller may explicitly allow missing independent PID/time observations.
    It must retain the returned limitation instead of synthesizing observations.

    A failed compilation can have all three observed destructions before a
    failed backend. It is still not a completed successful compilation. Missing
    frontend-unwind observations do not prove that an owner remained alive.
    """
    selected = profile_contract(contract)
    require(isinstance(records, list), "invalid lifetime record inventory")
    require(len(records) <= 1, "duplicate lifetime record")
    require(execution in {"driver", "cli", "borrowed"}, "unknown lifetime execution ownership")
    require(mode in {"ir", "object", "native"} and optimization in {"O0", "O2"}
            and (mode != "ir" or optimization == "O0"), "invalid lifetime compilation mode/optimization")
    require(type(profiling) is bool and type(allow_unmeasured) is bool, "invalid lifetime applicability")
    result = {"record": None, "complete": False, "owners_complete": False, "limitations": []}
    if not profiling:
        require(profile is None and not records, "profiling-disabled execution emitted compiler observations")
        return result
    if selected == BUILD0:
        require(not records, "historical producer emitted unexpected lifetime record")
        return result
    if execution == "borrowed":
        require(not records, "borrowed publication claimed destruction of caller-owned resources")
        return result
    require(isinstance(receipt, dict) and type(receipt.get("returncode")) is int,
            "lifetime observation lacks process outcome")
    success = receipt["returncode"] == 0
    if profile is None:
        require(not records, "lifetime record lacks its final compiler profile")
        require(not success, "successful owning producer omitted required lifetime record")
        result["limitations"].append("Interrupted execution retained no completed profile/release stream; "
                                      "owner destruction and failure unwinding are not established by this observation.")
        return result
    require(isinstance(profile, dict) and profile.get("schema") == "forge.compilation-profile.v1"
            and integer(profile.get("pid"), positive=True) and type(profile.get("success")) is bool,
            "invalid compiler profile associated with lifetime record")
    require(profile["success"] is success, "lifetime profile outcome contradicts process exit")
    require(not receipt.get("stop_reason") or not success,
            "interrupted execution claims a completed successful lifetime sequence")
    stages = stage_intervals(profile)
    total = stages["compilation"]
    require(total["failed"] is not success, "lifetime total interval contradicts compiler outcome")
    backend = [stage for name, stage in stages.items() if name in BACKEND_STAGES]
    require(mode != "ir" or not backend, "IR-only lifetime evidence contains an external backend interval")
    require(optimization != "O0" or "optimization" not in stages,
            "O0 lifetime evidence contains an optimization interval")
    if not records:
        require(not success and not backend, "owning producer omitted required lifetime record")
        result["limitations"].append("Frontend failure has no explicit release observations. Failure unwinding "
                                      "is uninstrumented; absence is not evidence of a lifetime violation.")
        return result
    record = records[0]
    require(isinstance(record, dict) and set(record) == {"schema", "pid", "success", "releases"}
            and record["schema"] == LIFETIME_SCHEMA, "invalid lifetime record schema")
    require(integer(record["pid"], positive=True) and record["pid"] == profile["pid"],
            "lifetime record PID contradicts compiler profile")
    require(type(record["success"]) is bool and record["success"] is success,
            "lifetime record success contradicts process outcome")
    observed_pid = receipt.get("pid")
    if observed_pid is None and allow_unmeasured:
        result["limitations"].append("The retained subprocess comparison has no independent observer PID; "
                                      "lifetime PID is bound only to the accompanying compiler profile.")
    else:
        require(integer(observed_pid, positive=True) and record["pid"] == observed_pid,
                "lifetime record belongs to another measured process")
    start, end = receipt.get("started_unix_ns"), receipt.get("completion_detected_unix_ns")
    if start is None and end is None and allow_unmeasured:
        result["limitations"].append("The retained subprocess comparison has no independent process interval; "
                                      "release times are checked against compiler intervals only.")
    else:
        require(integer(start, positive=True) and integer(end, positive=True) and start <= end,
                "lifetime record lacks a valid measured process interval")
        require(start <= total["start_unix_ns"] <= total["end_unix_ns"] <= end,
                "lifetime compiler interval lies outside measured process")
    releases = record["releases"]
    require(isinstance(releases, list) and releases, "empty lifetime record")
    require(all(isinstance(release, dict) and set(release) == RELEASE_FIELDS for release in releases),
            "invalid lifetime release fields")
    owners = [release["owner"] for release in releases]
    require(owners == list(OWNERS[:len(owners)]), "lifetime owner destruction order or inventory differs")
    require(not (success or backend) or owners == list(OWNERS), "owning producer omitted required owner release")
    previous = total["start_unix_ns"]
    for release in releases:
        timestamp = release["released_unix_ns"]
        require(integer(timestamp, positive=True) and previous <= timestamp <= total["end_unix_ns"],
                "lifetime release timestamps are reordered or outside compilation")
        previous = timestamp
    analysis = releases[0]["released_unix_ns"]
    construction = completed(stages, "ir_construction")
    verification = completed(stages, "ir_verification")
    require(max(construction["end_unix_ns"], verification["end_unix_ns"]) <= analysis,
            "analyzed-image release precedes completed generation/verification")
    serialization = stages.get("ir_serialization")
    if serialization is not None:
        require(analysis <= serialization["start_unix_ns"], "analyzed-image release follows serialization start")
    if len(releases) >= 2:
        serialization = completed(stages, "ir_serialization")
        require(serialization["end_unix_ns"] <= releases[1]["released_unix_ns"],
                "module release precedes completed serialization")
    if backend:
        require(releases[-1]["released_unix_ns"] <= min(stage["start_unix_ns"] for stage in backend),
                "external backend started before required owner release")
    if success:
        completed(stages, "ir_serialization")
        if mode != "ir":
            completed(stages, "code_generation")
            completed(stages, "native_publication")
            if optimization == "O2":
                completed(stages, "optimization")
            if mode == "native":
                completed(stages, "native_linking")
    validate_release_resources(releases, stages, receipt)
    result.update(record=record, complete=success, owners_complete=owners == list(OWNERS))
    result["limitations"].append("Release events report completed owner destruction, not allocator page return. "
                                  "Parent lifetime peak RSS is cumulative and must not be read as a stage-local peak.")
    if not success:
        result["limitations"].append("The compiler outcome failed. Retained release events describe only explicitly "
                                      "observed destruction; uninstrumented failure unwinding is not reconstructed.")
    return result
