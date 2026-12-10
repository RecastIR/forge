# Differential process-owner finding and corrective handoff

## Finding and priority

**Historical finding; D04 blocking correction approved December 10, 2026.**
The [correction](owner-correction.md) is implemented locally and awaits exact
successor review and native qualification. This section describes the old owner. `tests/differential/native.py` owns
subprocess groups through `supervised`, `kill_group` and `ActiveProcesses`.
`command_status` and `execute` can reap the leader using `wait()` before
`supervised` requests SIGKILL on its numeric group. The Darwin EPERM branch
can also wait before signalling again. The original ordinary archive retains
`independent-linux/owner-probe.py` and `.log`: a real successful wait preceded
an intercepted signal request. No signal was delivered by that probe and no
misdirected signal or leaked process was observed. This pre-existing source is
identical at original baseline, original BUILD.0d implementation and reviewed
head; it is not an introduced BUILD.0d regression or an explanation of F1/F2.

After leader retirement the numeric identity is no longer reserved. Successful
qualification cannot establish that signalling the reused identity is safe.
The helper also lacks a positive group-empty cleanup result: absence of an
exception is not evidence every descendant retired. Current NativeTests already
require descendant writers to stop on normal exit, timeout and interruption.
The repository prioritizes safety, and accepted BUILD.0c.1 explicitly prohibits
destructive signals after leader release. That implementation's scope is the
profiler, but the identity hazard also exists here. No basis for waiving it for
the current differential acceptance path has been established. Retain the
merge blocker; do not claim affected self-hosted execution safe.

## Owner and affected consumers

The authoritative implementation owner is the differential harness, not runtime
core or the compilation profiler. Qualification-baseline review belongs to
`@ziflex` under `.github/CODEOWNERS`; there is no separate CODEOWNERS assignment
for `native.py` itself.

Consumers include differential inspect/analyze/lift commands, shared and private
CMake harness builds, negative-test harness projects, native execution,
startup executable lift/execution, and CPU campaign batch execution through
`campaign_execution.execute_batch`. Debug/Release and baseline/O2 paths share
the helper; worker cancellation uses the same handles. Local POSIX controls
exercise it on Linux; ordinary target execution is macOS ARM64. Independent
Windows Job-object and Wine owners are distinct and not corrected here.

Thirteen active ordinary arithmetic observation contracts bind `native.py`:
flag_add, observe_add_byte, observe_mov_ah, observe_mov_ax, observe_mov_eax,
observe_shr_dword, sequence_alias, sequence_carry_borrow,
sequence_flag_preserve, sequence_join, sequence_shift, sequence_stack and
shift_dword (all `ordinary.arithmetic.*.ci4c1.v1`). Exact IDs and all eighteen
active baseline identities are retained in [closure-audit.json](closure-audit.json).
The other five managed contracts do not directly list this source; inspect
transitive scope before any correction rather than assuming they need changes.

## Corrective acceptance contract

Keep this correction in the existing BUILD slot; no third active task. Required
behavior is to reserve process/group identity until the last destructive action,
then reap the direct leader exactly once and confirm owned descendant retirement.
Success, nonzero exit, timeout, output overflow, interruption, cancellation races,
failed registration and exceptional cleanup must all settle through one owner.
Do not return positive observation or producer evidence with unconfirmed cleanup.
Preserve primary failure and cleanup failure separately; release descriptors,
temporary files and directories exactly once, including partial construction.

Evaluate the existing `profile_ownership.py` lifecycle observation and bounded
Darwin group-membership mechanisms first. Its guarded Python worker is not a
drop-in supervisor for arbitrary CMake/compiler/native children. Do not import
its global process guards blindly or add a general process framework. Hosted
Python 3.12 on macOS lacks the Python `waitid(..., WNOWAIT)` option, so a Linux-only
waitid fix is insufficient. Any lifecycle wrapper must retain original command
status/streams and ensure its lifecycle descriptor is not inherited by arbitrary
descendants. Preserve existing command and observation deadlines; make cleanup
failure explicit rather than silently increasing them or assuming inaccessible
groups are empty.

Regression controls must reject signal-after-reap without delivering signals
to unrelated processes, cover Darwin EPERM and denied/incomplete membership
queries, normal/nonzero exit with descendants, timeout/overflow, cancellation
and exceptions, and repeated cleanup. Use real disposable descendant controls
and mocked adverse kernel results. Preserve existing NativeTests and native
negative suite. A successful Linux control is not Darwin qualification.

Changing this shared observer requires exact previous/replacement contract
identities, historical retention and explicit successor review under
`docs/instruction-qualification.md`; fresh hashes alone do not authorize the
transition. Require structural/historical validation, relevant harness tests,
Debug/Release differential execution, negative suite, independent references,
managed-memory checks and the ordinary aggregate gate after final changes.
Do not dispatch a dedicated experiment. Until correction or independent safety
evidence, prohibit expanded self-hosted macOS use. D04 approval of a blocking
disposition does not itself complete the correction or authorize merge.
