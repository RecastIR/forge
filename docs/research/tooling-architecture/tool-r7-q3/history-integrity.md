# Can this host trust the latest reservation?

[Admission policy](admission.md) · [Settlement](settlement.md) · [Q4a controls](evidence.md#reservation-history-witnesses)

**Accepted Q3a design, pending implementation and platform proof.**
The enrollment binding for the #134 clearance is a [later amendment](readiness.md#changes-after-architectural-acceptance)
awaiting consolidated review. An authentic prefix ending in “available” and
the original history at that instant have identical bytes. Replaying the
chain alone accepts both. Require a second, independently retained
commitment to the latest transition before using the first history.
Agreement establishes eligibility for ordinary checks only.

## Choice and failure boundary

| Candidate | Decision |
| --- | --- |
| Generation and history head retained separately | **Select.** Keep a small append-only commitment journal with a pending phase. It can veto an older history without storing a second copy of every decision. |
| Independent operator or allocation records | Require these for initial enrollment, external holds and recovery. Occasional receipts miss intervening changes and unacknowledged requests. Recording every transition synchronously would make them the commitment journal. |
| Two full durable histories | Independent restore domains could detect divergence at greater storage and replay cost. Two locations in one snapshot can revert together. Neither two copies nor a majority of paths proves freshness. |
| External monotonic authority | Reconsider if coordinated rollback must be detected. It would need to bind the domain, epoch and exact head, survive both restores and be available for every commit. No service or consensus dependency is justified for this cooperative scope. |

The operator provisions one stable physical contention domain, one
enrollment epoch, a stable lock, a registry store and a commitment store
outside the registry's restore unit. Require audited independent custody,
backup and restore procedures, for example a separately managed local
volume excluded from registry snapshots and restores. Two paths, device
names or volume labels alone establish no such separation. The stores
may share a host and lose availability together.

Pin both physical store and directory identities, ownership, lock identity,
supported filesystem profile, enrollment and host incarnation in trusted
operator configuration outside caller control. Require coherent current
reads, exclusion across every participating process, reliable file and
directory durability barriers, atomic no-replacement publication within
each store and stable bindings for the duration of each decision. Forbid
live restore, stale replicas, lock replacement and concurrent uncoordinated
writers. Refuse unsupported configurations and detected violations.
Neither journal confines a nonparticipant.

Only explicit first enrollment under exclusive operator control may seed a
matching genesis, after inventory of both [historical holds](settlement.md#separate-host-clearance-finding)
and other obligations. Bind the [administrative clearance](decisions.md#operational-clearance)
separately from the continuing exclusions. Never seed records on behalf of
a historical producer. Keep admission disabled through provisioning and
independent readback. Partial enrollment, empty stores, new identities,
changed incarnation or a known restore require review. Never initialize
on open or infer availability from silence. Exact replay retains its epoch.
Replacement enrollment must use a fresh one.

A single-store rollback past a committed transition leaves conflicting
heads. One narrower loss can be invisible. Rolling back the anchor after
P but before any H write can erase the only intent, leaving the old pair.
No grant, acknowledgment, release or workload could have escaped at that
cut. A known restore, missing continuity or surviving intent evidence
still requires a hold.

Loss of either required record, a stale anchor against current history
or an unreadable store blocks admission. **Coordinated rollback**
to a matching pair, including any newer trusted evidence, can be
indistinguishable from the old state. A known restore or contradictory
operator record vetoes that pair. Without a surviving witness the protocol
cannot detect it. Deliberate control of all trusted storage or the host,
and simultaneous writers outside the lock discipline, are out of model.

## One transaction under the existing lock

History records the decisions. The anchor constrains which exact history
may be current. Apply this sequence to every registry transition, including
task and queue changes, borrows, grant, closing, hold and release. A refusal
when storage is unusable is retained separately and grants no rights.

1. Freeze prerequisite evidence. For release, close dispatch, settle all
   obligations and obtain the [independent close witness](admission.md#release-and-independent-readback)
   before preparing anything that could free capacity. The reader works
   on immutable inputs outside the transition lock. Bind its verdict to
   the exact closing head, grant and evidence digests.
2. Under the lock verify configuration, authoritative store bindings,
   complete ordered records and exact current pair. Recheck the reader's
   inputs, original owner's authority, generation and applicable policy.
   A change invalidates the decision. Never hold the lock through child
   work or independent review. With a fresh transaction ID, construct the
   unique next history record and compute its digest over canonical bytes.
3. Publish **P** (prepare) in the anchor journal. Bind protocol version,
   domain, epoch, incarnation, both store identities, prior committed
   generation and head, next generation and head, transaction, operation,
   request, owner, resulting disposition and obligation and witness digests.
   Chain anchor records to their predecessor. A pending P excludes all
   competing decisions, including when the proposed result is free.
4. Publish **H** in history, binding that transaction and predecessor to
   the exact proposed bytes. H alone grants nothing. Publish **C** (commit)
   in the anchor journal referencing P and the same new generation and
   head. Require exactly one H and one P/C pair per committed step, with
   consecutive generations and no extra, pending or damaged tails.
5. Reopen and compare both publications under the lock against the request
   and frozen inputs. Only after durable C and successful readback may the
   owner issue a positive acknowledgment for that transaction. Record the
   result separately from delivery. Hand out a private grant only against
   the still-current reservation. Never dispatch on an unanswered request.
   An unacknowledged grant still excludes competitors. A caller cannot
   revive a superseded grant with a delayed response.

For **each** of P, H and C, write a fresh exclusive staging file in its
target directory, synchronize the complete file and check close. Publish
under its unique final name atomically without replacement, then
synchronize that directory. Stop on any failed operation. Finish the
barrier and check the record before starting the next publication. No
cross-store atomicity is assumed. Preserve staging remnants for review.
Seeing a final name after owner death does not prove its directory was
synchronized.

## Interruption table

Classify the **requested transition**, separately from whether the host
may run. **N** is definitely not committed, **U** is uncertain and held,
**C** is definitely committed. U describes uncertainty for the
next decision. A known P or H without C proves the final step has not
completed, but the unresolved intent still imposes U. Never act on the failed writer's
report alone. The following cuts apply to acquisition and release and
include both sides of each operation.

| Cut or observed failure | Class | Consequence |
| --- | --- | --- |
| Before staging-file creation or any write, including rejected preparation or missing settlement | N | Prior state stands. No new rights. A failed close leaves the reservation in force. |
| P staging creation, write, file sync, close, publication or directory sync begun without confirmed completion | U | No H or workload. Only a verified untouched old pair with no residue or other obligation can resolve this to N. |
| P durable, before H | U | Pending intent survives. Neither old availability nor proposed release is usable. |
| H staging creation, write, file sync, close, publication or directory sync incomplete | U | P blocks even if H is missing, torn or visible. |
| H durable, before C | U | A full new history with only P still cannot authorize work. |
| C staging creation, write, file sync, close, publication or directory sync incomplete | U | A visible C is insufficient. Require the reconstruction below. |
| C directory sync known successful, before or during readback | C | Transaction is durable. Withhold action until exact readback. An observer unable to establish durability or consistency must treat it as U. |
| Successful readback, before acknowledgment, during delivery or after lost response | C | Acquisition stays reserved. Before relying on release after interruption, independently verify the committed transaction and settlement. |
| Acknowledgment received | C | Use only the current bound grant or perform ordinary checks for a new request. Never treat a response as authority over a conflicting store. |
| Any later mismatch, missing evidence, failed read or unknown durability | U for the reader | Block use even if the original writer observed C. Preserve both views. |

For each incomplete publication distinguish interruption before and after
staging creation (even an empty remnant keeps U), partial and complete
writes, each side of file sync and close, atomic
publication with either visible outcome and each side of directory sync.
The preceding row covers the cut before a step and the next confirmed
row covers successful completion. A failed barrier can leave visible bytes.

## Recovery without execution

Fence admission on owner loss or uncertain acknowledgment. **Every new
lock acquirer** lacking continuous proof of prior barriers must perform
recovery, including an ordinary request with no reported crash. A writer
may have died just after publishing a visible C. Under the lock require
fresh successful file and directory barriers in P, H, C order on the
complete candidate records lacking proof, then reopen and compare.
Never create missing records. This can establish durability **now**, never
prove an earlier acknowledgment. An I/O fault with uncertain storage
integrity, debris, invalid record or unresolved discrepancy keeps the
domain held.

Capture the exact stable snapshot of both journals and operator bindings
under the lock, then drop it. The independent Python reader verifies all
predecessor and transaction links, recomputes heads and state from
genesis, and reconciles external holds, owner and settlement evidence.
The writer rechecks the exact snapshot
under the lock before using that result, including on routine admission
after a release. Readers never grant or release.
A competing transition invalidates the snapshot. Reconstruct the original
transaction by ID, including when later decisions exist.

- An intact old pair with no trace of the request can establish N only
  with continuity of both stores, no contrary evidence and the rule that
  no grant escaped before commit. Missing proof keeps U.
- An exact durable pair with complete evidence establishes C. Preserve
  an outstanding acquisition even after caller loss. For release require
  the original independent witness and verified readback before reuse.
  Lost delivery cannot reopen dispatch, mint a second capability or
  invalidate settlement.
- Pending, divergent or damaged records stay held. Never truncate,
  promote a prepare, choose the higher counter, synthesize missing bytes
  or repeat work. Preserve evidence for explicit operator reconciliation.
  If continuity cannot be restored, follow [exceptional recovery](settlement.md#exceptional-recovery-requiring-a-separate-owner-decision)
  and require separate reviewed enrollment of any replacement epoch,
  carrying forward unresolved obligations. Administrative clearance may
  enable future capacity only. Historical roots remain quarantined.

## Qualification boundary

Q4a can model two independent stores and all cuts with synthetic records.
A later separately allocated platform exercise must establish the actual
Darwin filesystem, media and barrier guarantees, lock continuity across
process loss, cache visibility versus persistence, failure on unsupported
mounts, and independent snapshot and restore behavior. Inject interruption
at every cut with cold reopen, including I/O errors and loss of either
store. Compare observed bytes and decisions with independent replay.
Verify real operator custody and restart procedures separately. Until
qualified, no real host may rely on these assumptions for admission.
