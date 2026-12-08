#!/usr/bin/env python3
"""FS.1 semantic, historical-integrity and source-applicability checks.

The Go driver owns execution. This validator reuses Forge's existing Python
History/Observation utilities. No native API is called and no result is recaptured.
Exit 2 is missing evidence/history, exit 1 is contradiction, exit 0 is the
requested check passing. A passing historical failed run remains a failed run.
"""

import argparse
from collections import Counter
import copy
import itertools
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent))
from evidence_revisions import (APPLICABILITY_SCOPE, History, MissingEvidence,  # noqa: E402
                                Observation, compare, require_commit, sha256)
from revision import BASELINE, source_paths  # noqa: E402


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate JSON key: {key}")
        result[key] = value
    return result


def parse(raw):
    def invalid(value):
        raise ValueError(f"non-JSON constant: {value}")
    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)


def same(a, b):
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return a == b


def integer(value, label, minimum=None):
    require(type(value) is int and (minimum is None or value >= minimum), f"invalid integer: {label}")
    return value


def exact(value, expected, label):
    require(same(value, expected), f"semantic mismatch: {label}: {value!r} != {expected!r}")


def environment(doc, platform):
    exact(doc.get("platform"), platform, "platform")
    env = doc.get("environment")
    require(isinstance(env, dict), "environment must be an object")
    for key in ("os", "architecture", "filesystem", "compiler"):
        require(isinstance(env.get(key), str) and env[key], f"missing environment {key}")
    if platform == "darwin":
        exact(env["os"], "Darwin", "native Darwin OS")
        exact(env["architecture"], "arm64", "native Darwin architecture")
    return env


TRACE_KEYS = {"event", "open", "object", "size", "position", "live", "pending", "operations",
              "storage_pins", "cleanup", "native_closed", "cleanup_count", "native_close_count"}
COUNTERS = ("live", "pending", "operations", "storage_pins", "cleanup_count", "native_close_count")


def model_trace(trace):
    require(isinstance(trace, list) and trace, "missing model trace")
    last = {}
    events = []
    for row in trace:
        require(isinstance(row, dict) and row.keys() == TRACE_KEYS, "model trace fields changed")
        for key in COUNTERS:
            integer(row[key], key, 0)
        integer(row["open"], "open", 1)
        integer(row["size"], "size", 0)
        integer(row["position"], "position", 0)
        require(type(row["cleanup"]) is bool and type(row["native_closed"]) is bool,
                "model cleanup states must be booleans")
        require(isinstance(row["object"], str) and row["object"], "missing object incarnation")
        require(row["cleanup_count"] <= 1 and row["native_close_count"] <= 1, "repeated cleanup")
        require(not row["cleanup"] or row["live"] == row["pending"] == 0, "publication after semantic cleanup")
        require(not row["native_closed"] or (row["cleanup"] and row["operations"] == row["storage_pins"] == 0),
                "native close while an admitted operation/storage pin remains")
        event = row["event"]
        old = last.get(row["open"])
        if old is None:
            exact(event, "reserve-open", "initial open event")
            exact([row[k] for k in COUNTERS], [0, 1, 0, 0, 0, 0], "initial ownership")
            exact([row["cleanup"], row["native_closed"], row["position"]], [False, False, 0], "initial open state")
        else:
            require(not old["native_closed"], "state transition after final native destruction")
            wanted = dict(old, event=event)
            deltas = {
                "reserve-duplicate": {"pending": 1}, "publish": {"pending": -1, "live": 1},
                "abort": {"pending": -1}, "close-binding": {"live": -1},
                "admit-operation": {"operations": 1}, "complete-operation": {"operations": -1},
                "retain-storage": {"storage_pins": 1}, "release-storage": {"storage_pins": -1},
                "read-original": {"position": 1}, "read-duplicate": {"position": 1},
            }
            if event in deltas:
                for key, delta in deltas[event].items():
                    wanted[key] += delta
                if event in ("publish", "reserve-duplicate", "admit-operation"):
                    require(not old["cleanup"], "new authority after cleanup")
                if event == "publish":
                    require(old["pending"] > 0, "publication lacks pending authority")
                if event in ("read-original", "read-duplicate"):
                    require(old["live"] > 0 and not old["cleanup"], "position operation lacks live authority")
            elif event == "semantic-cleanup":
                require(not old["cleanup"] and old["live"] == old["pending"] == 0,
                        "semantic cleanup omitted pending or live ownership")
                wanted.update(cleanup=True, cleanup_count=1)
            elif event == "native-close":
                require(old["cleanup"] and not old["native_closed"] and
                        old["operations"] == old["storage_pins"] == 0, "premature/repeated native close")
                wanted.update(native_closed=True, native_close_count=1)
            elif event in ("commit-create", "commit-truncate"):
                require(old["pending"] == 1 and not old["cleanup"], "effect without acquisition")
                wanted["size"] = 0
            elif event == "commit-native-write":
                require(old["operations"] == 1, "native write without admitted operation")
                wanted["size"] = 4
            else:
                raise ValueError(f"unknown model event {event}")
            exact(row, wanted, f"trace transition {event}")
        last[row["open"]] = row
        events.append(event)
    for row in last.values():
        exact([row[k] for k in COUNTERS], [0, 0, 0, 0, 1, 1], "final model ownership")
        exact([row["cleanup"], row["native_closed"]], [True, True], "final cleanup")
    return events


