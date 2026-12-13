# TOOL.R7-Q1a · Process-family attribution and resource evidence

**F1 correction for independent review.** The Python qualification runner
now checks recorded family observations before collecting final artifacts
or releasing either reservation. Q1 acceptance and native qualification
remain open. [Reproduction](reproduction.md) · [Checksums](SHA256SUMS)

| Role | Git object |
| --- | --- |
| Consolidated candidate | `86b87ea4d9213d15642877f60084ea251d3ad29c` |
| Original measured producer and v2 reader | `b9b3e34d7f3163df70af11668155b84691cb4193` |
| Reviewed Q1 publication and Q1a parent | `478aa9966a6b72d4386ff12b324983ebaa7403b6` |
| Q1a measured producer | `9fc59a8f18ccfa56177639c173a68cb4b4faac10` |
| Separate main comparison | `827e96d753a96bbbc25a75735c802431c7b38947` |

The reviewed publication changes only documentation and retained evidence
relative to the v2 producer. The five producer and test edits are measured
against that producer. The [Q1 record](../tool-r7-q1/README.md) remains
unchanged. See its ownership, timeout and guest contracts for the inherited
rules.

## What failed at the reviewed head

[Deterministic witnesses](witness.py) ran before the correction against a
clean checkout of the reviewed publication. The two process rows each use
a reserved leader 42, its own group 42 and an additional PID 43 in group 43.
The test varies 43's parent. Both cases have 120 KiB total and one matching
peak. All identities and probe results in these [observations](evidence/baseline.json)
are synthetic.

| Witness | Observation |
| --- | --- |
| Outside process with parent 1 | The v2 reader returned complete with no evidence error. It required only a leader and consistent numeric aggregates. |
| Outside process with parent 42 | The same trace went from a settlement error to complete when only `family_clear` changed from false to true. There was no final identity record. A retained error string still prevented completeness. |
| Committed detached child | The live sampler confirmed absence or refused clearance for presence, changed start and lookup error. The process stream was identical across all four. Matching and changed starts shared one error message. A reader could not reconstruct these distinctions or tell a missing lookup from a reported success. |
| Failed first acquisition | The sampler recorded a measurement error, retained no obligation, made no final lookup and reported clearance. |
| Failed memory or discarded pending measurement | Both retained the live identity through shutdown. Neither retained the discovery in the resource stream. Only the failed probe recorded a measurement error. |
| Reparented 43 with child 44 | The live closure returned 42 and 43, missing 44. It had completed the parent traversal before adding 43. |

These witnesses establish admission and evidence gaps. They establish no
historical wrong-process action or actual false worker selection.

## Contract and invariants

The [sampler](../../../../tools/trial_sampling.py) takes a numeric process
snapshot. A reserved group member is a seed. A retained detached member
can seed attribution only with the same Darwin group and microsecond start
identity, a corresponding table row and a matching queried PID. Following
parent edges from those seeds yields the measured family. This includes
new descendants of a previously detached member. A process-table row alone
cannot restore a disconnected numeric PID.

Discovery first walks the possible branches from the group and the open
obligations represented in the table. It reserves all possible outside
PIDs before the first fallible lookup. It then verifies continuity and
walks the valid closure. A provisional identity has no power to seed that
closure. A failure in one branch leaves observations of other branches
available. No row, lookup or replay decision authorizes signaling.

| Direct observation | State transition |
| --- | --- |
| PID, group and full start agree | Keep the established identity. A newly connected valid process can establish a first identity. |
| Only the table row is missing | Keep the obligation until a direct observation settles it. A present process without a usable row prevents a complete sample. |
| Lookup fails or was never attempted | Retain uncertainty, including for a first observation. |
| Start or group disagrees | Keep the original open identity. Record the observed value. Prevent attribution by that PID alone. |
| Darwin reports ESRCH | Discharge only that PID's current obligation. A simultaneously present table row makes this measurement ambiguous. A later PID occurrence needs fresh proof. |

