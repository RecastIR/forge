# Source adaptation and native qualification

Supporting RTP.2b. The [RTP.1a provenance record](../runtime-component-sourcing/provenance-stateful.json)
remains authoritative for the upstream pins, original implementation, headers,
import records and notices. This investigation adds a narrow
[research patch](adaptation.patch), original host fixtures and new observations;
it does not vendor an upstream tree or select production dependencies.

## Decision and scope

**The three identified source concerns have narrow resolutions for valid,
host-owned tables containing callbacks whose actual type is `int (void)`.
The adapted component is not qualified for production guest integration.**
Its unchanged detached-batch lifecycle, lack of terminal-effect propagation,
and absence of a qualified guest-storage/callback bridge remain separate issues.
Changing the source loop does not make the MinGW compatibility implementation
equivalent to a Microsoft UCRT artifact or Forge's legacy cleanup.

Both pins contain identical `onexit_table.c` bytes. The patch applies to both
with zero fuzz and produces identical adapted sources. This narrowly extends
RTP.1a's existing update rehearsal; it does not repeat a full-header/runtime
upgrade or establish future maintenance cost.

## Three source findings

### Reverse iteration

The original predecrement loop evaluates `--last` when `last == first`, forming
a pointer before the allocation. This is outside C's array-pointer arithmetic
domain even when that value is only compared. The relevant rules are
[WG14 N1570, §§6.5.6p8–9](https://www.open-std.org/JTC1/SC22/WG14/www/docs/n1570.pdf)
and the committee's [pointer-arithmetic clarification](https://www.open-std.org/jtc1/sc22/wg14/www/docs/dr_221.htm).

The adaptation tests `last != first` before decrementing. Every decrement is
therefore from a valid one-past/element position to a valid element. It preserves
reverse registration order, skips the same null entries and retains the original
buffer base for release. An index loop would also work; this smaller change
avoids adding a second count while eliminating one-before-begin formation.

The original and adapted ordinary builds agree at O0, O2 and O3 with both tested
compilers. No optimizer-induced loop divergence was observed. That result does
not constrain what an optimizer may do when compiling a program with undefined
behavior, and no sanitizer pass is used as the pointer-arithmetic proof.

### Callback types

Registration accepts `_onexit_t`, an integer-returning no-argument function
pointer. The source stores it as `_PVFV`, a void-returning function pointer, and
originally calls through that latter type. C permits a function pointer
conversion and conversion back, but invocation requires the compatible function
type; ignoring a result does not remove that requirement. See
[N1570 §§6.3.2.3p8 and 6.5.2.2p9](https://www.open-std.org/JTC1/SC22/WG14/www/docs/n1570.pdf).

The patch converts the stored value back to `_onexit_t` immediately before the
call. It preserves the three-pointer table and existing slot type. The fixture's
actual callbacks are declared `int callback(void)` and return a nonzero value
where useful; execution still returns success and ignores those callback values.

There is a measured discriminator beyond source inspection: pinned Clang 18.1.8,
targeting native Linux x86-64, traps the original body with
`-fsanitize=function -fsanitize-trap=function` (return code `-4`, SIGILL). The
adapted body completes all 18 observations with the same instrumentation.
Clang documents both the [wrong-function-type check and trap mode](https://clang.llvm.org/docs/UndefinedBehaviorSanitizer.html).
Both the provider body and fixture are instrumented. Trap mode needs no UBSan
runtime library, which matters because this LLVM-mingw package lacks Linux ASan
runtime archives.

This result is deliberately narrow. Some `atexit` consumers cast an actual
`void (void)` function to `_onexit_t` before registration. Casting that back to
`int (void)` does not make it a compatible native C call. A selected native
integration needs a truly typed adapter for the original callback signature and
an admitted callable identity. It cannot represent arbitrary guest VAs as host
function pointers. A previously compiled Windows binary also has a different
qualification boundary: its machine calls and register effects need validation,
not an assertion that compiling equivalent source afresh is safe.

### Capacity arithmetic and allocation failure

The original uses a `size_t` capacity derived from pointer subtraction and
computes `len * sizeof(void*) * 2` without an explicit guard. In the tested
32/64-bit data models, `size_t` arithmetic can wrap; a small requested allocation
could then disagree with the newly published end pointer. No additional integer
narrowing occurs in that expression. Converting a negative or nonrepresentable
pointer difference would already violate the valid-table assumption.

The patch uses the callback-slot width, `sizeof *table->_first`, and computes
`maximum = min(SIZE_MAX / slot_width, PTRDIFF_MAX)`. Growth rejects when
`len > maximum / 2`, before multiplication, pointer repair or reallocation.
Successful growth consequently keeps the byte request representable and the
element count representable as a pointer difference. Existing registration and
end pointers remain unchanged on either guard failure or allocator failure;
the lock is released on each return path. Initial capacity remains 32.

For the Win64/native-64 model with eight-byte slots, the byte-size bound is
`2^61 - 1` slots; a doubling request can admit an old capacity no larger than
`2^60 - 1`. For a 32-bit model with four-byte slots the corresponding limits are
`2^30 - 1` and `2^29 - 1`. These are arithmetic limits, not allocation promises
or production resource budgets. The arithmetic models also cover the first
rejected capacity and show the original unsigned result where it wraps.

Two finite compiled experiments lower only the provider declaration shim's
`SIZE_MAX` or `PTRDIFF_MAX`. They exercise the actual new guard on a real,
valid 32-entry allocation: the next growth fails before the allocator is called,
all three table fields remain unchanged, and all 32 callbacks later run.
No synthetic out-of-range pointer or enormous allocation is formed. These are
explicit test models; they are not Windows allocation-failure observations.

The guard cannot validate a forged table after the fact. Pointer subtraction
still requires pointers into the same live allocation, ordered according to the
component invariant, with a representable difference. A production native bridge
must reject foreign, malformed, wrong-domain or incompatible representations
before this source receives ordinary host pointers. Guest and host arithmetic
widths must be qualified separately even when both happen to be 64-bit.

## Experimental closure and ownership

[native-probe.py](native-probe.py) reads the already pinned RTP.1/RTP.1a
declaration shims and creates an additional original `stdint.h` shim containing
only compiler-derived size limits and explicit test overrides. Provider objects
use `-nostdinc`; they incorporate no host libc headers. The GNU `typeof` already
in upstream source is compiled under `-std=gnu11`. This is a declared compiler
mode, not a claim of strict ISO-only source portability.

[native-harness.c](native-harness.c) supplies host-owned table objects and native
callback functions, a deterministic allocator, per-domain ownership tags and
sequential lock instrumentation. Successful reallocation always moves backing,
copies the original contents and releases old backing; failure leaves the old
allocation live. Every successful callback-buffer allocation has one ledger
owner and one release. No real runtime errno is qualified: the two error slots
belong to the test allocator's domains.

Two tables can share one explicit test allocator/lock domain. A separate case
uses identical provider code with two distinct test domains, independent tables,
traces, owners, locks and errors. An alias case has two callers using the same
authoritative table. These experiments demonstrate the distinctions an adapter
must preserve; they do not demonstrate a current Forge provider resolver.

The upstream numeric lock key is 8. The shim checks that exact dependency and
that callbacks occur outside it. It does not establish the key's Windows CRT
meaning, a recursive mutex, thread identity or contention semantics. In
particular, an identifier named `_EXIT_LOCK1` in this source must not be equated
to another CRT's similarly named constant. This host fixture creates no additional
threads and executes no guest code. Cross-domain use changes explicit test context only while no lock is
held and restores it before returning to the caller's detached batch.

## New measured corpus

[GCC evidence](native-linux-gcc.json) and [Clang evidence](native-linux-clang.json)
record compiler identity, source and artifact hashes, build variants, observations,
negative controls, failed commands and clean-replay results. Each compiler ran
12 normal builds: original/adapted × v12/v13 × O0/O2/O3. All 18 observations
agree within and across these configurations.

| Area | New observation and limit |
| --- | --- |
| Empty and duplicate callbacks | Empty execution succeeds; registering `1,1,2` produces `211`; integer callback results are ignored. |
| Growth | 129 registrations require capacities 32, 64, 128 and 256; three forced-moving reallocations preserve all callbacks. |
| Failure rollback | Failed initial allocation leaves an empty table; failed growth preserves the original buffer and 32 callbacks. |
| Registration during dispatch | First detached pass is `41`; one fresh active allocation remains; later pass produces `413` and releases both buffers once. |
| Nested execution | Same-empty table gives `51`; registration plus nested drain gives `631` with two concurrent allocation lifetimes; another-table drain gives `B31`. |
| Cross-table registration | `713` across two drains, using an explicitly shared test allocator. |
| Independent occurrences | Domain-zero trace `81` and domain-one trace `2`; each releases only its own allocation; injected error is local to domain one. |
| Reinitialization | Normal completed execution followed by explicit initialization works; reinitialization of the empty active table during detached dispatch is labeled implementation characterization. |
| Retirement | A test owner explicitly releases outstanding active registrations without callbacks. This characterizes an additional owner obligation; upstream supplies no such retirement API. |
| Terminal effect model | A callback sets a test terminal flag and returns; upstream still invokes the remaining callback (`T1`). No guest termination, stack abandonment or nonlocal transfer occurs. |

The fixture emits 18 observation records, including two phases of the reentry
case. That count is not 18 independent Windows conformance cases. Callback
reentry/nesting and execution without an intervening initialization are MinGW
implementation characterization; documented lifecycle observations are labeled
separately. The primary callback signatures and all actual address identities
are native host functions, not guest addresses.

## Negative controls

Seven isolated mutations are compiled and run as disposable subprocesses.
Every control fails an intended behavior/ownership assertion; merely completing
a build is not counted as detection.

| Mutation | Detecting check |
| --- | --- |
| Forward callback order | Expected `211` trace differs. |
| Clear newly active registrations at the end of the old batch | Outstanding allocation/lost registration is detected before the next scenario. |
| Reset the last pointer on failed growth | Snapshot preservation fails before any later dispatch. |
| Omit detached batch release | Allocation ledger remains live. |
| Release a detached batch twice | Owner ledger rejects the second release; this negative test double retains backing until process exit, so no second actual `free` is attempted. |
| Release through the other domain | Owner-domain assertion rejects before release. |
| Collapse allocator owners to domain zero | Domain-one release rejects the mismatched owner. |

These controls demonstrate the harness's sensitivity, not production validation.
The separate composition validator covers the proposed provider-selection
rejections. Intentionally incorrect sources remain generated in disposable
directories; they do not enter the ordinary build or guest execution path.

Independent review identified a limit of the lost-reentry control above: it
detects a dropped active pointer through the resulting allocation leak. A faulty
implementation that releases the new buffer without running its callbacks can
finish with balanced resource counters. The original harness conditionally
executes a second pass when a new active buffer remains, so that leak-free
discard requires an independent semantic check.

The [matched reference-corpus producer](native-reference-probe.py) now includes
one additional O2 negative control: it releases and resets callback-created
active storage before releasing the older detached batch. The mutated child
returns normally, makes two allocations and two releases, and ends with zero
live allocations and held locks. Its ordered events nevertheless omit callback
`3`: `4, 1, after_first_execute` and completion count 2 replace the unmodified
`4, 1, after_first_execute, 3` and count 3. The comparison rejects that measured
semantic difference without relying on a crash or leak. The
[matched-native receipt](native-reference-results.json) retains both event
digests, the actual mutated event stream and artifact identities. A second clean
replay reproduces the control's observations and all three mutated artifacts.

## Sanitizers and reproduction

GCC 14.2 ASan/UBSan instrumented and exercised both the provider body and host
fixture. Original and adapted runs pass with explicit `detect_leaks=0`.
Both leak-enabled attempts run the corpus but finish with LeakSanitizer's fatal
diagnostic mentioning ptrace. The cause is not established here. These remain
failed LSan runs even though the custom allocation ledger ends at zero.

The pinned LLVM-mingw Clang 18.1.8 package can compile and link ordinary native
Linux fixtures, but its ASan link fails because Linux `libclang_rt.asan` archives
are absent. The separate function-type trap experiment is executable because it
requires no sanitizer runtime. Linux observations do not establish the same
detector behavior on Darwin.

The [partial second Darwin ARM64 attempt](darwin-attempt-2.json), using Apple
Clang 21, accepted and linked the function-type trap flags but the original body
returned normally with all 18 observations. Its internal cause is unproven.
This is a **missed negative-control expectation**, not evidence that the original
C invocation is valid. That attempt separately completed 12 ordinary native
executions and two arithmetic-boundary cases. Both leak-disabled ASan/UBSan
runs completed; both leak-enabled attempts aborted with an explicit unsupported
platform diagnostic. The record identifies the stages not reached and is not a
complete Darwin qualification or a successful LeakSanitizer run.

The recorder now preserves original normal completion as
`expected source defect not detected` with `expectation_met: false`, then
continues independent experiments. A SIGILL/SIGTRAP from the original
function-type control remains a recorded detection; other failures are classified
separately. The adapted function-type build must still return normally or the
reproducer fails. Compiler/linker rejection remains unsupported. This records a
detector limitation without changing the source-safety conclusion or a production
gate. Refreshed GCC/Clang Linux runs and clean replays retain their prior outcomes.

### Final Darwin ARM64 source execution

The [completed Darwin source record](native-darwin.json) and
[host context](darwin-context.json) come from hosted run `47600736964`, job
`145928904784`, on macOS 26.7.2 build 25G332. The producer is Apple Clang 21.0.0
(`clang-2100.1.1.101`), targeting ARM64 with the explicitly selected macOS SDK
under Xcode 26.6. The expected PR head was
`8ffda98dc8715ab0584240111007908d02b2ab48`; the checked-out GitHub test-merge
commit was `d109ed731f01e4ac514765c4003fc4db48917045`. Source-file hashes bind the
record to the same frozen fixtures and patch as the Linux records.

Both clean Darwin runs completed all 12 original/adapted v12/v13 O0/O2/O3
executions, with the same 18 observation records per build, both finite growth
guard cases and all seven original lifecycle/resource negative controls.
Independent inspection of each run's 84 command receipts confirms those
executions and the following sanitizer outcomes:

| Darwin check | Observed result in both clean runs |
| --- | --- |
| Original/adapted ASan/UBSan with `detect_leaks=0` | Both return 0 and emit all 18 observations; provider and host fixture are instrumented. |
| Original/adapted with `detect_leaks=1` | Both abort with return code -6 and no observation records; the diagnostic says leak detection is unsupported on this platform. These are failed attempts, not leak checks that passed. |
| Original function-type trap control | Returns 0 with all 18 observations; `expected source defect not detected`, `expectation_met: false`. The source-language defect remains unresolved in the original implementation despite the detector miss. |
| Adapted function-type control | Returns 0 with all 18 observations; `expectation_met: true`. This does not establish that the platform's detector could recognize every wrong callback type. |

The clean replay confirms identical producer inputs, normal semantic
observations and provider-object hashes. It explicitly records
`all_normal_executables_identical: false`. The reason for the executable-byte
difference is unproven; neither byte-reproducible native executables nor a guessed
linker explanation is claimed. The compact receipt retains first-run executable
identities and the replay comparison result, without inventing second-run hashes.

These are native, host-owned source experiments. The separately recorded
[Darwin PE/Forge attempt](pe-darwin.json) uses a different declared build closure
and records `ENTRY_DLL` rejection for each exported table operation, with no
published translated output. Native source success does not qualify guest
memory, guest callbacks, cross-image execution or a production provider.

### Reproduce native source experiments

```sh
python3 docs/research/runtime-stateful-qualification/native-probe.py \
  --mingw build/tmp/rtp2b-source-inputs/mingw-v12 \
  --update-mingw build/tmp/rtp2b-source-inputs/mingw-v13 \
  --cc gcc --output build/tmp/rtp2b-native-first

python3 docs/research/runtime-stateful-qualification/native-probe.py \
  --mingw build/tmp/rtp2b-source-inputs/mingw-v12 \
  --update-mingw build/tmp/rtp2b-source-inputs/mingw-v13 \
  --cc gcc --output build/tmp/rtp2b-native-second

python3 docs/research/runtime-stateful-qualification/source-record.py \
  build/tmp/rtp2b-native-first --replay build/tmp/rtp2b-native-second
```

Source acquisition uses the already documented v12/v13 clones. The reproducer
checks their exact revisions and clean status and performs no downloads. It
records every subprocess and environment override in `commands.json`; full
observations are in `results.json`. The summary writer replaces repeated
observation arrays with checked digests. Clean Linux replays reproduce all
ordinary observations and all 12 ordinary object/executable hashes for each
compiler. This does not promise reproducibility across compiler/host versions;
sanitizer diagnostics may include process IDs and temporary paths.

On Darwin, use `--cc "$(xcrun -f clang)" --cc-arg=-isysroot
--cc-arg="$(xcrun --show-sdk-path)"` to identify the SDK explicitly. On Linux,
use a compiler path plus `--cc-arg=--target=x86_64-linux-gnu` for the recorded
LLVM-mingw compiler.
Sanitizer failures are retained and classified rather than suppressed. Assertions
remain enabled in optimized fixture builds. No production safety gate changes.

## Licensing and maintenance delta

The original implementation notice is retained. The patch adds a dated
modification note; it changes only iteration, the invocation type and allocation
width/guards. The new native shims, harnesses and orchestration are original
Forge research material under Forge's Apache-2.0 with LLVM exception terms.
Host libc, GCC runtime/sanitizer support and LLVM tools are test infrastructure;
no generated host executable or tool is included in this PR.

The implementation's public-domain notice does not classify the previous PE
closure as wholly public domain. Existing ZPL-covered generated inputs/header
defaults and Apache-2.0 with LLVM exception compiler headers remain documented
in RTP.1a. The native declaration-only route has a different closure from a
Windows SDK/header route. Any actual new PE header closure introduced by
`stdint.h` must be recorded by that build's producer; this report grants no
distribution approval.

There is one small persistent source patch, two native declaration adaptations
reused from prior work, one new limits declaration, and nontrivial prospective
memory/callback/domain adapters. The source patch is easy to reapply to these two
unchanged source pins; the unimplemented guest adapters and exact contract
compatibility dominate the remaining cost. No numeric maintenance savings are
claimed. A conditional upstream proposal could reduce patch ownership later;
no upstream message or contribution is sent by this task.
