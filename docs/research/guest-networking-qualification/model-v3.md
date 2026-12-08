# NET.1a sequential lifecycle model

The schema 3 model strengthens the original thirteen lifecycle families and adds
two schedules to isolate native descriptor reuse and registration replacement.
It executes fifteen bounded sequential schedules, records each transition as it
happens, and validates those records through a separately coded causal replay.
It remains isolated research code. It neither implements networking nor changes
the proposed NET decisions or the MEM, EXEC, CONC, IO or RTP authorities.

## Reproduced limitation of schema 2

The reviewed baseline is
`51441f27fefc1b92aca82694b93d811118979075`.
`TestLegacyModelV2GuardRemovalReproduction` reads the original committed
`go.mod`, `model.go`, `qualify.go` and `native_semantics.go` with `git show`, copies
them to temporary directories, and changes only selected producer predicates.
The copied independent validator remains byte-for-byte original.

The retained [development reproduction](checks/net1a-model-reproduction.json)
contains the exact source hashes, test harness source and digest, Go identity,
commands, configured environment, timeout, execution output, actual baseline
trace and each observed trace digest. The following five separately compiled
variants all passed the original validator's thirteen schedules:

| Executed producer variant | Observed result |
| --- | --- |
| Original producer | Thirteen schedules accepted |
| Socket binding/owner comparison removed | Thirteen schedules accepted |
| Registration comparison removed | Thirteen schedules accepted |
| Both identity comparisons removed | Thirteen schedules accepted |
| Completion notification process-cutoff comparison removed | Thirteen schedules accepted |

All five actual trace digests were
`89cfbe1cf6c59933128dc4581c3f6fd8ed91e8705701d1d4bb04efb54b3a167a`.
In original M03, closure had already disabled the binding and registration; the
replacement changed identity fields without publishing a live replacement.
In original M07, the completion notification lacked an active registration.
Those independent admission failures made the removed predicates unnecessary
for the schedules that actually ran.

This finding narrows the original model's coverage. It does not rewrite its
producer, receipt, outcome, registered digest or provider artifact. The original
schema 2 model and validator remain in `tool/model.go`; their evidence does not
satisfy the strengthened-model gate. The reproduction is standalone development
evidence, not a new authoritative capture or a native observation.

To reproduce and optionally retain the result, run from the repository root:

```sh
NET1A_MODEL_REPRO_OUTPUT="$PWD/docs/research/guest-networking-qualification/checks/net1a-model-reproduction.json" \
  go -C docs/research/guest-networking-qualification/tool test \
  -run '^TestLegacyModelV2GuardRemovalReproduction$' -count=1 -v .
```

## Distinct identities and obligations

Schema 3 uses separate logical records for the resource, native owner, guest
binding, readiness registration, queued event, admitted operation, completion
notification and admitted memory binding. Each record has an immutable identity
within its process occurrence. Numeric guest slots and native descriptor
numbers are separate fields and can be reused only under their own rules.

The resource retains its local read/write state and committed accept/transfer
effects. Its native owner records one native close obligation. The guest binding
records live membership in a reusable guest slot. Removing a binding does not
destroy its resource, close its native owner, retarget an operation, or revoke
an independently retained memory binding.

A registration owns a native subscription obligation until disarm and drain.
A queued event retains the original binding, resource, native owner and
registration identities. Drain can detach the logical event from its native
subscription: it then retains only logical storage, so its native descriptor
can close while the event remains queued. Resource storage survives until that
detached event receives its final disposition. This selected model does not
assert that already queued Windows message-loop notifications disappear after
`WSAAsyncSelect` cancellation or socket closure.

An operation retains its original binding/resource/native owner and admitted
publication operand. Native completion changes that resource's progress only.
Publication uses the retained operand identity; a replacement allocation at the
same address supplies no authority. The four-unit publication is an illustrative
result carrier, not a claim about the layout or aliasing of real send buffers,
receive buffers, transfer-count fields or overlapped structures. A completion
notification is its own operation-bound obligation, independent of readiness
registrations. Native settlement and notification suppression require no guest
execution.

## Executed schedules

