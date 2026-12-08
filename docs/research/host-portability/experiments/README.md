# HOST.0 bounded mechanism experiments

**E1 produced Windows x64 COFF and macOS ARM64 Mach-O objects from the same
handwritten LLVM IR.** This is preliminary cross-compilation evidence using
installed **LLVM 19.1.7**, not Forge's pinned LLVM 23.1.5. No original guest,
Forge-recompiled executable, native Windows process or native Darwin process
ran. E2–E5 remain explicitly **not run**. There is no production host admission
or instruction qualification change.

## Capture identity and inventory

| Item | Recorded value |
| --- | --- |
| Audited main | `20b0d8d984ec8a35e253c034d59194d252bf93bb` |
| Committed producer | `1f2f0c7910e61b584a26c38791688e0b7ec7b20a` |
| Producer contract | `HOST0-LLVM19-CAPI-1` |
| Capture host | Linux x86-64; full kernel/platform identity in the receipt |
| LLVM | 19.1.7, `/usr/lib/x86_64-linux-gnu/libLLVM.so.19.1` |
| LLVM binary SHA-256 | `3523f50f635d2a1ea47518a392451f2854b92823ceaf1345fb806099dd1a3b8a` |
| Python | 3.12.16; executable identity/hash retained |
| Guest configuration | None: standalone LLVM fixture, not guest instruction lifting |
| Fixture SHA-256 | `6864a0a25cd81d5ff5f1b8bbc4fc7c5c8eabfd6bff720d7497da2aae69838c34` |
| Receipt SHA-256 | `45858723b2c1360ed8ff91386968f4e83d8a4493a12bd3aa625f03b57abc7288` |
| Historical producer bundle | 10,780 bytes; one producer commit over the audited baseline |
| Bundle SHA-256 | `e15e2195ac11cccf17c2ed43e01650ae62b9db5cf212d982321ad66b05a67335` |

The [committed configuration](config.json) independently declares all six
experiment rows. The [retained receipt](evidence/linux-llvm19-attempt1/receipt.json)
records the same inventory, source digests, tool identities, commands, raw
stdout/stderr, exit statuses, target data layouts, observations and artifact
digests. This was the first code-generation attempt; both child commands exited
zero and no failed generation attempt was discarded.

| Declared experiment | Actual result | Limit |
| --- | --- | --- |
| E1.windows-x64 | Cross-compiled COFF object and assembly | LLVM 19; no link or execution |
| E1.darwin-arm64 | Cross-compiled Mach-O object and assembly | LLVM 19; no Apple SDK link or execution |
| E2.windows-executable | Not run | No Windows linker/SDK or real Windows execution environment |
| E3.windows-memory | Not run | No native Windows memory specimen executed |
| E4.windows-abi-native | Not run | E1 assembly is static evidence only; no native ABI witness |
| E5.three-path-differential | Not run | No integrated Forge Windows target; no three-path execution |

The standalone producer has no hidden native execution path. A native recipe
cannot become a successful row through a configuration switch. New executable
producers need separately reviewed contracts and evidence. Detailed bounded
[native experiment recipes](native-plan.md) retain the missing obligations.

## What was exercised

The [fixture](shared.ll) takes six explicit `i64` arguments, performs wrapping
addition, reads a writable global, calls an unresolved external function, writes
the result and returns it. A global pointer introduces a native address
relocation. Its `uwtable` attribute requests native unwind information. No
arithmetic flag, guest architectural state, pointer-width conversion, structure,
floating-point, thread, exception or callback contract is modeled.

The producer selects a target machine, obtains that machine's data layout,
assigns the triple/layout to a fresh parsed module and verifies the IR. Assembly
and object emission each use an independently cloned module because code
generation may mutate it. The `optimization_level: 2` is LLVM's
`LLVMCodeGenLevelDefault`; **no IR optimization pipeline runs**. It must not be
reported as baseline-versus-O2 IR qualification.

Installed LLVM CLI executables and development headers were unavailable. The
narrow [ctypes binding](llvm_probe.py) calls the installed shared library's
official C interface. Python is used for that direct binding and the adjacent
evidence check, reusing [historical source binding](../../evidence-revisions.md).
It does not introduce a second general orchestration framework, download a
toolchain, relax `tools/go.mod`, modify a production backend, or add a default CI
allocation. The source scope contains the binding, capture, validation,
configuration, fixture and shared historical-identity helper.

