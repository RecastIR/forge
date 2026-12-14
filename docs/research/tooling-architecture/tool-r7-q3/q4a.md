# TOOL.R7-Q4a · Synthetic host reservation and independent replay

**Implementation specification only.** The [architecture is accepted](decisions.md).
Implementation and its budget need a separate decision. The deliverable
would demonstrate cooperative exclusion under a simulated failure model.
It cannot admit a host, retire a process, release a real claim or qualify a
workload. Consult the [roadmap](../roadmap.md) and [responsibility matrix](../tool-r7/transition.md)
in the [combined preview](readiness.md) for dependencies and authority.

## Boundaries and handoff

| Future component | Owns | Must never do |
| --- | --- | --- |
| `tools/internal/hostreservation`, existing Go module | Typed state, request validation, serialized transitions, one history and one append-only commitment journal. Private package tests are its first consumer. | Enroll a machine, open a real registry, issue a usable credential, spawn a workload or decide qualification. |
| Go test fixtures in that package | Deterministic interleavings, synthetic clock and lock, fault injection, two independently restorable stores, raw trace export. | Infer durability from visibility, rely on wall time, read live claims or use an alternate production implementation. |
| Independent Python 3.12 reader in the future Q4a research bundle | Read an independently specified plan and the two raw journals, trace, enrollment and external witnesses. Reconstruct transitions, obligations, safety and expected outcomes. | Import writer code, accept its summary as truth, repair state, grant or release. |

Keep production CLI, Make, CTest, CI, qualification schemas and callers
unchanged. No real filesystem adapter, daemon, platform waiter or second
scheduler. Model non-start and settlement with immutable inputs. Later
lifecycle work must reuse BUILD's reserved wait. Adding a Go package under
`tools` can change the sealed source selection even without a caller.
Reassess the actual future diff and prospective contracts before acceptance.

## Fixture contract

1. Freeze an independent case inventory before generating traces. Each
   case binds a control, intact twin, operation, cut and observation,
   synthetic domain, epoch, incarnation, lock and two store identities,
   initial commitments, owner and task IDs, requests, clock, limits,
   external obligations and expected result. Deliberately map aliases
   to the same physical identity. Omit all real host identifiers.
2. Use versioned canonical UTF-8 JSON records, sorted ASCII keys, compact
   separators, ASCII identifier strings, nonnegative signed 64-bit
   counters and offsets, no floats or implicit defaults. Hash canonical
   record bytes without a trailing newline using SHA-256. Reject duplicate
   keys, unknown fields or versions, noncanonical bytes, overflow and
   invalid ordering. Keep torn raw bytes intact outside the valid record
   stream. Pin independent cross-language byte and digest examples.
