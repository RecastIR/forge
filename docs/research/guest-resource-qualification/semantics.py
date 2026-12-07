"""Audit recorded IO.1a facts against the exact historical fixture contracts.

This is a validator, not a capture producer or a native implementation. Constants
printed after aggregate fixture assertions are checked as those recorded claims;
they do not reconstruct native calls or manufacture measurements absent from a
receipt. Unknown fixture bytes require a new semantic audit before acceptance.
"""

from evidence_revisions import MissingEvidence


SCHEMAS = {"forge.guest-resource-qualification.v1", "forge.guest-resource-qualification.v2"}
RELATIVE = "docs/research/guest-resource-qualification"

# Audited at b25ea30b18134c3f2c28824c7eedcf48c3ac6614 and unchanged in the
# successful v2 producer 80fda348d65009ccc80e17779408183e2ecdd51e. The earlier
# C4701 Windows producer has no completed execution and gains no semantic pass.
AUDITED_FIXTURES = {
    "windows.c": "4b87370379190bc939e70b9cc78c1f717988f0d137375725a1b7595937e56097",
    "posix.c": "6305e3322010ac8ef06cccd8fd2d43747c7d56ee6318a8aa47d8a5bc7b74c918",
    "retention.cpp": "22d53fd25656c0ed8a6a5189cab601ccf66973e55f74d5c6f298dde5b997aa0f",
}

# A literal is an exact typed fact. The `int` marker means a recorded integer
# whose source-supported bounds/relationships are checked below, not a value
# copied from one native run. Python bool never satisfies this integer marker.
COMMON_NATIVE = {
    "duplicate-position": ("IO-R01", {"original_byte": 97, "duplicate_byte": 98}),
    "close-one-reference": ("IO-R03", {"remaining_byte": 99}),
}
WINDOWS = {
    **COMMON_NATIVE,
    "independent-open": ("IO-R02", {
        "same_filesystem_object": True, "shared_position": 2, "independent_first_byte": 97}),
    "reduced-file-rights": ("IO-R04", {"read_succeeded": True, "write_error": 5}),
    "closed-null-pseudo-wrong-type": ("IO-R05", {
        "closed_error": 6, "null_error": 6, "wrong_type_error": 6, "pseudo_context_valid": True}),
    "handle-reuse-observation": ("IO-R06", {
        "attempts": 1024, "equal_value_observations": int, "reuse_is_required": False}),
    "mapping-after-close": ("IO-R07", {"view_survived_file_and_mapping_handle_close": True}),
    "pipe-final-writer-eof": ("IO-R08", {"before_final_close": "connected-empty", "after_error": 109}),
    "event-after-original-close": ("IO-R10", {"duplicate_signaled": True}),
    "ucrt-handle-transfer": ("IO-R11", {
        "get_osfhandle_borrowed_same_handle": True, "fclose_closed_original": True,
        "dup_survived": True, "close_closed_duplicate": True}),
    "native-process-retirement": ("IO-R12", {
        "child_exit": 37, "exclusive_open_released": True, "committed_write_survived": True}),
    "winsock-specific-close": ("IO-R13", {
        "closesocket_succeeded": True, "query_return": int, "query_error_if_failed": int,
        "query_type_if_succeeded": int, "numeric_reuse_outcome_required": False}),
    "failed-duplication-preserves-source": ("IO-R14", {
        "duplication_error": int, "source_valid": True, "close_source_flag": False}),
}
POSIX = {
    **COMMON_NATIVE,
    "independent-open": ("IO-R02", {
        "same_filesystem_object": True, "independent_position": 1, "shared_position": 2}),
    "native-number-replacement": ("IO-R06", {
        "replacement_byte": 66, "retained_byte": 65, "forced_by_dup2": True}),
    "mapping-after-close": ("IO-R07", {"readable_after_last_file_descriptor_close": True}),
    "pipe-final-writer-eof": ("IO-R08", {"before_final_close": "would-block", "after_final_close": "eof"}),
    "shared-status-local-descriptor-flags": ("IO-R09", {
        "nonblocking_shared": True, "close_on_exec_shared": False}),
    "posix-fdopen-ownership": ("IO-R11", {
        "fclose_closed_supplied_descriptor": True, "duplicate_survived": True}),
    "native-process-retirement": ("IO-R12", {"child_exit": 37, "committed_write_survived": True}),
    "native-socket-final-close": ("IO-R13", {
        "duplicate_survived_close": True, "last_close_delivered_eof": True}),
    "native-limit-and-rollback": ("IO-R14", {
        "limit_failure": "EMFILE", "retry_succeeded": True, "staged_duplicate_closed": True}),
}
MODEL = {
    "model-retained-reference": ("IO-R15", {
        "retained_original_identity": True, "retained_original_authority": True,
        "destroyed_after_operation_release": True}),
    "model-raw-id-negative-control": ("IO-R15", {
        "unsafe_fresh_lookup_reassociated_with_replacement": True, "undefined_memory_access": False}),
    "model-publication-rollback": ("IO-R14", {
        "unpublished_owner_destroyed_once": True, "replacement_destroyed_once": True}),
}


