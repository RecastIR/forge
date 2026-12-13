# BUILD.1-V.1 · Direct-child ownership and group retirement

**Proposed for independent review.** Local retirement controls passed on macOS
ARM64 and the selected Linux ARM64 controls passed. The new source-bound
capture is deliberately **blocked**. LLVM was left unselected. Both O0 and O2
remain unattempted. All seven [native obligations](../README.md) and both
downstream integration obligations remain open.

This report accompanies the [code](../../../../tools/compilation-units/),
[reproduction instructions](reproduction.md), [evidence archive](evidence.tar.gz)
and [SHA-256 manifest](SHA256SUMS). The evidence names the clean producer
commit. The subsequent publication commit adds documentation and evidence.

## Defect and reach

The [baseline command path](https://github.com/RecastIR/forge/blob/d162439b4e30b2feffe8c388c75e24e6527afcff/tools/compilation-units/capture.go)
called `child.Run()` and then `inspectCleanup(child.Process.Pid)`. In pinned
Go, `Run` invokes `Cmd.Wait`, which invokes `Process.Wait` and consumes the
child status. The later group kill used a number whose reservation had ended.
`TestRunReleasesWaitAuthority` runs a harmless child and observes `ECHILD`
after `Run`. It never sends a group signal. No PID reuse was attempted and
there is no evidence of an actual historical wrong-target signal.

Every path via `run`, `tool` or `runBound` now has the same owner. These
include Git revision, tree and source-state queries, Go version and producer
build, native tool and SDK discovery, versions, opt verification and
optimization, llc compilation, object inspection, driver/link observations,
image execution and intended verifier/linker failures. The old descendant
test could also signal a saved PGID in teardown. Its writer now has a private
directory, a readiness marker and a four-second cooperative cutoff. Only the
live command owner can request destructive group cleanup.

The [integrity decision and INT2-D05](../../tooling-architecture/integrity.md),
[differential owner](../../../../tests/differential/process_owner.py) and
[profiling owner](../../../../tests/benchmarks/compilation/profile_ownership.py)
supply the ordering and one-second retirement precedent. The implementation
is private to this probe. Offline verifier Git reads, test bootstrap commands,
the separate qualification-trial cleanup issue and other process owners are
outside this replacement. A1.EXEC.1 Disposition D remains in effect.

## Lifetime and failure contract

1. [Capture](../../../../tools/compilation-units/capture.go) predeclares the
   inventory and saves a running row before launch. It exclusively creates
   file-backed stdout/stderr and checks fresh outputs, tools and inputs.
   [The owner](../../../../tools/compilation-units/owner.go) checks cancellation
   and rejects ignored SIGCHLD. It opens null stdin and starts a new session
   with `os.StartProcess`. Only descriptors 0–2 are passed. Prelaunch failure
   claims no child. A failure closing parent stdin after acquisition still
   enters retirement.
2. One goroutine owns the process and wait authority. The supported setup
   requires ordinary SIGCHLD handling and **no concurrent reaper**. A wait
   check cannot protect against a foreign waiter racing the next syscall.
   `exec.Command` only computes argv and the directory-sensitive environment.
   `CommandContext` can install a competing kill callback. `WaitDelay` cannot
   prove settlement, and mixing `Cmd.Wait` with a manual wait risks a double
   reap. Signal notification for SIGINT/SIGTERM only cancels a context. No
   callback receives a PID or reaping authority.
3. Poll `waitid(P_PID, WEXITED | WNOHANG | WNOWAIT)` for the selected leader.
   Validate signal, identity, terminal reason and status. A stopped, trapped
   or continued process has no terminal result. The 20-second native and
   two-minute preparation deadlines are separate from retirement. On a
   concurrent stop, keep any terminal status actually observed at the
   boundary. Timeout or cancellation still vetoes acceptance. With no such
   status the primary result stays timeout, cancellation, construction or
   observation failure. Later termination belongs to retirement.
4. Start one monotonic **one-second** budget shared by group observation,
   intervention, settlement, wait and absence. Inspect membership while the
   exited leader is reserved. A lone exited leader requires no signal.
   Before a necessary stop, sample wait authority again and repeat membership
   if exit is visible. A failed observation cannot authorize a stop. At most
   one group SIGKILL may be requested here. A signal error persists even if
   the group then drains. Any witnessed extra member after exit, including
   one seen only during settlement, defeats command acceptance.
5. Require an observed exited leader alone in the group. Permanently seal
   destructive operations before the sole consuming `wait4(WNOHANG)`.
   Pending returns and EINTR can be retried within the same budget. Require
   agreement with the observed status. After reap, only `kill(-pgid, 0)`
   with ESRCH establishes absence. Occupancy, denial and other errors remain
   failures. ECHILD latches lost ownership and prevents further identity use.
   Repeated retirement returns the saved result without additional operations.
6. Release the Go process handle and close parent streams, including on failed
   construction. Wait failure or expiry can leave an outstanding child or
   group obligation. Even after failed settlement the owner attempts a
   nonblocking reap if authority remains. No unbounded waiter is installed.
   Preserve the failed directory and trace, stop the campaign and isolate the
   environment for its independent owner. Never retry a kill by recorded PID.
   The budget bounds polling and rejects overruns. It cannot preempt a blocked
   kernel, scheduler stall, filesystem operation or abrupt runner death.

### Platform choices and limits

**Darwin ARM64.** [The Darwin adapter](../../../../tools/compilation-units/observe_darwin.go)
uses Go 1.27.4 `syscall.Syscall6` (`src/syscall/asm_darwin_arm64.s` and
`zsysnum_darwin_arm64.go`), the 64-bit SDK 27.2 `sys/signal.h` 104-byte
`siginfo_t` layout and `sys/wait.h` selectors. The
[XNU exit path](https://github.com/apple-oss-distributions/xnu/blob/main/bsd/kern/kern_exit.c)
and Go `src/os/wait_waitid.go` motivated the explicit terminal check. The
[libproc wrapper](https://github.com/apple-oss-distributions/xnu/blob/main/libsyscall/wrappers/libproc/libproc.c),
[selectors](https://github.com/apple-oss-distributions/xnu/blob/main/bsd/sys/proc_info_private.h)
and [kernel implementation](https://github.com/apple-oss-distributions/xnu/blob/main/bsd/kern/proc_info.c)
describe the `SYS_PROC_INFO` list-PIDs call (1), process-group filter (2),
PGID, zero and two 32-bit slots. The kernel returns bytes. Four bytes must
identify the reserved leader. Eight must show two distinct valid IDs and prove
an extra member even when the result is truncated. Empty, malformed or
ambiguous samples and permission errors fail.

This private syscall ABI avoids adding cgo, a linked helper or a new module
to the offline producer. A kqueue event alone lacks the required membership
and complete status. The linked XNU sources are explanatory and mutable.
Compatibility rests on the tested host, pinned compiler and native probes.
Require renewed review on ABI changes. No fallback infers a lone leader.

**Linux.** [The Linux adapter](../../../../tools/compilation-units/observe_linux.go)
uses the 128-byte waitid buffer layout from pinned Go
`src/internal/syscall/unix/siginfo_linux.go` and a bounded visible procfs
view. It checks self identity, mount type, root and hidepid, then scans
numeric entries with `getpgid`. A vanished nonleader can drop out. A missing
leader, ambiguous view or query error blocks confirmation. Limits are 1 MiB
of mount information, 65,536 entries and at most 250 ms of the remaining
budget per scan. A directory scan is not atomic. The final kernel absence
probe remains mandatory. Both platforms assume ordinary trusted helpers
remain in the owned group. Escaping descendants, hostile writers and
compromised host observations are outside this assurance.

## Proposed receipt evolution

The review covers `forge-build1-native-mechanism-v4` and the corresponding
`forge-build1-runner-build-v2`. A command carries primary outcome and return
code, timeout, cancellation, a PID when acquired, ordered `ownership.steps`,
elapsed retirement time, `retired`, stream disposition, validation errors and
the final command verdict. A normal trace requires acquire, observe, members,
settle, seal, reap, absent and release. Intervention adds authority, applicable
recheck, kill or expiry and any additional witness. Errors and ownership loss
are attributed to the operation. No cleanup exit fills an absent primary.

[Independent replay](../../../../tools/compilation-units/validate_owner.go)
checks exact JSON fields, legal conditional predecessors, unique operation
order, status consistency, membership, deadline and final absence. It
reconstructs eligibility and compares it to reported success. Positive commands
require zero. Negative commands require a natural 1–125 exit, the intended
diagnostic and no crash or infrastructure signature. Both require clean
retirement, stable bytes and the existing command/experiment contract.

Streams move from pending to retained only after closure, confirmed writer
retirement when launched, matching file identity, size, timestamp, bytes and
hash. A cancelled command may retain a stable prefix. Unconfirmed writers or
a replaced file leave partial evidence without a final identity. Incomplete
retirement, partial streams or a failed receipt write inhibit reuse. A pending
atomic snapshot cannot qualify an interrupted command. Checks extend through
the nested preparation receipt, its five commands and the exact build
manifest. Replay establishes consistency with trusted source. Exit 0 still
requires complete native qualification, 2 means valid unqualified evidence,
and 1 indicates contradiction or verifier error.

## Evidence and observations

The [archive](evidence.tar.gz) contains `capture/` with the producer, exact
source snapshot, build record, preparation receipt and streams, plus
`validation/` logs and `development/` prerequisite and retry logs. Files
are archived as data without execute permission. [review.py](review.py)
checks both inventories and all six successful command traces against Git
and an independently built verifier. [review.json](review.json) contains the
full path maps, deltas and replay diagnostics. No retained executable needs
to be run.

| Scope | Observation |
| --- | --- |
| Local Darwin | macOS 26.7.3 (25G342), Darwin 25.6.0 arm64, SDK 27.2, Go 1.27.4. Offline build, gofmt, vet, 61 top-level tests plus the fuzz target, 205 passing events including nested controls. The full package also passed under the Go race detector. Bounded replay fuzzing ran 640,256 executions in 15 seconds with two workers. |
| Independent native observations | The [Darwin probe](../../../../tools/compilation-units/observe_darwin_test.go) arms kqueue NOTE_EXIT before releasing a fork barrier, observes exit 19 without consuming it and compares exact membership to system Python 3.9.6 ctypes calling libproc from another session. Cases cover a running singleton, reserved exited leader with child, and lone reserved leader after cooperative release. A separate final wait checks status. Immediate exits 0 and 237, SIGKILL and stopped-child controls passed. |
| Actual commands | Exact stdout/stderr, intended and unintended diagnostics, ordinary nonzero, crash, invalid executable, missing tool, fresh inputs and artifact substitution checked. A real writer retained the output descriptor after leader exit 1. The Darwin trace records two members, stop, later singleton, seal, one reap and absence in 2,716,500 ns of retirement. The negative command still failed. The Linux trace records the same result in 3,019,666 ns. These are individual observations. |
| Cancellation | Real SIGINT at observation and SIGTERM during cleanup yielded one stop, one reap, primary cancellation, secondary signal 9 and an interrupted command on each host. Context and file rendezvous also covered prelaunch, acquisition, partial writes, concurrent natural exit, repeated cancellation during cleanup, final absence and late publication. A short test-only deadline and a delayed observation checked expiration and a simultaneous zero exit. Both vetoed success. |
| Controlled failures | Real child status was consumed by a separate test boundary to produce ECHILD. No later destructive use or second wait occurred. File substitution and a blocked atomic publication exercised actual filesystem failures. Injected EMFILE/EIO, EINTR, denied stop, missing or inconsistent membership, transient extra member, permanent nonsettlement, occupied or unavailable final probe all exercised their intended branches. The one-second exhaustion case retained exit zero and failed. No permission failure was induced against a foreign target. |
| Linux boundary | Go cross-compiled ARM64 tests executed in an offline, read-only Ubuntu 24.04 container with init. 27 selected tests, 90 passing events. A Linux verifier also replayed the old blocked Linux capture with exit 2. No Linux native mechanism claim or generalization to other architectures. |
| Omission sensitivity | [omissions.py](omissions.py) compiled an intact instrumented control and eight overlays. [All eight](omissions.json) failed at the specified boundary with the expected trace and diagnostic. They exercised early reap, post-release stop, duplicate reap, bypassed cancellation, missing settlement, erased primary, accepted failed rejection and unstable output. The real destructive primitive was disabled in every overlay. Spies observed intent and forwarded only the first consuming wait. |
| Receipt sensitivity | The intact capture replayed as blocked (2). All ten altered copies were rejected (1) with their intended diagnostics after updating the affected outer and inner byte bindings. Cases include missing preparation wait/settlement, manifest and file inventory disagreement, late kill, duplicate reap, hidden cancellation, unstable streams, missing explicit false and relabelled v3. Package tests also cover malformed failed traces and contradictory verdicts. |
| Repository | Formatting and lint passed with cached LLVM 23.1.5 and Conan dependencies. Existing C++ warnings remain in the lint log. Structural and historical/current qualification checks each returned 29 selected contracts, no changed identities, no changes requiring review and no validation failures. Qualification, coverage and evidence suites passed 78, 59 and 66 tests respectively. |

Initial cache-only setup lacked CLI11 in the default cache and lint could
not start. Selecting the existing provisioned cache resolved both. An early
Linux run encountered a noexec temporary mount. The isolated tmpfs was made
executable for the launch fixture. A stale development binary path was also
found during evidence review. The published Linux log comes from the explicit
producer-specific test binary. An inherited Linux target prevented one local
historical verifier launch (126). Rebuilding from source for Darwin fixed the
target. No archived runner was launched and no historical attempt was rerun.

### Memory and Resource Safety

The command owner holds the only live process handle. Native calls borrow its
reserved identity and local fixed-size buffers for one synchronous call. The
Go handle is released after sealing, including rollback. Stream descriptors
belong to capture and are lent to the child at launch. A parent-only sentinel
was absent in the child. The test kqueue is close-on-exec and explicitly
closed. Linux procfs files are closed per scan. Repeated retirement was inert
after a single wait. Twelve command repetitions kept open descriptors at 5
on Darwin and 7 on Linux, and goroutines at 2 on both. Race instrumentation
covered the local Go test package and helper execution. It cannot establish
kernel ABI compatibility, eliminate the exclusive-reaper assumption or
establish containment after uncatchable termination.

## Provenance and applicability

| Revision | Files | Source digest |
| --- | ---: | --- |
| Original `afe666e06457added4eb79a376232891ffb9f9ee` and refreshed main `d162439b4e30b2feffe8c388c75e24e6527afcff` | 20 | `42979563f0ec3a6795015da87c402b6b78c4cf96c9538d0e8f5fab274d4a6102` |
| Accepted TOOL.R7 F1 `be3c2a73f3fc8895766e481a2ad04c04abb5ba20` and consolidated `555ef3de9486b372d7be9d2ac2e87e8d45042a28` | 20 | `39918b310c09daf939429bd9bdddb5db6f00bf31296c2f928cc7ce019b1b91c6` |
| Corrected producer `afe5209af0896f266e1ddb78521cb753bddf045d` | 29 | `0e1d4d78ac4af74fe37c8a4cc1471c46133744aff75bb3c2a74390cf9f27c5e4` |

The clean producer tree is `183b31d392eaff1dc8f8af86a6460265c15cd73f`.
The build used Go 1.27.4 with CGO disabled and offline module settings.
Build info exposed the same revision, tree and aggregate digest. The runner
SHA-256 is `a14701429c7f66b74b4a48c36d43792f1810e5532189fb36e5686091ec11f293`
and the blocked receipt SHA-256 is
`fcf6b9798b75fd483c79de4d02e0ff64d0df5641e582614521c137eed85d9851`.
The Git probes, Go version, runner build and repository-revision command all
observed natural zero, sole leader, one matching reap and final absence.
Unselected opt, llc and llvm-objdump halted preconditions with all eight
experiment rows retained.

The corrected inventory includes the module, all 20 package Go files including
both platform implementations and tests, four shared research Go files and
four unchanged LLVM inputs. Seventeen Go paths differ from main, all in this
package. No shared package or module change was needed. The two platform
dependency listings show only standard packages and the existing research
import in the executable. None of the 459 retained observation contracts
directly binds a changed Go path. The 29 selected by local validation are
assessed against main independently of TOOL.R7.

### Protected history

The original [queued ledger](../evidence/build1v/native-attempt-1.json)
observed attempt 1 on December 8 at 15:45:38 UTC. A [separate later read](attempt-1-completed.json)
records [run 48095521342](https://github.com/RecastIR/forge/actions/runs/48095521342)
as failed. [Job 147580425201](https://github.com/RecastIR/forge/actions/runs/48095521342/job/147580425201)
was cancelled at 16:21:58 UTC, runner ID zero, empty runner name, zero steps.
No native job executed. The original evidence tree remains
`6d90ea56b7418bfa2d24cb8eb42c85e2cb66f5a5`.

All three Python/Go preflights stayed blocked. Both archived bundles matched
their original sizes and digests. The v3 Linux capture stayed blocked with
both a newly compiled original verifier and current offline replay. Its
preparation stayed `not_run` and the bootstrap remained failed. These are
valid unqualified reads (2). Legacy replay recognizes pinned receipt bytes
and inventories only. It confers no v4 retirement evidence.

### Handoff after independent acceptance

1. Review the Darwin ABI, supported process model, v4/v2 semantics and
   omission evidence. Then separately authorize a fresh BUILD.1-V campaign
   on a selected native macOS ARM64 runner respecting application priority.
   Prepare a clean accepted build with Go 1.27.4 and LLVM 23.1.5. Retain and
   independently replay both full O0/O2 configurations and all negatives
   against the exact source. Keep BUILD1-NATIVE-1–7 open until that succeeds.
   Keep BUILD1-INTEGRATION-1 and BUILD1-INTEGRATION-2 with downstream work.
2. For a separately approved candidate reconciliation, compare the accepted
   patch to refreshed candidate and main. Carry only the reviewed correction
   and evidence into an isolated integration. The candidate differs in this
   original closure only at `tools/go.mod` (its XML requirement). Preserve the
   candidate module and vendor policy. Regenerate the combined source map,
   executable and receipts under their new identities. Repeat offline builds,
   controls and source validation. Retain the original producer for replay.
3. The [candidate source policy](https://github.com/RecastIR/forge/blob/555ef3de9486b372d7be9d2ac2e87e8d45042a28/tools/internal/ctestsession/source.go)
   includes the full tools subtree, including the package README. Recompute
   sealed guard, application projection and affected prospective bindings
   against [F1's 1,919-file assessment](https://github.com/RecastIR/forge/blob/555ef3de9486b372d7be9d2ac2e87e8d45042a28/docs/research/tooling-architecture/tool-r7/f1.md#source-bindings).
   Keep the 13 inherited assertion failures and 29 changed contracts visible
   as separate obligations. Review the [trial cleanup issue](https://github.com/RecastIR/forge/blob/555ef3de9486b372d7be9d2ac2e87e8d45042a28/docs/research/tooling-architecture/tool-r7/transition.md)
   separately. No successor activation, production authority change, compiler
   integration, hosted allocation or merge is part of this correction.
