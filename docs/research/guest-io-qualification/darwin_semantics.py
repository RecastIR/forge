"""Semantic predicates for the native macOS ARM64 IO.1b pipe/dispatch profile.

The enclosing capture validator must bind producer revision, source hashes,
native OS/architecture and raw-to-normalized equality before using these rules.
This module neither runs Darwin operations nor authenticates native execution.
"""

from copy import deepcopy


EXPECTED = {
    "IO-H01": {
        "empty_return": -1, "empty_errno": 35, "blocking_nonblock_bit": 0,
        "write_return": 1, "read_return": 1, "read_errno": int, "byte": 65,
    },
    "IO-H02": {
        "events": 1, "event_filter": -1, "event_error_eof_bits": 0,
        "event_available": 1, "write_return": 1, "drain_return": 1,
        "drain_byte": 66, "late_return": -1, "late_errno": 35, "late_byte": 90,
    },
    "IO-H03": {
        "original_fd": int, "retained_fd": int, "original_close": 0,
        "write_return": 1, "read_return": 1, "byte": 67, "worker_close": 0,
    },
    "IO-H04": {
        "write_return": 1, "cancel_requested": 1, "finished_at_request": 0,
        "cleanup_at_request": 0, "fd_open_at_request": 1, "handler_entries": 1,
        "handler_finished": 1, "cleanup_calls": 1, "read_return": 1, "byte": 68,
        "close_return": 0,
    },
    "IO-H05": {
        "reused_fd": int, "retained_fd": int, "replacement_fd": int,
        "dup2_return": int, "old_write_return": 1, "new_write_return": 1,
        "retained_read_return": 1, "replacement_read_return": 1,
        "retained_byte": 69, "replacement_byte": 70,
    },
    "IO-H06": {
        "write_return": 3, "writer_close": 0, "requested": 8, "first_read": 3,
        "terminal_read": 0, "byte0": 71, "byte1": 72, "byte2": 73,
        "committed_write": 1, "observed_read": 1, "observed_byte": 74,
        "reader_close": 0, "failed_write": -1, "failed_errno": 32,
    },
}


def require(condition, message):
    if not condition:
        raise ValueError("Darwin semantic evidence: " + message)


def validate(rows):
    """Reject missing/extra fields, type substitutions and scenario contradictions."""
    require(type(rows) is list and len(rows) == len(EXPECTED), "scenario count")
    require(all(type(row) is dict for row in rows), "row object type")
    require([row.get("id") for row in rows] == list(EXPECTED), "scenario identity/order")
    for row in rows:
        identifier = row["id"]
        expected = EXPECTED[identifier]
        require(set(row) == {"id", *expected}, f"{identifier} field inventory")
        for key, wanted in expected.items():
            actual = row[key]
            require(type(actual) is int, f"{identifier}.{key} is not a JSON integer")
            if wanted is int:
                require(0 <= actual < 2 ** 31, f"{identifier}.{key} native integer bounds")
            else:
                require(actual == wanted, f"{identifier}.{key} contradicts acceptance")

    retained = rows[2]
    require(retained["original_fd"] != retained["retained_fd"], "retained descriptor aliases number")
    reuse = rows[4]
    require(len({reuse["reused_fd"], reuse["retained_fd"], reuse["replacement_fd"]}) == 3,
            "distinct admitted/replacement descriptor identities")
    require(reuse["dup2_return"] == reuse["reused_fd"], "dup2 did not replace the recorded number")
    # errno after the successful IO-H01 read is a recorded diagnostic only.
    # POSIX does not give it failure meaning; zero is deliberately not required.


def corruption_controls(rows):
    """Return independent and coordinated mutations; the caller must reject each."""
    validate(rows)
    mutations = []

    def change(label, index, **values):
        changed = deepcopy(rows)
        changed[index].update(values)
        mutations.append((label, changed))

    change("blocking-read-lost-payload", 0, byte=0)
    change("readiness-misreported-as-transfer", 1, late_return=1, late_errno=0, late_byte=66)
    change("readiness-identifies-error", 1, event_error_eof_bits=16384)
    change("readiness-zero-available", 1, event_available=0)
    change("retention-reuses-original-number", 2, retained_fd=rows[2]["original_fd"])
    change("cancel-frees-before-handler-return", 3, cleanup_at_request=1, fd_open_at_request=0)
    change("cancel-double-settlement", 3, cleanup_calls=2)
    change("cancel-drops-running-handler", 3, handler_finished=0, read_return=0, byte=0)
    change("reuse-retained-number-collision", 4, reused_fd=rows[4]["retained_fd"],
           dup2_return=rows[4]["retained_fd"])
    change("reuse-reassociates-payload", 4, retained_byte=70, replacement_byte=69)
    change("short-read-erases-prefix", 5, first_read=0, byte0=0, byte1=0, byte2=0)
    change("failure-rolls-back-committed-effect", 5, committed_write=0, observed_read=0, observed_byte=0)
    change("native-error-is-linux-value", 0, empty_errno=11)
    change("integer-replaced-by-boolean", 3, cleanup_calls=True)
    change("integer-replaced-by-float", 3, cleanup_calls=1.0)
    missing = deepcopy(rows)
    missing[1].pop("late_errno")
    mutations.append(("missing-observation", missing))
    duplicate = deepcopy(rows)
    duplicate[-1] = deepcopy(rows[0])
    mutations.append(("duplicate-scenario", duplicate))
    return mutations


def characterization_variations(rows):
    """Legitimate varying values whose exact equality to one run is not required."""
    validate(rows)
    numbers = deepcopy(rows)
    numbers[2].update(original_fd=50, retained_fd=51)
    numbers[4].update(reused_fd=70, retained_fd=71, replacement_fd=72, dup2_return=70)
    success_errno = deepcopy(rows)
    success_errno[0]["read_errno"] = 7
    return [("consistent-descriptor-renumbering", numbers),
            ("errno-after-success-is-not-an-error-result", success_errno)]
