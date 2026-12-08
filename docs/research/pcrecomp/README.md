# COMP.2 experiment and evidence guide

The [comparative report](../pcrecomp-comparative-investigation.md) owns the
architectural conclusions. This directory retains original probes, the reviewed
experiment inventory, historical source identities and bounded observations.
It is an opt-in research record, not a production instruction-support gate.

## Capture identity

The retained capture began **2026-12-08 15:17:44 UTC / 10:17:44 EST**. It uses
Forge `20b0d8d984ec8a35e253c034d59194d252bf93bb` as the architectural baseline and
pcrecomp `a23ba8b9f765946714590b475222050608df9bfa` as the primary experimental
subject. The game repositories and bounded SystemES3 inspection have their own
pins in [contract.json](contract.json). No game executable, asset, save file,
generated game source or released game binary was an experiment input.

The environment was Linux x86_64 with glibc 2.41, Python 3.12.16, GCC 14.2.0 and
GNU Make 4.4.1. It exposed nine logical CPUs and 10,451,402,752 bytes of physical
memory; builds used one job. CPU model information was unavailable through the
recorded platform query. Python dependencies were Capstone 5.0.6, pefile
2024.8.26 and Unicorn 2.1.3. Compiler/Python executable hashes, distribution
metadata hashes and version output are in [environment.log](evidence/environment.log).
Distribution metadata identifies the provisioned packages; it is not a hash of
every installed dependency byte or the entire native toolchain.

The producer is [probe.py](probe.py); its SHA-256 and the contract digest are
bound in [capture.json](evidence/capture.json). It invokes unchanged upstream
APIs/scripts in separate source checkouts. Python is needed for those APIs and
matches Forge's existing research-evidence tooling. The capture never installs
dependencies, downloads games or modifies upstream tracked files.

## Experiment outcomes

The contract requests **25 stages**. The retained result contains **20 subprocess
exits of zero, two nonzero exits and three blocked stages**. Those are execution
outcomes, not a percentage of qualified instructions or supported applications.
Both original failures remain visible alongside the explicitly adapted runs.

### E1 — minimal PE32 translation and invocation

An independently authored **1,536-byte PE32 i386** has two functions, one direct
call, ordinary prologue/epilogue, and a leaf loading 41. The caller adds one.
The fixture has no CRT, imports, relocations or commercial input. The shared
`python -m tools` path discovers the two functions and emits two C body units,
a dispatch unit and declarations. Generated C totals **2,270 bytes**, excluding
the header and the original native observer.

The original generated bodies omit the cross-function declaration include.
Compilation with this probe's C11 GCC command consequently fails with an
implicit-declaration error: [E1.build-original.log](evidence/E1.build-original.log),
exit 2. The adapted command **force-includes the generator's own
`gen/recomp_funcs.h`**; it does not edit generated C or disable that diagnostic.
The full Makefile and native-observer identities are retained in the capture.

The resulting 18,136-byte artifact is independently inspected as **ELF64,
EM_X86_64** and actually executed on Linux x86_64. Direct invocation of its
translated entry produces EAX=42, ESP=`0x00420004`, EBP=`0x00421000`.
Independent execution of the original synthetic bytes in Unicorn produces the
same three observations and reaches the synthetic return sentinel EIP
`0x00430000`. Native EIP is not observed. This is direct function invocation,
**not Windows process startup, a PE loader test or a complete Win32 host**.

Evidence: [translation](evidence/E1.translate.log),
[reference](evidence/E1.reference.log), [adapted build](evidence/E1.build.log),
[execution](evidence/E1.execute.log), [artifact header](evidence/E3.artifact.log).

### E2 — instruction comparisons and failure policy

The unchanged upstream default `difftest.py -v` fails to link on this GNU host
because its command omits libm. That is retained as
[E2.original-differential.log](evidence/E2.original-differential.log), exit 1.
An explicit `RECOMP_CC` wrapper executes `/usr/bin/gcc` with the original
arguments followed by `-lm`. Its exact content/digest is in the receipt. The
adapted run reports **419/419 matches, zero known divergences and zero failures**.
[Full per-case verdict log](evidence/E2.libm-differential.log)

The upstream log calls its reference “hardware”; this run actually uses
**Unicorn 2.1.3**. The result applies to the global-register x86-32 lifter,
upstream comparison rules, GCC O0 and the harness's configured state. The
observer covers eight GPRs, selected flags including DF, changed memory and
x87 depth. It does not independently read every XMM/MMX/x87 value. Its x87
control word selects 53-bit precision. This is a reproduced comparison corpus,
not complete instruction certification or evidence for the separate CPU-object
emitters, optimized game configurations or ARM64 execution.

