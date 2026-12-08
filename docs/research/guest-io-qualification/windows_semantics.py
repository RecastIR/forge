"""Semantic predicates for the native Windows named-pipe profile, version 1.

These predicates do not establish that a receipt was captured on Windows. The
capture/history layer separately verifies the producer, platform and hashes.
"""

from copy import deepcopy


def _expect(condition, message):
    if not condition:
        raise ValueError(message)


def _keys(value, names, context):
    _expect(type(value) is dict and set(value) == set(names), f"{context}: fields")


def _numbers(facts, context):
    for name, value in facts.items():
        _expect(type(value) is int, f"{context}.{name}: exact integer required")
        minimum = -1 if name == "byte" else 0
        _expect(minimum <= value <= 0xFFFFFFFFFFFFFFFF, f"{context}.{name}: range")


def _values(facts, expected, context):
    for name, expected_value in expected.items():
        _expect(facts[name] == expected_value, f"{context}.{name}: semantic mismatch")


def validate(rows):
    """Reject malformed, incomplete or semantically contradictory observations."""
    _expect(type(rows) is list and len(rows) == 9, "Windows profile requires nine scenarios")
    expected_ids = [f"IO-O{number:02d}" for number in range(1, 10)]
    _expect([row.get("id") for row in rows if type(row) is dict] == expected_ids,
            "Windows scenario order/identity")

    specifications = {
        "IO-O01": ({"write_ok", "write_bytes", "read_ok", "read_bytes", "byte"},
                   {"write_ok": 1, "write_bytes": 1, "read_ok": 1, "read_bytes": 1, "byte": 65}),
        "IO-O02": ({"submit_ok", "submit_error", "event_before", "query_ok", "query_error",
                    "query_ex_ok", "query_ex_error", "timed_ok", "timed_error", "pending_status",
                    "cancel_ok", "terminal_wait", "terminal_ok", "terminal_error"},
                   {"submit_ok": 0, "submit_error": 997, "event_before": 258, "query_ok": 0,
                    "query_error": 996, "query_ex_ok": 0, "query_ex_error": 996, "timed_ok": 0,
                    "timed_error": 258, "pending_status": 259, "cancel_ok": 1,
                    "terminal_wait": 0, "terminal_ok": 0, "terminal_error": 995}),
        "IO-O03": ({"submit_ok", "submit_error", "write_ok", "write_bytes", "terminal_wait",
                    "terminal_ok", "bytes", "byte", "internal", "internal_high"},
                   {"submit_ok": 0, "submit_error": 997, "write_ok": 1, "write_bytes": 1,
                    "terminal_wait": 0, "terminal_ok": 1, "bytes": 1, "byte": 83,
                    "internal": 0, "internal_high": 1}),
        "IO-O04": ({"submit_ok", "submit_error", "cancel_ok", "cancel_error", "terminal_wait",
                    "terminal_ok", "terminal_error", "late_cancel_ok", "late_cancel_error"},
                   {"submit_ok": 0, "submit_error": 997, "cancel_ok": 1, "terminal_wait": 0,
                    "terminal_ok": 0, "terminal_error": 995, "late_cancel_ok": 0,
                    "late_cancel_error": 1168}),
        "IO-O05": ({"submit_ok", "submit_error", "cancel_ok", "cancel_error", "writer_join",
                    "write_ok", "write_bytes", "terminal_wait", "terminal_ok", "terminal_error",
                    "bytes", "byte"},
                   {"submit_ok": 0, "submit_error": 997, "writer_join": 0, "write_ok": 1,
                    "write_bytes": 1, "terminal_wait": 0}),
        "IO-O06": ({"submit_ok", "submit_error", "close_ok", "packet_ok", "packet_error",
                    "packet_key", "same_overlapped", "terminal_wait"},
                   {"submit_ok": 0, "submit_error": 997, "close_ok": 1, "packet_ok": 0,
                    # Last named-pipe endpoint closure is not CancelIoEx. The first
                    # native capture disproved the initial 995 hypothesis: this
                    # controlled Windows profile reports ERROR_BROKEN_PIPE (109).
                    "packet_error": 109, "packet_key": 0x1234, "same_overlapped": 1,
                    "terminal_wait": 0}),
        "IO-O07": ({"submit_ok", "submit_error", "duplicate_before", "write_ok", "write_bytes",
                    "duplicate_wait", "original_wait", "terminal_ok", "bytes", "byte",
                    "internal", "internal_high", "reset_wait", "auto_first", "auto_second"},
                   {"submit_ok": 0, "submit_error": 997, "duplicate_before": 258, "write_ok": 1,
                    "write_bytes": 1, "duplicate_wait": 0, "original_wait": 0, "terminal_ok": 1,
                    "bytes": 1, "byte": 69, "internal": 0, "internal_high": 1,
                    "reset_wait": 258, "auto_first": 0, "auto_second": 258}),
        "IO-O09": ({"submit_ok", "submit_error", "packet_ok", "packet_error", "packet_null"},
                   {"submit_ok": 0, "submit_error": 5, "packet_ok": 0,
                    "packet_error": 258, "packet_null": 1}),
    }

    for row in rows:
        _keys(row, {"id", "facts"}, "row")
        identity = row["id"]

        if identity == "IO-O08":
            _ports(row["facts"])
            continue

        fields, expected = specifications[identity]
        _keys(row["facts"], fields, identity)
        _numbers(row["facts"], identity)
        _values(row["facts"], expected, identity)

    race = rows[4]["facts"]
    _expect(race["cancel_ok"] in (0, 1) and race["terminal_ok"] in (0, 1),
            "IO-O05: BOOL domains")

    if race["cancel_ok"] == 0:
        _expect(race["cancel_error"] == 1168 and race["terminal_ok"] == 1,
                "IO-O05: no matching request requires normal completion in this fixture")

    if race["terminal_ok"] == 1:
        _expect(race["bytes"] == 1 and race["byte"] == 82,
                "IO-O05: successful race must transfer writer's byte")
    else:
        _expect(race["cancel_ok"] == 1 and race["terminal_error"] == 995 and race["byte"] == -1,
                "IO-O05: canceled race must be terminal; failed-read destination is not inspected")
        # Failed GetOverlappedResult's byte count is deliberately not interpreted.


