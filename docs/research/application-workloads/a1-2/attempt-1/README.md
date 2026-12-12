# A1.2 · Authorized campaign 49000183321

**Failed. A1.2 remains incomplete.** Both Windows PEs produced the expected bytes.
The two Debug ARM64 products matched 20 of the 40 required comparisons.
The Windows Release receipt recorded zero elapsed seconds. Its rejection
stopped the job before either native Release product was built or executed.

## Allocation and provenance

[Run 49000183321, attempt 1](https://github.com/RecastIR/forge/actions/runs/49000183321/attempts/1)
used exactly one [Windows x64 job](https://github.com/RecastIR/forge/actions/runs/49000183321/job/150714784236)
and one [macOS ARM64 job](https://github.com/RecastIR/forge/actions/runs/49000183321/job/150714949059).
The authorization is consumed. PR #113 remained at its approved head throughout the allocation.
The maintainer accepted the Windows ObserverFailure stream-retention limitation for this attempt.
Both raw Windows streams for each configuration are present. No ObserverFailure occurred.

| Boundary | Identity |
|---|---|
| Main | `8ad875fa00ec1c9030191f0a828325993e09a683` |
| Approved PR head | `1e8f2e2e89cce9c417be0751856dc3f819fb3bfe` |
| Trigger and execution producer | `ea26179c76d35920ccb9a9a9a366bdcfcf223830` |
| Trigger tree | `4b146bdf10cf70f69175c7e0017fe3dfb3e05a31` |
| Workflow SHA-256 | `b981003765c7e11ba095af0a0710223943ee3e3ae76f9eb65118973aa9d9ca8d` |
| Input ZIP SHA-256 | `65514c3aad386bc08980f3efca415f925858bdfe59a3c13d4ab28f194e1c2902` |

The [trigger](https://github.com/RecastIR/forge/commit/ea26179c76d35920ccb9a9a9a366bdcfcf223830)
adds only the reviewed template with the approved head and draft number substituted.
Preflight verified the absent trigger ref, unchanged main, open draft and the 14-path
research diff. All five active run queries returned zero. GitHub reported Actions
operational with no open incidents. Both labels had successful assignments in the
preceding completed main run. TOOL.2d remained independent.

The preflight reopened four builds and the exact two-PE ZIP, checked the frozen upstream
and corpus identities, all 724 sites, 134 source bindings and 459 contracts, and
repeated the structural and historical checks. All four static objects matched.
Only the path comment in each optimized module changed in the alternate build directory.
The original supplemental archive replayed successfully. The nine adverse control
groups passed locally on the approved revision and again on the trigger.

## Windows producer and replay

The original ZIP from artifact `16626979201` and the manifest printed by the Windows
producer both verified. Windows Server build 10.0.20348, image 20261207.389.1,
used AMD64 CPython 3.12.10. Both PEs ran through normal process entry with the 20 s
deadline. Both returned zero and produced 111,950 bytes, ten ordered records and empty stderr.
Both stdout streams matched the frozen SHA-256 `84c2aa4158e003ddab13febee007b7de9add7f5dc9f543460cce66379556cd00`.
Each reader reached EOF. Both Job memberships were complete and empty after process exit.

| PE | PID | Outer elapsed reading | Raw observation and settlement | Reference admission |
|---|---:|---:|---|---|
| Debug | 4316 | 0.047 s | Passed | Admitted |
| Release | 1124 | 0.0 s | Passed | Rejected |

The unmodified [A1.2 capture wrapper](https://github.com/RecastIR/forge/blob/ea26179c76d35920ccb9a9a9a366bdcfcf223830/docs/research/application-workloads/a1-2/capture.py#L28-L73)
validates identity, lifecycle and bytes inside the attempt, then records the difference
between two monotonic readings. The [replay gate](https://github.com/RecastIR/forge/blob/ea26179c76d35920ccb9a9a9a366bdcfcf223830/docs/research/application-workloads/a1-2/adler.py#L151-L169)
requires a completed stage, no error and strictly positive elapsed seconds. Release
satisfied the first two conditions. Its unchanged receipt fails the third.
The independent replay reproduced `ValueError: incomplete capture: build/windows/Release`.

[CPython 3.12.10 on Windows](https://github.com/python/cpython/blob/v3.12.10/Python/pytime.c#L1054-L1085)
uses GetTickCount64 for this clock. The measurements are consistent with start and finish
in one clock tick. The true elapsed duration cannot be inferred from this observation.
No timestamp, raw record, process outcome or acceptance condition was changed.

## Native execution and comparison

Step 7 of the macOS job failed at [reference admission before the Release lift](https://github.com/RecastIR/forge/blob/ea26179c76d35920ccb9a9a9a366bdcfcf223830/docs/research/application-workloads/a1-2/capture.py#L269).
The last Windows Release event was stderr EOF. Neither Release variant reached
native realization or case 0. There is no failing guest instruction or case to identify.
The failure upload preserved both completed Debug products. The native manifest
and aggregate matrix were never emitted, so the complete two-manifest replay
cannot run. The original ZIP digest anchors examination of the partial output.

| PE | Mach-O ARM64 mode | Cases compared with same PE | Process group | Execution seconds | Product seconds |
|---|---|---|---:|---:|---:|
| Debug | baseline | 0–9 matched | 9270 | 0.023011 | 20.464135 |
| Debug | LLVM default&lt;O2&gt; | 0–9 matched | 10046 | 0.023971 | 19.476570 |
| Release | baseline | 0–9 unrun | — | — | — |
| Release | LLVM default&lt;O2&gt; | 0–9 unrun | — | — | — |

Both Debug products ran on macOS 26.7.3 (25G342), ARM64 image 20261207.0551.1,
with Xcode 26.6 (17F113), SDK 26.5, Apple clang 21, ld 1267 and LLVM 23.1.5.
The retained tool profile, lift and product receipts identify the binaries, compiler inputs,
layout, descriptor rows, flags, runtime archives and executable bytes. The generated
objects match the corresponding locally prepared Debug ARM64 objects. Independent
LLVM 23.1.5 verification passed on the canonical and optimized modules.
The executable and object headers identify Mach-O ARM64 in both builds.

| Debug executable | SHA-256 |
|---|---|
| baseline | `9cdffff955e56fee5c87eec12216aaa8dbef9519c7acea404b61b844449a3087` |
| default&lt;O2&gt; | `3359ffcaa407995643106ff98717857647ba07e2d6e24b0e1798ae76f39cb444` |

The independent examination called the approved `reference`, `check_product` and
`compare` functions. It verified complete A1V1 bytes and frozen record hashes for
each of the 20 available comparisons. Cases 8 and 9 each yielded 835101582.
Every independent full64 return and stored status was zero. No Debug discrepancy
appeared. The identical Windows streams do not permit substituting Debug for Release.

### Memory and resource safety

Each Debug product registered one generated image, used guest address
`0x140008040` and retained its writable backing across the ten cases. The WSV1
streams preserve all 20 initializations and 20 readbacks of 11,184 bytes each.
Replay checked activation boundaries, initial bytes, guards, the entire payload
and the reserved byte (0xcc) separately from the wire comparison. Both owners
reported successful detach, thread and instance destruction, zero exit, empty
stderr, direct reap and empty process group. No Release native owner started.

| Job | UTC on 2026-12-12 | Queue | Assigned | Ceiling | Conclusion |
|---|---|---:|---:|---:|---|
| windows-2022 | 16:52:10–16:52:38 | 2 s | 28 s | 600 s | success |
| macos-26 | 16:52:41–17:00:18 | 3 s | 457 s | 2700 s | failure |

Run creation to final update took 491 seconds, with 485 assigned seconds and
5 queued seconds across the two jobs. The macOS host reported three CPUs
and 7,516,192,768 bytes of memory. At the second Debug execution the capture
process reported cumulative child CPU of 90.496774 s and maximum child RSS
of 192,446,464 bytes. These numbers exclude the earlier runner setup and
core build. No Windows CPU or RSS observations were supplied by the owner.
No concurrent run, retry or ordinary CI allocation was used.

## Retained evidence

[Archive](evidence.tar.xz) · [Checksums](SHA256SUMS) · [Observed results](result.json)

The archive contains preflight records, the exact rendered workflow, GitHub
run and job records, both job logs, both original artifact ZIPs, independent
diagnostics and their outputs. An internal SHA256SUMS covers all 51 evidence files.
The Windows manifest SHA-256 was
`50f1548b27fdcfc7bed9b8512b8cb5abc7e47d26fb7c4b716ba4c2fb3630c7cd`
in both producer logs and on reopening.

| Artifact ID | Members | Bytes | GitHub and independently computed ZIP SHA-256 |
|---|---:|---:|---|
| 16626979201 | 7 | 27839 | `eeb5c1eb03eeaf09cbac56f4cbd20b9dc4e1c383223a3736ea5b6bdcdd73eac4` |
| 16628207089 | 40 | 9159883 | `7a3e4e349ea21935aaeb89f9a53bb77d14fb2e6c3b921172a968e733fac218eb` |

The hosted and local adverse controls passed all nine groups, including
status, checksum bit 16, consumed and unused bytes, guards, reserved byte,
record inventory, stale initialization, identity, observer and settlement.
The positive-control bytes remain outside the observed comparison counts.
See [control definitions](../test_adler.py), `controls.log` in the macOS ZIP,
and `replay/controls.log` in the archive.

## Reopen the failure without executing either workload

Use Bash, Python 3.12 and a clean detached worktree. The trigger is the sole
child on `research/a1-2-1e8f2e2e89cce9c417be0751856dc3f819fb3bfe`.
Fetch that ref if the commit is absent locally. From the publication root run

```bash
set -euo pipefail
A=docs/research/application-workloads/a1-2
T="$A/attempt-1"
(cd "$T" && sha256sum -c SHA256SUMS)
out=$(mktemp -d)
tar -xJf "$T/evidence.tar.xz" -C "$out"
(cd "$out" && sha256sum -c SHA256SUMS && python3 -B replay/verify-hosted.py | cmp - replay/run-summary.json)
git worktree add --detach "$out/trigger" ea26179c76d35920ccb9a9a9a366bdcfcf223830
(
  cd "$out/trigger"
  python3 -m zipfile -e "$A/evidence/inputs.zip" build/inputs
  python3 -m zipfile -e "$out/hosted/windows-16626979201.zip" build/windows
  python3 -m zipfile -e "$out/hosted/mac-16628207089.zip" build
  python3 -B "$out/replay/source.py" | cmp - "$out/replay/source.log"
  python3 -B "$A/test_adler.py"
  for check in windows products; do
    status=0
    python3 -B "$out/replay/$check.py" > "$out/$check.json" 2> "$out/$check.err" || status=$?
    test "$status" = 1
    grep -Fx 'ValueError: incomplete capture: build/windows/Release' "$out/$check.err"
    cmp "$out/$check.json" "$out/replay/$check.json"
  done
)
```

Both post-run diagnostics must exit 1 and reproduce the observed JSON exactly.
The first checks the Windows bytes and owner outcomes independently of the later
receipt gate. The second reopens all available products and records the blocking
error. Neither produces an acceptance manifest. For supplemental static checks,
use LLVM 23.1.5 in the trigger worktree and run

```bash
cd "$out/trigger"
opt -passes=verify -disable-output build/mac/Debug/generated/lifted.ll
opt -passes=verify -disable-output build/mac/Debug/o2/optimized.ll
for variant in baseline o2; do
  d=build/mac/Debug/$variant
  llvm-readobj --file-headers "$d/product" "$d/lifted.o"
  cmp "$d/product" "$d/native/bin/differential_workspace"
  cmp "$d/lifted.o" "$d/native/tests/lifted.o"
  cmp "$d/a1v1.bin" build/windows/Debug/stdout.bin
done
```

The publication check repeated the [local qualification commands](../validation.md#checks)
against accepted main, the nine control groups and `make format-check`. Structural
and historical validation completed with zero failures or changes requiring
review. Checking a fresh extraction reproduced both nonzero exits, all observed
record hashes and the original job and artifact summary.

## Disposition

A1.2 remains blocked at Windows Release receipt admission. This attempt
establishes no new instruction qualification or general compatibility claim.
The smallest separate task would be to measure the outer A1.2 capture with a
high-resolution elapsed clock such as `time.perf_counter_ns()`, test same-tick
measurements and preserve the strict positive duration check. Reopen the
completed receipts on Windows before handing them to macOS. Keep the qualified
process owner unchanged. This is a proposal only. Any new execution would
require separate authorization and fresh evidence.
