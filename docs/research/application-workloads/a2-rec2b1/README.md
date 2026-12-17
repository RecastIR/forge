# A2.REC.2b.1 · Stack-saved import recovery

## Maintainer decision · December 13, 2026

| Item | Disposition | Evidence |
| --- | --- | --- |
| F1 · Demand-driven frame analysis | **Accepted and closed** | [Correction](follow-up/README.md) at `fd30bef63792dcf47bac99bc71c45b9edc634d2d` |
| F2 · Watchdog investigation | **Accepted and complete** | [Investigation](watchdog-investigation/README.md) at `729656860676ddc6c75814702d81cbc95a3cef77` |
| F2 · Native qualification | **Open** | [Release timeout](follow-up/differential/README.md) and [Dev console headroom](watchdog-investigation/suites.md) |

The timeout remains unresolved. The 18 successful diagnostic observations
cannot complete the failed Release receipt or the unstarted aggregate.
The fresh campaign remains on hold. Hosted qualification and merge
require separate authorization.

## Original implementation

The candidate extends PE-entry register CALL recovery at integrated base
`827e96d753a96bbbc25a75735c802431c7b38947`. Production code is at
`b03f906a72a9ff3a88a61bc03363995ef9c6e0f7`. The final test revision
`3b7f059c8ee17b8b659736cfe2dbaedc1b993f5c` supplies a malformed declaration
as its underlying byte in a negative unit case. The results below
describe the original implementation before F1.

**Release reached the ordinary binder at all 13 saved sites.** Recovery
identified `msvcrt.dll!_stricmp` through slot `0x253b0` each time. The
subsequent failure at the byte-indexed jump at `0x175d2` prevented final
validation of the caller. There is no published saved CALL in this image.
Debug still reaches `atoi`. These are static observations only.

* [Application traces and next blockers](application.md) · [proof data](proof.json)
* [Native tests and reproduction](validation.md) · [control correspondence](controls.json) · [independent omissions](omissions.md)
* [Costs and attribution](cost.md) · [historical replay](history.md) · [hosted proposal](hosted.md)

## What establishes an identity

[Discovery](../../../../compiler/src/lift/cfg.cpp) asks
[reachingImportSlot](../../../../compiler/src/lift/guarded_call.cpp) for an
original slot RVA. The existing direct proof retains its limit of 256
distinct positions, including for paths with many parallel edges. A
matching RSP reload cannot establish a direct import. It starts a separate
bounded walk from the CALL, so the target-register path also pays the
saved walk's edge and state costs. An overlapping 32-bit load is recognized
only for refusal.

Each demand records the instruction **before** which a value is needed,
a phase and either the full MC register or the starting byte relative to
entry RSP. The byte demand always covers eight bytes.

| Phase | A predecessor can satisfy it by | Examples that stop the proof |
| --- | --- | --- |
| Target | Unindexed `MOV64rm` from RSP into the actual CALL register, same frame and interval on every path | Partial reload, clobber, intervening call, different offsets, mixed direct and saved paths |
| Saved | An exact unindexed `MOV64mr` to the interval. Follow its source independently on each path | Narrow store, byte overlap, unknown alias, unmodeled effects, implicit or atomic write, unavailable call effects |
| Source | A full-width ordinary RIP-relative load to that source register, agreeing on one original slot across paths | Entry, register alias definition, call, non-IAT source or conflicting slots |

A known disjoint plain integer MOV within the frame can be crossed.
[GuestRange](../../../../runtime/include/forge/guest_range.h) checks
half-open byte overlap. An exact replacement kills the earlier definition
and must prove its own source. Equal observed values have no standing.
The existing alias check includes explicit and implicit definitions,
including partial-register writes. The walk trusts no arbitrary pointer
alias or stack escape. Computing an address supplies no write permission
or alias proof. A write via another base, publishing a pointer through
untracked storage or passing it to a writer fails the saved demand.
Indexed slots, heap objects, arbitrary frame normalization and general
function-pointer analysis remain outside this rule.

### Stack and control flow