def model(doc):
    exact(doc.get("schema"), "forge-fs-model-v1", "model schema")
    environment(doc, "model")
    exact(doc.get("scope"), "bounded logical schedules; no native or production qualification", "model scope")
    exact(doc.get("sharing_scope"), "nonempty read/write/delete categories only; metadata-only opens are not modeled", "model sharing scope")
    rows = doc.get("sharing_rows")
    required = [(1, 1, 1, 1), (2, 7, 1, 1), (1, 0, 2, 7), (4, 7, 1, 3),
                (1, 0, 1, 7), (2, 7, 1, 0), (3, 7, 1, 7), (4, 7, 4, 7)]
    require(isinstance(rows, list) and len(rows) == len(required), "sharing matrix inventory")
    for row, values in zip(rows, required):
        require(row.keys() == {"new_access", "new_share", "old_access", "old_share", "compatible"}, "sharing fields")
        exact([row[k] for k in ("new_access", "new_share", "old_access", "old_share")], list(values), "sharing tuple")
        a, s, old_a, old_s = values
        # Independent expression of both directions, checked one access category at a time.
        expected = all(not (a & bit) or old_s & bit for bit in (1, 2, 4)) and \
            all(not (old_a & bit) or s & bit for bit in (1, 2, 4))
        exact(row["compatible"], bool(expected), "bidirectional share admission")
    scenarios = doc.get("scenarios")
    require(isinstance(scenarios, list) and len(scenarios) == 21, "model scenario inventory")
    expected_schedules = {
        "duplicate-source-close-target-retirement": list(itertools.permutations(["close-source", "publish", "retire-target"])),
        "operation-completion-retirement": list(itertools.permutations(["close-binding", "complete", "retire-process"])),
        "failed-publication-effects": list(itertools.product(["create", "truncate"], ["no-slot", "retirement"])),
        "namespace-replaced-before-destructive-commit": [("resolve", "replace", "validate")],
        "storage-pin-cannot-publish": [("pin", "close", "duplicate", "unpin")],
        "independent-open-versus-duplicate-position": [("open", "open", "duplicate", "read", "read")],
        "pending-open-reserves-sharing": [("reserve-read", "try-write", "abort-read", "reserve-write", "abort-write")],
        "native-id-and-handle-slot-reuse": [("open-old", "close-old", "reuse-native-id", "reuse-slot", "lookup-stale")],
    }
    observed = {name: [] for name in expected_schedules}
    for row in scenarios:
        require(row.keys() == {"id", "name", "schedule", "facts", "trace", "publications", "rejections", "settlements"}, "model scenario fields")
        exact(row["id"], "FS-Q07", "model family")
        name, schedule, facts = row["name"], row["schedule"], row["facts"]
        require(name in observed and isinstance(schedule, list) and isinstance(facts, dict), "unknown model scenario")
        observed[name].append(tuple(schedule))
        events = model_trace(row["trace"])
        for key in ("publications", "rejections", "settlements"):
            integer(row[key], key, 0)
        exact(row["publications"], events.count("publish"), "publication accounting")
        exact(row["settlements"], events.count("publish") + events.count("abort"), "one-shot settlement accounting")
        if name == "duplicate-source-close-target-retirement":
            published = schedule.index("publish") < schedule.index("retire-target")
            wanted = {"duplicate_published": published, "target_active": False, "second_settlement_rejected": True}
            exact(row["publications"], 1 + int(published), "duplicate publication count")
            exact(row["rejections"], int(not published), "target cutoff rejection")
            inventory = {"reserve-open": 1, "publish": 1 + int(published), "reserve-duplicate": 1,
                         "close-binding": 1 + int(published), "semantic-cleanup": 1, "native-close": 1}
            if not published:
                inventory["abort"] = 1
        elif name == "operation-completion-retirement":
            wanted = {"committed_size": 4, "guest_deliveries": int(schedule.index("complete") < schedule.index("retire-process")), "process_active": False}
            exact(row["rejections"], 0, "operation rejections")
            require(events.index("commit-native-write") < events.index("complete-operation"), "write effect/completion ordering")
            inventory = {key: 1 for key in ("reserve-open", "publish", "admit-operation", "commit-native-write",
                                           "close-binding", "complete-operation", "semantic-cleanup", "native-close")}
        elif name == "failed-publication-effects":
            wanted = {"published": False, "name_survives": True, "size": 0, "second_settlement_rejected": True}
            exact(row["publications"], 0, "failed acquisition cannot publish")
            exact(row["rejections"], 1, "failure rejection")
            require(events.index("commit-" + schedule[0]) < events.index("abort"), "external effect/abort ordering")
            inventory = {key: 1 for key in ("reserve-open", "commit-" + schedule[0], "abort", "semantic-cleanup", "native-close")}
        elif name == "namespace-replaced-before-destructive-commit":
            wanted = {"identity_matches": False, "old_size": 7, "replacement_size": 9, "published": False}
            exact(row["publications"], 0, "namespace mismatch cannot publish")
            inventory = {key: 1 for key in ("reserve-open", "abort", "semantic-cleanup", "native-close")}
        elif name == "storage-pin-cannot-publish":
            wanted = {"cleanup_while_storage_retained": True, "acquisition_rejected": True}
            require(events.index("semantic-cleanup") < events.index("release-storage") < events.index("native-close"), "retention/cleanup distinction")
            inventory = {key: 1 for key in ("reserve-open", "publish", "retain-storage", "close-binding",
                                           "semantic-cleanup", "release-storage", "native-close")}
        elif name == "independent-open-versus-duplicate-position":
            wanted = {"shared_position": 2, "independent_position": 0, "same_object": True, "same_open": False}
            inventory = {"reserve-open": 2, "publish": 3, "reserve-duplicate": 1, "read-original": 1,
                         "read-duplicate": 1, "close-binding": 3, "semantic-cleanup": 2, "native-close": 2}
            final_positions = [state["position"] for state in row["trace"] if state["event"] == "native-close"]
            exact(sorted(final_positions), [0, 2], "trace positions agree with separate/shared open facts")
        elif name == "pending-open-reserves-sharing":
            wanted = {"while_pending_rejected": True, "after_abort_admitted": True, "unchanged_size": 8}
            exact(row["rejections"], 1, "pending sharing rejection")
            inventory = {key: 2 for key in ("reserve-open", "abort", "semantic-cleanup", "native-close")}
        else:
            wanted = {"stale_rejected": True, "new_binding_correct": True,
                      "old_identity": "volume-A/native-17/incarnation-1", "new_identity": "volume-A/native-17/incarnation-2",
                      "old_generation": 1, "new_generation": 2}
            inventory = {key: 2 for key in ("reserve-open", "publish", "close-binding", "semantic-cleanup", "native-close")}
            exact([state["object"] for state in row["trace"] if state["event"] == "reserve-open"],
                  [wanted["old_identity"], wanted["new_identity"]], "retained incarnation trace")
        exact(facts, wanted, name)
        exact(dict(Counter(events)), inventory, name + " event inventory")
    exact(observed, expected_schedules, "complete deterministic schedule inventory")


def call(value, label, expected=None, error=None):
    require(isinstance(value, dict) and value.keys() == {"return", "error"}, f"invalid syscall record {label}")
    ret = integer(value["return"], label)
    if ret == -1:
        integer(value["error"], label + " errno", 1)
    else:
        require(ret >= 0 and value["error"] is None, f"success errno must be unclaimed/null: {label}")
    if expected is not None:
        exact(ret, expected, label + " return")
    if error is not None:
        exact(value["error"], error, label + " errno")
    return ret


def identity(value, label):
    require(isinstance(value, dict) and value.keys() == {"device", "inode", "links"}, f"invalid identity {label}")
    for key in ("device", "inode"):
        require(isinstance(value[key], str) and re.fullmatch(r"[0-9]+", value[key]), f"invalid native identity {label}")
    integer(value["links"], label + " links", 0)
    return value["device"], value["inode"]


