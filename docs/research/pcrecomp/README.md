# COMP.2 experiment and evidence guide

The [comparative report](../pcrecomp-comparative-investigation.md) owns the
architectural conclusions. This directory retains original probes, their
experiment contract, historical source identities and bounded observations.
COMP.2a corrects the SSE observer and completes the retained-evidence checks;
it does not expand the comparative investigation or change production Forge
behavior, instruction admission, memory authority or host support.

## Capture identity and reassessment

The retained v2 capture began **2026-12-08 16:49:56 UTC / 11:49:56 EST**. It uses Forge
`20b0d8d984ec8a35e253c034d59194d252bf93bb` as the architectural baseline and
pcrecomp `a23ba8b9f765946714590b475222050608df9bfa` as the primary experimental
subject. The game repositories and bounded SystemES3 inspection retain their
original pins in [contract.json](contract.json). No game executable, asset, save,
generated game source or released game binary was an experiment input.

The environment was Linux x86_64 with glibc 2.41, CPython 3.12.16, GCC 14.2.0 and
GNU Make 4.4.1. It exposed nine logical CPUs and 10,451,402,752 bytes of physical
memory; builds used one job. The recorded platform query returned no CPU model.
Python dependencies were Capstone 5.0.6, pefile 2024.8.26 and Unicorn 2.1.3.
Versions, selected executable hashes/sizes and distribution metadata hashes are
in [environment.log](evidence/environment.log). These identities do not cover
all package bytes, compiler subprograms, the linker, libc or transitive native
dependencies.

[capture.json](evidence/capture.json) binds [probe.py](probe.py), the contract,
the four supporting validation modules and [corpus_inventory.json](corpus_inventory.json).
Capture invokes unchanged upstream APIs/scripts in separate source checkouts.
Python is needed for those APIs and follows Forge's existing research-evidence
tooling. Capture installs no dependencies and changes no upstream tracked files.

