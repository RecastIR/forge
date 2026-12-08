# IO.1b independent operation lifecycle model

## Scope and interpretation

[`lifecycle.cpp`](lifecycle.cpp) exercises a **proposed** decomposition of operation
identity, admitted resource use, retained storage, native terminal outcome, guest
publication and notification obligations. It does not link Forge or call a native
Windows or Darwin I/O API. It is not an implementation recommendation, concurrency
proof, compatibility result, throughput measurement or production readiness gate.

The specimen uses a single operation slot with a monotonically changed
incarnation, a reusable handle slot with a separate resource incarnation, two
guest views and an independently owned native staging buffer. The guest data and
operation-metadata views are distinct. Addresses are logical values; no native
pointer is fabricated, dereferenced after free, or used as an operation identifier.
All model transitions are serial, with explicit prescribed schedules. IO-M21
enumerates bounded interleavings instead of relying on sleeps or native scheduling.
The action order `T < P < D` is a selected policy of this model. It is not a
universal ordering requirement for guest notification mechanisms.

The selected model policy stages a symbolic result, requires both destination
views to remain valid before publishing either one, and suppresses a guest-code
delivery obligation if its result cannot be published. These are deliberately
bounded model choices. They establish neither a universal staging requirement nor
atomic Windows buffer/status publication. Native profiles and eventual consumers
must select their own API-specific data, error, notification and publication rules.

`process-retire` closes **new operation, memory-publication and guest-execution
admission** in the model. It does not mean Forge has published its public terminal
process result. In particular, IO-M11 demonstrates why an uncancellable native
operation still needs owned state; it does not authorize changing the existing
EXEC public terminal boundary or leaving native cleanup unowned beyond it.

## Owners and authority

| State | Owner or borrower in this specimen | What retention does not authorize |
| --- | --- | --- |
| Resource storage | Handle entry and admitted operation share the original `Resource`; explicit storage pins exist only in IO-M19/20 | A new operation after the last-handle semantic retirement boundary |
| Operation | `World` exclusively owns one `Operation`; its identity has a slot and incarnation independent of the handle | Treating a delayed completion for an older occupant as a completion for the new occupant |
| Native staging | Operation exclusively owns `NativeBuffer` until native terminal outcome and native cleanup | Reclaiming it when cancellation is merely accepted or when process admission closes |
| Guest backing | Current views and the admitted operation hold storage references until publication resolves | Writing through a revoked view, a new backing at a reused address, or a replaced metadata view |
| Resource grant | Admission binds the current resource identity and increments its outstanding-use obligation in one transition | Re-resolving the guest handle at native completion |
| Result record | Operation stores the terminal outcome, transferred count and symbolic payload before releasing native storage | Undoing committed endpoint effects if publication later fails |
| Notification | Operation owns a bounded number of explicit unsettled obligations | Running guest code after process/origin execution admission closes |
| Observers | Weak references and external counters observe destruction without retaining storage | Proving global leak freedom, native release timing or actual race freedom |

Resource has no reference to Operation. Native cleanup removes the operation's
resource use and storage reference without waiting for resource destruction or
guest delivery. Resource destruction requires zero handle references and zero
outstanding native uses. This is the model's acyclic release path. The counters
and trace receiver outlive all owners and borrowers; `finish()` releases the
remaining views and checks original weak-reference expiration.

Cancellation request/acceptance, native phase, publication state and notification
counts are separate dimensions. Accepting cancellation changes neither native
terminal outcome nor reclamation eligibility by itself. The model permits a
successful terminal result and a partial failed result after accepted cancellation.
These are controlled outcomes, not measurements of cancellation probabilities.

## Named scenario profile

Every ordinary scenario emits one JSON object containing `id`, exact typed
`facts`, and an ordered `trace`. Destruction, terminal outcome, publication,
delivery and settlement counters are recorded by the actions that perform them.
Payload markers `41`, `99` and `88` distinguish the intended write from untouched
replacement storage. Transfer counts are symbolic model values, not real I/O.