3. Separate history H from commitment entries P and C. Use the
   [accepted field bindings and write order](history-integrity.md#one-transaction-under-the-existing-lock)
   for every state-changing decision, including task, denial, borrow,
   stop, close and release. Log a local refusal separately when a store
   cannot safely advance. Model exclusive staging, visibility and durable
   bytes separately in each store. A simulated storage reopen drops volatile
   state. A changed host incarnation separately requires review. An explicit restore can replace either durable image.
4. Export immutable case inputs, raw store snapshots including debris,
   barrier observations, caller delivery events, independent close
   witnesses and external facts separately from writer verdicts. Bind
   every artifact by relative path, size and digest. Reject missing,
   foreign, duplicate or extra cases and files. The reader derives its
   expected set from the frozen plan before opening the writer results.
5. Emit one reader verdict per case with transaction ID, reconstructed
   generation and head, commit class, reason, task and heavy counts,
   outstanding borrows, capability issuances, delivery and dispatch counts,
   exclusions and settlement. Report capacity eligibility separately from
   observation success. Compare both implementations to the plan. Exit
   successfully only if every planned outcome and refusal reason matches.
   Agreement between two incorrect summaries is insufficient.

## State and recovery

Use the [admission contract](admission.md) throughout. Register A and B,
try a third task, and simulate both request orders on competing roots.
At most two tasks can coexist and one can hold heavy capacity. Bound the
FIFO by caller deadlines. Exercise non-waiting refusal, withdrawal, clock
regression, expiry and loss of the owner. Releasing a task cannot release
capacity. No expiry, free lock or disconnected caller can reclaim it.

Use G0 (available), G1 (A reserved), G2 (dispatch closed) and G3 (A released)
as milestones. Other committed decisions consume their own generations.
Fork each perturbation from the same immutable prefix so a probe by B
cannot affect later cuts. Register narrowed borrows and in-flight intents
before simulated dispatch. Latch stop before issuing another permit.
Account for every prior intent by non-start or settlement. Require an
independent close witness before preparing release.

| Reader classification | Permitted outcome |
| --- | --- |
| N, definitely uncommitted | Prior state stands only with proven continuity, no residue, no contrary witness and no possible escaped right. A fresh request must pass ordinary checks. |
| U, uncertain | Refuse, fence the domain and preserve both views. Never repair, truncate, promote a prepare, pick the higher counter or replay a workload. Escalate unresolved discrepancies for explicit review. |
| C, committed | Keep an acquisition exclusive even after lost delivery. Issue no duplicate capability. Require durable agreement and exact readback before action. Release also needs the original independent settlement witness. |

For every fresh lock acquirer lacking continuous proof, model fresh file
and directory barriers in P/H/C order on existing complete records,
then reopen. Capture both journals and bindings under lock. Replay outside
it, then compare the same snapshot under lock before using the verdict.
Inject a competing transition in the gap. A stale verdict must confer no
rights. Resolve the original transaction by ID even after later decisions.
Recovery itself issues no grant and performs no dispatch. A failure to
prove safety keeps the hold.

## Required witnesses

Use all 19 controls from the [control matrix](evidence.md) and
[history witnesses](evidence.md#reservation-history-witnesses). Preserve
the intact run for each mutation. Recompute dependent hashes for semantic
mutations while keeping the independent evidence under test fixed. Test
torn bytes separately. Check the decision, reason and retained state.

| Control | Positive witness | Adverse witness and required result |
| --- | --- | --- |
| C01 | Either contender can win first. | Race across roots and aliases, then attempt a third registration. Exactly one heavy grant, two tasks maximum, recorded denials. |
| C02 | A delivered grant replays once. | Lose acknowledgment, tear a transition, replace a store, lose the owner or add a hold. No automatic recovery or duplicate grant. |
| C03 | A bound narrower borrow closes cleanly. | Try sibling release, stale generation or cancellation across construction. No foreign release or post-stop issue. Reconcile every intent. |
| C13 | Failed assertion with proven settlement permits safe capacity release but fails qualification. | Passing assertions without settlement block both. Neither case frees an excluded root. |
| C16–C18 | G0 passes policy and G1 binds A. | External veto, intact G0 history against G1 anchor, or missing decision against a surviving receipt. Distinguish policy denial, rollback and omission. |
| C19–C22 | Both bound stores agree at the specified milestone. | Missing, inaccessible or substituted anchor, anchor behind, anchor ahead or rehashed equal-generation fork. Refuse each discrepancy. |
| C23–C24 | Acquire once and release only after verified close. | Interrupt both directions at every cut below. Probe B each time. Also remove the close witness and lose the release reply. No unsafe reuse or revival of A. |
| C25–C27 | Clean G3, explicit enrollment and unchanged incarnation. | Restore both to G2, empty or reseed a store, or change incarnation. Retain the close hold or require reviewed enrollment and recovery. |
| C28 | Original G0 is eligible. | Roll both stores back to G0 after G1. A known restore or surviving witness vetoes. Without any trusted clue show identical reader inputs and record undetectability. |
| C29 | Final barriers and readback proven. | Lose writer after visible C before directory sync, without crash notice. Require fresh barriers, independent replay and locked comparison. Fail each in turn. |
| C30 | Clean G0 before intent. | Lose the sole P before H. Known restore or surviving intent blocks. With no trace show equivalence to G0 and prove no grant, dispatch or release escaped. |

Also pair administrative clearance with both historical exclusions intact
against a rewritten settlement or attempted root reuse. Reject both changes.
Use synthetic stand-ins only. Preserve the strict missing-original refusal.

For C23 and C24 enumerate each [interruption boundary](history-integrity.md#interruption-table)
for P, H and C. Include before creation, empty, partial, fully written,
syncing, synced, closing, closed, publishing, visible, directory sync in
progress, durable and record checked. Cover both possible visible outcomes,
debris, each I/O failure, cold reopen, failed or interrupted final readback,
before/during/after acknowledgment and lost delivery. For the paper comparison use the prior pair before creation,
then prior with or without debris through close, also the new name at the
three publication, visibility and directory-sync cuts, and the new name at the last two.
This gives 1 + 7×2 + 3×3 + 2 = 26 observations per publication. Cross
barrier proof, replay validity, external veto and settlement. Reconcile the case inventory
to the [2,496 paper combinations](integration.md#q3a-correction) and list
additional delivery and fault cases separately. The paper model supplies
no implementation passes.

## Effort and offline limits

Estimate **7–12 engineer-days** for one implementer. Allow 3–5 for state,
fixtures and basic independent replay, 2–3 for anchored history and
reconstruction, 2–4 for expanded interruption and adverse controls.
Exclude review, actual platform validation, queues, CI and defect repair.

Propose one development slot and zero heavy allocations. Run serially
using the existing pinned offline toolchain and vendored inputs. From
the tools module, plan a focused `go test -mod=vendor -count=1 -p=1 ./internal/hostreservation`
with local toolchain selection, disabled network and private output.
Run the independent Python reader against the resulting frozen bundle,
then replay from a second path and compare canonical verdict bytes. Allow
30 minutes wall time, 1 GiB combined working memory and 512 MiB of
disposable fixture scratch per run, including trace export and replay.
Stream and verify cases in bounded batches. Preserve failing inputs.
Stop before exceeding a ceiling and record incomplete coverage. Do not
shrink the inventory, retry silently or change a production budget.

Acceptance requires a complete inventory, deterministic repeat, exact
independent verdicts and diagnostics, no unexplained capability or
obligation, verified exclusions, recorded resource use and independent
review. Stop on any divergence, missing evidence, unsupported assumption,
real resource access or production coupling. Keep Darwin lock continuity,
failure and visibility semantics, file and directory durability, independent
restore domains, operator custody, restart behavior and real process
lifetimes for separately authorized platform qualification.