To retain actual state rather than only upstream pass summaries, a separate
bounded run uses **eight independently authored cases**: carry, signed overflow,
partial AL preservation, INC carry preservation, zero-count shift, backward
copy, x87 load/store and SSE arithmetic/store. The producer records each case's
bytes, initial registers/memory/control, raw reference observations, raw target
observations and differences in [E2.raw-observations.log](evidence/E2.raw-observations.log).
All eight agree on their declared projections. References run and are flushed
to the log **before target compilation**, so target failure does not erase them.
The verifier reconstructs GPR, changed-memory, x87-depth and modeled-flag
agreement directly; it does not trust an empty `differences` field.

Two failure-policy controls separately exercise unchanged emitter APIs:

- Capstone recognizes the selected `RDRAND EAX` encoding; global `lift32` emits
  an unimplemented marker and no TODO marker. No RDRAND instruction is executed.
- A deliberately injected emitter exception causes the default generation
  helper to write an empty failed body and return one dispatch-inventory entry.
  This is explicit fault injection into the producer API, not an upstream
  source change or a claim about every game driver.

[Failure-policy observations](evidence/E2.failure-policies.log)

### E3 — host targets

The synthetic Linux x86_64 artifact has both format and execution evidence.
Windows builds/runs and ARM64/macOS builds/runs are **blocked** by the absent
SDKs and execution environments. No successful C compilation is promoted into
cross-ISA game support. Source-only game configurations remain in the
[runtime host matrix](memory-execution-runtime.md#6-same-os-and-cross-host-assessment).

### E4 — application substitution mechanism

The pinned RA2 `apply_patches` helper is invoked on independently authored text
with one synthetic instruction-address tag. A matching insertion applies; a
matching replacement removes the old line; a nonexistent target silently
leaves the text unchanged. The positive and absent-target controls both ran.
This qualifies the inspected patch API's behavior on that input, not a patched
native executable or any original game's modified semantics.
[E4.patch-targets.log](evidence/E4.patch-targets.log)

The ecosystem chapter separately traces real sidebar, function-hook, voxel and
asset-overlay modifications from source, without treating those traces as new
gameplay runs. Missing-target rejection, original-byte identity, composition
and invalidation remain valuable PATCH requirements.

### E5 — compilation and regeneration

A **3,072-byte PE32 fixture** contains a chain of 64 functions. The selected
split size is eight functions per C file. Recovery emits eight body units plus
one dispatch unit, **61,370 bytes of generated C**, and an ordinary header.
The independent build recipe compiles these plus the observer serially at O0
and links a **53,664-byte ELF64 executable**. This recipe is an original, ordinary
GNU Make graph; it is not one of the games' CMake builds or their O2 profile.

An unchanged Make invocation performs no compilation. Rerunning translation on
identical input preserves all file contents but rewrites generated source,
declaration and catalogue timestamps; Make consequently rebuilds all ten
objects and relinks. Changing the leaf immediate from 41 to 42 changes only the
input bytes and final body unit's generated content, but regeneration again
rewrites every generated unit/header and rebuilds all objects. The edited
native entry returns 105 with the expected EBP/ESP observations.

The five snapshots in capture.json bind file names, sizes, digests and mtimes
before/after these steps. They retain artifact identities, not generated
implementation source. Build commands and no-op output are in the E5 logs.

### E6 — behavioral observers

The upstream whole-function self-check matches its **40** input cases; swapping
the generated sin/cos results produces **37** discrepancies. This is useful
observer-sensitivity evidence for that bounded mutation.
[E6.function-self-check.log](evidence/E6.function-self-check.log)

Synthetic negative controls then reproduce important limits of broader
comparators. The function comparator accepts a changed memory word
`0x3f800000` → `0x3f800001` under float tolerance, despite the integer difference.
It accepts target `skip` against reference `fault`. Civ3's save comparator
ignores `0x00400000` → `0x00400001` as pointer-like values. Controls confirm
that a GPR change and an ordinary small scalar change are detected and that
unequal save lengths are rejected. No actual game save was supplied.
[E6.comparator-controls.log](evidence/E6.comparator-controls.log)

Commercial-game scenario reproduction is **blocked**. Upstream 19-turn Civ3
comparisons, RA2 playtests and KotOR conformance remain upstream-reported with
the source/observer qualifications in the ecosystem chapter.

## Compilation measurement boundaries

These are **single informational trials**, with warm/uncontrolled OS caches.
“Cold” below means no generated native objects existed, not cold storage or a
statistically characterized benchmark. Each stage wall measurement includes
launch/observation overhead. The observer polls at approximately 20 ms; the
smallest durations are consequently coarse.

| Stage | Wall seconds | Largest child-process high-water RSS, KiB |
| --- | ---: | ---: |
| Initial 64-function translation | 0.122 | 24,532 |
| Clean-object native build, compile plus link | 3.710 | 91,572 |
| Unchanged Make invocation | 0.023 | 13,568 |
| Identical-input regeneration | 0.142 | 24,532 |
| Build after identical regeneration | 3.143 | 91,564 |
| One-immediate regeneration | 0.122 | 24,528 |
| Build after edit | 3.604 | 91,568 |

The RSS column is Linux `wait4.ru_maxrss`: the largest individual child-process
high-water mark in that waited process tree. It is **not aggregate simultaneous
RSS**, does not measure retained Python controller memory, and is not directly
comparable to BUILD.0's whole-pipeline profiles. Compilation and linking share
one timed build stage; separate linker time/peak were not measured. No game
build duration, million-instruction memory estimate, cold-cache estimate or
Forge-versus-pcrecomp performance conclusion follows from this table.
[Exact timings and configuration](evidence/capture.json)

## Reproduction

Provision the six source checkouts separately. Forge must contain its recorded
baseline in Git history; the five upstream checkout HEADs must match
contract.json and have no tracked modifications. Put the upstreams in siblings
named `pcrecomp`, `redalert2-recomp`, `civ3`, `kotor-recomp` and
`systemes3recomp`. SystemES3's submodule need not be initialized: its different
gitlink is inspected, not composed with the experimental primary pin.

Provision dependencies explicitly, outside the repository:

```sh
python3 -m pip install --target /tmp/comp2-deps \
  capstone==5.0.6 pefile==2024.8.26 unicorn==2.1.3
```

On a Linux x86_64 host with the recorded GCC/Make profile, from the Forge root:

```sh
python3 -B docs/research/pcrecomp/probe.py capture \
  --upstream /path/to/upstream-checkouts \
  --deps /tmp/comp2-deps \
  --work /tmp/comp2-new-work \
  --out /tmp/comp2-new-evidence
```

Use new empty work/output directories. The producer refuses to overwrite
retained evidence, limits each subprocess stage to 120 seconds and kills the
stage process group on timeout. Capture does not provision a new target SDK or
try to turn blocked commercial workloads into synthetic passes. Generated C,
native objects and binaries remain in the explicit work directory for optional
inspection; they are not copied into Forge.

Verify the committed record without upstream packages, compilers or network:

```sh
python3 -B docs/research/pcrecomp/probe.py verify docs/research/pcrecomp/evidence
python3 -B docs/research/pcrecomp/test_probe.py
python3 -B docs/research/pcrecomp/test_source_check.py
```

Verify cited historical source bytes and capture tree identities using already
available Git objects:

```sh
python3 -B docs/research/pcrecomp/source_check.py verify \
  --upstream /path/to/upstream-checkouts \
  --capture docs/research/pcrecomp/evidence/capture.json
```

The source checker reuses [evidence_revisions.History](../evidence_revisions.py).
It does not fetch, read moving branch files or substitute working-tree bytes.
Missing history is incomplete evidence, not a source mismatch. Five external
dependency-license records remain separately identified as remotely inspected
metadata; the local byte check does not claim to have reverified those bodies.

## What validation does and does not establish

The capture verifier binds the producer and contract digests, repository pins,
stage order/inventory, commands, controlled environment/cwd, log identities,
fixture/harness identities, required snapshots, output/header and reference
relations, and the bounded raw-state comparison. It rejects missing records,
contradictory observations and relabelled retained failures. Historical producer
paths are recorded data; the same producer can verify the capture after moving
to another checkout. The source verifier separately checks historical Git
objects and citation/file inventory.

These are consistency checks on retained local evidence, **not cryptographic
execution attestation**, full compiler/OS provenance, a universal CPU oracle or
proof of the broader report's architectural conclusions. The 419-case log retains
upstream verdicts; full successful state is retained for the separate eight-case
projection only. Source-tree identity does not qualify a later revision.
Generated binaries not retained in Git can be identified by their receipts,
but those receipts alone cannot rehash a missing binary.

Focused integrity regressions cover missing records/snapshots, command/pin
substitution, altered logs, fixture/artifact contradictions, hidden raw-register
differences, failure relabeling and relocation. They are research-validator
tests, not tests of production Forge or an imported pcrecomp implementation.

## Review and checks

- All 25 planned stages are accounted for; the two original build/link failures
  and three blocked scenarios remain visible.
- Retained capture verification passes.
- Sixteen focused capture-integrity tests pass, including the two defects found
  by independent review: historical-path relocation and raw-state contradiction.
- Fifteen source-checker tests pass across temporary synthetic Git repositories,
  including missing history, source/citation tampering and working-tree substitution.
- Source identities and citation ranges are checked against pinned Git objects.
- `make format-check` was attempted but could not run: `cmake` is absent from
  PATH (Make exited 2). `make lint` was attempted but could not run: the `lint`
  preset is not provisioned (Make exited 2). Neither is reported as a quality pass.
- Production Forge build, CTest, sanitizers and platform qualification were not
  run for this research-only change. No new production behavior needs admission.

The repository's LLVM/CMake quality-tool availability does not change the
experiment outcomes above. No C++ or production build configuration was changed.
