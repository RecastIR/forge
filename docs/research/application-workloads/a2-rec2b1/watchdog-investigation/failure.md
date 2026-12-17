# Reconstruction of the stopped Release producer

[Original case and cleanup](../follow-up/differential/windows-x64/release/arithmetic/memory_or32rm/result.json)
· [Suite](../follow-up/differential/windows-x64/release/suite.json)
· [Original log with local prefix removed](../follow-up/differential/release.log.txt)
· [Verified digests and timestamp pairs](original.json)

## Chain of custody

The failed checkout was `c5dfdf15f276c0c7bf4a5075b4a23e0ea56c683d`,
tree `150647e93dcf9ce60e01f8d290580e34758827c5`. Its production and
unit correction was `fd30bef63792dcf47bac99bc71c45b9edc634d2d`.
The evidence-only child `5cd85b9f5ebd4dad0e244af62c20c7fdd8c3eaba`
already matched local, remote and draft PR #129 before this investigation.
The [earlier remote snapshot](../follow-up/differential/remote-at-stop.json)
belongs to the failure date and point of observation.

The [audit](original.py) verified the private archive against the published
[digest](../follow-up/differential/archive.sha256), matched the archived
manifest to its original and rehashed all 6,377 listed local files. It
also verified the retained Windows ZIP and compared the selected PE,
checksum list, reference record and both streams to that ZIP. The private
archive remains local. The timestamps below come from the original files
on disk. Digests authenticate content, not modification times.

| Producer or input | Identity |
| --- | --- |
| Negative control, 26/26 | `8D5DB8EA-D402-4EE1-8E79-B6030470F8DC` |
| Release differential, 81/82 | `D3F98532-DC8B-4814-B6F0-B36143ADD245` |
| Source for frozen [Windows inputs](../../a2-crt1/hosted/artifact-producers.json) | `49135161482-1-c85788f7a2f16b909932153f09c5f0c56c07cc8b`, job `151147124793`, artifact `16685765070` |
| ZIP SHA-256 | `c9442120fbb9581c5266fa654f625fa32e7be4e3d96b4b0a406d03e84aa4877e` |
| Windows Release PE | `19a98acf2c5568b143c8d87284528707ce853368258237033f12fcff3dde671b` |
| Manifest | `81a4527794dbc001039c54057e235a9bcedb27c05e471017a8aee34a191ac893` |
| Wine 8.0 reference record | `3decb2553f23f0ddfe774c56a12fa6644b1e54aae5cacd0a8380dafb6fa786f1` |
| Dev Forge | `8ae94fd6c907b8bee673b8592fe68256354f3f895cca83b9b81cf76d349d125b` |
| Canonical and baseline IR | `9eca1f5b19913ec72987bc3a9b48088f9d63b89ab579071d62cc155fa62cd246` |
| O2 compiler IR | `6b3196e9c46535715cbef87373a51dd1b39a780b14950c2ff1d06fd459045443` |
| Baseline Mach-O | `df6b9cdb66d9cae1458aba08e1e2d7f140d2691400f1162bc48f0de961eb8b55` |
| O2 Mach-O | `e27b13a511cb452bbda9d3dc5d1af707da0cfa881d47ab388bc25b033d21e436` |

The differential subtree `58618eb9258075c6c11d071db3ad9a2036612c7c`
is common to the Windows source, integrated main, reviewed and F1 revisions.
The [fixture recipe](../../../../../tests/differential/fixtures/CMakeLists.txt)
selects `integer_driver.c` with `FIXTURE_FUNCTION=memory_or32rm` and
`memory_operands.S`. The [manifest](../../../../../tests/differential/manifests/arithmetic_memory_or32rm.json)
supplies 24 vectors × 22 projections. See the [exact OR32rm claim](../../a1-cpu2/or32rm.md)
for defined flags, upper-half clearing and memory obligations. Earlier
CPU-D9 acceptance has its own producer.

## Commands and comparison

The following reconstruction uses the retained worker-2 Makefiles, logs
and unchanged [runner](../../../../../tests/differential/differential.py).
Paths stand for the corresponding producer directories. The owner did
not record a kernel argv trace or the randomized working directory.

```bash
"$DEV/forge" inspect "$IMAGE" --format json
"$DEV/forge" analyze "$IMAGE" --functions --format json
"$DEV/forge" lift "$IMAGE" --rva 0x7fea --signature 'i64(i64,i64)' \
  --output "$CASE/generated/lifted.ll" --diagnostics-format json
cmake --build "$WORKER" --config Release --target diff-arithmetic-memory_or32rm-baseline --parallel 1
"$CASE/baseline/native/bin/differential_decimal_pairs" "$@"
cmake --build "$WORKER" --config Release --target diff-arithmetic-memory_or32rm-o2 --parallel 1
"$CASE/o2/native/bin/differential_decimal_pairs" "$@"
```

Here `"$@"` stands for the manifest's ordered 1,056 strings, each a separate
argument. SHA-256 of their NUL-terminated concatenation is
`9152d7aa0b99c0e74bebad9db834fa3d4d2c3fa89e6a60e479d9ed4979c981e2`.
Each launch uses a private directory under its variant for cwd, HOME and
TMPDIR, `LC_ALL=C`, `TZ=UTC`, `PATH=/usr/bin:/bin`, null stdin and separate
stdout and stderr pipes.

