# A1.EXEC.1b — Darwin process retirement at the leader reap boundary

**D — Cause remains unresolved.** Confidence is high in the failing operation
and low in any specific cause. The owner failed closed as required. The surviving
evidence cannot tell us who, if anyone, occupied group 83659 at the denied probe.
No implementation or contract change is justified. Hold ordinary qualification
and A1.2. Request the [focused observation below](#proposed-native-observation)
before considering another ordinary allocation.

## Exact occurrence and inspected revisions

[Run 48877853344, attempt 1](https://github.com/RecastIR/forge/actions/runs/48877853344)
used the [fourth allocation](hosted-qualification-fourth.md). Its Sanitize job
used macOS ARM64 26.7.3 build 25G342, image 20261207.0551.1. These identities
do not identify the running kernel with a particular public XNU commit.

| Boundary | Git identity |
| --- | --- |
| CPU2 integration base | `4f6690db7b742966c0aa8b4ab2b79e0f8349161c` |
| Implementation | `978695b8a2eb50f0e1d2e79f16d8a76666d33ed4` |
| Contract activation | `8d038db5bdd504132e47ae6a51f88024e6efe111` |
| Approved candidate | `f5b326de778de1007ae3b81f990d97e8edb4b1a7` |
| CI trigger | `9738ae910e0be5d226c0e8e817189868d438ecf6` |
| Tested merge of base and trigger | `28aba557c6a698d7d8940e580544a0a6fefa8b88` |
| Common candidate, trigger and producer tree | `a53e1857f6c3844693ca15ff30a69fc7ace4df54` |
| Evidence head inspected on PR #106 | `26670bad4b72d808ff601c0925ef78538c00f289` |
| Live main rechecked December 11 | `451cb43ea53a6bb6622287350cacacec411176dc` |

Git confirmed the parents and trees. Only documentation and evidence changed
between producer and evidence head. Main added branding and merged TOOL.2b
(#108) since the CPU2 base. The 35 intervening paths do not intersect any
active source binding or this branch's changes. No TOOL code was imported.
Recheck the actual base, prospective producer and all bindings before allocation.

| Tested file under `tests/` | Git blob |
| --- | --- |
| `differential/process_owner.py` | `48563f1009a06fec62ff47df312034486fe73623` |
| `benchmarks/compilation/profile_ownership.py` | `1da6cd77cb4fd956ae34371a31bdb9bf6d0b9723` |
| `differential/native.py` | `3c986fd91a9314d158827e6b1d688c910a3fa166` |
| `differential/differential.py` | `4fa853aa70f64a91014539bf0adfe1429010e746` |
| `differential/test_differential.py` | `fd62506b2f6f25506fe4dca25b9d9039fbb5252e` |
| `benchmarks/compilation/test_profile_validation.py` | `8e9bfc303861029e09ae0b000d051f8ff1e5cc55` |
| `support/decimal_pairs.cpp` | `0e194324fbfe249808f4c1dbe284d450608d4425` |
| `differential/fixtures/arithmetic/integer_cases.S` | `38f1b9d56d42ab4e1a60fb2d83be4eed1ba777f1` |

The [raw archive](evidence/fourth-hosted-receipts.tar.xz) contains
`artifacts/macos-arm64-differential-debug-a1/arithmetic/flag_sbb/result.json`,
SHA-256 `665aaf6154805b4d093727b448a6842283dfc27dfa609f5fb4369a33f8ff9b6b`.
It agrees with `failure-disposition.json`, the regression coverage report,
jobs 150313699336 and 150335635852, and the [published facts](evidence/fourth-hosted-run.json).
These report the same occurrence. Debug baseline passed. Debug O2 compilation
passed, execution completed with observed exit and direct reap status 0, then
`ProcessOwner.close` recorded only `group absence probe: [Errno 1] Operation not permitted`
for `os.killpg(83659, 0)`. Cleanup was unconfirmed and `group_empty=false`
means absence was unproved. The supervisor raised `CleanupFailure`, the case
reported infrastructure failure and comparison never ran. There is no semantic
verdict. Among 164 Debug variant receipts, nearby IDs 83657, 83658 and 83680
confirmed retirement. Numeric proximity supplies no timeline or identity proof.

Dev and Sanitize CTest both passed 88/88. Release passed 82/82 and Debug
passed 81 with this one error. All four workspace variants matched independent
Windows observations. The 26 mandatory negative controls passed. Five managed
selections qualified and all nineteen ordinary selections failed closed.

## What the owner could establish

1. `native.supervised` lends the command handle to the consumer. The owner
   requires default SIGCHLD and exclusive child reaping. A successful
   `Popen(start_new_session=True)` establishes a new session and group led by
   the child. Detached descendants and outside waiters are unsupported.
2. `native.execute` drains bounded output and waits. Darwin kqueue NOTE_EXIT
   observes without consuming status. The ESRCH registration path relies on
   exclusive reaping of an already exited child. Linux uses waitid with
   WNOWAIT. Neither EOF nor exit observation proves group retirement.
3. Under the cancellation/close lock, an observed Darwin exit permits the
   two-slot query. Only exactly the leader permits omitting group SIGKILL.
   Otherwise the owner requests group termination. It also addresses the
   reserved direct child, including partial construction. Detected loss of
   ownership inhibits destructive signaling. An inspection error remains an
   error in this owner even if a later probe reports absence.
4. With known extra members and no errors, the owner checks for the leader
   alone within the original one-second cleanup budget. A live cancellation
   or timeout can enter cleanup without observing exit and skip that query.
   There is no separate positive settlement receipt at the loop boundary.
   The owner finishes destructive signals before its one direct wait, giving
   the wait only the remaining budget. Repeated close uses the cached result.
5. After successful reap only signal zero is permitted. A successful probe
   leaves the group unresolved and bounded polling continues. ESRCH establishes
   absence under the accepted contract. Other errors, including EPERM, end
   verification unsuccessfully. Finally the owner closes owned streams.
   Confirmation requires direct reap, absence and no errors. The supervisor
   preserves primary failures separately and rejects registration-release
   errors. A completed command cannot publish positive evidence on failed cleanup.

The SBB receipt lacks the query result, signal decisions, settlement history,
elapsed budget and a generation identifier. No query error was recorded.
That does not select the sole-leader branch. The scalar harness parses pairs,
calls the lifted arithmetic leaf and prints results. Neither source explicitly
launches children. This makes a deliberate descendant unlike the writer controls,
but cannot exclude other processes created at runtime.

## Darwin evidence and hypotheses

The following links pin Apple's public XNU revision used in the
[BUILD investigation](../../compilation-validation-reliability.md).

* [PID allocation](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/kern/kern_fork.c#L952-L986)
  advances a wrapping counter and excludes process, group and session hashes.
  [Reaping](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/kern/kern_exit.c#L2825-L2851)
  removes the child from its group and process hash. The unreaped leader
  reserves the number. Surviving members can preserve the original group after
  its leader is gone. [Group lookup and last-member removal](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/kern/kern_proc.c#L2524-L2639)
  distinguish an empty group from a retained reference. [Final destruction](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/kern/kern_proc.c#L2949-L2968)
  removes the group hash entry and releases its session reference.
  **Reuse** becomes possible once reservations clear. A later numeric lookup
  carries no generation. There is no evidence of allocator wrap, a replacement
  leader or a different group here. An immediate reap does not itself reuse a PID.
* [libproc](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/libsyscall/wrappers/libproc/libproc.c#L45-L85)
  returns PID counts and can return zero on syscall error.
  [The kernel query](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/kern/proc_info.c#L359-L485)
  checks policy, scans active and zombie lists under the process-list lock,
  skips shadows and stops at capacity. The helper rejects zero, negative,
  oversized, duplicate and nonpositive results. Two entries may truncate.
  Another PID alone cannot certify a sole leader. A validated singleton is
  useful while ownership holds, but does not attest later reap, visibility
  on a different kernel, or post-release generation. Query denial establishes
  nothing about membership. The profiler's fallback after lookup failure
  does not override the differential owner's stricter disposition.
* [Darwin kill(2)](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/man/man2/kill.2#L112-L130)
  describes permissions and missing groups. The [UNIX03 wrapper](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/libsyscall/wrappers/kill.c)
  selects POSIX behavior. In the inspected [explicit-group path](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/kern/kern_sig.c#L1642-L1721),
  failed lookup returns ESRCH. The filter excludes SZOMB and system processes
  before the callback. [Iteration](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/kern/kern_proc.c#L4266-L4347)
  re-resolves sampled PIDs and checks membership. Members can disappear.
  Signal zero sends nothing. Success requires at least one counted member,
  despite broader manual wording. Zero counted after lookup yields EPERM on
  the POSIX path, ESRCH on the legacy path. [MAC and credential checks](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/kern/kern_sig.c#L301-L379)
  can deny eligible targets. Thus **denied permissions, policy, a zombie-only
  group or a concurrent departure** can produce ambiguous evidence. The
  reaped leader alone cannot explain a post-reap zombie group. No sandbox
  denial record, remaining member or applicable kernel trace selects a cause.

**Proof decision.** The post-reap check can conservatively reject a later
occupant. That ambiguity cannot justify acceptance. The existing mechanisms
have no identity-aware replacement for this observation. Preserve the
[approved ownership decisions](../../compilation-validation/build0d/maintainer-decisions.md)
and [mandatory probe](../../compilation-validation/build0d/compound-outcomes.md).
Replacing it with a pre-reap singleton and successful wait would require a
reviewed proof of complete membership, no pending entrant or fork, continuity
through reap and safe treatment of every uncertain branch. That would require
an architectural decision first. No EPERM retry, relaxed predicate, broader
inspection, signal after release or budget change is proposed.

## Related failures by stage

| Record | What failed or was exercised |
| --- | --- |
| [BUILD.0c.1](../../compilation-validation-reliability.md) | Group SIGKILL **before** reaping an exited profiler leader could encounter a zombie-only group. This led to the scoped membership query. It does not explain a denial after that leader was reaped. |
| [BUILD.0d handoff](../../compilation-validation/build0d/differential-owner-handoff.md) | Earlier destructive signaling after wait was unsafe. No misdirected signal was demonstrated. This ordering is absent in the inspected SBB path. |
| [BUILD.0d.3a archive](../../compilation-validation/build0d/compound-local-validation.zip) | `ctest/initial.xml` and `logs/diff.log` show post-reap EPERM for deliberate descendant writers with direct statuses 0 and 1. The final owner waits for known descendants before reap. The [reporting examples](../../compilation-validation/build0d/compound-examples.json) inject denial and are separate. |
| [CPU1](../a1-cpu1/validation.md), [EXEC local](validation.md) and [BUILD Linux](../../compilation-validation/build0d/owner-validation.json) | Descendant-writer group absence remained unconfirmed by deadline in Linux containers. The separate reference-lifecycle owner also had a denied-listing control failure. These do not identify a Darwin error. |
| [CPU2 second run](../a1-cpu2/second-qualification.md) | Sanitize `guest_process` CTest hit 120 seconds before Debug differential execution. No evidence links it to the SBB probe. The later [CPU2 pass](../a1-cpu2/qualification.md) retains its own producer. |
| EXEC allocations [one](hosted-qualification.md), [two](hosted-qualification-second.md) and [three](hosted-qualification-third.md) | Analysis ownership omission, synthetic ZIP producer identity drift and runner acquisition failure respectively. None establishes group retirement. |

In both fourth-run `artifacts/native-timings-*-a1/required-tests.xml` files,
`windows_differential_runner` passed all 73 tests while printing an actual
signal-zero EPERM with reap status 0 after 57 completed tests. Sanitize also
printed one with status −9 after 45. The unchanged unittest order places these
in `test_output_limits_and_timeout` and `test_command_stops_descendants_before_returning`
respectively. Both exercise primary failures with descendant scenarios and
neither injects that errno. The neighboring `group leader exiting` error is an
injected destructive-signal failure. The XML has no per-subcase membership or
PGID for the denied probes. This is an order-based attribution, not proof of
which subcase or member was responsible. These controls can pass their primary
error assertions with an attached cleanup error. SBB instead reached natural
exit and needed confirmed cleanup for comparison. No observed membership-query
denial connects the cases.

## Local validation and preservation

Linux x86-64, Python 3.12.14, source `26670bad`. As in BUILD.0d, a disposable
Linux parent used PR_SET_CHILD_SUBREAPER to collect orphaned grandchildren
because container PID 1 is `tail`. It waited only for its own children and
forwarded the test command status. The test process retained exclusive direct
reaping. No changes to the owner, host policy, clocks or deadlines were made.

| Command from repository root | Result |
| --- | --- |
| `python3 -B tests/differential/test_differential.py -v` | 72 passed, one case-insensitive-volume skip |
| `python3 -B tests/benchmarks/compilation/test_profile_validation.py -k darwin` | 4 passed, synthetic libproc and signal controls |
| `python3 -B tests/differential/reference/test_lifecycle.py` | 48 passed, five Windows-only skips |
| `python3 -B tests/differential/test_campaign.py BatchAccounting` | 14 passed |
| `python3 -B tests/differential/test_coverage.py` | 58 passed |
| `python3 -B tests/differential/test_qualification_evidence.py` | 66 passed with pinned Unicorn 2.1.4, initially 65 passed and one dependency skip |
| `python3 -B tests/differential/test_memory_qualification.py NativeProducerBindings` | 11 passed |
| `python3 -B tests/differential/test_workspace.py` | 12 passed |
| `python3 -B tests/differential/test_workspace_reference.py` | 2 passed |

Final counts are **287 passed, six platform skips**. Five additional disposable
checks used the actual owner on exited Linux children. After waitid observation,
the checks injected the Darwin branch, membership and signal results, then used
the real direct wait and `native.confirmed_cleanup`. Sole leader plus denied
probe failed after one probe. Persistent numeric occupancy failed at the
existing deadline. Denied inspection and failed descendant settlement each
failed despite later ESRCH. Only sole leader plus ESRCH confirmed. All retained
status 0, one wait and idempotent close with no late destructive signal. These
are synthetic state transitions. **The historical Darwin EPERM was not
reproduced locally.**

* `python3 -B tests/differential/qualification.py --structural-only --base-ref REV --format json`
  passed with REV set to each full CPU2 base and live main SHA above. Both
  reports cover 32 forms and 58 existing review transitions.
* The same invocation without `--structural-only` against live main passed
  after fetching missing historical commits and blobs in the partial clone.
  The original pilot validated six receipts and 2,320 scalar observations.
  No prior evidence was promoted.
* `make format-check` initially lacked CMake. With disposable CMake 4.5.1
  and clang-format 23.1.5, `cmake -DFORGE_RUNTIME_ONLY=ON -DACTION=format-check -P cmake/quality.cmake`
  passed using the repository's standalone formatter discovery and full style
  inventory. No C++ changed. No lint build, sanitizer run, native negative
  suite, native guest or Windows capture was performed. The genuine 26-case
  negative suite requires the native products and matching fixture evidence.
* `sha256sum -c *hosted-receipts.sha256` in `evidence/` passed for all four
  archives. The fourth digest is `46be4597d6ce051875041771b8857fc7e43d5acd8f75dac42547b1b59100c615`.
  Streaming inspection counted 6,376 files and reopened the selected receipts.
  The [original publication checks](evidence/fourth-publication-validation.json)
  retain the full per-member and 37 ZIP validations. The unused [preflight](failed-job-rerun-preflight.md)
  archive matched `f0807fbd9289df5f90b2bf689824f33a00c9c93f9b97bebb8f25f99a2e314372`.
  It grants no allocation. The EXEC evidence tree stays
  `7bc3eb81cbaaec45c4276092f2c857b88d465af7`.

The [activation digests](evidence/contract-activation.json) match both registry
files. Direct JSON comparison with parent `9ee771de0640b9dd724f6fb038a2445dba63c8f0`
confirmed all 372 predecessor objects in order, plus 29 approved `.a1exec1.v2`
successors for 401 total. Main alone has 353 and omits the earlier 19 EXEC
objects. All 96 distinct active source paths matched their SHA-256 bindings.
The associations and baseline blobs remain `a9193494d636ab9dc85e4c59890791218ab4551e`
and `7f8796819cea280c5e14993293f0e020898549b1`. No new transitions are needed.
Each of the owner, membership helper and native supervisor binds the same 19
ordinary contracts used by 24 forms. Any future source change there requires
exact successor and form review before qualification. Shared consumers include
analysis, lift, harness builds, ordinary and negative execution, startup,
workspace and campaign batches. The independent Windows and Wine authorities
remain separate.

### Memory and resource safety

No executable changes. The owner retains the child, session and streams through
the reviewed cleanup sequence. The libproc allocation remains two integers.
Failure to prove empty is still a blocking resource uncertainty. Guest image
backing, registration, separate initialization, invocation and observation
activations, repeated use, independent return and stored values, complete
11,184-byte readback including guards and unused bytes, terminal traps and
A1V1 remain unchanged. The [frozen PE identities](README.md#frozen-release-applicability)
remain historical. The zlib driver, corpus and source tree match the tested
tree at `5f5ae7e96b76bb9d4b6b714c87d44fe2e2ea2651`. Neither PE was rebuilt
or executed. No CPU semantics or [CI.5 budgets](../../compilation-validation/ci5/README.md)
changed.

The three archive inspections took 28.47 s combined, 6.14 user and 0.75
system seconds, maximum observed process RSS 98,804 KiB. Timed local tests,
synthetic checks, binding comparison, formatting and qualification including
the initial missing-history and optional-dependency attempts totaled 47.62 s
summed elapsed, 30.26 user and 4.47 system seconds, maximum child RSS 74,552
KiB. These intervals can overlap. Git transfers, provisioning, interactive
inspection and total session costs were not metered. Hosted use was zero.
Historical assigned macOS time remains 15,469 seconds across four allocations.

## Proposed native observation

**Proposal only. Separate maintainer authorization required.** One macOS ARM64
job, maximum ten minutes including setup, no retries or additional jobs.
Prefer the recorded image if available. Record actual OS, kernel build,
Python, source and product identities. Use the retained Debug O2 SBB product
only after verifying its provenance and compatibility, with the original
manifest inputs. Stop if those prerequisites fail. Run it once through the
unchanged supervisor and run the existing natural-exit writer and two
timeout/interrupt controls once each. No rebuild campaign or PID reuse test.

Use a disposable test observer to record monotonic ordering and results of
existing calls only. Capture exit registration/event, bounded pre-reap member
tuples and truncation, signal targets/results, settlement observations,
remaining budget, direct wait status and final probe errno. Keep normal stream
and cleanup errors. Never signal a released identity, retry EPERM, inspect
unrelated processes or turn diagnostic output into qualification evidence.
This distinguishes a sole observed leader from extra members, a failed query
or cleanup without an observed exit. Even recurrence would not independently
identify a later numeric occupant or establish a sandbox cause. Linux and the
retained receipts cannot recover these missing Darwin events.

Return the observations for review even if there is no recurrence. **No
ordinary rerun is justified yet.** Any future ordinary allocation requires
another explicit decision, current integration and contract checks, then all
existing native, reference, negative and aggregate gates. PR #106 remains
draft and unmerged.