The recorded producer is immutable. Review subsequently strengthened the replay
validator and the current inspector's symbol-name handling. HOST.0a adds fixture
relationship checks without changing that producer, configuration, receipt or
generated artifact. The successful emissions and their original source
identities remain unchanged; a stronger replay does not imply new execution.

| Identity | Authority and scope |
| --- | --- |
| Original producer | The exact commit and source bytes in `historical/producer.bundle`; authority for what executed |
| Original observation schema | `forge.host0.mechanism-capture.v1`; section names/sizes, symbol names and relocation offsets/types only |
| Retained generated artifacts | Original IR, assembly and object bytes under the receipt's digests |
| Current historical replay | `validate.py`, `object_relationships.py` and `emitted_artifacts.py`; reconstruct additional facts from those bytes |
| Current regression tests | `test_evidence.py`; coordinated mutations of copied captures, never edits to attempt1 |
| Future producers | Require a separately reviewed fixture/configuration/source contract; the historical replay accepts only the original producer |

New fields appear under the replay report's separately versioned
`forge.host0.historical-replay.v1` result. They are not added to the historical
receipt or represented as observations captured by the original producer. A
future producer that changes its observation schema must version that schema
and include all of its source dependencies; the original configuration's source
inventory remains immutable.

## Static observations and implications

| Property | Windows x64 | Darwin ARM64 |
| --- | --- | --- |
| Requested triple | `x86_64-pc-windows-msvc` | `arm64-apple-macosx15.0.0` |
| Object bytes | 740 | 1,000 |
| Text bytes in this fixture | 55 | 60 |
| External spelling | `host0_external` | `_host0_external` |
| Six input arguments in generated assembly | Four integer registers plus two stack loads | `x0`–`x5` |
| Live native state across the call | RSI saved/restored; 32-byte outgoing call area | x19/x20 and frame/LR saved/restored in a 32-byte frame |
| Unwind sections present | `.xdata`, `.pdata` | `__compact_unwind`, `__eh_frame` |
| Code relocations | AMD64 REL32 | ARM64 PAGE21, PAGEOFF12, BRANCH26 |
| Global pointer relocation | AMD64 ADDR64 | ARM64 UNSIGNED |

All observations are inspectable in the retained
[Windows assembly](evidence/linux-llvm19-attempt1/windows-x64/module.s),
[Darwin assembly](evidence/linux-llvm19-attempt1/darwin-arm64/module.s) and raw
object summaries in the receipt. For example, the Windows callee pushes RSI,
subtracts 32 bytes, then reads its fifth/sixth arguments at offsets 80/88 from
the adjusted stack pointer. Those offsets include its prologue adjustment; they
must not be copied as universal entry-stack offsets. Darwin's assembly uses
`adrp`/page-offset accesses and a native `bl` call.

