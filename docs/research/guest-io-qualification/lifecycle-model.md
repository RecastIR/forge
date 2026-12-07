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
| IO-M08 | Replace operation-metadata backing while pending | Publication rejected; replacement marker `88` and original data remain untouched |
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
| IO-M21 | Enumerate cancellation C, terminal T, publication P, delivery D, process cutoff X with T before P before D | Exactly twenty distinct legal schedules; each retains its own publication, delivery, cancellation, terminal, cleanup, settlement, destruction and effect outcomes |

IO-M21's aggregate acceptance predicates require **20** native cleanups,
settlements and resource destructions, **80** committed effect units, **10**
accepted publications, **10** rejected publications, **5** admitted guest
deliveries, **15** suppressed deliveries and **5** accepted cancellation requests.
These totals follow from the complete permutation inventory and the cutoff
rules, but totals are insufficient to establish correct individual outcomes.
Every schedule's trace entry retains its observed counts. The validator
independently enumerates the legal action orders and requires publication if
and only if P precedes X, delivery if and only if D precedes X, and cancellation
acceptance if and only if C precedes T. Each schedule must have exactly one
native terminal, cleanup, settlement and resource destruction, zero destruction
violations, and four committed effect units. There are no fairness, duration,
throughput or concurrent-memory-ordering assertions.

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

Its **17** corruption controls include coordinated fact/trace changes that claim:
early reclamation after cancellation; rebinding to a replacement resource;
publication into reused memory; guest delivery after process cutoff; duplicate
terminal settlement; reuse of an old operation identity; collapsing two required
notifications into one; rollback of partial committed effects; and hiding the
deliberate negative controls. Missing/duplicated scenarios, incomplete schedule
inventories, wrong types and native cleanup before terminal outcome also fail.
One control exchanges the per-schedule outcome payloads of CTPDX and CXTPD
without changing their identities or any aggregate totals. It demonstrates
rejection of a spurious post-cutoff publication/delivery offset by a missing
valid publication/delivery in another schedule.

These controls can be applied simultaneously to both raw and normalized rows by
the common receipt validator. All model outcomes are prescribed, so this profile
has no nondeterministic characterization variants. Native cancellation races have
separate acceptance ranges in their own platform profiles.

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

It does not implement duplication, native descriptor ownership, guest rights,
Windows handle encoding, actual memory pinning, MEM revocation synchronization,
EXEC blocked/runnable transitions, CONC locking/progress, resource-specific
notification ordering, APC alertability, IOCP, multishot kernel requests,
provider cleanup, quotas or cross-process behavior. Twenty bounded schedules
cannot prove an unbounded concurrent system. Those obligations remain in the
canonical research report and consumer-specific qualification ledgers.
