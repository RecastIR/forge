"""Observe a -B script launch using the same command identity as the process tests."""
import sys

from process_execution import command_digest
from process_inventory import digest


if __name__ == "__main__":
    # CMake compares this complete response literally, including any startup output.
    sys.stdout.buffer.write(b"sys.executable=" + sys.executable.encode("utf-8"))
    if not hasattr(sys, "orig_argv"):
        sys.exit("The process producer requires sys.orig_argv.")
    try:
        observed = command_digest()
    except (ValueError, OSError) as error:
        sys.exit(str(error))
    if observed != digest([sys.executable, "-B", sys.argv[0]]):
        sys.exit("The producer observed a different Python command.")
