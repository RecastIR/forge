# FS.1a review disposition and evidence contracts

FS.1a begins at PR #66 head
`58ed2223a9fac13e6e3b677a4fc815e193cdd4c7`, the reviewed revision.
The production audit remains
`34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f`. This correction changes research
observability and qualification, not Forge production filesystem behavior.

## Review-finding disposition

| Finding | Reproduced behavior | Correction and independent check |
| --- | --- | --- |
| Lifecycle traces were insufficiently bound to their schedules | Distinct duplication and completion traces could be exchanged while preserving schedules, facts and counters. Two retirement schedules produced identical v1 traces. | `forge-fs-model-v2` records actual action execution, identities, process retirement and publication/delivery decisions. Independent replay checks each action body and derives ownership/facts from identity sets. FS-N01–FS-N08 and additional ownership controls reject the corruptions. |
| Historical validation bypassed the authoritative ledger | Removing a successful or failed receipt, adding an unregistered capture, or changing a ledger outcome still passed the old historical CLI with no native gaps. | `forge-fs-captures-v1` is the mandatory complete inventory for historical and applicability commands. Missing/extra/substituted files, inconsistent identities/outcomes/digests and unsafe paths reject before qualification. FS-N09–FS-N15 isolate inventory and hosted-provenance predicates. |
| Historical command/instrumentation validation was incomplete | The old full historical validator accepted a sanitizer recovery override, extra compilation input, reordered execution/validation, unrelated raw input, wrong validator path and changed timeout. | Historical driver and source-identity helper bytes select reviewed exact contracts. Stage order, argv, cwd, timeout, compiler/output/raw linkage, source identity and recorded environment are checked. FS-N16–FS-N23 run across the legitimate historical forms; unknown producers require explicit applicability review. |

The pinned reproduction records are
[lifecycle](lifecycle-false-passes.json),
[inventory](inventory-false-passes.json), and
[producer contracts](producer-contract-reproduction.json). They identify the
reviewed validator and actual retained evidence; no baseline result was inferred
from the repaired implementation.

## Reproduced lifecycle failures

| Group | Original schedule A | Original schedule B | Result before FS.1a |
| --- | --- | --- | --- |
| Duplication | close source → publish duplicate → retire target | publish duplicate → close source → retire target | Different valid traces could be exchanged; both claimed schedules passed. |
| Completion | close binding → complete operation → retire process | complete operation → close binding → retire process | Different valid traces could be exchanged; aggregate delivery stayed the same. |
| Retirement | close binding → retire process → complete operation | retire process → close binding → complete operation | v1 traces were identical: no event identified the actual retirement boundary. |

Schedules, aggregate facts and counters were retained for these swaps. The
reproduction therefore isolates missing causal observations rather than a
checksum or malformed-JSON error. Historical v1 receipts are preserved and
explicitly reported as aggregate-transition evidence; they cannot satisfy the
new `--require-model-v2` gate.

## Versioned lifecycle observation contract

The model retains the original 21 schedules and eight nonempty read/write/delete
sharing tuples. Identities are scoped to one scenario, identified by its family,
name and complete schedule. Different ownership domains never share an identity
namespace within a scenario.

| Observation | Meaning and validator obligation |
| --- | --- |
| `action-begin` / `action-end` | Emitted immediately around the executed closure. Setup, scheduled actions, checks and teardown have explicit phases. The declared schedule must match actual action order, and every action must execute its required operations against the required identities. |
| Process occurrence | `process-N` starts active. `process-retire` records active → retired before its handle removals, publication rejection or suppressed delivery can be attributed to retirement. |
| Handle binding | `{process, slot, generation}` distinguishes the owning process and slot incarnation. `close-binding`, `publish`, operation admission and read events name that binding. |
| No-effect action | `close-noop` records an attempted close whose binding is absent. It cannot be replaced with an empty action or an omitted close. |
| Acquisition | `acquisition-N` binds a pending reservation to its open and target process. A publication decision records target admission, pending state, slot availability, accepted/rejected result and reason. A reservation commits or aborts exactly once. |
| Operation and delivery | `operation-N` identifies admission, committed native write and native completion. A separate delivery decision identifies the process and its execution admission at delivery; native completion can succeed while guest delivery is suppressed. |
| Semantic cleanup | `semantic-cleanup` names its open and reason. Replay derives eligibility from the absence of live bindings and pending acquisitions, preserving storage/operation retention separately. |
| Native destruction | `native-close` requires semantic cleanup and settlement of admitted operations and storage pins. One-shot cleanup/destruction counters are derived, not trusted. |
| External effect and namespace | Committed create/truncate/write events change the replay's object/name state. Publication failure and retirement cannot erase those committed effects. Pinned and current name identities remain distinct. |
| Snapshots and aggregate facts | After each state transition, snapshots must equal independently derived identity-set counts and state. Final facts, publications, rejections and settlements must agree with replay. |