Every outstanding identity has its own shutdown result. A discharged parent
cannot discharge its children. The final set must match the reconstructed
open set exactly. Only direct absence clears an open obligation. A retained
tuple matching the prior tuple means continued presence. A differing tuple
records ambiguity or reuse. A failed or unattempted lookup leaves no basis
for clearance. All three restrictions have the same publication consequence.

### Version and representation

`forge-ctest-trial-v3` covers setup, retirement, resources, process stream
and comparison. The existing plan digest binds the setup inputs and rotation.
The trial key carries this digest, preset, absolute trial path digest, round,
workers and command. Each comparison row has the corresponding expected
binding. The comparison remains derived from the scheduled inputs.

- `retirement.json` retains the Q1 owner grammar, the number of initiated
  sampling attempts and SHA-256 of the closed `processes.jsonl.gz`. The
  first stream line binds generation, trial key and acquired leader.
  Each attempt and final line carries the SHA-256 of compact, sorted JSON
  for that header. These checks detect accidental splicing and truncation.
- An attempt has a consecutive ID, monotonic start, optional table observation
  and end offsets in nanoseconds, relevant rows, identity lookups and probe
  records. A row retains PID, parent, group and RSS in KiB. An observation
  pairs a PID with `[group, seconds, microseconds]`, null for direct absence,
  an attributed error or `not_attempted`. Replaying earlier facts supplies
  prior membership. No saved classification or host-wide inventory is needed.
- The process probe precedes any due VM and swap probes. Their return codes,
  file closure, startup, observation and shutdown failures are explicit.
  Before and after snapshots use the same probe records. A successful
  memory probe retains its output. The process probe retains the bounded
  discovery instead of its raw output.
- Only `complete` contributes a sum, count and first strictly greater peak.
  `resources.json` references the peak attempt and value. `failed` preserves
  its diagnostic and any discovery. `execution_ended` closes one in-flight
  attempt after owner retirement. The probe sequence distinguishes a pending
  table from pending VM or swap acquisition. The final line contains all
  outstanding direct observations and their shutdown boundary.

A table probe abandoned before observation adds no family facts. A measurement
abandoned during memory acquisition retains the complete discovery, including
discharges, and any partial memory results. Both keep the count and peak
unchanged. Neither can erase a prior failure. An empty run, missing required
memory results, a failed attempt or observer uncertainty cannot establish
complete sampling.

### Replay and publication

The [reader](../../../../tools/trial_evidence.py) imports no live attribution
code. It follows parent chains backwards, caches connected and disconnected
paths, verifies identities, checks observation coverage and applies every
transition even for failed or abandoned attempts. It bounds observation
times by acquisition and the first execution-ending owner event. Shutdown
observations follow release. The reader validates probe order, the 250 ms
and ten-second scheduling boundaries, unique rows, arithmetic, counts and
peak identity. It checks the derived sampling, observer and family results
against reported fields. Invalid claims generate evidence errors. A truthful
failure stays readable and cannot qualify.

The [orchestrator](../../../../tools/qualify-native-ctest.py) reopens the
partial evidence before collection. It requires independent owner retirement,
family clearance and closed probes and trace. Claim verification also guards
the guest marker before collection. A second read checks the settled evidence
before release. A failed check preserves both durable claims and prevents
later admission. A proved non-launch with closed observers retains Q1's
special release path. A settled diagnostic trial with incomplete measurements
can release and authorize diagnostic upload but cannot qualify. Any unsafe
row prevents schedule qualification and the comparison upload output.

The single main-thread waiter, permanent seal, immutable terminal observation,
one consuming wait, 1,500-second execution limit, 10/15-second retirement
budgets and separate guest authority are unchanged. The trial owner and
reservation implementations have no edits.

### Compatibility

