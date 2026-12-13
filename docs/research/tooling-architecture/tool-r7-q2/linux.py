"""Only in the dedicated, private procfs and PID namespace created by linux.sh."""
import os
from pathlib import Path
import sys
import time
import unittest

sys.path.insert(0, "tests/differential")
import process_owner

if (sys.argv[1:] != ["--fixture-only"] or sys.platform != "linux" or not Path("/.dockerenv").is_file()
        or os.getppid() != 1 or os.readlink("/proc/self") != str(os.getpid())
        or Path("/proc/1/comm").read_text().strip() != "docker-init"
        or "hidepid" in Path("/proc/self/mountinfo").read_text()):
    raise SystemExit("private Docker fixture namespace with matching procfs required")

try:
    process_owner.ProcessOwner(["never"])
except ValueError as error:
    assert "visibility" in str(error)
else:
    raise AssertionError("Linux launched without visibility")

def members(group):
    # This procfs belongs to the dedicated fixture namespace. Only the
    # supervisor, docker-init and the controlled test commands are visible.
    until = time.monotonic() + 0.1
    found = []
    with os.scandir("/proc") as entries:
        for index, entry in enumerate(entries):
            if time.monotonic() >= until or index > 512:
                raise TimeoutError("incomplete Linux membership")
            if not entry.name.isdecimal():
                continue
            pid = int(entry.name)
            try:
                if os.getpgid(pid) == group:
                    found.append(pid)
                    if len(found) == 2:
                        return found
            except ProcessLookupError:
                if pid == group:
                    raise
    if found != [group]:
        raise ValueError("reserved leader not visible")
    return found

process_owner.linux_members = members
suite = unittest.defaultTestLoader.loadTestsFromNames(
    ["test_differential.NativeTests", "test_retirement", "test_campaign.BatchAccounting", "test_lifecycle"])
result = unittest.TextTestRunner(verbosity=2).run(suite)
sys.exit(not result.wasSuccessful())