def posix(doc, platform):
    env = environment(doc, platform)
    exact(env.get("sizeof_off_t"), 8, "64-bit native offsets")
    errors = env.get("errno_constants")
    require(isinstance(errors, dict), "missing native errno constants")
    for key in ("EEXIST", "ENOENT", "ELOOP", "EWOULDBLOCK", "EFBIG"):
        integer(errors.get(key), key, 1)
    exact(errors, {"EEXIST": 17, "ENOENT": 2, "ELOOP": 62 if platform == "darwin" else 40,
                   "EWOULDBLOCK": 35 if platform == "darwin" else 11, "EFBIG": 27}, "native errno profile")
    rows = doc.get("scenarios")
    require(isinstance(rows, list), "scenario array required")
    exact([row.get("id") for row in rows], ["FS-Q01", "FS-Q02", "FS-Q04", "FS-Q05", "FS-Q06", "FS-Q08"], "POSIX inventory")
    obs = {row["id"]: row["observations"] for row in rows}
    q = obs["FS-Q01"]
    call(q["exclusive_existing"], "exclusive existing", -1, errors["EEXIST"])
    call(q["missing_existing"], "missing existing", -1, errors["ENOENT"])
    require(call(q["nondestructive_open"], "nondestructive open") >= 0, "nondestructive open failed")
    exact([q["size_before"], q["size_after_open"], q["size_after_truncate"]], [6, 6, 0], "open/truncate effects")
    call(q["truncate"], "truncate", 0)
    require(call(q["created"], "create") >= 0, "create failed")
    call(q["unpublished_close"], "unpublished close", 0)
    exact(q["created_name_survives"], True, "creation survives unpublished native close")
    q = obs["FS-Q02"]
    for key in ("original_read", "duplicate_read", "independent_read", "duplicate_after_close"):
        call(q[key], key, 1)
    call(q["original_close"], "original close", 0)
    for key, value in {"original_hex": "61", "duplicate_hex": "62", "independent_hex": "61", "duplicate_after_close_hex": "63",
                       "original_position": 2, "duplicate_position": 2, "independent_position": 1,
                       "original_append": True, "duplicate_append": True, "independent_append": False}.items():
        exact(q[key], value, key)
    q = obs["FS-Q04"]
    ids = {key: identity(value, key) for key, value in q.items() if key.endswith("_identity")}
    exact(ids["hardlink_identity"], ids["original_identity"], "hardlink identity")
    exact(ids["renamed_identity"], ids["original_identity"], "rename identity")
    exact(ids["unlinked_identity"], ids["original_identity"], "open-unlinked identity")
    require(ids["replacement_identity"] != ids["original_identity"], "replacement silently reused pinned object")
    require(ids["recreated_identity"] not in (ids["original_identity"], ids["replacement_identity"]), "recreation silently reused pinned object")
    exact([q[k]["links"] for k in ("original_identity", "hardlink_identity", "renamed_identity", "unlinked_identity")], [1, 2, 2, 0], "link transitions")
    for key, value in {"old_after_replace_hex": "6f6c64", "replacement_hex": "6e6577", "old_after_unlink_hex": "6f6c64", "recreated_hex": "7265626f726e"}.items():
        exact(q[key], value, key)
    q = obs["FS-Q05"]
    for prefix in ("case", "unicode"):
        old = identity(q[prefix + "_original_identity"], prefix + " original")
        lookup = call(q[prefix + "_lookup"], prefix + " lookup")
        created = call(q[prefix + "_create"], prefix + " create")
        if lookup >= 0:
            exact(identity(q[prefix + "_lookup_identity"], prefix + " lookup"), old, prefix + " alias identity")
            call(q[prefix + "_create"], prefix + " alias exclusive create", -1, errors["EEXIST"])
            exact(q[prefix + "_second_identity"], None, prefix + " exclusive collision")
        else:
            exact(q[prefix + "_lookup"]["error"], errors["ENOENT"], prefix + " distinct lookup error")
            exact(q[prefix + "_lookup_identity"], None, prefix + " failed lookup identity")
            require(created >= 0, prefix + " distinct name was not creatable")
            require(identity(q[prefix + "_second_identity"], prefix + " second") != old, prefix + " distinct identity")
    call(q["invalid_utf8_create"], "invalid UTF-8 characterization")
    call(q["symlink_nofollow"], "nofollow symlink", -1, errors["ELOOP"])
    exact(q["directory_is_regular"], False, "nonregular profile boundary")
    exact(q["held_directory_after_rename_hex"], "68656c64", "retained parent after rename")
    require(isinstance(q["names_hex"], list) and q["names_hex"], "missing original directory name spellings")
    require(all(isinstance(value, str) and re.fullmatch(r"(?:[0-9a-f]{2})+", value) for value in q["names_hex"]), "invalid raw filename bytes")
    require(len(set(q["names_hex"])) == len(q["names_hex"]), "duplicated directory names")
    names = set(q["names_hex"])
    require("4361736550726f6265" in names, "original case spelling disappeared")
    exact("6361736570726f6265" in names, q["case_create"]["return"] >= 0,
          "case alias/collision versus original directory entries")
    unicode_names = {"756e69636f64652dc3a9", "756e69636f64652d65cc81"} & names
    exact(len(unicode_names), 1 if q["unicode_lookup"]["return"] >= 0 else 2,
          "Unicode equivalence versus original directory entries")
    if env["filesystem"].lower() == "apfs":
        require("756e69636f64652dc3a9" in unicode_names,
                "APFS original composed filename spelling was not preserved")
    if q["invalid_utf8_create"]["return"] >= 0:
        require("696e76616c69642dff" in q["names_hex"], "unrepresentable filename disappeared")
    else:
        require("696e76616c69642dff" not in names, "failed byte-name creation changed directory")
    q = obs["FS-Q06"]
    for key, value in {"zero_read": 0, "short_read": 3, "eof_read": 0, "zero_write": 0,
                       "large_seek": 4294967313, "large_write": 1, "large_pread": 1,
                       "truncate": 0, "append_first": 1, "append_second": 1, "fsync": 0}.items():
        call(q[key], key, value)
    for key, value in {"short_hex": "616263", "large_size": 4294967314, "large_hex": "5a",
                       "position_after_truncate": 4294967314, "size_after_truncate": 2,
                       "after_truncate_hex": "6162", "append_hex": "784142"}.items():
        exact(q[key], value, key)
    if platform == "linux":
        exact(q["fullfsync"], None, "Darwin-only durability primitive")
    else:
        call(q["fullfsync"], "F_FULLFSYNC characterization")
    call(q["partial_first"], "bounded first partial write", 4)
    call(q["partial_second"], "write at file-size limit", -1, errors["EFBIG"])
    exact(q["partial_child_exit"], 0, "partial-effect child completion")
    exact(q["partial_size"], 4, "partial effect preserved after error")
    exact(q["partial_hex"], "41424344", "partial bytes preserved after error")
    q = obs["FS-Q08"]
    call(q["parent_lock"], "parent advisory lock", 0)
    require(call(q["child_open"], "uncooperative child open") >= 0, "child open unexpectedly blocked")
    call(q["child_write"], "uncooperative child write", 1)
    call(q["child_lock"], "cooperating child advisory lock", -1, errors["EWOULDBLOCK"])
    exact(q["child_exit"], 0, "bounded child completion")
    exact(q["content_hex"], "4e6f6c64", "native actor effect under advisory lock")


def win_identity(value, label):
    require(isinstance(value, dict) and value.keys() == {"volume_serial", "file_index_high", "file_index_low"},
            f"invalid Windows identity: {label}")
    for key, number in value.items():
        integer(number, label + " " + key, 0)
        require(number <= 0xffffffff, "Windows identity field width")
    return tuple(value[key] for key in ("volume_serial", "file_index_high", "file_index_low"))


def win_open(value, label, opened=None, error=None, defined_success=False):
    require(isinstance(value, dict) and value.keys() == {"opened", "error"}, "invalid CreateFileW record " + label)
    require(type(value["opened"]) is bool, "opened must be boolean")
    if opened is not None:
        exact(value["opened"], opened, label + " result")
    if not value["opened"]:
        integer(value["error"], label + " error", 1)
    elif defined_success:
        integer(value["error"], label + " success error", 0)
    else:
        exact(value["error"], None, label + " unspecified success error")
    if error is not None:
        exact(value["error"], error, label + " defined error")


def win_bool(value, label, success=True, error=None, count=None):
    require(isinstance(value, dict) and "success" in value and "error" in value, "invalid Win32 result " + label)
    exact(value["success"], success, label + " success")
    if success:
        exact(value["error"], None, label + " unspecified success error")
    else:
        integer(value["error"], label + " error", 1)
        if error is not None:
            exact(value["error"], error, label + " error")
    if count is not None:
        exact(value.get("count"), count, label + " count")
    elif "count" in value and not success:
        exact(value["count"], None, label + " unspecified failed count")


