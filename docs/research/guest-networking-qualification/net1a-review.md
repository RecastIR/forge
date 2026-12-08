# NET.1a review corrections

## Scope and preserved authorities

NET.1a continues PR #71 from reviewed revision
`51441f27fefc1b92aca82694b93d811118979075`. The production implementation audit
remains `20b0d8d984ec8a35e253c034d59194d252bf93bb`.

This correction strengthens evidence for the existing proposal. NET-D01–15,
NET-I01–18, the bounded IPv4 nonblocking profile, host-namespace limitations,
SO_ERROR mediation, UDP error gates and candidate IO.2b slices are unchanged.
IO.2a still owns architectural reconciliation. The model and qualifier add no
production resource, memory, execution or notification authority.

The [starting command record](checks/net1a-baseline-command.json) and
[baseline qualification output](checks/net1a-baseline-qualification.json)
reproduce the reviewed result before correction: eleven registered receipts,
six successful captures, five preserved failed captures, thirteen model
schedules and 301 controls with their expected outcomes. Reproductions of the
review findings use isolated copies of the exact committed producer. They do
not edit any historical receipt or original artifact.

## Finding disposition

| Finding | Reproduced limitation | Correction and relevant acceptance boundary |
| --- | --- | --- |
| F1: stale readiness and cutoff guards were not independently necessary | Removing socket identity, registration identity, both identity checks, or the completion-notification cutoff check left all thirteen original schedules accepted with the same trace digest. M03 had no live replacement; M07 had no otherwise eligible notification. | A separately versioned fifteen-schedule model represents independently owned original/replacement resources and subscriptions. Actual producer guard omissions cause wrong delivery, rejected by independent causal replay. Original model evidence remains historical and cannot satisfy the new gate. |
| F2: successful execution diagnostics were ignored | Injected ASan or UBSan stderr with zero exit, no timeout and unchanged valid observations passed the original command/semantic and recomputed-envelope layers. The separate original-artifact check rejected the changed receipt bytes. | Passed executions require empty stderr. New producers preserve diagnostic-bearing failures under `execute-diagnostics`, including raw streams, status and independently valid normalized observations. Old failed records retain their original failure stages and contracts. |
| F3: recorded Go sources did not establish actual package inputs | An uncommitted eligible Go file entered both `go run .` and `go build .` without appearing in the source map. Committing the same extra file still produced a successful capture that omitted it. | One committed manifest admits explicit compilation inputs; a single-file launcher checks eligible committed and working inputs before building the driver. Driver and model builds have separately validated commands and executable identities. Unknown versions and historical-to-strengthened promotion are rejected. |

The [model reproduction](checks/net1a-model-reproduction.json) retains actual
commands and byte-preserved trace output. The
[diagnostic reproduction](checks/net1a-diagnostic-reproduction.json) separately
records acceptance by the old command/semantic layer and rejection by immutable
artifact binding. The [source-inventory assessment](source-inventory.md) records
the two source-scope reproductions and their development-only status.

## Lifecycle correction

The [schema 3 model](model-v3.md) records resources, native owners, guest bindings,
readiness registrations, queued logical events, operations, completion
notifications and admitted memory bindings independently. Numeric guest slots
and native descriptor numbers are not owner identities.

M03 retires A's binding and drains RA, then publishes independent B in the same
guest slot with live RB while A's different native descriptor remains retained.
The old event is rejected under otherwise valid process/binding/registration
admission, and a new B event succeeds. M14 separately reuses the native number
only after A's native close. Its old queued event is detached logical storage,
not an outstanding native subscription borrower. M15 replaces a registration
while the socket, binding and native owner remain unchanged.

M12 completes an admitted operation on A after B occupies A's old guest slot.
The result can publish through A's original admitted operand; binding retirement
alone does not revoke that authority. B's transport, publication and ownership
state remain unchanged. Each native owner closes once.

M07 and M09 use operation-completion notifications, independent of readiness
registrations. Both have terminal native work, a published result and a live
delivery target. The position of process cutoff is the deciding difference:
delivery after cutoff is suppressed; delivery before cutoff succeeds. Native
cleanup follows without requiring guest execution.

The producer records actual before/action/admission/after transitions. Replay
is separately coded and validates full identity-specific effects and final
obligations. The socket, registration and cutoff necessity controls rerun the
producer with one guard omitted; they must first observe the resulting erroneous
admission. Other controls cover coherent reassociation, altered replacement
state, unjustified suppression, early reuse, premature/duplicate/missing cleanup,
and trace exchange with preserved aggregate outcomes. Detailed control outcomes
and rejection layers are retained in the current qualification output.

