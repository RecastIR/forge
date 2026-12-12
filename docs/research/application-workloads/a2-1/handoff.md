# Implementation handoff

**First corrective task — REC, bounded option-switch recovery in the two original
mains.** Keep the executable route as the progress test. The static ledger is
research evidence and must never become a target allowlist. No task below was
launched.

## Dependency order

The first rejection is observed. Downstream ordering follows the current recovery,
layout, handler, import, emission and publication gates. Within recovery, rerun
both PEs after each independently accepted slice and let the next actual blocker
select the next slice. Preserve every previous refusal outside the new proof.

| Owner and minimum slice | Invariant and evidence available | Missing proof and independent acceptance |
|---|---|---|
| 1a · REC, Debug switch | Existing signed relative-table reader, `3bc0–3beb`, base `1f278`. The compared 32-bit stack slot must equal the reloaded index. | Prove the same frame location and no intervening write, scale 4, identical base, CDQE sign and checked target range. Recover all 119 ordered entries and 20 destinations independently from PE bytes. Reject clobbered slot, changed scale, wrong second base, mid-instruction and outside targets. |
| 1b · REC, Release switch | `17424` defines RDI. `17458–17478` contains the call, -1 check, unsigned guard and indexed load. | Prove the same preserved base over every predecessor and loop iteration, EAX zero extension and signed displacement. Check all 119 entries against base `1ae80`. Reject alternate incoming base, unguarded reentry, changed register width or table write. |
| 2 · REC with MEM, remaining indirect sites | [Table evidence](tables.tsv), existing register-import and bounded initializer proofs. The eight normal mask functions and the stream accessor are demanded by success paths. | Reopen both partial reports. For each remaining rejection prove the exact transfer family. Start with the relevant switch or pointer site, including the writable Debug mask table, the Release saved `_stricmp` pointer or the local stream cell only where required. Compare initial and rebased slots, prove alias stability and ABI preservation. Reject alternate stores, changed IAT identity and unresolved callbacks. |
| 3 · ARCH/PE with RTP, static TLS | Both independent layout probes reject the directory. The template, index, callback vector and explicit CRT call are known. | For these templates, establish per-thread backing and index lifetime, loader notification order and separation from the CRT's explicit reason-2 call. Use an independent Windows marker fixture covering init, normal exit and failed initialization, with duplicate, missing and reordered callback controls. |
| 4 · ARCH/PE with EXEC, entry handler | Entry is necessarily reachable. The decoded one-scope C handler currently fails reachable-handler policy. | Establish an owner-reviewed contract for this exact filter, continuation and fault/unwind boundary. Compare normal and exercised exceptional paths on Windows, reject malformed scopes and unproved handlers. Never silently strip the handler on success-only evidence. |
| 5 · RTP/CRT, eager bindings | [Readiness](readiness.md) lists the exact 40 absent bindings. Current startup fixtures already exercise adjacent services. | Split by the listed semantic groups. Start with `GetEnvironmentVariableW` for getopt and `__argv` data coherence. Then qualify the exact string, allocation and stream functions used by the corpus. Resolve every other required eager slot under the existing catalogue rules before admission. Reconcile all 74 identities and stability checks, reject a missing, aliased or wrongly typed slot and test each new service against Windows. |
| 6 · CPU, exact demanded forms | The site ledgers locate unmatched forms in mask processing and output. A1 establishes narrower IMUL and memory cases. | Recheck the recovered group before selecting each change. For the ASCII row loop isolate Debug `IMUL32rm` at `3038` and Release `TEST8mi` at `2757`. The former reads a dword, zero-extends the low product in EAX and sets CF/OF for signed overflow. The latter reads one byte, changes flags and must leave memory intact. Split remaining mask operations, signed division and required XMM forms by actual demand. For each form apply CPU-D9 with independent reference, both builds, relevant flags, partial register effects and guarded access faults. Check quotient/remainder and divide faults, and XMM lane preservation and faulting stores where applicable. Do not infer SIMD support from integer coverage. |
| 7 · MEM with RTP/CRT, backing and state | The [stack, heap and stream census](inventory.md) supplies frame sizes, probes, allocation sites and resource owners. | Establish actual maximum live stack and heap for the fixed inputs. Reuse existing checked storage. Exercise page crossings, partial allocation failure, realloc preservation, final free, argv/env lifetime, explicit stdout close, pending stderr and process cleanup. Require no stale mappings or cross-run state. Add backing work only if this evidence shows a deficiency. |
| 8 · EXEC with HOST/BUILD, normal entry and retirement | CI.6 and A1 provide existing observer and retirement contracts. These PEs use ordinary startup and both main return and explicit exit. | Bind the input, guest name, target, archives and native product. Verify both termination paths, distinguish full guest result from host projection, require EOF, settled work, cleanup and no guest reentry. Inject observer and cleanup failures independently. Block uncertain reuse and reject stale or wrong-product receipts. |

Rows 7 and 8 are evidence obligations. Linux cannot establish a product defect
in the Darwin host. Move an obligation earlier if a concrete rejected operation
depends on it. In particular, checked memory precedes dependent CPU proofs.
Absence of file operands does not authorize dropping import slots. A broader
loader, filesystem or CRT implementation needs its own demonstrated consumer.

## Proposed A2.2 qualification boundary

Only after the owner gates close and a separate allocation is authorized, compare
the two [exact PEs](../../../../tests/differential/workloads/qrencode/images.json)
across [nine scenarios](../../../../tests/differential/workloads/qrencode/scenarios.json).
Require 18 fresh Windows x64 observations and 18 corresponding normal-entry
Apple Silicon standalone comparisons under the production optimization policy.
Bind PE, corpus, toolchain, target and product identities before running. Any
additional product variant needs its own complete matrix.

Use the same guest executable identity and deterministic command lines. Capture
the Windows environment and CRT versions, separate unmodified streams through
EOF and unsigned exit codes. Verify the full guest outcome independently of
the standalone low-byte projection. Include initializer, stream flush/close,
termination-handler and retirement evidence with independent controls. A path
that cannot expose these facts remains unqualified. Keep timeout, observer
failure, refusal, native build failure, guest fault, cleanup failure and mismatch
distinct. Never fill missing Windows cells with Wine.

Follow [INT.3](../../architecture-integration/int3/README.md) and the
[accepted decisions](../../architecture-integration/int2/decision-register.md).
D01–D04 bind the source snapshot, name, image interpretation and single chain.
D05–D06 govern settlement and process outcomes. D07–D08 leave provider and file
profiles bounded. D09–D12 preserve evidence ownership, dependency precision and
application-led sequencing. Keep publication subject to the separate
[redistribution hold](../../../../tests/differential/workloads/qrencode/README.md#distribution-hold).