def win_deletion(q, classic, env):
    exact(q["method"], "FileDispositionInfo" if classic else "DeleteFileW", "selected deletion API")
    exact(q["delete_success"], True, "deletion request")
    exact(q["delete_error"], None, "deletion success error")
    old = win_identity(q["old_identity"], "retained old object")
    exact(q["retained_duplicate_byte"], 68, "deletion/new name does not retarget retained duplicate")
    metadata = q["state_after_delete"]
    require(isinstance(metadata, dict) and metadata.keys() == {"exists", "error", "size"}, "deletion metadata shape")
    require(type(metadata["exists"]) is bool, "deletion metadata result")
    # Metadata lookup is recorded independently of CreateFile admission. A
    # visible attributes entry does not establish that a pending file can reopen.
    if metadata["exists"]:
        exact(metadata, {"exists": True, "error": None, "size": 1}, "retained deletion metadata")
    else:
        integer(metadata["error"], "deleted metadata error", 1)
        require(metadata["error"] in (2, 5, 303), "unexpected deleted metadata failure class")
        exact(metadata["size"], None, "failed deletion metadata size")
    if classic:
        win_open(q["reopen_while_open"], "explicit classic pending reopen", False, 5)
        win_open(q["reopen_while_duplicate"], "explicit classic duplicate reopen", False, 5)
        win_open(q["recreate_while_duplicate"], "classic pending create", False)
        # Existing-name collision and delete-pending/access-denied conditions
        # overlap here. This fixture does not prescribe their error precedence.
        # MS-FSA 2.1.5.1.2 FILE_CREATE returns STATUS_OBJECT_NAME_COLLISION;
        # deletion admission also supplies STATUS_DELETE_PENDING. Preserve the
        # exact observed Win32 winner; no arbitrary nonzero error is accepted.
        require(q["recreate_while_duplicate"]["error"] in (5, 80, 303), "classic CREATE_NEW failure class")
        exact(q["new_identity_while_duplicate"], None, "classic pending create must not publish a new object")
        exact(q["state_after_final_old_close"], {"exists": False, "error": 2, "size": None}, "classic final-close visibility")
        win_open(q["recreation_after_final_old_close"], "classic recreate after cleanup", True)
        new = win_identity(q["new_identity_after_final_old_close"], "new classic name binding")
        # After complete destruction, the native ID may legitimately be reused.
    else:
        # This observation profile is intentionally build-qualified, not a
        # universal interpretation of DeleteFileW's internal disposition flags.
        exact(env["os"], "Windows 10.0.20348", "qualified DeleteFileW default profile")
        win_open(q["reopen_while_open"], "observed DeleteFileW reopen", False, 2)
        win_open(q["reopen_while_duplicate"], "observed DeleteFileW duplicate reopen", False, 2)
        win_open(q["recreate_while_duplicate"], "DeleteFileW name reuse while old object retained", True)
        new = win_identity(q["new_identity_while_duplicate"], "new object while old object retained")
        require(new != old, "new deletion name reused the still-retained old object")
        exact(q["state_after_final_old_close"], {"exists": True, "error": None, "size": 0}, "old cleanup preserves recreated name")
        win_open(q["recreation_after_final_old_close"], "second create sees recreated binding", False, 80)
        exact(q["new_identity_after_final_old_close"], None, "failed second create has no identity")
    exact(win_identity(q["final_name_identity"], "final name binding"), new, "final name remains the admitted new incarnation")