v2 lacks attempt identities, complete identity histories and final lookup
results. Its coarse process rows and reported clearance cannot establish v3
qualification. Mixed bindings and generations fail. Historical evidence
stays with its pinned reader, including the earlier six synthetic tests and
the original CI.1b level calculation. The published v2 miniature retains
owner events, a trace digest and summary fields. Its raw trace was discarded
when the fixture directory closed. [Historical replay](evidence/v2-replay.json)
reconstructs the retained owner result, with exit zero, retired, partial and
guest unconfirmed. The fresh v2 and [v3](evidence/v3-replay.json) captures
preserve their own full traces for replay. Neither is a replacement for the
original miniature or a qualifying application run.

## Controls on Darwin ARM64

The measured producer passed all **31** [owner and sampler tests](../../../../tests/integration/test_trial_owner.py)
and **30** [orchestration and reader tests](../../../../tests/integration/test_qualify_native_ctest.py).
The [archive](evidence/checks.tar.gz) retains verbose logs, records and
validator outputs. The table maps the requested controls to the named tests.

| ID | Control and observed result |
| --- | --- |
| C01–C03 | `test_c01_c02_c03_transitive` accepted a leader alone, a same-group process and an out-of-order transitive chain. |
| C04–C05, C17 | `test_c04_c05_c17_recomputed_foreign` rejected disconnected and unsupported parents after rebuilding RSS, count, peak and trace digest. |
| C06–C07 | `test_c06_c07_retained_parent_and_independent_child` included the reparented member and its new child. Discharging the parent during abandoned memory acquisition left the child's independent obligation. |
| C08 | `test_c08_reused_pid` rejected a one-microsecond change. `test_missing_table_row_then_ambiguity` preserved the original open identity. |
| C09–C10 | `test_c09_c10_failed_first_identity` retained an unresolved first lookup. `test_multiple_siblings_and_early_absence` preserved the remaining branch. |
| C11 | `test_c11_memory_failure` kept discovery, independently confirmed absence and invalidated sampling. A later abandoned probe could not erase an earlier failure. |
| C12 | `test_c12_abandon_during_memory` and `test_abandon_before_table` preserved the earlier count and peak. Empty runs stayed incomplete. Failed shutdown blocked observer closure. |
| C13 | `test_c13_discharge_then_reattribute` required fresh proof for a later PID and rejected redundant final lookups. |
| C14–C15, C22 | `test_c14_c15_c22_final_outcomes` read matching, changed, failed and unattempted terminal observations as restrictive. `test_partial_family_disables_comparison_upload` preserved diagnostic readability and blocked upload. |
| C16, C18 | Missing final records or lookup coverage, missing identity details, invalid fields or clocks, count, sum, peak and closure alterations failed. Additional controls cover a failed table with outstanding obligations and missing or substituted attempts. |
| C19–C20 | `test_c19_family_inhibits_publication`, `test_forged_family_claim_before_collection` and `test_c20_family_restart_refusal` used a successfully retired leader. The family check alone inhibited collection, later workers, separate invocation and outputs. Both claims survived and the file snapshot was unchanged. |
| C21 | `test_c21_safe_diagnostic_release` permitted diagnostic collection and subsequent measurement with independent clearance. The comparison controls rejected unsupported completeness and qualification. |
| C23 | `test_c23_v2_and_mixed_generations` rejected v2 plan, resource, receipt and stream substitutions. The v3 reader also rejected the fresh v2 capture. |
| C24 | The original Q1 reconstruction passed at the v2 producer. The pinned 19 owner and 14 comparison tests passed. A separate fresh v2 trace replayed successfully. |

All original Q01–Q23 controls remain covered, including cancellation,
deadline, exclusive consuming wait, escalation, loss of wait authority,
permanent seal, durable refusal, historical readers and CI.1b levels.
A native forked child created a separate session, appeared with its actual
Darwin identity and disappeared after its parent waited. The new synthetic
controls never force PID reuse. Real CTest ran only sleeping fixtures. The
two-worker miniature correctly failed qualification on inadequate test
evidence. The separate offline sandbox captures each committed three samples.

