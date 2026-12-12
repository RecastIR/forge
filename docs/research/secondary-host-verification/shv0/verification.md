# What counts as evidence

Keep the [CPU-D9 owners](../../../instruction-qualification.md), [differential procedures](../../../../tests/differential/README.md), [managed recorder](../../../../tests/integration/memory_events.py) and [evidence validator](../../../../tests/differential/qualification_evidence.py) authoritative. The SHV inventory is a dated analysis. No schema, workflow job, success state or required configuration is added.

## Compare each result to its own authority

| Source | What it can answer | What remains outside |
|---|---|---|
| Original guest on Windows | Actual result for this PE, inputs, services and environment | All legal outcomes on other versions, undocumented general behavior |
| Documented instruction, ABI and service contracts | Defined bits, permitted outcomes and restrictions | Execution evidence |
| Independent formulas and state models | Bounded expected computation, access and state transitions | Unmodeled behavior, service fidelity |
| Original-code mechanisms, including existing Unicorn and Wine reference routes | Their selected observations and disagreements with other references | Native Windows authority outside approved applicability. Never enter the translated execution path. |
| Native Darwin translated execution | Required configuration-specific comparison, native integration and lifecycle | An independent guest oracle |
| Supplemental Linux translated execution | Additional lowering, runtime mechanism and compiler sensitivity | Windows reference, Darwin admission, support or a vote on expected values |

Treat a GNU x64 original-instruction reference separately from an x64 translated result. Source-level independence is about how the answer is produced. Two compilers can share an incorrect expectation, two translated targets can share the same bad lift, and two ARM64 products can share the same LLVM decision. [E5c](evidence/E5c.txt) illustrates the last risk.

## Application to an observation

1. Locate the existing case, form obligation and configuration. Bind the exact image, selected RVA, guest base, bytes, input order, initial register/flag masks, memory, services and observation point. Distinguish ordinary, private edge, retired and public-control paths. A change to any of these can change the question.
2. Derive expected values independently of the translated hosts using the applicable owner. Compare defined bits, untouched bytes, allowed writes, fault class/address/access, status and retirement at the owner's phase. Use only existing equivalences, such as explicit address-relative representations or the ordinary process import multiset. No fresh tolerance, line trimming, pointer masking, stdout rewriting or reclassification after a failure. A raw address with no defined correspondence is host-local.
3. Retain undefined output bits as unasserted where the contract permits. Undefined **input** cannot justify a newly observed guest effect. Preserve origins, nonvolatile and stable-choice constraints. Unspecified outcomes require the owner's allowed set. A missing required observation stays missing. Treat native signals, diagnostics, queue delay and resource exhaustion separately unless the guest contract maps them.
4. Bind producer source and source closure, build and attempt, tool hashes, IR before and after observation and optimization, triple, layout, profile or override, ISA features, archive identities, harness, reference, environment and raw result hashes. Keep machine-optimization level distinct from the IR pipeline. A Linux diagnostic derived by overriding a Darwin module must retain both identities. It cannot claim a resolved profile.
5. Require complete ordered inputs, per-case and per-variant outcomes, deadlines, clean output capture and settled resources. Preserve original failures, timeouts, partial batches, unavailable tools, failed references and inconclusive attribution independently. A completed collector or a process exit of zero is insufficient. [E4](evidence/E4.txt) succeeded at reproducing failed rows.
6. Replay only through the original validator under the applicable source bindings. Changing fixtures, contracts, observers, normalization, toolchain, target, inputs or implementation invalidates the affected comparisons pending owner review. Preserve historical records. Reuse successful sibling evidence only under existing same-run rules, including original producer and attempt, expected artifacts, matching digests and retained outputs. [CI.6c.3](../../compilation-validation/ci6c3/attempt-2/README.md) illustrates this. No cross-commit cache success is inferred.

## Discrepancy handling

| Pattern on comparable inputs | Investigation |
|---|---|
| Independent authorities disagree | Resolve scope, definedness, environment and reference mechanism first. Leave the comparison inconclusive. |
| Both translations disagree with an independent authority | Inspect shared recovery, semantics, IR assumptions, service model, oracle and common LLVM passes. Agreement between hosts gives no waiver. |
| Linux alone differs | Check retargeting, IR and object identity, optimization flags, ABI and local mechanisms. Report to the owning compiler/runtime or observer team. |
| Darwin fails, Linux matches | Preserve the native failure and investigate Darwin. Linux cannot supply the missing configuration. |
| Same target differs by variant | Compare the first divergent state and instruction, then optimizer input, codegen flags and undefined-value handling. |
| Host mechanism or capture fails | Record the failure phase and partial results, distinguish it from a semantic mismatch. No silent rerun. |

Record raw disagreement before attribution. A diagnostic transformation belongs in a distinct record alongside the untouched result.

## Negative controls for any future proposal

- A fixture with broken expected semantics must fail against an independent authority even if both hosts agree. Keep the existing prior-write mutation and REP count-one undefined-input guard.
- A changed opaque cell must disagree with its captured value. Exercise unchanged and deliberately incremented cells on both optimization axes. Keep origin corruption separate from backing-bit corruption.
- Reject stale observer digests, substituted PE bytes, changed command flags, forged host labels, mismatched ABI or archive role and unexpected ISA requirements. Verify wrong-target rejection before execution.
- Drop an input, duplicate a row, truncate output, fail the second reference, interrupt retirement and omit a native receipt. Each must leave explicit debt or failure. [E1](evidence/E1.txt) exercised the historical and supplemental label barriers. The others are review requirements unless already established by their owners.
- Leave every Linux comparison green while removing one mandatory Darwin result. Acceptance must still fail through the existing gate. No SHV reader may issue a qualification decision.