def windows(doc):
    env = environment(doc, "windows")
    exact(env["architecture"], "x86_64", "Windows native x64 architecture")
    exact(env.get("pointer_bits"), 64, "Windows pointer width")
    require(env["filesystem"].upper() == "NTFS", "this Windows predicate profile requires local NTFS")
    exact(env.get("drive_type"), 3, "local fixed Windows volume")
    volume = integer(env.get("volume_serial"), "volume serial", 0)
    require(volume <= 0xffffffff, "volume serial width")
    case_config = env.get("directory_case_configuration")
    require(isinstance(case_config, dict) and case_config.keys() == {"success", "error", "flags"}, "directory case query shape")
    require(type(case_config["success"]) is bool, "directory case query status")
    if case_config["success"]:
        exact(case_config["error"], None, "case query success error")
        integer(case_config["flags"], "directory case flags", 0)
    else:
        integer(case_config["error"], "directory case query failure", 1)
        exact(case_config["flags"], None, "failed case query output")
    exact(doc.get("cleanup_success"), True, "Windows isolated cleanup")
    exact(doc.get("failure"), None, "Windows fixture failure")
    rows = doc.get("scenarios")
    require(isinstance(rows, list), "Windows scenario array")
    exact([row.get("id") for row in rows], ["FS-Q01", "FS-Q02", "FS-Q03", "FS-Q04", "FS-Q05", "FS-Q06", "FS-Q08"], "Windows inventory")
    obs = {row["id"]: row["observations"] for row in rows}
    def volumes(value):
        if isinstance(value, dict):
            if value.keys() == {"volume_serial", "file_index_high", "file_index_low"}:
                win_identity(value, "captured volume member")
                exact(value["volume_serial"], volume, "fixture identity volume")
            else:
                for child in value.values():
                    volumes(child)
        elif isinstance(value, list):
            for child in value:
                volumes(child)
    volumes(obs)
    q = obs["FS-Q01"]
    require(isinstance(q["cases"], list) and len(q["cases"]) == 10, "Windows disposition matrix inventory")
    for row, (disposition, existed) in zip(q["cases"], itertools.product(range(1, 6), (False, True))):
        exact(row["disposition"], disposition, "disposition")
        exact(row["existed_before"], existed, "preexisting condition")
        exact(row["access"], 0xc0000000, "disposition requested rights")
        exact(row["share"], 7, "disposition share categories")
        opened = not ((disposition == 1 and existed) or (disposition in (3, 5) and not existed))
        status = 80 if disposition == 1 and existed else 2 if not opened else \
            (183 if existed else 0) if disposition in (2, 4) else None
        win_open(row["result"], "disposition", opened, status, disposition in (2, 4))
        exists_after = existed or opened
        size = (4 if existed and disposition not in (2, 5) else 0) if exists_after else None
        exact(row["opened_size"], size if opened else None, "opened size")
        exact(row["state_after"], {"exists": exists_after, "error": None if exists_after else 2, "size": size}, "disposition namespace effect")
        exact(row["contents_after_hex"], ("61626364" if size == 4 else "") if exists_after else None, "disposition content effect")
    win_open(q["sharing_conflict"], "destructive sharing conflict", False, 32)
    exact(q["conflict_size_after"], 4, "sharing failure must not truncate")
    exact(q["conflict_contents_after_hex"], "61626364", "sharing failure bytes")
    q = obs["FS-Q02"]
    for key, value in {"first_byte": 97, "duplicate_byte": 98, "independent_byte": 97,
                       "shared_position": 2, "independent_position": 1, "close_original_success": True,
                       "read_after_original_close": 99, "close_duplicate_success": True, "close_independent_success": True}.items():
        exact(q[key], value, key)
    exact(win_identity(q["original_identity"], "original"), win_identity(q["independent_identity"], "independent"), "same object, separate open")
    q = obs["FS-Q03"]
    for key in ("new_access_conflict", "after_original_close_conflict", "new_share_conflict"):
        win_open(q[key], key, False, 32)
    for key in ("after_last_duplicate_close", "metadata_only_open"):
        win_open(q[key], key, True)
    # MS-FSA 2.1.5.1.2.2 applies the R/W/D comparison only when BOTH opens
    # request one of its listed data/execute/delete categories. These ordinary
    # NTFS fixtures have no oplock or separate denial precondition.
    for key in ("metadata_zero_share_during_exclusive_data", "data_after_metadata_zero_share"):
        win_open(q[key], key, True)
    q = obs["FS-Q04"]["names"]
    for prefix in ("hard_link", "rename"):
        exact(q[prefix + "_success"], True, prefix)
        exact(q[prefix + "_error"], None, prefix + " unspecified success error")
    identity_keys = ("original_identity", "hard_link_identity", "renamed_identity", "replacement_identity",
                     "target_identity_after_open_attempt", "rebound_target_identity", "reopened_hardlink_identity")
    ids = {key: win_identity(q[key], key) for key in identity_keys}
    exact(ids["hard_link_identity"], ids["original_identity"], "Windows hardlink identity")
    exact(ids["renamed_identity"], ids["original_identity"], "Windows rename identity")
    exact(ids["target_identity_after_open_attempt"], ids["original_identity"], "rejected classic replacement target")
    exact(ids["rebound_target_identity"], ids["replacement_identity"], "closed-target Windows replacement lookup")
    exact(ids["reopened_hardlink_identity"], ids["original_identity"], "old object remains named by hardlink")
    require(ids["replacement_identity"] != ids["original_identity"], "replacement aliased retained old object")
    win_bool(q["open_target_replacement"], "classic replacement rejects open target", False, 5)
    win_bool(q["closed_target_replacement"], "classic replacement after target handles close")
    for key, value in {"retained_byte_after_rename": 65, "target_byte_after_open_attempt": 65,
                       "retained_original_byte_before_close": 65, "retained_alias_byte_before_close": 65,
                       "retained_source_byte_before_close": 66, "rebound_target_byte": 66,
                       "reopened_hardlink_byte": 65}.items():
        exact(q[key], value, key)
    for key in ("source_state_after_open_attempt", "target_state_after_open_attempt"):
        exact(q[key], {"exists": True, "error": None, "size": 1}, key)
    exact(q["source_state_after_closed_attempt"], {"exists": False, "error": 2, "size": None},
          "source name consumed by successful closed-target replacement")
    win_deletion(obs["FS-Q04"]["delete_file_api"], False, env)
    win_deletion(obs["FS-Q04"]["classic_disposition"], True, env)
    q = obs["FS-Q04"]["delete_on_close"]
    win_open(q["reopen_after_source_close"], "delete-on-close surviving duplicate", True)
    win_open(q["reopen_after_duplicate_close"], "delete-on-close cleanup", False, 5)
    exact(q["independent_byte"], 67, "independent delete-on-close retention")
    exact(q["state_after_final_close"], {"exists": False, "error": 2, "size": None}, "delete-on-close final visibility")
    q = obs["FS-Q05"]
    if case_config["success"]:
        exact(q["case_variant"]["result"]["opened"], not bool(case_config["flags"] & 1), "directory case configuration versus lookup")
    reference = None
    for key in ("case_variant", "trailing_dot", "trailing_space", "dot_component", "extended_trailing_dot"):
        item = q[key]
        require(item.keys() == {"result", "identity", "same_object"}, "path relation shape")
        expected = False if key == "extended_trailing_dot" else None if key == "case_variant" else True
        win_open(item["result"], key, expected)
        if item["result"]["opened"]:
            current = win_identity(item["identity"], key)
            exact(item["same_object"], True, key + " alias")
            if reference is not None:
                exact(current, reference, key + " object relation")
            reference = current
        else:
            exact(item["identity"], None, key + " failed identity")
            exact(item["same_object"], None, key + " failed identity relation")
            exact(item["result"]["error"], 2, key + " nonexistent spelling")
    win_open(q["unicode_nfc"], "NTFS NFC create", True)
    win_open(q["unicode_nfd"], "NTFS NFD create", True)
    nfc = win_identity(q["unicode_nfc_identity"], "NFC")
    nfd = win_identity(q["unicode_nfd_identity"], "NFD")
    require(nfc != nfd, "NTFS Unicode spellings collapsed")
    exact(q["unicode_same_object"], False, "NTFS Unicode identity relation")
    win_open(q["unpaired_surrogate"], "unpaired UTF-16 characterization")
    q = obs["FS-Q06"]
    for key, count in {"zero_read": 0, "zero_write": 0, "short_read": 4, "eof_read": 0, "append": 1}.items():
        win_bool(q[key], key, count=count)
    for key, value in {"zero_read_position": 0, "zero_write_position": 0, "size_after_zero": 4,
                       "short_read_hex": "61626364", "position_after_eof": 4, "large_position": 4294967313,
                       "size_after_large_seek": 4, "contents_after_hex": "61625a", "close_success": True,
                       "close_error": None}.items():
        exact(q[key], value, key)
    win_bool(q["negative_seek"], "negative seek", False, 131)
    win_bool(q["truncate"], "SetEndOfFile")
    exact(q["truncate"]["size"], 2, "truncated size")
    exact(q["truncate"]["position"], 2, "truncate retains current position")
    win_bool(q["flush"], "FlushFileBuffers")
    win_bool(q["reduced_rights_write"], "reduced duplicate write", False, 5)
    q = obs["FS-Q08"]
    for key, value in {"child_before_close_exit": 32, "child_after_original_close_exit": 32,
                       "child_after_last_duplicate_exit": 0, "retiring_child_exit": 37, "byte_after_child_retirement": 82}.items():
        exact(q[key], value, key)
    win_open(q["open_after_child_retirement"], "cross-process retirement", True)


def semantic(doc, platform):
    require(isinstance(doc, dict), "observation document must be an object")
    if platform == "model":
        model(doc)
    else:
        exact(doc.get("schema"), "forge-fs-native-v1", "native schema")
        if platform == "windows":
            windows(doc)
        elif platform in ("darwin", "linux"):
            posix(doc, platform)
        else:
            raise ValueError("unknown native platform")


def validate_views(raw, normalized, platform):
    document = parse(raw)
    exact(document, normalized, "raw/normalized typed equality")
    semantic(document, platform)