def _ports(facts):
    names = {"pending", "immediate", "skip_immediate", "skip_pending", "low_bit_pending"}
    _keys(facts, names, "IO-O08")
    fields = {"submit_ok", "submit_error", "write_ok", "write_bytes", "terminal_wait",
              "packet_ok", "packet_error", "packet_bytes", "packet_key", "packet_null",
              "same_overlapped", "byte", "next_ok", "next_error", "next_null"}

    for name, case in facts.items():
        context = f"IO-O08.{name}"
        _keys(case, fields, context)
        _numbers(case, context)
        immediate = name in {"immediate", "skip_immediate"}
        suppressed = name in {"skip_immediate", "low_bit_pending"}
        _values(case, {"submit_ok": int(immediate), "write_ok": 1, "write_bytes": 1,
                       "terminal_wait": 0, "byte": 80, "next_ok": 0, "next_error": 258,
                       "next_null": 1}, context)

        if not immediate:
            _expect(case["submit_error"] == 997, f"{context}: did not qualify pending")

        if suppressed:
            _values(case, {"packet_ok": 0, "packet_error": 258, "packet_null": 1,
                           "same_overlapped": 0}, context)
            # GQCS byte/key outputs are not defined when no packet is dequeued.
        else:
            _values(case, {"packet_ok": 1, "packet_bytes": 1, "packet_key": 0x1234,
                           "packet_null": 0, "same_overlapped": 1}, context)


def corruption_controls(rows):
    """Coordinated raw/normalized callers must still reject these semantic changes."""
    validate(rows)
    controls = []

    def changed(name, row_number, field, value, case=None):
        mutated = deepcopy(rows)
        target = mutated[row_number]["facts"]

        if case is not None:
            target = target[case]

        target[field] = value
        controls.append((name, mutated))

    changed("sync-wrong-byte", 0, "byte", 66)
    changed("sync-no-transfer", 0, "read_bytes", 0)
    changed("pending-reported-success", 1, "submit_ok", 1)
    changed("pending-wrong-error", 1, "submit_error", 995)
    changed("pending-signaled-event", 1, "event_before", 0)
    changed("pending-query-success", 1, "query_ok", 1)
    changed("timeout-reported-completion", 1, "timed_ok", 1)
    changed("success-wrong-byte", 2, "byte", 82)
    changed("success-internal-still-pending", 2, "internal", 259)
    changed("cancel-does-not-imply-success", 3, "terminal_ok", 1)
    changed("cancel-missing-terminal-status", 3, "terminal_error", 0)
    changed("already-complete-cancel-accepted", 3, "late_cancel_ok", 1)
    changed("race-writer-did-not-finish", 4, "writer_join", 258)
    changed("closed-operation-lost-packet", 5, "same_overlapped", 0)
    changed("closed-operation-wrong-key", 5, "packet_key", 0)
    changed("closure-is-not-explicit-cancel", 5, "packet_error", 995)
    changed("manual-event-consumed", 6, "original_wait", 258)
    changed("auto-event-not-consumed", 6, "auto_second", 0)
    changed("result-metadata-wrong-count", 6, "internal_high", 2)
    changed("pending-no-packet", 7, "packet_ok", 0, "pending")
    changed("immediate-missing-packet", 7, "packet_null", 1, "immediate")
    changed("skip-success-still-packet", 7, "same_overlapped", 1, "skip_immediate")
    changed("skip-pending-incorrectly-suppressed", 7, "packet_ok", 0, "skip_pending")
    changed("low-bit-still-packet", 7, "packet_null", 0, "low_bit_pending")
    changed("submission-failure-is-pending", 8, "submit_error", 997)
    changed("submission-failure-queued-packet", 8, "packet_null", 0)
    changed("integer-substituted-bool", 0, "read_ok", True)
    changed("integer-substituted-float", 2, "bytes", 1.0)
    changed("unrecognized-fact", 1, "invented_field", 1)
    missing = deepcopy(rows)
    missing.pop()
    controls.append(("missing-scenario", missing))
    duplicated = deepcopy(rows)
    duplicated[-1] = deepcopy(duplicated[0])
    controls.append(("duplicate-scenario", duplicated))
    impossible_race = deepcopy(rows)
    impossible_race[4]["facts"].update(cancel_ok=0, cancel_error=1168, terminal_ok=0,
                                       terminal_error=995, byte=-1)
    controls.append(("no-cancellation-but-canceled-race", impossible_race))
    return controls


def legitimate_variations(rows):
    """Allowed race winners; these are validator controls, not captured executions."""
    validate(rows)
    variations = []

    for name, changes in [
        ("cancel-wins", dict(cancel_ok=1, cancel_error=0, terminal_ok=0,
                             terminal_error=995, bytes=0, byte=-1)),
        ("completion-wins-before-cancel", dict(cancel_ok=0, cancel_error=1168, terminal_ok=1,
                                             terminal_error=0, bytes=1, byte=82)),
        ("completion-wins-after-cancel-request", dict(cancel_ok=1, cancel_error=0, terminal_ok=1,
                                                    terminal_error=0, bytes=1, byte=82)),
    ]:
        varied = deepcopy(rows)
        varied[4]["facts"].update(changes)
        variations.append((name, varied))

    return variations
