# Old-profiler ownership negative control

This directory retains the deterministic ownership failure observed against
`98458fa2c43e904f24eff8f9e3b9e553714c6fe0`. The profiler source SHA256 is
`0df48d7198be12de0b69373e37a40f3b6067f54337cba04c01fbb31966e14d90`.
The original source remains in that Git commit; it is not copied into this directory.

The retained [result](result.json) records an outer timeout while a nested
`run_attempt()` worker remained active. The nested worker answered a pipe request
after the outer attempt returned. Its process group and session differed from
the outer worker's. The ownership assertion therefore **failed as expected**.
The disposable fixture then requested the nested worker's exit, reaped it,
and confirmed fixture cleanup. The original result and
[reproduction script](reproduce.py) are retained without modification; their
digests and source identity are recorded in [provenance.json](provenance.json).

This is a failure demonstration against the old implementation. It does not
record a corrected-profiler pass or qualify any historical v1 measurement
under BUILD.0c.1's cleanup requirements. An exit status of zero from this
reproducer means that it demonstrated the old defect and settled its fixture.
The recorded wall time is not a performance result.

## Reproduce in a disposable directory

Run the following from the repository root on Linux. The fixture uses a
process-local Linux child-subreaper setting to reap its own descendants.
That fixture mechanism introduces no dependency or platform guarantee for the
production profiler, and this result does not qualify macOS behavior.
The script waits for a pipe handshake before applying the outer wait deadline;
it does not use a guessed startup delay to establish that the nested worker is active.

```bash
negative_work=$(mktemp -d)
trap 'rm -rf "$negative_work"' EXIT
cp docs/research/compilation-validation/local/build-0c1-negative-control/reproduce.py \
  "$negative_work/reproduce.py"
python3 - "$negative_work" <<'PY'
import hashlib
from pathlib import Path
import subprocess
import sys

revision = "98458fa2c43e904f24eff8f9e3b9e553714c6fe0"
source = "tests/benchmarks/compilation/profile_validation.py"
expected = "0df48d7198be12de0b69373e37a40f3b6067f54337cba04c01fbb31966e14d90"
result = subprocess.run(
    ["git", "show", f"{revision}:{source}"],
    check=True, capture_output=True, timeout=5,
)
if hashlib.sha256(result.stdout).hexdigest() != expected:
    raise ValueError("The retrieved historical profiler has an unexpected identity")
(Path(sys.argv[1]) / "old_profile_validation.py").write_bytes(result.stdout)
PY
python3 -B "$negative_work/reproduce.py"
```

The fresh result is printed and written inside the disposable directory.
The committed observation is not overwritten. The interpreter path, process
IDs, temporary paths and timing in a fresh result will differ from the original.
The relevant original findings are `outer_result.status == "timeout"`,
`nested_alive_after_outer_return == true`,
`nested_owned_boundary_assertion == "failed-as-expected"` and
`fixture_cleanup_confirmed == true`.