def self_check(doc, platform):
    semantic(doc, platform)
    mutations = []
    def add(name, fn):
        changed = copy.deepcopy(doc)
        fn(changed)
        mutations.append((name, changed))
    add("wrong-profile", lambda d: d.update(platform="wrong"))
    add("missing-scenario", lambda d: d["scenarios"].pop())
    add("duplicated-scenario", lambda d: d["scenarios"].append(copy.deepcopy(d["scenarios"][0])))
    if platform == "model":
        add("one-way-sharing", lambda d: d["sharing_rows"][2].update(compatible=True))
        add("publication-after-cutoff", lambda d: d["scenarios"][1]["facts"].update(duplicate_published=True))
        add("lost-native-effect", lambda d: d["scenarios"][12]["facts"].update(name_survives=False))
        add("independent-position-shared", lambda d: d["scenarios"][18]["facts"].update(independent_position=2))
        add("stale-incarnation-accepted", lambda d: d["scenarios"][20]["facts"].update(stale_rejected=False))
        add("numeric-boolean", lambda d: d["scenarios"][0]["facts"].update(second_settlement_rejected=1))
        add("integer-to-float", lambda d: d["scenarios"][0]["trace"][0].update(pending=1.0))
        add("missing-reservation", lambda d: d["scenarios"][0]["trace"][2].update(pending=0))
        add("double-native-close", lambda d: d["scenarios"][0]["trace"][-1].update(native_close_count=2))
        add("native-close-with-operation", lambda d: d["scenarios"][6]["trace"][3].update(native_closed=True))
        def post_destruction(d):
            row = copy.deepcopy(d["scenarios"][0]["trace"][-1])
            row["event"], row["position"] = "read-original", row["position"] + 1
            d["scenarios"][0]["trace"].append(row)
        add("operation-after-native-destruction", post_destruction)
    elif platform in ("linux", "darwin"):
        def q(d, name):
            return next(row["observations"] for row in d["scenarios"] if row["id"] == name)
        add("truncate-on-discovery", lambda d: q(d, "FS-Q01").update(size_after_open=0))
        add("creation-falsely-rolled-back", lambda d: q(d, "FS-Q01").update(created_name_survives=False))
        add("duplicate-position-independent", lambda d: q(d, "FS-Q02").update(duplicate_hex="61"))
        add("replacement-retargets-open", lambda d: q(d, "FS-Q04").update(old_after_replace_hex="6e6577"))
        add("share-lock-stops-native-write", lambda d: q(d, "FS-Q08").update(content_hex="6f6c64"))
        add("truncate-changes-position", lambda d: q(d, "FS-Q06").update(position_after_truncate=2))
        add("numeric-boolean", lambda d: q(d, "FS-Q02").update(original_append=1))
        add("integer-to-float", lambda d: q(d, "FS-Q06")["large_seek"].update(**{"return": 4294967313.0}))
        add("error-on-success", lambda d: q(d, "FS-Q06")["zero_read"].update(error=5))
        add("missing-alias-identity", lambda d: q(d, "FS-Q04")["hardlink_identity"].update(inode="999999999999999"))
        add("lost-partial-effect", lambda d: q(d, "FS-Q06").update(partial_hex=""))
        if doc["environment"]["filesystem"].lower() == "apfs":
            def changed_original_spelling(d):
                names = q(d, "FS-Q05")["names_hex"]
                q(d, "FS-Q05")["names_hex"] = list(dict.fromkeys(
                    "756e69636f64652d65cc81" if name == "756e69636f64652dc3a9" else name for name in names))
            add("lost-original-unicode-spelling", changed_original_spelling)
    elif platform == "windows":
        def q(d, name):
            return next(row["observations"] for row in d["scenarios"] if row["id"] == name)
        add("truncate-on-share-failure", lambda d: q(d, "FS-Q01").update(conflict_size_after=0))
        add("success-last-error-ignored", lambda d: q(d, "FS-Q01")["cases"][3]["result"].update(error=0))
        add("duplicate-position-independent", lambda d: q(d, "FS-Q02").update(duplicate_byte=97))
        add("one-way-sharing", lambda d: q(d, "FS-Q03").update(new_share_conflict={"opened": True, "error": None}))
        add("duplicate-releases-sharing", lambda d: q(d, "FS-Q03").update(after_original_close_conflict={"opened": True, "error": None}))
        add("metadata-only-invents-exclusive-sharing", lambda d: q(d, "FS-Q03").update(
            data_after_metadata_zero_share={"opened": False, "error": 32}))
        add("replacement-retargets-open", lambda d: q(d, "FS-Q04")["names"].update(retained_original_byte_before_close=66))
        add("classic-replacement-claims-posix-success", lambda d: q(d, "FS-Q04")["names"].update(
            open_target_replacement={"success": True, "error": None}))
        add("delete-duplicates-lost", lambda d: q(d, "FS-Q04")["classic_disposition"].update(retained_duplicate_byte=0))
        add("classic-delete-premature-recreation", lambda d: q(d, "FS-Q04")["classic_disposition"].update(
            recreate_while_duplicate={"opened": True, "error": None}))
        add("new-delete-binding-aliases-retained-object", lambda d: q(d, "FS-Q04")["delete_file_api"].update(
            new_identity_while_duplicate=copy.deepcopy(q(d, "FS-Q04")["delete_file_api"]["old_identity"])))
        add("truncate-changes-position", lambda d: q(d, "FS-Q06")["truncate"].update(position=0))
        add("failed-count-invented", lambda d: q(d, "FS-Q06")["reduced_rights_write"].update(count=99))
        add("numeric-boolean", lambda d: q(d, "FS-Q02").update(close_original_success=1))
        add("integer-to-float", lambda d: q(d, "FS-Q06").update(large_position=4294967313.0))
        add("uncoordinated-native-actor", lambda d: q(d, "FS-Q08").update(child_before_close_exit=0))
    rejected = []
    for name, changed in mutations:
        try:
            # Corrupt raw and normalized views together: equality succeeds and
            # only scenario predicates can reject the meaningful contradiction.
            validate_views(json.dumps(changed), copy.deepcopy(changed), platform)
        except (ValueError, KeyError, TypeError, IndexError):
            rejected.append(name)
        else:
            raise ValueError(f"negative control was accepted: {name}")
    mismatch = copy.deepcopy(doc)
    mismatch["platform"] = "raw-normalized-mismatch"
    try:
        validate_views(json.dumps(doc), mismatch, platform)
    except ValueError:
        rejected.append("normalized-only-mismatch")
    else:
        raise ValueError("normalized-only mismatch was accepted")
    return rejected


def positive_check(doc, platform):
    if platform == "model":
        return []
    changed = copy.deepcopy(doc)
    replacements = {}
    def renumber(value):
        if isinstance(value, dict):
            if platform == "windows" and value.keys() == {"volume_serial", "file_index_high", "file_index_low"}:
                key = (value["file_index_high"], value["file_index_low"])
                if key not in replacements:
                    replacements[key] = len(replacements) + 1
                value["file_index_high"], value["file_index_low"] = 333, replacements[key]
            elif platform != "windows" and value.keys() == {"device", "inode", "links"}:
                key = (value["device"], value["inode"])
                if key not in replacements:
                    replacements[key] = str(len(replacements) + 1000)
                value["device"], value["inode"] = "777", replacements[key]
            else:
                for child in value.values():
                    renumber(child)
        elif isinstance(value, list):
            for child in value:
                renumber(child)
    renumber(changed)
    semantic(changed, platform)
    accepted = ["coherent-native-identifier-variation"]
    if platform != "windows":
        for prefix in ("case", "unicode"):
            changed = copy.deepcopy(doc)
            q = next(row["observations"] for row in changed["scenarios"] if row["id"] == "FS-Q05")
            original = q[prefix + "_original_identity"]
            q[prefix + "_lookup"] = {"return": 101, "error": None}
            q[prefix + "_lookup_identity"] = copy.deepcopy(original)
            q[prefix + "_create"] = {"return": -1, "error": changed["environment"]["errno_constants"]["EEXIST"]}
            q[prefix + "_second_identity"] = None
            remove_name = "6361736570726f6265" if prefix == "case" else "756e69636f64652d65cc81"
            q["names_hex"] = [name for name in q["names_hex"] if name != remove_name]
            if prefix == "unicode" and "756e69636f64652dc3a9" not in q["names_hex"]:
                q["names_hex"].append("756e69636f64652dc3a9")
            semantic(changed, platform)
            accepted.append(prefix + "-equivalence-characterization")
    return accepted


SANITIZER_SCOPE = "only the standalone POSIX probe and paths it executes; no Forge/system-library instrumentation"


def normalized_path(value):
    require(isinstance(value, str) and value, "missing command path")
    return value.replace("\\", "/").rstrip("/")