| ID | Selected transition chain and independently checked distinction |
| --- | --- |
| NET-M01 | Native acquisition, rejected guest publication, native close, resource destruction; accepted external effect remains recorded. |
| NET-M02 | Process cutoff during acquisition rejects guest publication and still permits native cleanup. |
| NET-M03 | A's slot 17 retires; RA drains with an old logical event retained; independently acquired B owns native descriptor 24 and publishes slot 17 with live RB. The old A/RA event is rejected and a new B/RB event is delivered. A's descriptor 23 remains independently owned until its later close. |
| NET-M04 | Write-side half-close changes transport state while the binding and native resource remain retained. |
| NET-M05 | Nonconsuming close failure preserves the binding and permits a later admitted operation. |
| NET-M06 | Binding retirement and cancellation request do not manufacture native completion; an admitted read can complete and publish through its original retained operand. |
| NET-M07 | An operation is terminal, its result published, and its completion target live; process cutoff alone suppresses later notification delivery. |
| NET-M08 | Replacement allocation at the original address rejects publication into that replacement while preserving committed native read progress. |
| NET-M09 | The M07 completion conditions deliver successfully before cutoff; remaining cleanup follows without another notification. |
| NET-M10 | An already admitted write reports its selected progress after local write-side shutdown; cancellation, admission and completion remain separate. |
| NET-M11 | Retained resource storage after binding retirement cannot admit new work. |
| NET-M12 | A's admitted operation retains A while B publishes reused slot 17 with a distinct native owner. Completion and permitted publication affect A only; A and B settle their own native close exactly once. |
| NET-M13 | A valid readiness event is delivered through the current registration, followed by registration drain and cleanup. |
| NET-M14 | A's registration drains and descriptor 23 actually closes before B acquires descriptor number 23 with a new owner. The detached old event cannot use B; a current B event succeeds. Guest slots differ to isolate native-number reuse. |
| NET-M15 | A, its binding and native owner remain live while RA generation 1 drains and RA2 generation 2 becomes active. The old event is rejected; the new registration's event succeeds. |

M03 and M14 do not permit two live native owners to share a descriptor number.
Both original and replacement resources, owners, registrations and queued events
remain independently identifiable until their own obligations are settled.
Successful close removes the modeled local native capability; it does not
reverse an established external connection or claim that kernel TCP activity has
ceased everywhere.

## Independent validation and guard necessity

`produceModelV3` records the before-state, actual action, admission decision and
after-state immediately around each executed transition. `validateModelV3`
checks the exact typed schema, fifteen-schedule inventory and ordered actions,
then independently reconstructs each permitted transition. It checks every
record's identity and ownership relationships, compares the complete resulting
state, and requires every acquired native owner, resource, registration, event,
operation and notification to reach its own final settlement. Summary counters
are insufficient: transferring four units from A to B preserves the aggregate
and still fails the identity-specific delta check.

The producer's registration identity is decomposed into resource incarnation and
local registration generation. M03 deliberately gives RA and RB the same local
generation, 1, so only the socket-incarnation comparison distinguishes them.
M15 keeps the socket incarnation constant and changes generation 1 to 2. The
validator uses full retained registration identity and target ownership; it does
not reuse the producer's decomposed admission predicates.

The 24 model controls comprise **19 negative controls and five positive
controls**. NET-N01, NET-N02 and NET-N09 rerun the actual producer with exactly
one admission guard omitted. Each omission causes the relevant previously
rejected transition to execute, and independent replay rejects that admission
at M03, M15 or M07 respectively. These controls do not edit an arbitrary
finished trace and call that producer-guard coverage.

The other required classes exercise coordinated event reassociation, delivery
through a replacement registration, invalid suppression of a valid event,
premature descriptor reuse, retargeted original completion, replacement effects,
unjustified completion suppression, premature ownership destruction, duplicate
or omitted settlement, and exchange of otherwise valid traces with preserved
aggregate outcomes. Additional controls retain the original memory-publication,
committed-progress, cancellation and nonconsuming-close distinctions. Each
control checks its intended rejection layer. Positive controls cover live
replacement readiness, replacement registration, notification before cutoff,
original-result publication after guest-slot reuse and valid descriptor reuse
after close.

Run the focused causal and necessity checks with:

```sh
go -C docs/research/guest-networking-qualification/tool test \
  -run '^TestModelV3' -count=1 -v .
```

The new committed capture is subject to the strengthened producer/source and
execution-diagnostic contract, then the dedicated strengthened-model gate in
addition to the existing required native profiles. The independent sequential
model does not prove native API behavior, callback ordering, race freedom,
deadlock freedom, bounded native drain or production Forge correctness.