**Omission sensitivity.** [Eleven F1 controls](evidence/f1-omissions.json)
and all ten prior omissions passed. The [harness](omissions.py) changed
one behavior at a time in memory, intercepted signal primitives and checked
the actual assertion in a fresh interpreter. Each intact control passed.
Each mutation exited 1 at the targeted assertion, including loss of the
newly discovered child of a retained parent. The ledger contains commands,
expected and observed messages, selected methods and source hashes.
The original ten results are in `checks/omissions.json`. An early development
run exposed a partial fixture still carrying a final sanitizer log. The
fixture now removes that log alongside its other final artifacts.

## Memory and Resource Safety

The owner alone consumes the CTest status. The sampler borrows its leader
during execution and owns one probe and temporary output at a time.
Shutdown closes the probe and gzip stream, retaining available discovery
even when an attempt cannot commit. Probe closure and final identity lookup
failures retain the restrictive disposition. The claim owner verifies both
roots and guest markers. No automatic reclamation runs on exception.
Twelve native repetitions began and ended with four observed descriptors
and zero deferred Popen objects. The injected shutdown failure and repeated
stop controls exercised the failure paths.

The numeric process snapshot and child index last one discovery. Retained
state consists of currently open identities, one pending attempt, probe
records, diagnostic errors and constant-size counters and peak reference.
The stream stores only relevant branches and lookups. The reader hashes
compressed bytes in blocks and streams the decoded records. Parent traversal
caches visited paths. Sorting the observed candidates gives deterministic
order. Work scales with the observed table, relevant rows, still open
identities and recorded errors. Long-lived unresolved identities must
continue to cost lookups until settled.

| Synthetic attempts | Raw bytes | Gzip bytes | Peak traced reader allocation, bytes |
| ---: | ---: | ---: | ---: |
| 100 | 50,612 | 1,782 | 1,056,160 |
| 1,000 | 507,560 | 13,291 | 1,067,773 |
| 6,000 | 3,062,686 | 76,034 | 1,130,500 |

[Storage control](storage.py) · [Results](evidence/storage.json).
These are repeated synthetic three-process observations with a detached
chain, two direct checks, small memory payloads and terminal absence.
`tracemalloc` covers Python allocations during replay only. The separate
three-sample miniature grew from 703 to 1,200 compressed bytes across v2
and v3. Payloads and scheduling vary. No timing, worker-selection or
full-run size prediction follows. Sampled RSS can miss peaks and count
shared pages multiple times.

## Source and qualification attribution

[Bindings](evidence/bindings.json) · [Full map selections](evidence/membership.json.gz)
· [Direct contracts](evidence/qualification.json) · [Prospective projection](evidence/prospective.json)
· [Supplementary review](evidence/review.json) · [Assertion comparison](evidence/regression.json)

The assessment reconstructs Q1's prior membership before comparison,
reads the original Git blobs and selected public sealed receipts, and
checks the 17 protected hashes across all four trees. In the retained map
format, `candidate` means Q1 and `combined` means Q1a.

| Selection | Q1 → Q1a | Explanation |
| --- | --- | --- |
| Reviewed | 1,934 → 1,934 | Five edited files. The 119 additional files outside the guard are unchanged. |
| Sealed guard | 1,815 files and 264 directories on both | Same five edits, verified against sealed and live sources. |
| Application | 1,813 → 1,813 | New source ID `916562c4b0b0c1741f71ed940f942318870a416e0b107be727f18b3688be267a`. |
| Ordinary applicability and pilot | 1,031 and 846 on both | All five edits in ordinary applicability. The pilot sees both test edits. |
| Worker selections | 54 per target on both | Darwin/Linux × arm64/amd64, source and embed hashes identical. |
| Compilation-unit inventory and runner | 30 and 14 per OS on both | No input changes. Module, vendor, launcher and bootstrap source maps unchanged. |
| Supplemental review | 1,969 → 1,979 | Ten Q1a review programs beyond the inherited selections. |

