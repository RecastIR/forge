# Reproduction and resource review

## Offline review

From the repository root at this record, run the following. The offline
verifier reads only committed evidence and source. It checks the campaign
order, identities and file hashes, 18 non-overlapping timelines, exact
variant reports, both pipe EOFs, owner settlement and comparison, plus
the historical command totals. Its output includes the data in
[summary.json](summary.json) and the rows in [timings.csv](timings.csv).

```bash
set -euo pipefail
n=docs/research/application-workloads/a2-rec2b1/watchdog-investigation
p=/opt/homebrew/opt/python@3.12/bin/python3.12
"$p" -B "$n/verify.py"
```

The [original audit](original.py) additionally requires the preserved
`build/tmp/rec2b1a` scratch tree, the prior `build/tmp/rec2b1/final`
producer and private `build/tmp/rec2b1/history/a2-crt1/evidence/archives/16685765070.zip`.
It verifies the archive digest, manifest and original files, then
reconstructs the [published inventory](original.json). Re-extraction
can lose timestamp precision. The actual input ZIP was reopened locally.
No reference regeneration, external download or hosted allocation occurred.

```bash
"$p" -B "$n/original.py" | cmp - "$n/original.json"
```

[Static identities](static.json) include the toolchain at inspection and
three archived builds. Use the existing [F1 build recipe](../follow-up/reproduce.md)
for Dev only if reproducing elsewhere. This investigation reused the
three verified Dev builds. Rebuilds can differ by path, environment or
toolchain. The scripts intentionally stop on identity drift.

## Measurement recipe for an independently authorized reproduction

The measured campaign has exhausted its budget. These commands describe
its setup, not an instruction to append more trials. Use the canonical
interpreter with the pinned packages, Apple M2 Max, Darwin arm64, LLVM
23.1.5 and AppleClang 21. Keep the integrated and reviewed checkouts at
`827e96d753a96bbbc25a75735c802431c7b38947` and
`3e6105148dd437e97d2b4304b1b361899e0b2557`. The third checkout used
`5cd85b9f5ebd4dad0e244af62c20c7fdd8c3eaba` with only uncommitted
research files. Its compiled F1 source is
`fd30bef63792dcf47bac99bc71c45b9edc634d2d`.

```bash
export BASE_SRC REVIEW_SRC TOOLS  # absolute source roots and provisioned Forge tools
export PATH="$TOOLS/venv/bin:$TOOLS/llvm-23.1.5/bin:$PATH"
export PYTHONPATH="$TOOLS/venv/lib/python3.12/site-packages"
export LLVM_CONFIG="$TOOLS/llvm-23.1.5/bin/llvm-config"
export LLVM_DIR=$("$LLVM_CONFIG" --cmakedir)
export CMAKE_BUILD_PARALLEL_LEVEL=1 FORGE_DIFF_JOBS=1
t=$(mktemp -d "$PWD/build/tmp/watchdog.XXXXXXXX")
"$p" -B "$n/prepare.py" "$t/static" > "$t/static.json"
"$p" -B "$n/test_probe.py"
"$p" -B "$n/../follow-up/differential/isolate.py" "$$" > "$t/preflight.host"
"$p" -B "$n/host.py" "$t/host.done" > "$t/host.jsonl" &
monitor=$!
trap 'touch "$t/host.done"; wait "$monitor"' EXIT
"$p" -B "$n/trials.py" "$t/campaign" > "$t/trials.log" 2>&1
```

[Preparation](prepare.py) uses a private copy of each configured
`executable_contract` recipe and core archive, with a scratch LTO cache.
It builds [graph.cpp](graph.cpp) once per arm before scheduling. The
arm-independent [graph](graph.txt.gz) includes all ordered successors,
with decimal RVAs and numeric flow values. The probe only reads the
synthetic PE. It neither executes it nor substitutes for the CLI lift.

[Trials](trials.py) call `differential.run` with `fixture=arithmetic/memory_or32rm`,
`config=release`, `jobs=1`, each selected Dev Forge and a fresh output.
The suite and owner sources match across the three revisions. The
fixture-only path uses a fresh `SuiteBuild` project per pair. Its two
variants share only normal configuration, harness prerequisites and
canonical IR. The full stage used a project shared with other cases
per worker. No qualification helper receipt is fabricated for the
fixture-only path. The diagnostic records the actual Forge hash.

The [one-off continuation](remaining.py) documents the exact pause
before pair four. It binds the original log and completed pair hashes,
keeps the original order and invokes the same `pair` function. Its
SHA-256 is `19e75985dad3cf6157b0b709608b3eaadd21fe3c5a21da6cb6a40fc6a04ae62b`.
It cannot restart the completed campaign. A watchdog, missing receipt
or unsettled owner ends the campaign. Do not retry or fill a failed slot.

## How to read the observations

