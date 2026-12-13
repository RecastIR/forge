"""Synthetic differential receipts. Never used by a production producer."""
from retirement import SCHEMA, summarize


def receipt(code=0, pid=123):
    events = [[0, "acquire", [pid, f"{pid:064x}", [], True]], [1, "primary", ["exit", code, 1]],
              [2, "scan", [code, [pid]]], [3, "settled", None], [4, "seal", None], [5, "reap", code],
              [6, "absence", "ESRCH"], [7, "release", True]]
    return summarize(dict(schema=SCHEMA, events=events))


def portable_membership():
    """Inject conservative observations for unit tests on ordinary Linux."""
    import sys
    import unittest
    import process_owner
    if sys.platform != "linux" or process_owner.linux_members is not None:
        return
    seen = {}
    def members(pid):
        seen[pid] = seen.get(pid, 0) + 1
        return (pid, pid + 1) if seen[pid] <= 2 else (pid,)
    process_owner.linux_members = members
    unittest.addModuleCleanup(setattr, process_owner, "linux_members", None)