def receipt_contract(receipt):
    """Bind a successful label to its recorded build, execution and native host.

    The executable itself need not be retained, so its SHA-256 is structurally
    checked, not independently authenticated. This is a consistency check.
    """
    kind, platform = receipt.get("kind"), receipt.get("platform")
    require(kind in ("model", "native"), "unknown capture kind")
    require(platform in ("model", "linux", "darwin", "windows"), "unknown capture platform")
    exact(kind == "model", platform == "model", "kind/platform consistency")
    require(type(receipt.get("sanitized")) is bool, "sanitized label must be boolean")
    require(isinstance(receipt.get("binary_sha256"), str) and
            re.fullmatch(r"[0-9a-f]{64}", receipt["binary_sha256"]), "invalid binary SHA-256")
    commands = receipt["commands"]
    def command(stage):
        selected = [row for row in commands if row["stage"] == stage]
        require(len(selected) == 1, "missing/duplicate command: " + stage)
        row = selected[0]
        require(isinstance(row.get("argv"), list) and row["argv"] and
                all(isinstance(arg, str) and arg for arg in row["argv"]), "invalid argv: " + stage)
        require(isinstance(row.get("directory"), str) and row["directory"], "missing cwd: " + stage)
        return row
    build, execute = command("compile"), command("execute")
    argv = build["argv"]
    root = normalized_path(build["directory"])
    fixture = "model.go" if kind == "model" else "windows.cpp" if platform == "windows" else "posix.cpp"
    source = root + "/docs/research/guest-filesystem-qualification/" + fixture
    require(sum(normalized_path(arg) == source for arg in argv) == 1, "build does not select the recorded fixture source")
    if platform == "windows":
        outputs = [arg[4:] for arg in argv if arg.startswith("/Fe:")]
        require(len(outputs) == 1, "missing/duplicate MSVC output target")
        for option in ("/std:c++20", "/EHsc", "/W4", "/WX", "/O2"):
            require(option in argv, "missing Windows fixture compiler option: " + option)
        binary = outputs[0]
    else:
        require(argv.count("-o") == 1 and argv.index("-o") + 1 < len(argv), "missing/duplicate compiler output target")
        binary = argv[argv.index("-o") + 1]
    exact(normalized_path(execute["argv"][0]), normalized_path(binary), "execute target differs from compiled binary")
    executable_name = "/fs-probe.exe" if receipt.get("host", {}).get("os") == "windows" else "/fs-probe"
    require(normalized_path(binary).endswith(executable_name), "unexpected fixture executable name")
    exact(normalized_path(execute["directory"]), root, "compile/execute source roots differ")
    if kind == "model" or platform == "windows":
        exact(len(execute["argv"]), 1, "unexpected model/Windows fixture arguments")
    else:
        require(len(execute["argv"]) in (1, 2), "unexpected POSIX fixture arguments")
        for option in ("-std=c++20", "-Wall", "-Wextra", "-Werror", "-Wconversion"):
            require(option in argv, "missing POSIX compiler option: " + option)
    if receipt["sanitized"]:
        require(kind == "native" and platform in ("linux", "darwin"), "unsupported sanitizer platform/kind")
        exact(receipt.get("sanitizer_scope"), SANITIZER_SCOPE, "sanitizer scope")
        for option in ("-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-fno-omit-frame-pointer", "-g", "-O1"):
            require(option in argv, "sanitized label lacks instrumentation option: " + option)
        require(not any(arg.startswith("-fno-sanitize=") for arg in argv), "sanitizers disabled by later option")
    else:
        exact(receipt.get("sanitizer_scope"), "none", "unsanitized scope")
        require(not any(arg.startswith("-fsanitize") or arg.startswith("-fno-sanitize") for arg in argv),
                "ordinary capture unexpectedly carries sanitizer options")
    host = receipt.get("host")
    require(isinstance(host, dict), "capture host metadata")
    for key in ("os", "architecture", "go"):
        require(isinstance(host.get(key), str) and host[key], "missing capture host " + key)
    env = receipt["observations"]["environment"]
    if kind == "model":
        exact(argv[1:3], ["build", "-o"], "model build invocation")
        exact(len(argv), 5, "model build argument inventory")
        exact(env["os"], host["os"], "model execution OS")
        exact(env["architecture"], host["architecture"], "model execution architecture")
        toolchain = command("toolchain")
        exact(toolchain["argv"], [argv[0], "version"], "model compiler identity command")
        exact(toolchain["stdout"].strip(), "go version " + env["compiler"] + " " + host["os"] + "/" + host["architecture"],
              "model compiler/runtime identity")
    else:
        exact(host["os"], platform, "native capture host OS")
        if platform == "windows":
            exact(host["architecture"], "amd64", "Windows capture architecture")
            require(env["os"].startswith("Windows "), "Windows fixture OS")
            exact(env["architecture"], "x86_64", "Windows fixture architecture")
        elif platform == "darwin":
            exact(host["architecture"], "arm64", "Darwin capture architecture")
            exact(env["os"], "Darwin", "Darwin fixture OS")
            exact(env["architecture"], "arm64", "Darwin fixture architecture")
            exact(command("darwin-os")["argv"], ["sw_vers"], "Darwin OS identity command")
            exact(command("darwin-sdk")["argv"], ["xcrun", "--sdk", "macosx", "--show-sdk-version"], "Darwin SDK identity command")
            sdk_command = command("darwin-sdk-path")
            exact(sdk_command["argv"], ["xcrun", "--sdk", "macosx", "--show-sdk-path"], "Darwin SDK path command")
            sdk_path = sdk_command["stdout"].strip()
            require(sdk_path.startswith("/") and sdk_command["stdout"].splitlines() == [sdk_path],
                    "Darwin SDK lookup must identify one absolute path")
            exact(host.get("sdk_path"), sdk_path, "Darwin normalized SDK path")
            require(argv.count("-isysroot") == 1 and argv.index("-isysroot") + 1 < len(argv),
                    "Darwin compilation needs one recorded SDK sysroot")
            exact(argv[argv.index("-isysroot") + 1], sdk_path, "Darwin compiler SDK differs from lookup")
        else:
            exact(env["os"], "Linux", "Linux fixture OS")
            machines = {"amd64": {"x86_64"}, "arm64": {"aarch64", "arm64"}}
            require(host["architecture"] in machines and env["architecture"] in machines[host["architecture"]],
                    "Linux capture/fixture architecture disagreement")
        if platform != "windows":
            toolchain = command("toolchain")
            exact(toolchain["argv"], [argv[0], "--version"], "native compiler identity command")
            require(isinstance(toolchain["stdout"], str) and toolchain["stdout"].strip(), "missing native compiler version")
    for stage in ("source-identity", "source-identity-after"):
        identity_command = command(stage)
        exact(normalized_path(identity_command["directory"]), root, "source identity cwd")
        expected_args = [root + "/docs/research/guest-filesystem-qualification/revision.py", "--expected-revision",
                         receipt["expected_source_revision"], "--kind", kind, "--platform", platform]
        exact([normalized_path(identity_command["argv"][1]), *identity_command["argv"][2:]], expected_args,
              "source identity command arguments")


def receipt_self_check(receipt):
    receipt_contract(receipt)
    mutations = []
    changed = copy.deepcopy(receipt)
    changed.update(sanitized=True, sanitizer_scope=SANITIZER_SCOPE)
    build = next(row for row in changed["commands"] if row["stage"] == "compile")
    build["argv"] = [arg for arg in build["argv"] if not arg.startswith("-fsanitize")]
    mutations.append(("sanitizer-label-without-instrumentation", changed))
    changed = copy.deepcopy(receipt)
    next(row for row in changed["commands"] if row["stage"] == "execute")["argv"][0] += ".other"
    mutations.append(("executed-binary-differs-from-build", changed))
    changed = copy.deepcopy(receipt)
    changed["observations"]["environment"]["architecture"] = "unrelated-architecture"
    mutations.append(("fixture-host-architecture-disagreement", changed))
    changed = copy.deepcopy(receipt)
    changed["binary_sha256"] = "not-a-binary-digest"
    mutations.append(("invalid-binary-digest", changed))
    if receipt["platform"] == "darwin":
        changed = copy.deepcopy(receipt)
        argv = next(row for row in changed["commands"] if row["stage"] == "compile")["argv"]
        index = argv.index("-isysroot")
        del argv[index:index + 2]
        mutations.append(("sdk-sysroot-missing", changed))
        changed = copy.deepcopy(receipt)
        argv = next(row for row in changed["commands"] if row["stage"] == "compile")["argv"]
        argv[argv.index("-isysroot") + 1] = "/unrecorded/SDK"
        mutations.append(("sdk-sysroot-disconnected-from-lookup", changed))
        changed = copy.deepcopy(receipt)
        changed["host"]["sdk_path"] = "/unrecorded/SDK"
        mutations.append(("sdk-normalized-path-mismatch", changed))
        changed = copy.deepcopy(receipt)
        next(row for row in changed["commands"] if row["stage"] == "darwin-sdk-path")["stdout"] += "/unrecorded/second-sdk\n"
        mutations.append(("sdk-multiline-lookup", changed))
    rejected = []
    for name, changed in mutations:
        try:
            receipt_contract(changed)
        except (ValueError, KeyError, TypeError, IndexError):
            rejected.append(name)
        else:
            raise ValueError("receipt negative control accepted: " + name)
    return rejected