| ID | Controlled schedule | Required observation |
| --- | --- | --- |
| IO-M01 | Pending operation, then successful completion | One native terminal, publication, delivery and settlement; original storage expires |
| IO-M02 | Immediate completion before initiating call returns | Terminal result and notification creation precede call return; delivery and retirement remain separate |
| IO-M03 | Accepted cancellation, premature retirement attempt, then cancelled terminal outcome | Native state remains retained after cancellation; early retirement is rejected; zero transferred effects |
| IO-M04 | Accepted cancellation followed by successful completion | Success and all four committed effect units survive the cancellation request |
| IO-M05 | Cancellation request after native terminal success | Cancellation is not accepted; the already recorded success remains unchanged |
| IO-M06 | Close handle, reuse its slot for resource incarnation two, complete original operation | Operation stays bound to original resource; each resource has exactly one semantic cleanup and destruction |
| IO-M07 | Replace data backing at the same logical address while pending | Publication rejected; replacement marker `99` untouched; committed effects still four |
| IO-M08 | Replace the distinct scalar/result-metadata backing while pending | Publication rejected; replacement marker `88` and original data remain untouched; keeping the data binding cannot authorize an unrelated count/status destination |
| IO-M09 | Revoke write permission without releasing backing | Publication rejected despite valid retained storage |
| IO-M10 | Retire initiating execution context before native completion | Process result publication remains admitted; origin-bound guest execution is suppressed; native cleanup succeeds |
| IO-M11 | Close process admission, decline cancellation, attempt early retirement, eventually complete | Isolated native state remains owned until terminal; publication/delivery suppressed; subsequent preparation aborts without native submission |
| IO-M12 | Repeat terminal notification, attempt retirement with notification outstanding, repeat after retirement | Duplicate and late events ignored; exactly one native cleanup/settlement; premature and repeated retirement rejected |
| IO-M13 | Reuse operation slot, then deliver an old operation's completion | Old incarnation rejected; current operation completes independently; two total settlements |
| IO-M14 | Preparation after process admission has closed | Preparation aborts once; zero native terminals, publications and notifications |
| IO-M15 | Successful operation with zero notification obligations | One terminal settlement with no notification creation or delivery |
| IO-M16 | Synthetic guest policy creates two delivery obligations | Two deliveries but one native terminal and one terminal settlement; no universal one-notification rule |
| IO-M17 | Accepted cancellation followed by a partial failed terminal result | Two committed effect units and the partial result are preserved |
| IO-M18 | Deliberately bypass data-incarnation check after remapping | Negative control records one unsafe publication and overwrites the live replacement marker; no host UAF |
| IO-M19 | Retain storage, close final handle, attempt new admission | Positive control rejects admission despite the live storage pin |
| IO-M20 | Deliberately admit using storage retention alone | Negative control records one unauthorized admission after semantic cleanup; storage remains alive and cleanup still occurs once |
| IO-M21 | Enumerate cancellation C, terminal T, publication P, delivery D, process cutoff X with T before P before D | Exactly twenty distinct legal schedules; v2 retains each world's actual ordered bound transition trace and complete facts as well as the original outcome summary |

IO-M21's aggregate acceptance predicates require **20** native cleanups,
settlements and resource destructions, **80** committed effect units, **10**
accepted publications, **10** rejected publications, **5** admitted guest
deliveries, **15** suppressed deliveries and **5** accepted cancellation requests.
These totals follow from the complete permutation inventory and the cutoff
rules, but totals are insufficient to establish correct individual outcomes.
The original `bounded-lifecycle-v1` contract retained per-schedule outcome
summaries in IO-M21's `trace` array. Those strings were not actual transition
traces. Historical receipts remain qualified only to that original scope.

The strengthened `bounded-lifecycle-traces-v2` contract preserves those summaries
and adds an explicit `evidence_contract` plus a `schedules` array. Each entry has
the legal schedule as `id`, the complete world's `facts`, and its actual `trace`.
The recorder captures each event as it executes; the fixture never imports the
predicate or reconstructs transitions afterward from a schedule or counters.

Every bound event records the world identity, event name, operation slot and
incarnation, admitted resource slot and incarnation, and original data and
metadata view incarnations when relevant. Zero identities mean the event has no
binding of that kind; for example, a resource destructor names its resource, and
a native-buffer destructor names its owning operation. The original admission
identities survive as observation labels after cleanup without retaining storage
or granting authority. Recording identities does not introduce a production MEM
capability.

The C/T/P/D/X methods emit action-attempt events as they execute. The remaining
trace records preparation, admission, submission, initiating-call return,
cancellation acceptance or rejection, terminal outcome, native cleanup,
publication or rejection, notification creation, delivery or suppression,
process admission cutoff, last-handle semantic cleanup, resource and native
buffer destruction, final settlement and operation destruction.

The independent predicate enumerates legal schedules itself. It checks the
actual action sequence against the declared schedule, then derives the permitted
ordered transitions from the model's obligations. In particular, cancellation
acceptance requires C before T; publication requires P before X; guest delivery
requires D before X; resource destruction requires both handle retirement and
native cleanup; native buffer destruction follows terminal outcome and cleanup;
and operation settlement follows publication and notification settlement.
Every terminal obligation occurs exactly once. Four committed effect units
remain recorded even when cancellation was accepted or publication was rejected.

The predicate separately compares full per-world facts with independently
derived outcomes, counts events to verify their corresponding facts and
per-schedule summaries, and sums those observations to check the unchanged
aggregate totals. The exact 20 distinct legal schedule identities, typed event
bindings and all transition inventories are required. Totals do not substitute
for event causality. There are no fairness, duration, throughput, bounded drain,
deadlock-freedom or concurrent-memory-ordering assertions.

The two deliberate negative controls are successful experiments only when their
semantic violations are observed. They preserve physical storage lifetime and
record the violation instead of executing undefined memory access. They must not
be counted as proposed valid lifecycle behavior.

## Semantic validation and corruption controls

[`model_semantics.py`](model_semantics.py) requires the exact 21-scenario inventory,
field names, JSON types, expected values and ordered transition traces. Boolean
and floating-point substitutions for integers fail even where Python equality
would otherwise consider them equal. A successful process exit or matching raw
and normalized JSON is insufficient.

