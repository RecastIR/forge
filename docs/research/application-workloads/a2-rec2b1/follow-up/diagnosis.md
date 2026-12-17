# Native timing investigation

[Replay commands and sampling boundaries](reproduce.md) ·
[Per-producer totals and hashes](attribution.json) ·
[Interrupted Dev process timing](old-progress.json)

## Historical producers stay incomplete

The [earlier ledger](../validation.md) remains authoritative for those
producers. Dev was 85/89 with configuration failure, a 180.07 s console
timeout, a 95.05 s ordinary process timeout and managed refusal. Sanitize
was 88/89 with configuration failure. Its native executable suite took
173.33 s, leaving 6.67 s. Selected Release was 7/7 and Xcode passed
both configurations. The original Dev root is still quarantined with
the active marker, original progress, captures and partial receipts.
Nothing here retires that owner or completes either failed gate.

### Launcher identity

The old CMake cache registered the virtual environment's python3.
The disposable process-inventory test used its base executable under
the Homebrew Cellar. Launching it yielded a different argv identity,
`/opt/homebrew/opt/python@3.12/bin/python3.12`. The tail and preset
agreed and the digest described the observed command. An equivalent
interpreter version does not make the registered command identical.

Pin `Python3_EXECUTABLE` to that exact opt path. Load the pinned packages
via PYTHONPATH. Before expensive testing, check that the canonical
interpreter, its base executable and its launched child all report the
same path. All 15 process-inventory controls passed. The
[preflight](interpreter.py) also checks the public and internal CMake
cache, registered Python commands and the enclosing configuration test
on the selected build. On built trees the repository's inventory owner
checks the configured commands and their digests. The driver environment
can still supply build tools via PATH. No fallback, command normalization,
inventory change or TOOL.R6.1 code was needed.

## Focused diagnostic producers

These were sequential, opt-in observations with the configured CTest
watchdogs, fixture dependency and 2/2/3 worker settings. Only the named
test and its fixture ran in each invocation. Existing CTest diagnostic
output truncates long successful streams. These JUnits are useful for
timings only. All profiler events and replay results are retained below.

| Test | JUnit s | Limit s | Margin s | Saved method s | Other suite s | Fixture s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Reviewed Sanitize executable | 157.406 | 180 | 22.594 | 39.156 | 118.250 | 5.796 |
| Corrected Sanitize executable | 161.110 | 180 | 18.890 | 39.642 | 121.468 | 5.795 |
| Corrected Dev console | 179.646 | 180 | 0.354 | absent | 179.646 | 5.964 |

The fixture dependency is outside the individual watchdog. In corrected
Sanitize, 758 generator assembly, compiler and link commands consumed
5.446 s. The table below sums synchronous subprocess wall times in the
test driver. Native includes starting, running and collecting the
translated synthetic programs. The native time therefore cannot be
interpreted as guest computation alone. Unattributed time includes
Python, setup and teardown. CLI lift and contract commands include
their own internal stages, including backend work where requested.
The separate LLVM and linker rows contain only direct child invocations.

| Child group | Reviewed Sanitize s | Corrected Sanitize count / s | Saved subset count / s | Dev console count / s |
| --- | ---: | ---: | ---: | ---: |
| Synthetic preparation | 0.491 | 36 / 0.540 | 32 / 0.491 | 0 |
| Forge inspect | 0.816 | 18 / 0.815 | 15 / 0.683 | 13 / 0.444 |
| Forge lift | 30.827 | 155 / 31.543 | 15 / 3.120 | 225 / 39.070 |
| Executable contract | 13.193 | 94 / 12.755 | 30 / 1.370 | 105 / 12.529 |
| opt verify, O2, verify | 0.920 | 34 / 0.969 | 32 / 0.814 | 0 |
| llc | 1.747 | 69 / 1.769 | 64 / 1.427 | 8 / 0.359 |
| xcrun | 4.861 | 88 / 4.901 | 64 / 3.639 | 13 / 0.501 |
| Native programs | 103.324 | 259 / 106.595 | 64 / 27.950 | 392 / 124.610 |
| Other commands | 0.674 | 24 / 0.631 | 0 | 97 / 1.047 |

### How much could frame analysis explain?

The observer replayed 248 of 249 lift or contract inputs per Sanitize
suite. The unmatched command in each was a failed lift in
`test_publication_failures`. On the corrected trial's inputs, weighted
recovery took about 0.394 s reviewed and 0.363 s corrected, including
0.058 and 0.056 s for the 45 saved-method inputs. The other input set
gave 0.392 and 0.365 s. Dev console replay covered 330 of 330 inputs
and took 0.202 and 0.184 s. These estimates include all recovery and
are nested in the command categories above. They are separate static
measurements, with one sample per group, and cannot resolve small causal
differences or reconstruct the failed historical runs.

The 3.704 s difference between the two Sanitize trials includes 3.271 s
more in native children. Most of the saved method's cost follows the
distinct compilations, links and executions at two bases and two
optimization levels, with independent guard mutations. None of those
receipts can stand in for another. There is no evidence for removing or
sharing them. The Dev console margin is particularly narrow even without
the saved method. Neither isolated timing can establish hosted headroom.
No orchestration, worker count, deadline or selection changed.

The [old progress trace summary](old-progress.json) pairs matching
launch and return records only. Among 557 completed commands, 131
native children account for 79.516 s. All 58 lifts together account for
1.479 s. Launch 558 has no return at 94.451423 s. The process path
uses [--emit-process](../../../../../tests/unit/lift.cpp) and
[CompleteGroup](../../../../../compiler/src/lift/lift.cpp).
[Register-import discovery](../../../../../compiler/src/lift/recovery.cpp)
is enabled only for PeEntry. The eager frame path therefore cannot
directly account for this timeout. The trace establishes no hang or
wrong exit. The old overlap with other heavy work is a possible
contributor. These samples do not isolate the OS or prove contention.

### Raw observations

| Producer | Driver and fixture events | Recovery replay | Host samples |
| --- | --- | --- | --- |
| Reviewed Sanitize | [JSONL](reviewed.jsonl.gz) | [JSON](reviewed.profile.json.gz) | [Host](reviewed.host) |
| Corrected Sanitize | [JSONL](corrected.jsonl.gz) | [JSON](corrected.profile.json.gz) | [Host](corrected.host) |
| Corrected Dev | [JSONL](console.jsonl.gz) | [JSON](console.profile.json.gz) | [Host](console.host) |

[profile_stats.py](profile_stats.py) groups the raw rows. The compressed
replay JSON retains each invocation, SHA-256, base and method grouping
and matching observer identities. Group arrays hold exit code, recovery
wall seconds and parent CPU seconds. Timing samples show no concurrent
BUILD.1-V.2 validation. One corrected Sanitize sample includes a busy
unclassified process. No continuous host exclusivity is claimed.
