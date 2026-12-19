# Checked AOT selection at a memory CALL · A2.REC.7

**Decision pending.** The emitted IR covers both synthetic choices, keeps the
aliasing write and stops on an uncovered value. Ordinary recovery still refuses
that synthetic site. Release was left pending without reading the application.
There is no new measurement of how far it gets or of the next independent
refusal. Keep this as an experiment and defer indexed tables.

[Replay](replay.md) · [Costs](costs.tsv) ·
[Design boundary](../../../program-architecture.md#observer-only-memory-call-experiment) ·
[Tests](../../../../tests/integration/checked_call.py) ·
[IR checks](../../../../tests/unit/local_call.cpp)

## Release checkpoint

The last documented stop is `LIFT_UNSUPPORTED_CONTROL_FLOW` in caller
`0x17400` at `0x1749c`, with `no complete validated IAT slot at 0x18170`.
[The earlier study][study] used `2884f0da`, before the review fixes on
[#157][base]. It identifies a writable, relocated pointer outside the IAT and
an indexed guest wrapper. Replacing the wrapper with an import would lose the
nested frame and the offset added to the import result. Its original initializer
gives one candidate. There is no proof of its live value at the CALL.

| Expected from that study | Preferred | Relocated |
| --- | --- | --- |
| Guest base | `0x140000000` | `0x143210000` |
| Cell VA from `0x174a2 + 0xcce` | `0x140018170` | `0x143228170` |
| Initial VA at RVA `0x16cc0` | `0x140016cc0` | `0x143226cc0` |

[The historical checkpoint](../a2-rec5-release/README.md) recorded all three
switches and 13 bound, 13 revalidated and 0 published saved calls. **Every
current application count is unknown**, including the three guards at
`0x17478`, `0x175d2` and `0x178e9`. No real candidate revalidation, call
publication, nonempty body, normal continuation at `0x174a2` or later
blocker is claimed.

After separate clearance, [the static observer](release.py) compares fresh
#157, off and initializer-only recovery. It checks the opcode, signed field,
relocation and expected targets from the pinned image. It checks each
staged switch vector, records guard validation and partition status, and
counts distinct saved sites with the expected slot, service, effects and
return point. A [single settled attempt](evidence.py) supplies the measurements.
A partition with a pending nested error can expose a decoded successor for
diagnostics. The observer leaves normal return unknown until the dependency
scans complete. A terminal body has no returning continuation.

Continue only if the cleared comparison passes the site at both bases with
consistent guards and fresh proofs. Stop at the first independent refusal.
Pivot if a covered legal choice is lost, the method needs unbounded analysis,
the outcomes become ambiguous or the site cannot progress within these limits.

## What the compiler does

1. The [recovery path](../../../../compiler/src/lift/recovery.cpp) accepts an
   internal opt-in only at the original managed PE entry. For a decoded
   RIP-relative `CALL64m` it asks the validated import index first. Whole or
   partial IAT ownership keeps the ordinary binding path. Import errors cannot
   become local calls. Both adjacent register loads and the memory CALL pass
   an explicit field to the [same validator](../../../../compiler/src/lift/local_call.cpp).
   Private writable storage, eight-byte alignment, exact DIR64, loader
   exclusions, stable code and unwind-backed entry identity remain mandatory.
2. The application observer supplies no alternative. A separate synthetic
   probe can name another initializer field at one instruction. Both fields
   pass the same target checks before scheduling, with duplicate entries
   coalesced. Neither field adds a preservation fact. Each distinct target
   enters the existing input and return worklists. Revalidation checks the
   partitioned site and targets before publication. Completed recovery requires
   every body and the exact next instruction for any normal return.
3. [Group analysis](../../../../compiler/src/lift/group_analysis.cpp) selects
   the live qword for checked memory, admits each caller state, meets effects
   over returning choices and restarts a suspended caller if a late return
   widens its addresses. Conflicting inputs discard the attempt. No search
   limit changed.
4. [Lowering](../../../../compiler/src/lift/lift.cpp) computes the signed
   RIP-relative guest address and performs one checked eight-byte read.
   The same `i64` drives a membership switch before the push and a local
   switch to compiled bodies after it. A hit pushes one protected return and
   saves the union of nonvolatile state modified on returning paths. A fault
   or exit propagates immediately. A normal return checks RSP, expected guest
   VA and marks, pops once, and checks nonvolatile bits and origins before
   executing the continuation. Existing bounded tables keep their own range
   checks and control-fault default.

A successful sample outside the partial set stops with
`FORGE_RT_UNSUPPORTED` and status `FORGE_RT_OK`. Only that branch emits the
observer event `forge_observe_uncovered_call(i32 callRva, i32 cellRva, i64 sampleVA)`.
This external declaration in the inspected IR gives the reason and provenance.
It has no production implementation. No public field is repurposed. A coverage
miss says nothing about whether the address is valid. An experimental group
cannot populate executable readiness. The synchronous observer verifies the
usual ABI and IR, internalizes and renames the artifact accessor, and verifies
the IR again. The packaging validator rejects the observation.

## Evidence

The reference is [`554f38bb`][base], tree `5670efde67b480ff09dfd3601c94e8ab21b1bf91`.
The [implementation][implementation] has compiler tree
`2ef08f46ba810af9ce602b6961aa9218ea82519d`. The [additional assertions][assertions]
change only tests. The complete public [replay](replay.md) used
[`b61a1dd6`][verified], tree `911ef06598e16911e9d82ac37beb3c1b46592c3e`.
The follow-up corrects the byte deltas in this report only. All compiler
observations use the existing Windows x64 guest and macOS ARM64 LLVM AOT
profile. Generated guest execution is **untested**.

| Check | Observed result |
| --- | --- |
| Corrected #157 focused suite | 43/43 ordinary and 43/43 ASan/UBSan |
| Candidate focused suite | 56/56 ordinary and 56/56 ASan/UBSan, including the original 43 |
| Stock recovery and lift contracts | Both passed in both profiles on both compilers |
| Independent IR verification | Native ABI probes and each successful comparison configuration passed LLVM verification |
| Admission controls | Direct and bounded modules were byte-identical on #157 and off. With the observer on, only the artifact accessor differed for those controls |
| Import ownership | Nine failures matched across #157, off and on, including partial and terminator overlaps, aggregate directory, malformed index, bound, unsupported and overlapping imports. Valid `atoi` stayed a service |
| Existing saved-call controls | Both discovery orders and both final query orders agreed. State and predecessor limits still refused at 256/256 and 134/256 states/edges |

At both bases the synthetic linker swaps A and B in RVA order to reverse
the ready worklist. The independent oracle decodes the linked instruction
bytes, exports, relocations, immediate results and alias operands, then checks
actual LLVM values, dominance, cases, calls, failure branches, frame writes
and return checks. These are predicted guest effects from verified IR.

| Live guest value | Compiled set | Expected edge and result |
| --- | --- | --- |
| Initial A | A or A, B | A writes 101, protected return reaches ADD 7, giving 108 |
| Write B via `[RDX+8]` with RDX equal to cell minus eight | A, B | Store dominates read, B writes 202, same continuation gives 209 |
| Same write | A | Unsupported event with B's full VA, no push or transfer |
| Zero, A+1, wrong high bits or truncated B | A, B | Same miss path, no guessed target |

Five modified IR copies each failed the oracle when it lost the alias store,
lost B's body, changed RSP early, changed an upper address bit or pushed the
wrong continuation. Invalid initializers, loader overlap, unstable metadata,
undefined incoming RCX or undefined returning RAX and an absent continuation
also failed. A negative disp32 works after relocation. A later register call
still fails without its own preservation proof.

A delayed RET in B exposes the next instruction even when A terminates.
A poison HLT there fails only when reachable. The terminal IR arms propagate
without a pop. Both normal arms share the RBX checks when only B modifies RBX.
A conflicting later EDX edge caused one discard and restored the previously
pruned result 111. An HLT on that path was rejected. A second returning
address reached a helper after the caller had suspended again. Both memory
rows were selected. **Zero stale uses were observed** in these controls.

The [combined synthetic caller](synthetic.py) exercises the three switches
(119/20, 42/5 and 14/12 slots/distinct destinations) and all 13 saved
`_stricmp` calls, excluding the seed. Both orders, both profiles and both
bases gave three validated guards, **13/13/13** bound/revalidated/published
and a nonempty returning target with a normal continuation. The #157 and off
reports, traces and refusals agreed. Corruptions to the settled trace were
rejected or left the missing fact unknown. A nested unresolved import with a
decoded fallthrough stayed unknown. A terminating target reported false.

### Read outcomes

The [native callback](scalar.cpp) tested the process scalar resolver directly.
The LLVM checks separately inspect propagation and the uncovered path.
There was no dynamic observation of an emitted guest branch.

| Input | Native resolver result | Corresponding IR behavior |
| --- | --- | --- |
| Seventh byte missing, eighth present | Memory fault, read, unmapped at `cell+6` | Propagate unchanged |
| Two readable four-byte rows | Unsupported, status OK, empty fault detail | Propagate unchanged, no event |
| One readable row | `0x12345678fedcba98` | Successful load outside coverage, event then unsupported |

The latter two can have identical public failure fields. Only a completed
load followed by a mismatch produces the event. Neither failure touches the
CALL frame or enters a body.

## Cost

[Full measurements](costs.tsv) use the compiler at [`073e1a4f`][implementation]
and include ASan/UBSan. [The driver](costs.py)
rotates launch order for three fresh processes per base and discovery order,
12 observations per profile and row. [The probe](measure.cpp) times input
opening through verified in-memory module handoff, before printing. Peak RSS
is the largest Darwin `RUSAGE_SELF` value at that point, in bytes. Size counts
all module instructions and serialized LLVM text, including data. Relocated
bytes change escaping. Repeated output for each fixed input had to match.

| Ordinary fixture | Body calls | Target loads | IR instructions | IR bytes | Median µs | Peak RSS bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Direct, #157 | 1 | 0 | 354 | 24,634 | 2,279.5 | 13,860,864 |
| Direct, off | 1 | 0 | 354 | 24,634 | 2,249 | 13,877,248 |
| Bounded loop, #157 | 2 | 1 | 1,613 | 99,712–99,716 | 4,803 | 14,483,456 |
| Bounded loop, off | 2 | 1 | 1,613 | 99,712–99,716 | 4,790 | 14,516,224 |
| Cell, A | 1 | 1 | 409 | 29,923–29,927 | 2,320.5 | 13,697,024 |
| Cell, A and B | 2 | 1 | 461 | 33,043–33,047 | 2,430.5 | 13,762,560 |
| Alias, A | 1 | 1 | 472 | 33,851–33,855 | 2,515.5 | 13,811,712 |
| Alias, A and B | 2 | 1 | 524 | 36,973–36,977 | 2,592.5 | 13,828,096 |

Adding B to the same input costs 52 instructions in each fixture. LLVM
text grows by 3,120 bytes for the plain cell and 3,122 bytes with aliasing.
One qword load feeds both switches. The alias fixture adds a separate
checked store. Direct and bounded inputs differ in guest code and loop
structure. Timings are descriptive. No native code size, runtime speed,
dynamic access frequency or Release cost was measured.

[Separate traces](instrument.py) count work at the measured CALL in the final
notifying attempt. The first pass is silent to the binding observer. The
conflict fixture adds a discarded pass. Cell counts below are per destination.

| Fixture | Attempts | Admitted entries | Input refreshes | Loop checks | Cell revalidations |
| --- | ---: | ---: | ---: | ---: | ---: |
| Direct | 2 | 1 | 1 | 0 | 0 |
| Bounded | 2 | 2 | 1 | 3 | 0 |
| Cell or alias, A | 2 | 1 | 1 | 0 | 1 |
| Cell or alias, A and B | 2 | 2 | 1 | 0 | 2 |
| Conflicting input, A and B | 3 | 2 | 1 | 0 | 2 |

## CPU-D9 and limits

Under [CPU-D9](../../../instruction-qualification.md#cpu-d9-instruction-support-pr-acceptance-gate)
this is explicitly isolated experimental handling of near `FF /2`, decoded
`CALL64m` with 64-bit RIP addressing, signed disp32 and a 64-bit memory
operand. Existing prefix checks apply. No new register, segment override,
indexed, far, tail, unrecorded leaf or standalone form is admitted. CALL itself
preserves flags. Only defined effects of returning arms are available at the
join. Input validity, original address and width, prior stores, full-width
selection, faults, protected return and ABI effects remain obligations.

No production instruction claim expands. **Zero new `--require-qualified`
selections.** The [24 existing selections](../../../../.github/workflows/ci.yml),
ordinary observation contracts, associations, fixtures and qualification
baseline are unchanged. An expansion would require reviewed case associations,
independent reference observations, baseline and optimized translated runs
and comparisons of defined register and flag state, ordered memory effects,
frame state, faults and termination. None of Windows, Unicorn, guest execution,
optimized differential testing or qualification was run.

Formatting, the seven-unit two-phase lint driver, ownership inventory (161/161)
and eight process inventory admission tests passed. Repository-wide `make lint`
stopped before analysis because the lint preset was unavailable. The existing
signedness warning in `operands.cpp` remains. Size and complexity advisories
remain in the ordered call scan, worklist, effect and lowering functions.
Keeping insertion, error order and protected-frame sequencing together makes
those dependencies visible. The new return checks and fixture-specific LLVM
walks keep related witness comparisons together. No diagnostic was suppressed.

## Memory and Resource Safety

- The parsed image outlives recovery. Each call owns its candidate RVAs.
  The worklist stores values and indexes group-owned records after settlement.
  Spans borrow stable records during analysis and lowering. Conflict replay
  and the delayed-return tests exercise invalidation and resumed callers.
- The process owns guest mappings. The IR consumes the checked pointer in
  the scalar access. Only the guest integer crosses selection and calls.
  The native probe copies the qword during the borrow and retires its
  `ProcessImage` on normal completion and preparation failure. The gap,
  split and whole cases exercise normal retirement. Forced allocation
  failures and generated-code lifetimes were not executed.
- The observer owns its LLVM context and module, lends them synchronously
  and destroys the module first. Negative controls mutate separate clones.
  ASan/UBSan instrumented and exercised the focused compiler, contracts,
  recovery observers and measurement harness, plus the native probe and
  linked runtime core and host-memory subset. Prebuilt LLVM was uninstrumented.

All checks used one coordinated slot, serial jobs and disposable private
scratch. No full build, provisioning, hosted validation or qualification.
#156 remains separate. #129 and #133 stay frozen outside the build, #132
failed, incomplete and unconfirmed, #112 suspended, TOOL and Darwin postponed.
All quarantines remain in place.

[base]: https://github.com/RecastIR/forge/commit/554f38bb9b7cf0e53107b781e3d4ddbbb1dfb761
[study]: https://github.com/RecastIR/forge/blob/65b2edda5abfeded3a5740a3edbf8ebd5064d439/docs/research/application-workloads/release-call-1749c/README.md
[implementation]: https://github.com/RecastIR/forge/commit/073e1a4f32699d5d34b424c3a3402d6bc1a4a2fa
[assertions]: https://github.com/RecastIR/forge/commit/44755c5dd398b0f9f916d59c10498cde2a244df8
[verified]: https://github.com/RecastIR/forge/commit/b61a1dd672c573ef947501412e20031506ec7441