Relocation labels above interpret the recorded numeric types using LLVM 19's
versioned [COFF definitions](https://github.com/llvm/llvm-project/blob/llvmorg-19.1.7/llvm/include/llvm/BinaryFormat/COFF.h)
and [Mach-O definitions](https://github.com/llvm/llvm-project/blob/llvmorg-19.1.7/llvm/include/llvm/BinaryFormat/MachO.h).
The receipt retains numeric values and offsets without assuming those enums
are interchangeable between formats. Windows `.pdata` additionally contains
ADDR32NB relocations; Darwin's `__eh_frame` includes a SUBTRACTOR/UNSIGNED pair.

The exact target layouts are:

```text
Windows: e-m:w-p270:32:32-p271:32:32-p272:64:64-i64:64-i128:128-f80:128-n8:16:32:64-S128
Darwin:  e-m:o-i64:64-i128:128-n32:64-S128-Fn32
```

These are host LLVM layouts. Their address-space entries are not a description
of guest pointer width. This fixture has no guest data model. Its successful
emission establishes that an installed LLVM build can select both object
formats from equivalent target-neutral integer IR. It does not establish that
Forge's actual lifted IR, runtime C ABI, globals, linker/startup, exception
boundaries or guest semantic contracts work on Windows.

## Reproduction and verification

### Make the exact historical producer available

API-based publication creates a different commit identity from the local
experiment-producing history. The recorded producer
`1f2f0c7910e61b584a26c38791688e0b7ec7b20a` is therefore preserved in
[historical/producer.bundle](historical/producer.bundle), rather than assumed
remotely fetchable from GitHub by that SHA. The bundle contains the exact
producer commit and its object delta over baseline
`20b0d8d984ec8a35e253c034d59194d252bf93bb`; it advertises
`refs/host0/producer` and requires that baseline's objects to be present first.
It contains neither a substitute producer nor a rewritten receipt.

From the published PR checkout, ensure the baseline is available, then import
the bundle before historical reproduction or validation:

```sh
git fetch --no-tags origin 20b0d8d984ec8a35e253c034d59194d252bf93bb
git bundle verify docs/research/host-portability/experiments/historical/producer.bundle
git fetch --no-tags docs/research/host-portability/experiments/historical/producer.bundle \
  refs/host0/producer:refs/host0/producer
git cat-file -e '1f2f0c7910e61b584a26c38791688e0b7ec7b20a^{commit}'
```

The first fetch may be omitted when the baseline and its tree are already
available. A shallow checkout must still satisfy that prerequisite; fetching the
unpublished producer SHA from `origin` is not the recovery mechanism.

[Archive validation](historical/producer-bundle-validation.json) records a fresh
bare history populated with only the baseline commit and its tree, with no
alternates. It confirms that the producer was initially absent, verifies the
bundle, imports it, observes exactly one added descendant commit and passes the
unchanged evidence validator with `--history` pointed at that separate store.
This establishes historical availability and receipt replay, not new object
generation or native execution.

### Reproduce the original emissions

After importing the bundle, a disposable producer checkout can be created with:

```sh
git worktree add --detach /tmp/forge-host0-producer 1f2f0c7910e61b584a26c38791688e0b7ec7b20a
```

From a disposable checkout of the producer commit, using the explicitly
identified installed library and a **new** output directory:

```sh
python3 -B docs/research/host-portability/experiments/capture.py \
  --producer 1f2f0c7910e61b584a26c38791688e0b7ec7b20a \
  --library /usr/lib/x86_64-linux-gnu/libLLVM.so.19.1 \
  --output /tmp/host0-new-evidence
```

The capture rejects a different HEAD, dirty producer files, a different LLVM
version or an existing output directory. Each target runs in an isolated child
with a 45-second deadline. This historical producer should not be edited to
turn newer toolchain or native evidence into an old result.

### Replay retained evidence

Validation needs Python and the recorded Git history, but does not need LLVM or
the original absolute source/output paths to exist. It uses those paths as
recorded command identity, and validates copied artifacts relative to the
supplied capture folder:

```sh
python3 -B docs/research/host-portability/experiments/validate.py \
  --producer 1f2f0c7910e61b584a26c38791688e0b7ec7b20a \
  --capture docs/research/host-portability/experiments/evidence/linux-llvm19-attempt1

python3 -B docs/research/host-portability/experiments/test_evidence.py \
  --producer 1f2f0c7910e61b584a26c38791688e0b7ec7b20a \
  --capture docs/research/host-portability/experiments/evidence/linux-llvm19-attempt1
```

The independently selected `--producer` is essential. The verifier reads its
configuration and source bytes from Git through the existing `History`
mechanism; it does not reconstruct completeness from whichever successful rows
happen to remain. A missing historical revision returns incomplete (exit 2),
contradictory evidence returns invalid (exit 1), and a structurally valid record
returns its separate cross-compiled, failed and not-run lists. The two explicit
qualification booleans remain false, including when record integrity is valid.

[Prior replay output](validation.json) records the earlier historical
validation and **43 passing controls**. Those controls reject missing/duplicate/unknown
experiments, coordinated configuration/result deletion, producer/source changes,
missing/corrupt artifacts, a wrong object machine with a recomputed digest,
unrecorded artifacts, path traversal, duplicate JSON keys, native/integration
promotion, hidden process failure, raw/summary disagreement, coordinated target,
toolchain, required-symbol and relocation changes, fabricated decoding failure,
and invalid failed-command stream types. Additional controls alter the retained
COFF/Mach-O section names/sizes, symbol names, relocation offsets/types/references,
auxiliary counts, command bounds and string tables, then recompute the outer
artifact digest; the independent decoder still rejects them. Genuine synthetic
failures are retained as failures and never counted as successful objects.

The [HOST.0a validation record](validation-host0a.json) adds current verifier and
regression-test source identities, the unchanged capture identity, exact
commands and outcomes, and the richer reconstructed relationship report. It
also records replay through a separate history store populated from the baseline
and unchanged producer bundle, with no object alternates. Original source/output
paths are recorded identities only; the replay reads artifacts from the selected
capture directory and does not load LLVM.

The [initial 26-control transcript](validation-initial.json) remains available.
Its [exact test source](historical/test_evidence_initial.py) is archived with a
SHA-256 matching that transcript, although that test file was not part of the
producer commit. The original producer's validator is available from Git at the
recorded SHA. The initial transcript is historical evidence, not the current
test suite or a claim that it used the later independent table decoder.

### HOST.0a object relationships

The original producer checked object headers and trusted LLVM's table summary.
The first review replay independently decoded the summary's fields, but still
discarded relocation targets and symbol definitions. A valid symbol index could
therefore redirect a call without changing any compared observation. HOST.0a
replaces that incomplete reconstruction with the bounded decoder in
[object_relationships.py](object_relationships.py).

The decoder retains primary symbol-table indices, section ownership and values,
definition/linkage properties, relocation targets and reference classifications.
It preserves COFF and Mach-O distinctions. The original receipt is compared with
an explicit projection containing only the fields that its producer emitted;
the richer reconstruction is separately checked against the historical fixture.
The expected relationships are authored fixture rules, not a reconstruction of
expectations from a mutable object digest or receipt summary.

| Object and section | Historical relocation offsets | Required relationship |
| --- | --- | --- |
| COFF `.text` | 30, 45 | AMD64 REL32 references to defined writable `host0_state` |
| COFF `.text` | 35 | AMD64 REL32 reference to unresolved `host0_external` |
| COFF `.data` | 8 | ADDR64 initialization of `host0_slot` to `host0_state` |
| COFF `.pdata` | 0, 4, 8 | ADDR32NB references to `.text`, `.text`, `.xdata`, with addends 0, 55, 0 |
| Mach-O `__text` | 16; 28, 48 | PAGE21 and PAGEOFF12 references to `_host0_state` |
| Mach-O `__text` | 36 | BRANCH26 reference to unresolved `_host0_external` |
| Mach-O `__data` | 8 | UNSIGNED initialization of `_host0_slot` to `_host0_state` |
| Mach-O `__compact_unwind` | 0 | Local section reference to `__text` |
| Mach-O `__eh_frame` | 28, 28 | Ordered SUBTRACTOR/UNSIGNED pair naming `ltmp3` and `_host0_sum6` |

These offsets, widths and addends describe **the retained LLVM 19.1.7 objects**.
They are not future code-generation requirements. PAGE21/PAGEOFF12 address
materialization is distinct from the mandatory adjacent SUBTRACTOR/UNSIGNED
pair. Both relationships are checked according to their own semantics.

The function must be defined at the expected executable-section location; the
state and slot must be defined in writable data at their expected offsets, and
the external dependency must remain undefined. The initialized state and pointer
storage are checked in the object as well as the textual artifacts. A symbol
name by itself proves none of these relationships.

The bounded structural checks cover auxiliary-symbol exclusion, symbol and
section indices, symbol extents, string tables, load commands, section storage
and alignment,
supported relocation types and field extents, Mach-O external/local references,
PC-relative behavior, encoded width and paired references. Unsupported
structures fail explicitly. This remains a decoder for these small specimens,
not a general COFF/Mach-O library.

Mach-O addend reconstruction inspects only the relocation-bearing instruction
fields needed by this fixture's branch and page-address references. The CIE's
historical pointer encoding is checked before interpreting the FDE subtraction
relationship. This is not a complete native instruction or unwind interpreter.

### HOST.0a emitted IR and assembly

`validate.py` supplies [emitted_artifacts.py](emitted_artifacts.py) with fixture
text read through historical `History`, rather than the working tree or capture
receipt. The text validator checks source identity, target/layout, global definitions
and initializers, declaration and function signatures, arguments, attributes,
arithmetic, load/call/store sequence and returned value. Attribute-group
representation, comments and whitespace are normalized; substantive operations
and relationships are retained. Only string-only `llvm.ident` module metadata
is admitted as nonsemantic identification; other metadata and unsupported
constructs are rejected instead of silently omitted.

The target layouts above are exact historical LLVM 19.1.7 observations bound to
the two historical target triples. Coordinately editing the layout in both IR
and receipt cannot substitute a different layout. This is not a universal LLVM
layout authority, does not change Forge's LLVM 23.1.5 pin, and does not qualify
future native Windows ABI behavior.

Assembly checks tokenize executable instructions, labels, sections and directives
and match the complete ordered historical statement contract. They bind the
ordered body and unwind directives to the actual function, and
bind each initializer to its data label. Required names in comments or unrelated
declarations cannot satisfy those checks. The Windows checks cover RCX/RDX/R8/R9,
stack arguments at adjusted RSP+80/+88, RSI save/restore, the 32-byte outgoing
call area, external call, global read/write, restoration/return and SEH
directives. Darwin checks cover x0–x5, the 32-byte frame, x19/x20 and x29/x30
save/restore, PAGE/PAGEOFF materialization, external call, global read/write,
restoration/return and CFI directives.

Both assembly recognizers are deliberately limited to the retained historical
emissions. A future LLVM instruction selection requires its own reviewed
observations; it is not rejected as an ABI defect merely for differing here.

### Cross-artifact consistency and verification boundaries

The fixture, emitted IR, assembly, symbol definitions, section storage and
relocation relationships must agree on the function/external identities, global
definitions, initializers and references, and requested unwind representation.
Object relationship checks independently establish more than the original name
and relocation-type summaries. Argument handling, instruction ordering and
register/stack preservation remain **assembly observations**. The report labels
those evidence levels separately.

Negative controls redirect relocations to other valid symbols/sections, change
definitions and relocation attributes, break unwind relationships, and alter
IR or assembly behavior. They recompute affected artifact digests and reconcile
exposed receipt summaries/raw stdout where appropriate. Positive controls retain
legitimate textual normalization. Existing inventory, historical source,
artifact, failed-capture and qualification-promotion controls remain in place.

**Replay does not establish native machine-code equivalence with the IR or
assembly, cryptographically attest the capture host, link or execute a target,
or run an ABI witness.** Checking the recorded relocation sites does not prove
that the machine instructions at those sites implement the textual operations.
Static inspection, cross-compilation, native linking, native execution, ABI
qualification, integrated Forge execution and guest instruction correctness
remain distinct obligations. No new code-generation experiment was needed.

The local validation receipt is a test transcript, not a second authoritative
CPU evidence ledger. No existing CPU association, coverage baseline, admission
claim, workflow gate or production dependency is modified.

## Memory and resource review

The binding's child owns its LLVM context, target machine, data layout, modules,
clones, messages, iterators and copied object buffer. `LLVMParseIRInContext`
consumes its IR buffer. Object inspection borrows its separate object buffer;
iterators are disposed before the binary, and the binary before that buffer.
Module clones are disposed after each emission, followed by the original module,
layout, context and target machine. Cleanup runs on Python exceptions. An LLVM
fatal error or crash remains an isolated failed child capture.

The binding is deliberately restricted to this small producer fixture. It uses
fixed-width section-name reads for COFF/Mach-O and does not mistake
`LLVMGetSymbolSize`'s common-symbol size for a general body size. The historical
producer's `LLVMGetSymbolName` read is correct for its exact captured COFF bytes:
the eight-byte `@feat.00` name is followed by a zero Value field. Review found
that a nonzero Value would expose a missing terminator in that API wrapper.
The current inspector obtains symbol names from the bounded object decoder.
Actual current-inspector replay matches both historical objects and preserves
the eight-byte name after changing that Value to one; the exact commands and
observations are retained in `validation.json`. This is inspector replay, not
new code generation or native target execution. The ownership
rules were checked against versioned LLVM 19
[Object.h](https://github.com/llvm/llvm-project/blob/llvmorg-19.1.7/llvm/include/llvm-c/Object.h),
[Object.cpp](https://github.com/llvm/llvm-project/blob/llvmorg-19.1.7/llvm/lib/Object/Object.cpp),
[IRReader.cpp](https://github.com/llvm/llvm-project/blob/llvmorg-19.1.7/llvm/lib/IRReader/IRReader.cpp)
and [TargetMachine.h](https://github.com/llvm/llvm-project/blob/llvmorg-19.1.7/llvm/include/llvm-c/TargetMachine.h).
The successful capture exercises this normal path. No sanitizer-instrumented
LLVM library, native resource probe, native fault recovery or production memory
implementation was exercised.
