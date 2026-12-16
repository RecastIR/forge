# Reproduce the Q5a record

Start at the root of a clean Forge checkout with the **local** objects in
[the source map](sources.json). The measured reader is
`e23cc99476d0cf66fff741715a9bd9cdf7abd6b0`,
tree `741139809063e3d12d032f626f2c8a10b6d42ed0`.
The evidence-only publication keeps the same reader ID. The first
missing object or mismatched source stops replay. Do not fetch or replace
inputs. The historical test merge is metadata only, as explained in the
[freeze](contract.md).

Use the installed Darwin Python 3.12.16, standard library and Git. Use
one development slot and no heavy allocation. There is no package setup
or native build. The profile denies network access to the whole process
tree. The Python audit hook permits only serial local Git reads during
initial binding and forbids subprocesses during reconciliation. Only
[the fixture writer](synthetic.py) emits simulated receipts. `check` and
`replay` fail if the writer or campaign modules are loaded.

## Commands

The commands below use the same interpreter, options and macOS sandbox
as the measurements. Invoke the script directly. Importing it under
`verify` could shadow a historical module with that same name.
`q5a_offline` abbreviates one command. Run them
in order, waiting for each process to finish. Each invocation prints a
new private run directory on the first line of stderr. Keep the roots
until the comparison is complete. Assign `A` and `B` to the two exercise
directories, `R` to the replay directory and `K` to the recheck directory
as they are printed. Use absolute paths starting with `/private/tmp/`.
The names are deliberately absent from the published evidence.

```sh
Q=docs/research/tooling-architecture/tool-r7-q5a
q5a_offline() {
    /usr/bin/sandbox-exec -p '(version 1)(allow default)(deny network*)' \
        /opt/homebrew/bin/python3.12 -I -S -B "$Q/verify.py" "$@"
}
q5a_offline focused
q5a_offline exercise   # A
q5a_offline exercise   # B
q5a_offline replay "$B/relocated/bundles"   # R
q5a_offline recheck "$B/relocated/bundles"  # K
q5a_offline compare "$A" "$B" "$R" "$K"
q5a_offline check witness "$B/relocated/bundles/witness"
q5a_offline check witness "$B/invalid"
q5a_offline check witness "$B/relocated/bundles/watchdog"
```

The last two commands deliberately exit **1**. For `invalid`, require `request.interpreter`
at `dev/native_executable#0` with `/bin/python3.11` in place of the
expected `/bin/python3.12`. No such interpreter is launched. For
`watchdog`, require the [complete semantic failure](evidence/watchdog.json)
with only `terminal.watchdog` at `dev/native_console#0`. All the
earlier commands must exit 0. A missing source, skipped test, budget stop,
mismatched result or wrong rejection reason invalidates the exercise.
For a single supplied bundle use `check PROFILE ABSOLUTE_DIRECTORY`
with `witness`, `parent`, `jump` or `history`. The [wire contract](wire.md)
defines the separate failure, integrity and authority results.

## What to verify

1. `focused` runs the [unit and focused integration tests](test_q5a.py).
   It compares two distinct legal schedules and repeats the interleaved
   one byte for byte. Tests cover mandatory files without descriptors,
   retained streams, retirement order, archive metadata, XML and JSON.
2. Each `exercise` rebuilds the parent, jump and witness profiles,
   generates new bundles, reopens them and tests the entire catalogue. The
   [campaign](campaign.py) reads a fresh intact twin before each
   mutation. It verifies the rule and occurrence and checks member
   seals where the framing is meant to remain valid. The joint omission
   additionally audits every producer link, count and byte total. The
   [historical controls](historical_fixtures.py) retain the old verdicts.
   Generated inputs are renamed to `relocated/bundles` within their
   own root. No original `generated` directory remains.
3. `replay` runs in another interpreter. It requires the old location
   to be absent both before and after readback, verifies every delivered
   bundle from the second root and exports the same canonical results
   without constructing fixtures. The failed witness is checked separately
   from the accepted profiles. Compare `watchdog.json`, its observed ZIP,
   file sizes and [v2 handoff](handoff.md#failed-witness-readback).
   `recheck` reopens the relocated C12
   inputs for witness, parent and jump, verifies the byte copies and
   repeats the C12 twins and mutations in private scratch. It never
   edits either exercise.
4. [Comparison](repeat.py) requires four distinct roots. It reopens the
   deterministic files against their indexes and compares bytes. The
   two exercises must match in full. The replay must match every
   non-campaign file including `verdict.json`, expectations, compressed
   journals, sizes, four complete v3 owner reports and handoff rows. Rechecked C12 results and raw
   excerpts must match their original lines. Compare the printed
   verdict digest and `comparison.json` to the
   [published evidence](evidence/README.md).

## Resource and custody boundary

The [monitor](limits.py) requires isolated mode with bytecode disabled,
creates an owner-only run directory and sets that as the temporary root.
It samples elapsed monotonic wall time and the sum of self and completed
child peak RSS every 250 ms on Darwin. One local Git subprocess at a
time makes the latter a conservative bound on the recorded peaks.
Scratch sums the larger of logical size and allocated blocks for
entries below that run's root. The scan runs approximately every
second, at explicit phase boundaries and before releasing readbacks.
The limits apply to each invocation including source materialization,
readback copies and generated or decompressed files. In-memory inflation
is bounded and charged to RSS. Existing local objects and inputs from
an earlier run are read in place.

Abort at 1,740 seconds, 768 MiB combined RSS or 448 MiB incremental
scratch, leaving margin below 1,800 seconds, 1 GiB and 512 MiB.
Sampling is cooperative and cannot rule out a short-lived scratch
peak between scans. Source reads and archive expansion are independently
bounded. Preserve partial outputs on interruption. The resource report's
`complete` flag describes monitor completion. Check the command status
and verdict as well. The monitor measures this offline verifier alone.
It grants no host admission, ownership, settlement or budget decision.

## Check the published subset

Run this in the clean evidence checkout from the repository root.
It checks membership and hashes for the compact files and the binding
to the measured verdict. With the run roots retained, compare their
`index.json` files to the corresponding published indexes. A and B
share the same index. R and K use `replay-index.json` and
`recheck-index.json` respectively.

```sh
Q=docs/research/tooling-architecture/tool-r7-q5a
/usr/bin/sandbox-exec -p '(version 1)(allow default)(deny network*)' \
    /opt/homebrew/bin/python3.12 -I -S -B - "$Q" <<'PY'
from hashlib import sha256
from pathlib import Path
import json
import sys

root = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root))
from limits import monitored

with monitored("evidence") as guard:
    guard.allow_git = False
    evidence = root / "evidence"
    entries = (evidence / "SHA256SUMS").read_text().splitlines()
    actual = {}
    for path in sorted(evidence.rglob("*")):
        assert not path.is_symlink()
        if path.is_file() and path != evidence / "SHA256SUMS":
            assert path.stat().st_size < 1024 * 1024
            raw = path.read_bytes()
            actual[str(path.relative_to(evidence))] = sha256(raw).hexdigest()
    assert entries == [actual[k] + "  " + k for k in sorted(actual)]
    result = json.loads((evidence / "comparison.json").read_bytes())
    assert result["identical_bytes"] is True
    assert result["verdict"]["sha256"] == actual["verdict.json"]
    names = ["index.json", "index.json", "replay-index.json", "recheck-index.json"]
    assert result["index_sha256"] == [actual[k] for k in names]
    print(len(entries), "checksums verified", actual["verdict.json"])
PY
```