def require(condition, message):
    if not condition:
        raise ValueError("semantic evidence: " + message)


def contract(receipt, fixture, inventory):
    """Select an audited native/model producer after the caller binds Git hashes."""
    require(receipt["schema"] in SCHEMAS, "unsupported capture schema")
    system = receipt["host"]["system"]
    require(system in {"Windows", "Darwin", "Linux"}, "unsupported native platform")
    require(type(receipt["sanitized"]) is bool, "instrumentation is not boolean")
    require(system != "Windows" or receipt["sanitized"] is False, "unqualified Windows sanitizer profile")
    require(fixture in {"native", "model"}, "unknown execution fixture")
    if fixture == "model":
        source, rules = "retention.cpp", MODEL
    elif system == "Windows":
        source, rules = "windows.c", WINDOWS
    else:
        source, rules = "posix.c", POSIX
    recorded = receipt["source_files"].get(f"{RELATIVE}/{source}")
    if recorded != AUDITED_FIXTURES[source]:
        raise MissingEvidence(f"semantic audit required for {source} producer {recorded}")
    require(inventory == {name: identifier for name, (identifier, _) in rules.items()},
            f"historical inventory differs from audited {source} output")
    return rules


def check_variable_facts(name, facts):
    if name == "handle-reuse-observation":
        require(0 <= facts["equal_value_observations"] <= facts["attempts"],
                "handle reuse count is outside the bounded attempt count")
    elif name == "winsock-specific-close":
        for key in ("query_return", "query_error_if_failed", "query_type_if_succeeded"):
            require(-(2 ** 31) <= facts[key] < 2 ** 31, f"{name}.{key} is outside native int width")
        # The fixture intentionally accepts all query results. Check only the
        # exact conditional projections in its snprintf, without requiring an
        # invalid-socket result, a particular error, or one reused socket type.
        if facts["query_return"] != -1:
            require(facts["query_error_if_failed"] == 0, "socket error field is populated outside its failure branch")
        if facts["query_return"] != 0:
            require(facts["query_type_if_succeeded"] == 0, "socket type field is populated outside its success branch")
    elif name == "failed-duplication-preserves-source":
        # DuplicateHandle failure/source validity were aggregate assertions.
        # GetLastError was recorded, but the fixture did not require error 87.
        require(0 <= facts["duplication_error"] < 2 ** 32, "duplicate error is outside DWORD width")


def validate_rows(rows, receipt, fixture, inventory):
    rules = contract(receipt, fixture, inventory)
    require(len(rows) == len(rules), "incomplete audited scenario set")
    names = set()
    for row in rows:
        require(type(row) is dict and set(row) == {"id", "name", "passed", "facts"},
                "row fields differ from the audited producer")
        name = row["name"]
        require(type(name) is str and name in rules and name not in names, "unknown or duplicate scenario")
        names.add(name)
        identifier, expected = rules[name]
        require(type(row["id"]) is str and row["id"] == identifier and row["passed"] is True,
                f"scenario identity or aggregate assertion is invalid: {name}")
        facts = row["facts"]
        require(type(facts) is dict and set(facts) == set(expected), f"missing or extra fact fields: {name}")
        for key, wanted in expected.items():
            actual = facts[key]
            if wanted is int:
                require(type(actual) is int, f"{name}.{key} must be a JSON integer")
            else:
                require(type(actual) is type(wanted), f"{name}.{key} has the wrong JSON type")
                require(actual == wanted, f"{name}.{key} contradicts the fixture acceptance condition")
        check_variable_facts(name, facts)