- [Pairs](pairs.jsonl) is compact JSON Lines, one original `pair.json`
  object per line. [Local digests](local-sha256.json) cover the original
  pretty-printed records and logs. Only the checkout prefix was replaced
  with `$SRC` in the published driver logs. Output bytes and executables
  remain local. The frozen reference digest and both stream hashes,
  tool identities, variant report, per-file hashes and run identifiers
  allow the recorded comparisons to be checked independently.
- `utc_ns` is wall epoch time at entry. Other event times are monotonic
  nanoseconds. `child_us` is the user and system delta of
  `RUSAGE_CHILDREN` around `native.execute`, with no sibling child
  collected by this driver during the interval. CPU includes process
  setup and exit. It cannot separate guest computation.
- `sys.monitoring` records selected Python lines and returns. Each
  `deadline` event carries the same absolute deadline, including the
  context manager's line revisit on exit. Subtract ten seconds from
  that value to recover the start. `read` records stream and byte count
  after the owner's read. Zero indicates EOF. Python loop revisits can
  produce multiple `select` markers per call. `observed` records the
  owner's Boolean observation result. `settled` marks the assignment
  of confirmed cleanup. The returned receipt remains authoritative.
- The [sampler](host.py) is a sibling of the driver, joined at shutdown.
  It records the last of two `top` samples, kernel pressure level and
  [ancestry-filtered activity](../follow-up/differential/isolate.py)
  with epoch ns, load, own and external tool counts and anonymized
  busy process tuples. Neither command lines nor unrelated process
  contents are retained. The drivers' pre-pair samples use their own
  ancestry root. Sampling, Python callbacks, file hashing, serial order
  and fresh builds may perturb timing or cache state. There is no
  uninstrumented paired estimate of the overhead.

## Memory and resource safety

The C++ observer owns the analyzed image for longer than the recovery
group. Decoded steps borrow stable bytes and opcode names only inside the
group's lifetime. Output consists of copied numbers, hex and names.
All three observers compiled and completed. Standalone clang-tidy with
the configured Dev flags reported exception escape from `main` and
four-level nesting in the frozen observer. It consumes one verified
fixture in a disposable process. Construction failure aborts collection
through the checked subprocess status, and the loops mirror the ordered
function, block and step traversal. No reusable production interface is
introduced. Malformed-input unwinding and new sanitizer coverage were
not exercised.

The [ordinary owner](../../../../../tests/differential/process_owner.py)
retains exclusive reaping and the leader identity until signals finish.
Only a non-destructive group absence probe follows reap. The selector
borrows the two descriptors. The owner closes pipes on success and
failure. The temporary directory and active registration unwind under
the existing context managers. The observer retains timestamps, stream
names and byte counts in memory. It acquires no pipes, sends no signals
and never attempts another wait. Callback registration and the scoped
variant gate are released on exit. This assumes default SIGCHLD, no
outside reaper and no detached descendants. No reused identity or
unrelated process was targeted.

## Checks performed

Four [synthetic controls](test_probe.py) passed. The first version
injected a wait exception after a short-lived child had already exited.
The owner reported a group signal denial, reap status zero and unconfirmed
settlement, contradicting the test's expected confirmed retirement.
The final test keeps its owned toy child alive after EOF for this
injection. It checks the original failure, retained stream and confirmed
signal retirement. A separate injected registration-release error requires
unconfirmed status and stops the next variant. This control failure
involved no fixture observation and differs from the original `−9`
cleanup with no reported errors.

The following six existing owner controls passed. The release-error
control deliberately prints an unconfirmed cleanup diagnostic.

```bash
"$p" -B tests/differential/test_differential.py -v \
 NativeTests.test_darwin_exit_observation_does_not_reap \
 NativeTests.test_signal_precedes_reap_on_success_and_failure \
 NativeTests.test_constructor_exception_after_spawn_retires_resources \
 NativeTests.test_exception_retires_child_and_preserves_primary \
 NativeTests.test_registration_release_error_does_not_bypass_retirement \
 NativeTests.test_unconfirmed_probe_cannot_publish_success
```

After the measurements, formatting and full Darwin lint passed using
the existing diagnostic compilation database. The whole-project pass
covered 157 translation units and the changed-line phase reported 126
entries. The standalone observer was checked separately.

```bash
export FORGE_STYLE_BASE=827e96d753a96bbbc25a75735c802431c7b38947
clang-format --dry-run --Werror "$n/graph.cpp"
make format-check
LINT_DATABASE="$PWD/build/tmp/rec2b1a/focus/lint/compile_commands.json" \
 BUILD_ROOT="$t/quality" make lint
```

There was no new full differential, aggregate, sanitizer, benchmark,
application execution or hosted run. No production input changed, so
the F1 semantic controls and frozen application observations retain their
original producer identities.