def historical(path, history):
    receipt = parse(path.read_bytes())
    exact(receipt.get("schema"), "forge-fs-capture-v1", "receipt schema")
    expected = require_commit(receipt.get("expected_source_revision"), "expected producer")
    history.commit(expected)
    require(history.is_ancestor(BASELINE, expected), "producer does not descend from audited baseline")
    require(receipt.get("status") in ("passed", "failed"), "invalid capture status")
    if receipt["status"] == "failed" and "identity" not in receipt:
        require(isinstance(receipt.get("failure"), str) and receipt["failure"], "failed run lacks explanation")
        return receipt, None
    identity_record = receipt["identity"]
    exact(identity_record.get("source_revision"), expected, "producer revision binding")
    exact(identity_record.get("audited_baseline"), BASELINE, "audit baseline binding")
    exact(identity_record.get("committed_source"), True, "committed source")
    sources = identity_record.get("source_files")
    exact(set(sources), set(source_paths(receipt["kind"], receipt["platform"])), "source scope")
    for source, digest in sources.items():
        require(isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest), "invalid source digest")
        exact(sha256(history.read(expected, source)), digest, "committed producer: " + source)
    commands = receipt.get("commands")
    require(isinstance(commands, list) and commands, "missing command records")
    for row in commands:
        integer(row.get("exit_code"), "command exit")
        require(type(row.get("timed_out")) is bool, "timeout must be boolean")
    if receipt["status"] == "passed":
        require(all(row["exit_code"] == 0 and not row["timed_out"] for row in commands), "passed capture contains failed command")
        for stage in ("source-identity", "compile", "execute", "semantic-validation", "source-identity-after"):
            require(sum(row["stage"] == stage for row in commands) == 1, "missing/duplicate capture stage " + stage)
        for stage in ("source-identity", "source-identity-after"):
            actual = parse(next(row["stdout"] for row in commands if row["stage"] == stage))
            exact(actual, identity_record, "recorded source identity " + stage)
        raw = (path.parent / "raw.json").read_bytes()
        exact(sha256(raw), receipt.get("raw_sha256"), "raw observation digest")
        exact(raw.decode(), next(row["stdout"] for row in commands if row["stage"] == "execute"), "raw execution output")
        validate_views(raw, receipt.get("observations"), receipt["platform"])
        receipt_contract(receipt)
        if receipt["kind"] == "native":
            exact(next(row["stderr"] for row in commands if row["stage"] == "execute"), "", "native cleanup/sanitizer diagnostics")
            exact(receipt["host"]["os"], receipt["platform"], "capture host matches native claim")
            if receipt["platform"] == "darwin":
                exact(receipt["host"]["architecture"], "arm64", "capture Darwin architecture")
            if receipt["platform"] == "windows":
                exact(receipt["host"]["architecture"], "amd64", "capture Windows architecture")
    else:
        require(isinstance(receipt.get("failure"), str) and receipt["failure"], "failed run lacks explanation")
        if (path.parent / "raw.json").exists():
            raw = (path.parent / "raw.json").read_bytes()
            exact(sha256(raw), receipt.get("raw_sha256"), "failed raw digest")
            execution = [row for row in commands if row["stage"] == "execute"]
            require(len(execution) == 1, "failed raw output lacks its execution command")
            exact(raw.decode(), execution[0]["stdout"], "failed raw execution output")
            if "observations" in receipt:
                exact(parse(raw), receipt["observations"], "failed raw/normalized typed equality")
    return receipt, Observation(str(path), expected, sources)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    raw = sub.add_parser("raw")
    raw.add_argument("--file", type=Path, required=True)
    raw.add_argument("--platform", choices=("model", "linux", "darwin", "windows"), required=True)
    raw.add_argument("--self-check", action="store_true")
    for name in ("historical", "applicability"):
        child = sub.add_parser(name)
        child.add_argument("--evidence", type=Path, default=HERE / "evidence")
        child.add_argument("--history", type=Path, default=ROOT)
        child.add_argument("--self-check", action="store_true")
        child.add_argument("--require-native", action="store_true")
        child.add_argument("--target", default="HEAD")
    args = parser.parse_args()
    if args.command == "raw":
        doc = parse(args.file.read_bytes())
        semantic(doc, args.platform)
        negatives = self_check(doc, args.platform) if args.self_check else []
        positives = positive_check(doc, args.platform) if args.self_check else []
        print(json.dumps({"status": "passed", "platform": args.platform, "negative_controls": negatives,
                          "positive_controls": positives}, indent=2))
        return
    paths = sorted(args.evidence.rglob("receipt.json")) if args.evidence.is_dir() else [args.evidence]
    if not paths:
        raise MissingEvidence(f"no retained receipts in {args.evidence}")
    history = History(args.history)
    report, native = [], set()
    for path in paths:
        receipt, observation = historical(path, history)
        item = {"receipt": str(path), "historical_integrity": "passed", "recorded_outcome": receipt["status"],
                "platform": receipt["platform"]}
        if receipt["status"] == "passed":
            if args.self_check:
                item["negative_controls"] = self_check(receipt["observations"], receipt["platform"])
                item["positive_controls"] = positive_check(receipt["observations"], receipt["platform"])
                item["receipt_negative_controls"] = receipt_self_check(receipt)
            if receipt["platform"] == "windows" and receipt["observations"]["environment"]["filesystem"].upper() == "NTFS":
                native.add("windows-ntfs")
            if receipt["platform"] == "darwin" and receipt["observations"]["environment"]["filesystem"].lower() == "apfs":
                q = next(row["observations"] for row in receipt["observations"]["scenarios"] if row["id"] == "FS-Q05")
                native.add("darwin-apfs-" + ("ci" if q["case_lookup"]["return"] >= 0 else "cs"))
        if args.command == "applicability" and observation:
            item["applicability"] = compare(history, observation, args.target)
        report.append(item)
    required = {"windows-ntfs", "darwin-apfs-ci", "darwin-apfs-cs"}
    gaps = sorted(required - native)
    print(json.dumps({"results": report, "native_gaps": gaps, "applicability_scope": APPLICABILITY_SCOPE}, indent=2))
    if args.require_native:
        require(not gaps, "missing native qualification: " + ", ".join(gaps))


if __name__ == "__main__":
    try:
        main()
    except (MissingEvidence, FileNotFoundError) as error:
        print(f"INCOMPLETE: {error}", file=sys.stderr)
        sys.exit(2)
    except (ValueError, KeyError, TypeError, IndexError) as error:
        print(f"FAILED: {error}", file=sys.stderr)
        sys.exit(1)