The reviewed v1 record at
[`492f04d37dbafc9198975ed21210ca3a801472be`](https://github.com/RecastIR/forge/tree/492f04d37dbafc9198975ed21210ca3a801472be/docs/research/pcrecomp)
remains in Git history. Its SSE sequence stored XMM3 instead of the computed
XMM0, and both observers reported an empty memory delta. Its eight-case
agreement therefore did **not** establish the advertised SSE arithmetic result.
The v2 contract records the previous producer/contract digests and the reason
for reassessment. The new coherent capture supersedes that experimental claim;
historical v1 verification still uses the original rules and does not acquire
the corrected observer guarantees retroactively.

## Experiment outcomes

The v2 contract requests **27 stages**. The retained result contains **22
successful subprocess executions, two observed nonzero exits and three
explicitly excluded execution profiles**. There are no timeouts, launch failures
or prerequisite-blocked executions in this capture. These are execution counts,
not a percentage of qualified instructions or supported applications. Both
original failures remain visible alongside the explicitly adapted attempts.
[Recorded stage inventory](evidence/capture.json)

### E1 — minimal PE32 translation and invocation

An independently authored **1,536-byte PE32 i386** contains two functions, one
direct call, ordinary prologue/epilogue, and a leaf loading 41. The caller adds
one. The fixture has no CRT, imports, relocations or commercial input. The
shared `python -m tools` path discovers two functions and emits two C body
units, a dispatch unit and declarations. Generated C totals **2,270 bytes**,
excluding the header and the independent native observer.

The original generated bodies omit the cross-function declaration include.
Compilation with this probe's C11 GCC command consequently fails with an
implicit-declaration error: [E1.build-original.log](evidence/E1.build-original.log),
exit 2. The adapted command **force-includes the generator's own
`gen/recomp_funcs.h`**. It edits no generated C and suppresses no diagnostic.
The retained original and adapted commands remain distinct.

The resulting 18,136-byte artifact is inspected as an **ELF64 x86_64 executable**
and actually executed on Linux x86_64. Direct invocation of its translated
entry produces EAX=42, ESP=`0x00420004`, EBP=`0x00421000`. Independent execution
of the original fixture bytes in Unicorn produces the same three observations
and reaches return sentinel EIP=`0x00430000`. Native EIP and flags are not
observed. This is direct function invocation, **not Windows process startup,
a PE loader test or a complete Win32 host**.

The verifier reconstructs the fixture's bytes/digest, exact recovered function
catalogue, generated inventory, native artifact identity and expected register
values. The reference must retain all five declared uint32 fields, including
EIP/EFLAGS; native execution must retain its three declared uint32 fields. Its
prelaunch input/executable identities must match the appropriate snapshot.

Evidence: [translation](evidence/E1.translate.log),
[reference](evidence/E1.reference.log), [adapted build](evidence/E1.build.log),
[execution](evidence/E1.execute.log), [artifact header](evidence/E3.artifact.log).

### E2 — upstream corpus, bounded state and failure policy

The unchanged upstream `difftest.py -v` fails to link on this GNU host because
its command omits libm. This remains
[E2.original-differential.log](evidence/E2.original-differential.log), exit 1.
An explicit `RECOMP_CC` adapter then runs `/usr/bin/gcc` with the original
arguments followed by `-lm`. The adapted run reports **419 distinct cases,
419 matches, zero known divergences and zero failures**.
[Per-case verdicts](evidence/E2.libm-differential.log)

Completeness is established independently of that stdout inventory.
[E2.corpus-inventory.log](evidence/E2.corpus-inventory.log) reproduces the pinned
upstream `CASES` inputs and configuration before differential execution: names,
instruction bytes, initial registers/memory, undefined-flag exclusions,
known-divergence annotations, carry mode, join points and decoded assembly.
The verifier matches this against the separately retained, producer-bound
[corpus inventory](corpus_inventory.json), whose source digest is bound to the
unchanged pcrecomp revision. It then reconstructs distinct ordered verdicts and
summary totals, rejecting missing/duplicate cases, malformed verdicts,
unexpected assembly and unsupported totals.

The upstream log calls its reference “hardware”; this run actually uses
**Unicorn 2.1.3**. It applies to the global-register x86-32 lifter, the upstream
comparison rules, GCC O0 and the harness's configured state. The observer
covers eight GPRs, selected flags including DF, changed memory and x87 depth.
It does not independently read every XMM/MMX/x87 value. The x87 control word
selects 53-bit precision. This is reproduction of upstream verdicts, **not
complete instruction certification**, evidence for the CPU-object emitters,
optimized game configurations or ARM64 execution.

#### Eight independently authored cases

[E2.raw-observations.log](evidence/E2.raw-observations.log) separately retains
raw architectural state for eight bounded cases. Their common initial GPRs are
EAX=`0x10`, ECX=3, EDX=0, EBX=`0x80`, ESP=`0x420000`, EBP=0, ESI=`0x410000`,
EDI=`0x410100`; overrides and seed memory appear below. The mapped guest window
is `[0x400000,0x440000)`, initially zero except explicit seeds and the reference
instruction bytes. The translated observer does not place guest code in that
window. Both are checked on their complete changed-byte projection.

EFLAGS begins at `0x202`, the x87 control word at `0x027f`, and MXCSR at `0x1f80`.
Initial XMM registers are zero. The selected flag mask is `0x0cd5`
(CF/PF/AF/ZF/SF/DF/OF). None of these exact sequences leaves a selected flag
architecturally undefined. [observer.py](observer.py) declares the complete
inputs, preserved registers, expected memory regions, flags and comparison mask.

| Case | Intended property and input override | Required independent observation |
| --- | --- | --- |
| `add-carry` | `ADD EAX,ECX`; EAX=`ffffffff`, ECX=1 | EAX=0; CF/PF/AF/ZF set, SF/OF clear; other GPRs/DF preserved. |
| `add-overflow` | `ADD EAX,ECX`; EAX=`7fffffff`, ECX=1 | EAX=`80000000`; OF/SF/AF/PF set, CF/ZF clear; preserved GPRs/DF. |
| `partial-al` | `ADD AL,BL`; EAX=`89abcdff`, EBX=1 | EAX=`89abcd00`; upper 24 bits preserved; 8-bit carry/zero flags; EBX unchanged. |
| `inc-carry` | `STC; INC EAX`; EAX=`ffffffff` | EAX=0; CF remains set; PF/AF/ZF set and SF/OF clear. |
| `zero-shift` | `STC; SHL EAX,0` | EAX remains `10`; modeled flags remain those after STC, including CF=1. |
| `backward-copy` | `STD; REP MOVSB`; ECX=3, ESI=`410002`, EDI=`410102`; source `ABC`, destination `xyz` | Destination `ABC`; ECX=0, ESI=`40ffff`, EDI=`4100ff`, DF=1. |
| `x87-store` | `FLD dword [ESI]; FSTP qword [EDI]`; binary32 input 3.25 | Binary64 destination `0000000000000a40`; final depth proxy zero; preserved GPRs/flags. |
| `sse-store` | Load 1.5 and 2.25, `ADDSS XMM0,XMM1`, store XMM0 | Binary32 destination `00007040` (3.75); preserved GPRs/flags and zero depth. |

The other seven cases already connected their semantic objectives to retained
values; only the SSE instruction bytes required correction. Every case now
requires the exact eight uint32 GPRs, uint32 flags, canonical in-range memory
addresses with uint8 values, mandatory depth and stack-list fields, and the
independently expected result. Two empty register dictionaries cannot establish
agreement. The verifier reconstructs `semantic_failures` and `differences`
rather than trusting either field. References are flushed **before target
translation/compilation/execution**, preserving them if target work fails.

The pinned upstream x87 reference reports a TOP-derived depth proxy and returns
no live-register `st` values. Fresh Unicorn has FPSW=0 and FPTAG=`0x5555`, which
the capture checks; zero depth is not proof of empty architectural tags. All
eight cases finish at the expected depth zero with `st=[]`. The stored x87
value is observed exactly, but final x87 values/status/tags, XMM/MMX registers,
MXCSR, EIP and unmodeled flags remain unobserved. Those fields do not gain an
agreement claim from this bounded projection.

#### Corrected SSE result and observer sensitivity

The last instruction is now `f3 0f 11 07` (`MOVSS [EDI],XMM0`), replacing
`f3 0f 11 1f` (`MOVSS [EDI],XMM3`). Independently,
`3/2 + 9/4 = 15/4 = (1 + 7/8) × 2`, giving binary32 exponent 128, fraction
`7 × 2^20`, bits **`0x40700000`**, and little-endian bytes **`00 00 70 40`**.
The actual reference and target each retain only changed bytes EDI+2=`0x70`
and EDI+3=`0x40`. The verifier combines this delta with the initial destination
to reconstruct all four bytes and requires the expected value.

[E2.observer-controls.log](evidence/E2.observer-controls.log) contains **actual
execution-level controls**, each run through the reference and translated
observers with unchanged operands:

| Executed mutation | Independently expected mutated result | Observed result | Original ADDSS objective |
| --- | --- | --- | --- |
| Replace ADDSS with SUBSS | −0.75; bytes `000040bf` | Reference and target both produce −0.75. | Rejected despite agreement. |
| Store unrelated XMM3 | Zero; bytes `00000000` | Both produce zero and an empty changed-byte delta. | Rejected despite agreement. |

The validator requires each specified mutated result as well as rejection of
the original 3.75 objective. Arbitrary wrong output cannot stand in for these
controls. Separate **retained-evidence mutation tests** remove the destination
observation, move it to a wrong address, change its value, make both observers
incorrect in the same way, or substitute the old instruction encoding. These
mutations test verifier sensitivity; they are not additional executed ISA cases.

#### Emitter failure-policy controls

Capstone recognizes the selected `RDRAND EAX` encoding, while global `lift32`
emits an unimplemented marker without the expected TODO marker. RDRAND itself
is not executed. A deliberately injected emitter exception separately makes
the default generation helper emit an empty failed body and return one
dispatch-inventory entry. The verifier checks the retained instruction decode,
emitted text/markers, injected-failure body and returned entry. This is an API
fault-injection experiment, not a source edit or a universal game-driver claim.
[Failure-policy observations](evidence/E2.failure-policies.log)

### E3 — native artifact and excluded hosts

The synthetic artifact has separately bound ELF header, format, machine 62,
x86_64 architecture, digest and size observations. Linux native execution is
supported by E1's execution evidence, not inferred from its header. Windows
and ARM64/macOS execution are **unconditionally excluded by this experiment
profile** because the corresponding SDKs/hosts are unprovisioned. Their records
contain the exact exclusion reason and no fabricated execution command.
Source-only game configurations remain in the
[runtime host matrix](memory-execution-runtime.md#6-same-os-and-cross-host-assessment).

### E4 — application substitution mechanism

The pinned RA2 `apply_patches` helper runs on independently authored text with
one synthetic address tag. A matching insertion applies; a matching replacement
removes the old line and inserts the replacement; a nonexistent target silently
leaves the text unchanged. Every declared positive and negative control is
required. This demonstrates that input's source-text substitution behavior,
not patch composition, a patched native executable or game-level correctness.
[E4.patch-targets.log](evidence/E4.patch-targets.log)

The ecosystem chapter separately traces sidebar, function-hook, voxel and
asset-overlay modifications from source. Missing-target rejection, original
byte identity, composition and invalidation remain downstream PATCH concerns.

### E5 — compilation and regeneration

A **3,072-byte PE32 fixture** contains a chain of 64 functions, split eight per
C file. Recovery emits eight body units plus a dispatch unit, **61,370 bytes of
generated C**, a declaration header and a function catalogue. The original
Make recipe compiles these plus the independent observer serially at O0 and
links a **53,664-byte ELF64 executable**. It is an ordinary synthetic GNU Make
graph, not a game CMake build or its O2 profile.

Ten snapshots distinguish minimal generation/original build/adapted execution
and each scale generation/build boundary. They retain exact inventories of
source/metadata, infrastructure, objects and executables, with sizes, digests
and modification times. A generated clean snapshot cannot contain preexisting
objects. Additional unexplained artifact names are rejected. The recovered
catalogues are retained and checked against the independently constructed
function chain; generated implementation source remains outside Git.

| Scale operation | Content and timestamp relationships | Actual build observations |
| --- | --- | --- |
| Initial clean-object build | Eight body units, dispatch and observer produce ten objects plus the executable. | Ten exact compilation commands and one link; each resulting artifact exists and follows its dependencies. |
| Unchanged Make invocation | 0.021 | 19,456 |
| Identical-input regeneration and build | Input and generated content/sizes remain identical; body units, dispatch, header and catalogue get new timestamps. Rebuilt native content remains identical. | All ten objects compile again and one link runs; native artifact timestamps advance. |
| One-immediate edit and build | Fixture byte at file offset **2532** changes 41→42. Only `gen/recomp_0007.c` changes generated content; the other seven body units, dispatch, header and catalogue retain their contents. All generated files get new timestamps. | All ten objects compile again and one link runs. Only the last body object and executable change compiled content. |

[build_evidence.py](build_evidence.py) reconstructs unchanged, retimestamped,
content-changed, added and removed identities from the snapshots. It separately
parses retained compiler/source/object/link commands and requires their
relationship to produced artifacts. Timestamps alone cannot establish that
compilation occurred. The original failed E1 compile is distinguished from a
produced object.

The final edited execution is bound to the edited input and final executable.
Its independently expected result is `42 + 63 = 105`, with
ESP=`0x00420004`, EBP=`0x00421000`; all three observations are required.
[E5.execute-edit.log](evidence/E5.execute-edit.log)

### E6 — behavioral observers

The unchanged whole-function self-check matches **40** input cases; swapping
the generated sin/cos results produces **37** discrepancies. The capture wraps
its comparator calls to retain 80 ordered per-case records and the original
summary. Validation binds the seeded inputs, independently expected stops,
meaningful difference records and reconstructed totals. This remains bounded
observer-sensitivity evidence, not broader comparator correctness.
[E6.function-self-check.log](evidence/E6.function-self-check.log)

Six synthetic comparator controls reproduce specific limits and sensitivities.
The function comparator suppresses `0x3f800000` → `0x3f800001` under float
tolerance and accepts target `skip` against reference `fault`. Civ3's comparator
suppresses `0x00400000` → `0x00400001` as pointer-shaped integers. A GPR change
and an ordinary small scalar change are detected; unequal save lengths are
rejected. All six outcomes are required. No actual game save was supplied.
[E6.comparator-controls.log](evidence/E6.comparator-controls.log)

Commercial-game scenarios are the third profile exclusion. Civ3's 19-turn
comparison, RA2 playtests and KotOR conformance remain upstream-reported,
subject to the ecosystem chapter's source and observer qualifications.

## Stage and configuration contract

[contract.json](contract.json) and the producer modules are authoritative;
this section explains their boundaries. Every executed stage binds the exact
command, cwd, controlled environment, log name/digest and measured wall/RSS
fields. Status-dependent fields must form the exact declared schema.

| Status | Required meaning and observations |
| --- | --- |
| `success` | Exit code zero; complete stage-specific observations must reconstruct the claimed result. |
| `nonzero_exit` | An observed nonzero integer exit; retained diagnostics/partial observations do not establish success. The two original attempts are required to retain this distinction. |
| `timeout` | The 120-second deadline was reached; the process group was killed, with recorded exit −9 and consistent elapsed time. |
| `launch_failed` | Process creation failed; retained reason/diagnostic, no fabricated exit code. |
| `dependency_blocked` | No command executed. `blocked_by` must exactly identify unsatisfied declared predecessors, with a matching reason. |
| `environment_blocked` | One of the three explicit profile exclusions, with its exact profile/reason and no command, log or exit. |

A blocked record requires a declared profile exclusion or observed prerequisite
failure. A successful dependent stage cannot follow an unsatisfied prerequisite. The
reference E1 stage depends on the environment, so it can observe original bytes
even when translation fails. The adapted E1 build and E2 differential attempt
do not require the intentionally retained original attempts to succeed. E5's
successive translation/build steps do require their declared predecessors.
Typed partial raw-reference records survive target failure; later structured
records hidden after failure diagnostics are rejected.

| Stage identifiers | Substantive observation contract |
| --- | --- |
| `environment` | Exact host/profile, dependency versions and metadata, selected tool identities; typed informational machine observations. |
| `E1.translate` | Two recovered functions, generated counts/paths and complete catalogue/source snapshot. |
| `E1.reference` | Fixture identity and EAX/ESP/EBP/EIP/EFLAGS, with independently expected values/defined flags. |
| `E1.build-original`, `E1.build` | Original nonzero attempt remains separate; adapted source/object/link inventory and resulting snapshot. |
| `E1.execute` | Three expected native registers and prelaunch fixture/executable binding. |
| `E2.corpus-inventory` | Exact pinned upstream case-input/configuration inventory, independently retained before verdicts. |
| `E2.original-differential`, `E2.libm-differential` | Original failure remains incomplete; adapted distinct case verdicts and summary must match the independent inventory. |
| `E2.raw-observations` | Eight ordered complete reference/target projections, exact inputs/masks, independent expectations and reconstructed equivalence. |
| `E2.observer-controls` | Two executed mutations, their independently expected wrong values, and rejection of the original SSE objective. |
| `E2.failure-policies` | Decode, emitted markers/text, injected failure, empty body and dispatch entry. |
| `E3.artifact` | Executable ELF header/format, native architecture, machine, digest and size matched to the minimal artifact. |
| `E3.windows`, `E3.arm64-macos` | Exact unconditional profile exclusions; no execution inferred. |
| `E4.patch-targets` | Present insertion, absent-target unchanged result, original removal and replacement presence. |
| `E5.translate-cold`, `E5.translate-identical`, `E5.translate-edit` | Exact 64-function/catalogue/source inventories and content/size/timestamp relationships. |
| `E5.build-cold`, `E5.build-noop`, `E5.build-identical`, `E5.build-edit` | Actual compilation and link inventories, produced objects and corresponding snapshot transitions. |
| `E5.execute-edit` | Expected EAX=105 and stack/base-pointer values, bound to the edited input and final executable. |
| `E6.function-self-check` | Ordered original/mutated case observations, expected stops, valid differences and reconstructed summary. |
| `E6.comparator-controls` | All six declared comparator sensitivity/limitation outcomes. |
| `E6.gameplay` | Exact commercial-game profile exclusion. |

### Environment, adapter and native recipe

[capture_contract.py](capture_contract.py) binds Linux/x86_64/CPython, required
package versions, selected Python/GCC/Make executable versions/hashes/sizes,
and distribution METADATA hashes. CPU model, logical CPU count, physical memory
and the platform description are informational observations with typed fields;
they do not authorize a different host profile. The child environment is
explicit: controlled PATH, locale, timezone, Python hash seed/no-bytecode flag,
empty Make override flags, dependency path, pcrecomp path and selected compiler.
Inherited compiler/Make settings cannot silently change this profile.

The adapter is reconstructed from the contract and checked byte-for-byte,
including its independently recalculated digest and applicable stage path:

```sh
#!/bin/sh
exec /usr/bin/gcc "$@" -lm
```

Only the adapted corpus, raw-state and observer-control stages use it. The
original differential invocation remains bound to `/usr/bin/gcc` directly.
Changing the adapter and updating its recorded digest still fails validation.

Both retained Makefiles are reconstructed from the historical upstream path
and trusted native-build contract. Validation binds GCC selection, GNU C11/O0
flags, aliasing flag, generated declaration inclusion, exact generated-source
and observer inventory, corresponding objects, declaration/runtime-header
prerequisites, the executable target, libm and the serial `-j1` invocation.
The original E1 attempt explicitly overrides flags to omit the declaration
include. A syntactically valid or rehashed substituted Makefile is insufficient.
Historical paths are data used to reconstruct commands/recipes; verification
never requires those old filesystem locations to remain present.

## Compilation measurement boundaries

These are **single informational trials**, with warm/uncontrolled OS caches.
“Cold” means no generated native objects existed, not cold storage or a
statistically characterized benchmark. Each wall measurement includes
launch/observation overhead. The observer polls at approximately 20 ms, making
the smallest durations coarse.

| Stage | Wall seconds | Largest child-process high-water RSS, KiB |
| --- | ---: | ---: |
| Initial 64-function translation | 0.142 | 24,516 |
| Clean-object native build, compile plus link | 4.105 | 91,588 |
| Unchanged Make invocation | 0.021 | 19,456 |
| Identical-input regeneration | 0.162 | 24,516 |
| Build after identical regeneration | 3.479 | 91,584 |
| One-immediate regeneration | 0.121 | 24,520 |
| Build after edit | 3.052 | 91,588 |

The RSS column is Linux `wait4.ru_maxrss`: the largest individual child-process
high-water mark in the waited process tree. It is **not aggregate simultaneous
RSS**, excludes retained Python controller memory, and is not directly comparable
to BUILD.0's whole-pipeline profiles. Compilation and linking share one timed
stage; separate linker time/peak were not measured. No game-build duration,
million-instruction memory estimate, cold-cache estimate or Forge-versus-pcrecomp
performance conclusion follows. The regeneration result is specific to this
synthetic recipe and does not establish a general incremental-build guarantee.
[Exact measurements](evidence/capture.json)

## Reproduction and offline verification

Provision the six source checkouts separately. Forge must contain its recorded
baseline in Git history; the five upstream checkout HEADs must match the
contract and have no tracked modifications. Put upstreams in siblings named
`pcrecomp`, `redalert2-recomp`, `civ3`, `kotor-recomp` and `systemes3recomp`.
SystemES3's submodule need not be initialized: its different gitlink is inspected,
not composed with the experimental primary pin.

Provision Python dependencies explicitly, outside the repository:

```sh
python3 -m pip install --target /tmp/comp2-deps \
  capstone==5.0.6 pefile==2024.8.26 unicorn==2.1.3
```

The v2 execution profile additionally binds the recorded CPython/GCC/Make
executable identities and dependency metadata. Matching package names or a
Linux architecture alone is insufficient. Different provisioned identities do
not silently qualify as this capture configuration. From the Forge root in the
matching environment:

```sh
python3 -B docs/research/pcrecomp/probe.py capture \
  --upstream /path/to/upstream-checkouts \
  --deps /tmp/comp2-deps \
  --work /tmp/comp2-new-work \
  --out /tmp/comp2-new-evidence
```

Use new empty work/output directories. The producer refuses to overwrite
retained evidence, limits each subprocess to 120 seconds, and kills its process
group on timeout. Generated C, objects and executables remain in the explicit
work directory for optional inspection; upstream implementation is not copied
into Forge. The upstream corpus-input inventory is captured before differential
execution, and bounded reference records are flushed before target work. A
successful output cannot define its own expected case inventory.

Verify the committed capture and run all six focused test files without upstream
analysis packages, compilers or network. Source-history tests use temporary Git
repositories and require Git:

```sh
python3 -B docs/research/pcrecomp/probe.py verify docs/research/pcrecomp/evidence
python3 -B docs/research/pcrecomp/test_probe.py
python3 -B docs/research/pcrecomp/test_observer.py
python3 -B docs/research/pcrecomp/test_outcome_evidence.py
python3 -B docs/research/pcrecomp/test_build_evidence.py
python3 -B docs/research/pcrecomp/test_capture_contract.py
python3 -B docs/research/pcrecomp/test_source_check.py
```

Verify cited historical source bytes and captured tree identities from already
available Git objects:

```sh
python3 -B docs/research/pcrecomp/source_check.py verify \
  --upstream /path/to/upstream-checkouts \
  --capture docs/research/pcrecomp/evidence/capture.json
```

The source checker reuses [evidence_revisions.History](../evidence_revisions.py),
reads committed objects, disables lazy fetch/replacement-object substitution,
and never substitutes moving branch or working-tree files. Missing history is
incomplete evidence rather than a source mismatch. Five dependency-license
records remain separately labeled metadata-only; local byte verification does
not reverify those remote license bodies.

To verify the reviewed v1 evidence under its original producer, using the same
historical mechanism:

```sh
python3 -B docs/research/pcrecomp/probe.py verify \
  --at-revision 492f04d37dbafc9198975ed21210ca3a801472be \
  --history /path/to/forge
```

This reads the selected revision's receipt, producer files and logs into a
temporary directory and invokes that historical verifier. It does not apply
v2 guarantees to v1 observations. Missing historical objects return exit 2
with an incomplete-evidence diagnostic; contradictory identities fail.
Current-producer verification rejects incompatible historical schemas or
producer identities. Current v2 evidence also remains verifiable after moving
the checkout; no original absolute execution path needs to exist.

## F1–F4 resolution and limits

| Finding | Correction and implementation | Regression/evidence coverage | Remaining limit |
| --- | --- | --- | --- |
| F1: unobserved SSE arithmetic | [observer.py](observer.py) stores XMM0 and derives exact 3.75 independently; reconstructs destination bytes. | [observer tests](test_observer.py), [raw state](evidence/E2.raw-observations.log), [two executed controls](evidence/E2.observer-controls.log). | Eight exact inputs/projections; no upper-lane, complete FP-environment or instruction-form qualification. |
| F2: conclusions contradicted by observations | [outcome_evidence.py](outcome_evidence.py) and the observer validate case inventories, types, semantics, summaries and synthetic control results. | [outcome tests](test_outcome_evidence.py), [integrated rehashed mutations](test_probe.py), E1/E2/E3/E4/E6 logs. | Upstream corpus retains verdicts; function self-check retains stops/differences, not full per-case state. |
| F3: unreconstructed build conclusions | [build_evidence.py](build_evidence.py) binds exact artifact roles, ten snapshots, regeneration deltas, compiler/link activity and edited execution. | [build tests](test_build_evidence.py), [capture snapshots/recipes](evidence/capture.json), E5 build/execution logs. | One synthetic serial trial; no game-scale costs, comparative performance or universal incremental-build guarantee. |
| F4: incomplete configuration binding | [capture_contract.py](capture_contract.py) and [probe.py](probe.py) bind environment, adapter, recipe, stage statuses/prerequisites and historical producer identities. | [configuration tests](test_capture_contract.py), [integrated tests](test_probe.py), environment/adapter/command records and historical verification. | Selected executable/metadata identities are not complete toolchain provenance or execution attestation. |

The verifier establishes **consistency of retained local evidence**, not
cryptographic execution attestation, a universal CPU oracle, full toolchain/OS
provenance or proof of the broader architectural conclusions. The 419-case log
retains upstream verdicts; complete successful architectural projections are
retained only for the separate eight-case run and two execution controls.
Source identity does not qualify a later revision. A receipt identifies an
unretained native binary but cannot rehash that missing binary.

The regression tests preserve the earlier capture-integrity and source-history
cases and add semantic contradictions with updated log digests, so a stale hash
cannot be the sole reason for rejection. They distinguish actual executed
negative controls from evidence mutation, malformed records, failed execution
and excluded profiles. These test the research evidence machinery; they import
no upstream implementation or production Forge instruction admission.

## Review and checks

The corrected coherent capture passes substantive verification with all 27
stages accounted for. The following focused suites pass:

| Test file | Tests | Scope |
| --- | ---: | --- |
| [test_probe.py](test_probe.py) | 45 | Integrated capture integrity, rehashed semantic contradictions, configuration and relocation. |
| [test_observer.py](test_observer.py) | 40 | Complete bounded state, independent expectations, execution-control outcomes and partial-failure records. |
| [test_outcome_evidence.py](test_outcome_evidence.py) | 36 | Corpus completeness, translation/artifact results, emitter/patch/comparator controls and function self-check. |
| [test_build_evidence.py](test_build_evidence.py) | 35 | Source/object inventories, snapshots, regeneration/build transitions, recipe and edited execution. |
| [test_capture_contract.py](test_capture_contract.py) | 38 | Environment/configuration identities, typed statuses, prerequisite/exclusion policy and historical paths. |
| [test_source_check.py](test_source_check.py) | 16 | Git-history and citation/source integrity, including missing evidence and working-tree substitution. |

All **210 tests pass**. The earlier source-verification regressions remain
covered, including local missing history, source/citation tampering and
working-tree substitution.

Historical v1 verification also passes under its own original producer, with
its known observer/verifier limitations explicitly preserved. A focused regression
verifies v2 from a temporary Git history, preserving the repository-relative
layout when extracting its producer. Source identities
and citation bounds are checked against pinned Git objects after documentation
reconciliation; this remains separate from capture outcome validation.

The two original nonzero attempts and all three excluded profiles remain
visible. `make format-check` was attempted but could not run because `cmake`
was absent from PATH (Make exit 2). `make lint` was attempted but could not run
because the `lint` preset was unprovisioned (Make exit 2). Neither is a quality
pass. Production Forge build, CTest, sanitizers and platform qualification were
not run for this research-only change. No C++ or production build configuration
was changed; unavailable repository tooling does not alter the experiments'
observed outcomes.
