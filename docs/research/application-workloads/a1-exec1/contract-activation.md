# A1.EXEC.1 — authorized integration contract activation

The maintainer authorized activation of the exact 29 successors proposed after
the CPU2 merge, together with repeat validation and publication to PR #106.
Activation commit **`8d038db5bdd504132e47ae6a51f88024e6efe111`** changes only the
two qualification registries. Production code, reference/observer implementation,
validators, CI gates, fixtures and the frozen zlib corpus remain unchanged.

## Exact approved identities

- Previous publication: `9ee771de0640b9dd724f6fb038a2445dba63c8f0`.
- Rechecked main: `4f6690db7b742966c0aa8b4ab2b79e0f8349161c`.
- [Approved proposal](main-reconciliation-proposal.json), SHA-256
  `335238d3efaf46bde5b617e2acc963ac8f077074a078c1faa2c59f3e97507ca7`.
- **29** appended `.a1exec1.v2` observation contracts and **29** dependent form
  transitions match every proposed old/new digest exactly.
- All **372** predecessor objects and historical transitions remain unchanged;
  the registry now contains **401** objects, with **29** active successors.

Only the approved source hashes/scope additions and selected contract identities
change. Manifests, input and case definitions, observations, form semantics,
obligations, reference requirements and comparison policies remain identical.
Both original task inventories and all prior hosted/local evidence remain intact.
The proposal and [pre-activation reconciliation](main-reconciliation.md) retain
their original pending-review wording as historical records; this document records
the subsequent authorization and activation.

## Repeat validation

All **17 existing Python regression groups passed**: **596 tests passed and eight
optional capture-replay tests skipped**, 604 tests reported in total. This includes
all 58 coverage tests and 66 qualification-evidence tests; the prior **13 stale-binding
failures are resolved**. No test or validator assertion was changed.

Structural validation passed against both exact main and the previous publication,
checking 58 explicit review transitions (29 observation and 29 form transitions).
Historical evidence replay and formatting passed. The regression checks ran on the
exact registry bytes subsequently committed as the activation commit; committed
structural and historical reports also retain that revision.

The [activation record](evidence/contract-activation.json),
[validation archive](evidence/contract-activation-receipts.tar.xz) and
[per-file inventory](evidence/contract-activation-archive.json) retain exact commands,
outputs, proposal/registry hashes, scope checks and resource accounting.
All 96 distinct active source bindings match. Seventy-five historical files across
both task records remain byte-identical. The 17 sequential regression groups took
50.558 seconds elapsed in total; total CPU, peak RSS and monetary cost were not
measured.

The previous **16/16 focused CTests** and eight successful Linux workspace products
remain observations of integration implementation
`978695b8a2eb50f0e1d2e79f16d8a76666d33ed4`. They were not rerun for this metadata-only
activation and are not relabeled as new native observations. Full lint remains
unavailable with the previously documented reduced CLI-disabled compile database;
the formatting pass does not replace that gate.

## Remaining qualification and Memory and Resource Safety

This approval resolves source-contract review, not native execution qualification.
The integrated revision still requires a **separately authorized ordinary hosted
run** with all existing native/reference, negative, watchdog and retirement gates.
No hosted allocation or rerun was triggered. Workflow `48826002312` remains an
old-producer failure and cannot qualify this integrated revision. Its conditional
failed-job authorization was not consumed or expanded.

No runtime resource owner, guest backing, activation, process lifecycle or memory
operation changes. The existing synthetic/reference tests retain their own bounded
temporary resources. No new sanitizer or native workspace execution is claimed;
prebuilt LLVM and generated guest objects are not claimed as instrumented.
Hosted resource consumption is zero. PR #106 remains draft and unmerged; A1.2
has not begun.