The [native recipe](../../../../../tests/CMakeLists.txt) verifies the
baseline IR directly. O2 first verifies `lifted.ll`, applies
`opt -passes=default<O2> -S` and verifies the result. Both use LLVM
23.1.5 `llc -filetype=obj` with its default backend settings. Both link
the same `decimal_pairs.cpp.o` and their own `lifted.o` using
`/usr/bin/c++ -O3 -DNDEBUG -arch arm64 -Wl,-search_paths_first -Wl,-headerpad_max_install_names`.
The configuration reports AppleClang 21.0.0.21000401 and CMake 4.5.
Build logs report 0.358 and 0.439 seconds respectively.

The [harness](../../../../../tests/support/decimal_pairs.cpp) calls
`forge_lifted` directly. Neither link uses Forge runtime or startup archives.
The baseline load commands name libc++ and libSystem. [Tool hashes](static.json)
describe files at inspection time. The old receipt cannot independently
establish the system libraries loaded in the original child or hash every
host utility at launch. [Original hashes](original.json) include both
contract helpers, shared object, build rules, linker recipes and streams.

Earlier local Release `38125f44-318c-4804-a85d-5c80366ac6ae` passed both
variants. The [prior ledger](../differential.json) matches its suite digest.
The prior and failed cases differ only in the two compilation logs, path-bearing
inspection JSON and log, baseline stdout and result. Inspection files agree
after replacing the case directory. In particular both analyses, both IR
forms, corresponding objects and local binaries agree without normalization.
The [A2.CRT.1c](../../a2-crt1/hosted/README.md) macOS Release archive
`16686497311` also passed this exact case with the same input, reference,
analysis and IR. Its binaries have different hashes. No older receipt
supplies the missing comparison.

## Which interval expired?

1. Reference validation, analysis, lifting and compilation passed.
   [Supervision](../../../../../tests/differential/native.py) constructed
   the session leader and registered it before starting a ten-second
   monotonic deadline. A launch exception follows a different path.
   Successful launch does not prove that the harness reached `main`.
2. The selector reads bounded chunks from each pipe until EOF, then gives
   the remaining budget to `ProcessOwner.wait`. Both budget exhaustion
   with open pipes and an unsuccessful exit observation produce the same
   `ExecutionFailure`. The receipt contains neither the branch nor any
   selector events. Final stream files are written after cleanup. The
   empty captures prove no collected bytes. Buffered decimal printing
   with a final flush gives no per-invocation progress guarantee.
3. On Darwin [the owner](../../../../../tests/differential/process_owner.py)
   observes without reaping via kqueue, including the already-gone process
   lookup path. It records an observed exit before closing on success.
   Cancellation has a separate zero-time observation and interruption
   path. No cancellation was reported. Ordinary variant failures are
   returned as reports. The original loop therefore continued to O2.
4. The timeout kept `native_process_status=null` and `exit_observed=false`.
   The one-second cleanup budget is separate. The owner reserved the
   leader through its group and direct termination attempts, reaped
   it with `−9`, confirmed group 56152 absent and reported no errors.
   This establishes settlement under the group-contained, exclusive-reap
   contract. It does not establish a normal exit, a completed comparison,
   the exact signal time or which sender caused the signal. A normal
   exit simply observed late would retain its normal wait status, unlike
   this record. A pre-existing signal, delayed progress or delayed
   observation cannot be timed from this receipt. O2 group 56466 exited
   zero with confirmed cleanup and exact reference agreement.

## Adjacent workers

The original four-worker stage lasted 95.14 s. The log sums 227.36 s in
native execution across workers. The last write to `compilation.log` and
the write of `stdout.bin` bracket most of that operation, including setup
and cleanup. Summed differences for 164 products are 227.319 s. File
timestamps use wall time and cannot recover monotonic deadline crossings.

| Worker | Function and variant | Approximate window, UTC | Seconds |
| --- | --- | --- | ---: |
| 1 | flag_sub O2 | 20:16:09.495–12.355 | 2.860 |
| 4 | joined_flags O2 | 20:16:09.831–16.170 | 6.339 |
| 3 | memory_cmp32mi baseline | 20:16:10.343–18.757 | 8.414 |
| 2 | memory_or32rm baseline | 20:16:10.772–20.778 | 10.0065 |
| 1 | logic_flags baseline | 20:16:12.972–21.269 | 8.297 |
| 4 | memory_cmp32mr baseline | 20:16:16.743–22.421 | 5.678 |
| 3 | memory_cmp32mi O2 | 20:16:19.275–24.732 | 5.457 |
| 2 | memory_or32rm O2 | 20:16:21.219–25.299 | 4.081 |

Twelve windows exceeded four seconds, with a median of 1.010 s across
all 164. The earlier two-worker run had a median of 0.162 s and maximum
0.438 s, with this case at 0.162 and 0.225 s. Worker count, host state
and time changed together. Several unrelated harnesses slowed together.
That weakens an instruction-specific explanation but cannot isolate
a common cause.

The [contemporaneous samples](../follow-up/differential/differential.host)
caught TOOL.R7 before the window, an unidentified PID at 200% CPU inside
it and rustc later. No BUILD.1-V.2 match appeared. A bounded local unified
log query for these two harness PIDs and name from 20:16:08 to 20:16:26
UTC returned no matching entries. No historical child CPU, scheduling
trace, memory pressure series, first output, EOF, exit timestamp or
cleanup duration is available. Startup latency, work inside the child,
system-wide delays, observation delays and orchestration remain hypotheses.