Go emits transition events from the actual model methods; it does not reconstruct
a successful trace from the schedule or facts. The Python checker has its own
process, handle, acquisition, operation and storage sets. It checks action bodies
in addition to action labels. A dedicated control relabels both schedule and
action envelopes while retaining the wrong body, demonstrating that matching
producer-supplied schedule fields is not sufficient.

The write in the completion permutations still commits during setup, before
close/completion/retirement. Cleanup with an admitted operation retaining native
ownership therefore does **not** qualify releasing sharing before uncommitted
native write effects. The unidentified-creation/import protocol and original
MEM-binding copyback remain separate integration gates.

## Historical inventory and hosted provenance

`captures.json` has an explicit supported envelope, audit baseline and capture
list. Original entry contents are preserved. It is the authority for all retained
receipt/raw paths, digests, producer revisions, kinds, platforms, profiles,
success/failure outcomes and recorded hosted metadata.

Validation rejects missing successful **and** failed receipts, extra unregistered
files, substitutions, duplicate identities or paths, stale hashes, inconsistent
ledger fields, path traversal and symlinks. The two unsuccessful APFS setup logs
remain failed setup attempts, not completed native captures. The successful
setup/detach log is also retained and bound to the associated APFS captures.

Hosted checks use only metadata the original record contains: repository,
run/attempt, job name/ID, artifact ID/digest, producer, event revision and workflow
source revision/digest. The historical job must actually contain the requested
capture profile and exact producer checkout. A shared FS artifact must have
consistent ID/digest relationships in both directions. Available synthetic merge
objects must directly name the producer as their second parent and contain the
recorded workflow bytes.

These checks establish recorded consistency, not independent authentication of
GitHub execution. Historical artifact archives and executable bytes were not
retained by this package and cannot be rehashed offline. When an optional
synthetic event object is unavailable, the report explicitly identifies the
unverified graph relationship; it never substitutes the producer as the event.
Producer and workflow source objects are mandatory. Local captures carry no
hosted execution claim.

## Historical producer contracts

The original captures use two complete `capture/main.go` byte identities:

| Capture driver SHA-256 | Historical behavior |
| --- | --- |
| `b1d2b0684019a5b28845086a1e3f1405832f76ac5625b7660f83963e9232ea07` | Initial Windows, Linux and Go commands; Darwin OS/SDK version identification without explicit SDK-path/sysroot selection. The two Darwin compilation failures remain failures. |
| `599f0ffd0ef273c81c14a28041e1e611e5eb8f9773070a9d3d68413425f0df91` | Same commands plus Darwin SDK-path lookup, validation and exact `-isysroot` argument. The new model capture reuses this unchanged driver. |

The historical `revision.py` bytes independently select the allowed
source-identity shape. Old producers cannot acquire the new `source_scope`
marker by editing a receipt and both identity outputs. The v2 model source scope
adds `lifecycle.py` to the original producer/driver/revision/validator/shared
history files. Historical native source scopes retain their original identities.
An unknown driver or source-identity helper requires explicit applicability
assessment; it does not inherit the newest profile.

Successful receipts must contain the exact ordered stage inventory applicable
to that producer/platform: native host/SDK identification where recorded, source
identity, compiler/toolchain identification where recorded, compilation,
execution, semantic validation and final source identity. Every stage checks its
working directory, exact arguments, timeout and exit/timeout consistency.
Compilation names the correct fixture and output; execution selects that output;
semantic validation selects its retained raw output, platform and validator.
Source identities before/after execution agree with the committed producer.