The original 17 corruption controls remain. Two additional memory controls
challenge IO-M08's replaced scalar/result-metadata binding and IO-M09's retained
backing without current write authority. Together with IO-M07 and the deliberate
address-only IO-M18 experiment, these distinguish original-binding publication,
numeric-address rebinding, storage retention and current permission. IO-M08's
paired data/metadata policy is a logical model choice; it proves neither atomic
production output publication nor a particular synchronous API contract.

The v2 predicate adds 14 trace controls, for **33** semantic corruption controls
in total. Historical v1 validation exercises the 19 controls supported by its
recorded observations; it does not claim the 14 additional trace checks ran
against information absent from those receipts.

| Controls | Mutation | Intended rejection layer |
| --- | --- | --- |
| IO-EN10 | Exchange actual traces between CTPDX and CXTPD, preserving facts, summaries and totals; update enclosing world labels | Actual action sequence and schedule-specific causality |
| IO-EN11 | Move cancellation acceptance after terminal outcome | Cancellation/terminal causal transition |
| IO-EN12 | Move native cleanup before terminal outcome | Native borrow lifetime |
| IO-EN13 | Move publication across process cutoff | Publication authority and selected event order |
| IO-EN14 | Move guest delivery after cutoff while retaining all counters | Guest execution admission |
| IO-EN15 | Move final retirement before notification settlement | Outstanding obligation ownership |
| IO-EN16 | Remove an actual action while preserving its outcome summary | Complete action inventory |
| IO-EN17 | Duplicate settlement or destroy the native buffer prematurely | Exactly-once settlement and native ownership |
| Additional trace controls | Premature resource destruction, unrelated operation identity, unrelated data-view binding, duplicate actual schedule, v1 observations presented as v2 | Ownership, binding, inventory and evidence-version admission |

All controls are applied to in-memory copies. The common receipt validator can
apply coordinated mutations to both raw and normalized observations and recompute
their digests, so semantic rejection cannot be credited to incidental byte
integrity failure. The standalone predicate command prints each rejected
control's reason. All model outcomes are prescribed; native cancellation races
retain separate acceptance ranges in their platform profiles.

`validate`, `corruption_controls` and `characterization_variations` default to
`evidence_contract="bounded-lifecycle-traces-v2"`. Only the receipt validator's
audited producer mapping may select `bounded-lifecycle-v1` for an original
capture. Dropping v2 fields does not downgrade fresh validation. An unknown
contract is rejected explicitly.

## Reproduction and instrumentation

Use the common [capture/validation instructions](README.md) to bind retained
results to an exact committed producer and helper scope. The following command
is useful for development only and creates no historical qualification receipt:

```sh
mkdir -p build/tmp/io1b-model-development
g++ -std=c++20 -Wall -Wextra -Werror -Wconversion -O2 \
  docs/research/guest-io-qualification/lifecycle.cpp \
  -o build/tmp/io1b-model-development/lifecycle
build/tmp/io1b-model-development/lifecycle \
  > build/tmp/io1b-model-development/observations.jsonl
python3 -B docs/research/guest-io-qualification/model_semantics.py \
  build/tmp/io1b-model-development/observations.jsonl
```

The sanitizer development profile replaces `-O2` with `-O1 -g
-fsanitize=address,undefined -fno-sanitize-recover=all
-fno-omit-frame-pointer`. `ASAN_OPTIONS=detect_leaks=0` explicitly disables
LeakSanitizer under the local environment's established ptrace limitation. Only
the standalone `lifecycle.cpp` translation unit is instrumented and exercised.
Forge, native APIs, guest binaries and external workers are not instrumented by
this model. No ThreadSanitizer or race-detection result is claimed. Exact release
counters and weak expiration are independent bounded ownership observations,
not general leak detection.

## Reconciliation and limits

The model directly challenges IO-I03/04/05/06/07/09/14/15 from
[IO.1a's invariant ledger](../guest-resource-architecture.md#13-minimum-invariants-for-review).
Each operation admission is ordered with semantic cleanup; pins grant no new
authority; later operations use a new incarnation; guest-memory and execution
admission stay independent; native cleanup requires no guest callback.
IO-I08's exactly-once acquisition settlement remains unchanged: this specimen's
separate operation-settlement counter covers preparation abort or terminal
operation retirement and is not a replacement for a handle-publication token.

It does not establish actual Windows or Darwin cancellation behavior, production
MEM access or EXEC callback admission. It does not qualify every notification
ordering policy. It does not implement duplication, native descriptor ownership, guest rights,
Windows handle encoding, actual memory pinning, MEM revocation synchronization,
EXEC blocked/runnable transitions, CONC locking/progress, resource-specific
notification ordering, APC alertability, IOCP, multishot kernel requests,
provider cleanup, quotas or cross-process behavior. Twenty bounded schedules
cannot prove an unbounded concurrent system. Those obligations remain in the
canonical research report and consumer-specific qualification ledgers.