## Execution diagnostics and failure history

For successful native and model executions, the contract is zero exit, no
timeout, valid complete observations and empty execution stderr. Compiler and
host-identity stderr remain governed by their own stage-specific contracts.

The strengthened capture path records stdout, stderr, exit and timeout before
classifying the outcome. It retains independently valid normalized observations
before rejecting unexpected diagnostics. The `execute-diagnostics` failure
contract is selected only for the new producer version. Invalid or incomplete
output remains available as raw evidence and may require explicit failure-contract
review; a diagnostic does not manufacture valid observations.

All successful historical receipts are rechecked for empty execution stderr.
The five historical failures remain failures at their recorded stages: the
original Windows execution failure and both pairs of Darwin semantic failures
retain their existing source-bound applicability. No original failure receives
a retroactive producer-generated label. Diagnostic controls recompute the outer
receipt digest and require rejection at the diagnostic policy, rather than
crediting an unrelated archive mismatch.

## Build-input and driver provenance

The selected approach is explicit compilation from a qualified manifest. Package
compilation with a complete `go list` inventory was a credible alternative, but
it would retain a broader package/dependency-selection surface for this fixed
standard-library-only tool. Explicit compilation makes the actual argv small and
reviewable; independent eligibility checks still reject an unrecorded source
before capture admission. Test-only and build-excluded inputs remain separately
classified.

`go-inputs.json` is the compilation inventory. The new contract binds Go target,
build configuration, module bytes, launcher bytes, all selected source bytes and
the exact committed producer. It excludes unqualified dependency replacements,
cgo, embedded/generated inputs, object inputs, build-flag substitutions and
source names that could be interpreted as command options. The
[source contract](source-inventory.md) specifies the exact environment and
admission checks.

The single-file launcher is built through a documented explicit invocation. It
checks the input inventory before compiling or executing the capture driver,
records that driver's build command and binary identity, and invokes it with
the build record. Capture checks the running executable against that record.
The standalone model then has its own explicit build command and binary digest.
Equal source inventories or equal executable bytes do not collapse these two
build/execution roles into one record.

Historical schema-1 receipts retain their original fixed source map and package
commands. Inspection of their committed trees establishes the three ordinary
Go files present for those profiles. It does not prove the original working
tree contained no untracked eligible file. No original receipt is promoted to
the stronger inventory or driver-build claim. Unknown producer versions do not
inherit current acceptance policy.

This is a bounded controlled-checkout/toolchain provenance contract. It is not
cryptographic executable attestation, an adversarial filesystem snapshot, or a
proof against arbitrary external toolchain interference.

## Qualification and retained evidence

The current [NET.1a validation record](net1a-validation.md) identifies the exact
committed model producer, new capture, full control results, preservation checks
and final publication status. The strengthened gate is explicit:

```sh
go -C docs/research/guest-networking-qualification/tool run . validate \
  --ledger ../captures.json --self-check --require-native --require-strengthened-model
```

The eleven original receipts and contracts, five failed captures, native
observations, provider snapshots, artifact ZIPs, event commits, development
archives/bundle and production source audit are preserved. New model evidence
is appended, never substituted. The original successful native captures already
have empty execution stderr. Their fixture, commands and native semantic
obligations are unchanged, so NET.1a requires revalidation, not native recapture.

## Memory and resource safety

The model uses owned Go value records and copied transition snapshots. Even its
deliberately wrong guard executions and trace mutations use valid storage; they
do not execute undefined native memory accesses. Individual native-owner,
registration, event, operation and notification obligations are checked through
their complete lifecycle. Detached logical records cannot masquerade as native
borrowers, and socket-slot reuse supplies no new authority over an admitted
memory binding.

The model is sequential and bounded. It does not prove production synchronization,
race freedom, native callback ordering, transport behavior, deadlock freedom or
bounded native drain. Existing ASan/UBSan results still cover only the standalone
native specimen and exercised paths, with leak detection disabled. No production
Forge, system-library, kernel or race-detector coverage is added.

## Ordinary CI exception

The known `compilation_scalability_summary` timeout is outside NET.1a. This task
does not investigate it, change its timeout, disable tests, alter production
compilation or weaken the regression policy. Final-head hosted checks run under
the existing policy; their observed status is recorded separately. The
maintainer's instruction permits publication of the completed research without
waiting for that known issue, and does not classify a failed or unfinished gate
as passed. Any new NET-specific regression remains a blocker.