The historical Windows producer intentionally has no separate `cl` probe. Its
fixture records MSVC identity and its host records selected SDK/toolset variables.
The validator preserves that limit instead of inventing a missing stage. The
Darwin target and selected SDK are checked where recorded; no absent explicit
`-arch` option or unrecorded environment variable is inferred.

Sanitizer arguments are exact. The retained POSIX form includes the historical
`-O2` followed by `-O1`, ASan/UBSan, nonrecovering checks and frame pointers.
Appending a recovery override, another source, a disabling/optimization option,
or a different SDK/target option rejects. Recorded sanitizer options disable
LeakSanitizer and require UBSan halt/stacktrace behavior. No race detection,
Forge instrumentation, system-library instrumentation or broader leak claim is
made. The ordinary and instrumented profiles remain distinct.

Failed receipts preserve their recorded command prefix, actual terminal failure
and explanation. Prefix consistency never changes their recorded outcome or
satisfies a successful native gate.

## Validation paths and control isolation

`raw` is semantic validation only. `receipt` validates an unregistered development
receipt and its retained raw bytes, without historical inventory authority.
`historical` validates the complete ledger, and `applicability` adds source
identity comparison. Neither raw nor standalone validation accepts native/model
qualification-gate flags. Passing an individual receipt to `historical` rejects.

Every focused control reports its rejection layer and reason. Lifecycle/native
semantic controls coordinate raw and normalized observations. Producer controls
invoke the already baselined contract layer directly, and inventory substitution
controls update enclosing receipt digests where needed. Thus the intended
semantic/contract predicate, not an incidental checksum mismatch, must reject.
Original native positive identity and case/Unicode characterization variations
remain accepted. Every original successful and failed producer is a positive
historical contract case.

The final control and repository results are recorded in
[validation.md](validation.md#fs1a-validation) and the associated machine-readable
validation records. The [v2 receipt](evidence/model-v2-edf1542/receipt.json) identifies producer
`edf15423810f906d481ff1f681840d4a9e53dcb4` and its six-file source scope.
The new receipt is separately registered in the authoritative capture ledger.

## Preservation, applicability and native recapture

All 47 original evidence files are preserved: 23 receipts, 21 raw files and three
APFS setup logs. The original 23 ledger entries remain unchanged inside the new
versioned envelope. Native fixtures, the native experimental matrix, source
audit, Windows/Darwin interpretations and failed attempts are unchanged.

Only the lifecycle model requires recapture, because the original trace lacks
necessary observations. No native fixture defect was exposed by these corrections;
Windows or Darwin recapture is not required solely to strengthen historical
validation. Current-source applicability is reported separately: changed
validator/revision bytes do not invalidate old observations, and unchanged native
fixture bytes do not qualify a new Forge implementation.

Keep the producer commits reachable and preserve their identities when merging.
Squashing or rebasing without preserving those objects breaks historical source
verification. The unchanged original audit, imported-descriptor overlap rules,
bidirectional sharing admission, nontruncating acquisition, externally committed
effects, IO-I15 composition, original-binding MEM copyback, cooperative actor and
namespace scope, compatibility/confinement distinction and initial synchronous
profile remain as specified in FS.1. ASCII naming is an initial profile boundary,
not a permanent architecture limit. IO.2a remains architectural reconciliation;
IO.2b remains implementation planning.

## Memory and resource safety

The bounded Go machine owns all model objects until each scenario is complete
and serialized. Event snapshots copy values and compound binding identities;
they do not serialize pointers or retain mutable state snapshots. Replay derives
obligations from identity sets before admitting cleanup or native destruction.
Controls exercise pending acquisitions, admitted operations, retained storage,
incarnation mismatches and attempted post-retirement closes.

The historical validator reads fixed retained evidence and Git objects; it does
not execute old producers. Inventory paths cannot escape through traversal or
symlinks. Semantic validation is bound back to the ledger-verified receipt so an
intervening file replacement cannot change the qualified record. Per-validation
Git caches retain only immutable source bytes for that check.

Native RAII ownership, temporary-directory cleanup and child handshakes are
unchanged. Existing ASan/UBSan captures instrumented and exercised only the
standalone POSIX fixture. Go model checks and Python validation add no claim
about native use-after-free, real concurrent scheduling, production resource
management or guest-memory authority.