The local worker executable remains
`9343dd030b35b89672c36c01c235e1afd2b1f4aae03461d13cc032f692ed0f0e`.
The launcher binary changes because [bootstrap](../../../../tools/sealed-ctest.sh)
embeds the measured revision via `-X main.revision`. The selected files,
standard-library identities and recorded build settings agree.

All 29 active observations have the same direct change pattern. Each
direct map includes the changed qualification CLI and its comparison test.
The CLI now requires v3 replay before publication. Its test now constructs
v3 records and exercises independent refusal. Both paths were already
different from their reviewed versions. The 19 ordinary observations retain
17 reviewed differences each and the ten managed observations retain 14.
The reviewed associations, 459 retained contracts, 36 form links and
134 distinct direct paths remain unchanged.

Every prospective map also selects the changed sampler and reader via
the shared 315-file projection. The sampler establishes the bounded
observations and the reader independently reconstructs them. The 316-file
wider projection additionally selects the owner test with real and injected
family controls. The ledgers retain the previous and current identities for
each projection. No successor activates.

| Checks | Separate main | Consolidated, Q1 and Q1a |
| --- | --- | --- |
| Coverage, 59 methods | Pass | **Nine failed assertions in eight methods**, exit 1 |
| Qualification evidence, 66 methods | Pass | **Four failed assertions**, exit 1 |
| Qualification, 78 methods | Pass | Pass |
| Changed active observations | 0 | 29 |
| Structural forms, stale / unqualified / unknown | 0 / 31 / 1 | 29 / 2 / 1 |
| Historical forms, same order | 7 / 24 / 1 | 31 / 0 / 1 |

All 13 failures matched by ordered method, subtest, expression, assertion
result and full normalized diagnostic. Only test duration and checkout
prefixes were normalized. [Attribution](attribution.py) also checks the
prior publication records. Both validator modes completed with zero
validation errors and no pending contract edit. The historical pilot
validated. The two failing suites remain independent obligations.

## Validation, limits and open obligations

| Local check | Recorded result |
| --- | --- |
| Python | Build guard 9, process inventory 17, differential 74, workspace 14, style 18. Worker selection and nested qualification entry points passed. |
| Go | Vendored build, vet, formatting, ordinary tests and race tests passed. Each run recorded 213 top-level tests and 774 passes including subtests and seeds, zero skips. Race instrumentation covered the exercised Go packages only. |
| Sealed sessions | 97 lifecycle observations, all 43 protected reuse controls unchanged. Miniature explicit and standard Dev, Sanitize and Release routes, serial and refusal checks exercised. |
| Replay | 100 diagnostic checks, 40 shared decoding cases, 128 matching admissions with two expected summary failures and all 35 stage comparisons matching. |
| History | 119 checksums agreed before and after, including 22 Q1 entries and nine locally retained R7 F1 observations. The full original Q1 offline reconstruction also passed. |
| Quality | `make format-check`, cache-only lint provisioning, `make lint` over 157 translation units, actionlint, shell syntax, ShellCheck and diff whitespace checks passed. Clang-tidy still reports warnings such as header portability, function complexity and ignored cleanup results in unchanged C++. |

The evidence supports local F1 criteria 1–10 within these limits. The
publication check for criterion 11 belongs to the final draft head.
Independent acceptance remains open. This campaign used no hosted jobs,
full native concurrency or sanitizer qualification, Windows execution,
production application run or performance experiment. It makes no worker
selection. All seven BUILD1-NATIVE and both BUILD1-INTEGRATION obligations,
A1.EXEC.1 Disposition D, successor approval and production authority decisions
remain open. No BUILD.2, TOOL.R8, guest redesign or main reconciliation
is included.

The trusted host must supply consistent kernel observations, stable paths
and cooperating lock users. The table and identity queries are separate
observations. Processes escaping between samples, arbitrary daemonization,
hostile omission of an entire coherent history, external waiters and
uncatchable termination remain beyond this evidence. A hard stop can leave
a partial trace and outstanding reservations. Preserve both roots for
inspection. The claims establish refusal, never safe reclamation.