Discovery tracks an optional depth from each fresh entry. Checked pushes
and constant nonnegative `SUB RSP` allocations may increase it up to the
existing guest stack capacity. Other stack transformations and conflicting
incoming depths lose the fact. A checked returning call restores the
coordinate. This alone grants no byte preservation. The entire saved qword
must fit in the current allocation and the coordinate must agree from
store through reload to use. A negative displacement can survive only
long enough to diagnose an overlapping return push. A guest tail transfer
marks the target as inherited, including when it arrives after a fresh
entry. A late tail into an already published body that depended on a
fresh frame is rejected. Managed memory and protected stack rules still
apply at planning and execution.

The same decoded predecessor index supplies branch and table entries
and implicit sequential paths, respecting branch evidence and returnability.
A terminal exit has no returning edge. Discovery meets incoming depths on
first trace and propagates loss through decoded successors on new edges,
including fallthrough into existing code, restored branches and resumed
calls. An unresolved jump contributes edges when resolved. A site lacking
a proof can fail early. A provisional success cannot certify completeness.

Every distinct demand is enqueued once. Walking a previously seen demand
records another dependence. After all local checks succeed, a reverse
worklist marks demands reachable from establishing IAT loads. Every node
must be marked. This allows a carrying loop, rejects an orphan cycle even
beside an initialized path and avoids recursive proof. Either 257th state
or 257th predecessor is refused. See [decoded controls](../../../../tests/unit/recovery.cpp).

### Returning services and dependency order

[FunctionDiscovery](../../../../compiler/src/lift/recovery.cpp) owns
per-attempt call resolutions. A synchronous `ImportContext` borrows them
and the current catalogue. Only a resolved ordinary external target
with one matching identity can supply its actual binding. A table, a
guest callee, an exception, an ambiguous declaration or a nonreturning
edge gives no such evidence. A register-import dependency must be
strictly earlier in discovery order. A later proof cannot justify an
earlier one via a backedge. The first direct invocation can therefore
support a later saved one, which can support the next.

[The preservation predicate](../../../../compiler/src/lift/import_preservation.h)
uses [ServiceLocation](../../../../compiler/src/lift/service_location.h)
for positional stack arguments. Relative to pre-call RSP, the push uses
`[-8,0)`, home space uses `[0,32)` and every argument after the fourth
occupies another eight bytes. It checks those spans separately from the
callee contract. Invalid signatures, output arguments and `Unknown`
cannot preserve a save. The [catalogue](../../../../runtime/include/forge/service_signature.h)
retains all 43 earlier declarations and the integrated comparison service.
GetLastError and strcmp still have unknown effects.

`ReadOnlyInputs` permits no guest writes. The only production opt-in,
`_stricmp`, uses `ReadOnlyInputsExceptErrno`. Its two arguments are in
registers. On any successful bridge return, the permitted write is bounded
by the current managed occurrence's four-byte errno cell. Parameter mapping
excludes the primary stack. The process owns and pins that cell while the
execution context separately owns the stack bytes and marks. Registration
checks guest ranges and backing claims. Retirement removes the invocation
before reclamation. No callback, retention, deferred writer, remapping or
change in ownership can intervene under this declaration. The proof relies
on those [reviewed invariants](../a2-crt1/contract.md#the-eight-saved-bytes)
and a fresh managed stack interval. It never relies on the observed result.
This covers ordinary comparison and the successful null-error return
(`INT_MAX`, errno 22). Mixed-input null-first behavior remains Forge policy.
No additional Windows behavior is claimed.

### Completion and lowering

A provisional target goes through ordinary slot ownership, width, loader,
relocation, descriptor and service checks. A proved slot can therefore
fail with an attributable missing binding. Discovery rechecks identities
and intervals against all applicable edges, in proof order, during
dependency checks and before partition. A lost proof reports its CALL
and prior slot through the structured failure path. Later group analysis
consumes the graph and cannot certify its own discovery. The ordered
publisher receives only validated bodies. A subsequent group failure
can still withhold the artifact.

[Translation](../../../../compiler/src/lift/lift.cpp) keeps the checked
IAT load, save, reload and ordinary external-call representation. It
compares the full live register with the checked, loader-owned slot
before pushing the guest return address. The existing call, flags,
register, continuation and terminal fault paths are unchanged. No new
dispatch, fallback, runtime mapping, ABI or ISA semantics were introduced.
