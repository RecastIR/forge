# Current Forge source and checked-service qualification

This supporting record audits `main` at
`fe170b53061a9e11847d7a3ac0a47d42e629b26b`. The [machine-readable ledger](source-audit.json)
binds inspected files to SHA-256 hashes. The [main report](../runtime-leaf-qualification.md)
owns the comparative decisions. Upstream provenance remains in the existing
[RTP.1a leaf record](../runtime-component-sourcing/provenance-leaf.json) and
[RTP.1 pins](../runtime-provider-bootstrap/upstream-pins.json).

**Source-observed** means inspected implementation at the audit revision.
**Executed** below means a new run of the unchanged runtime linked into the
original research harness. **Derived** describes an engineering implication; it
is not an additional platform observation.

## Foundational state

The audit contains RTP.1 (#43), RTP.1a (#45), EXEC.1 (#41), EXEC.2a (#42), CONC.1
(#40), and the MEM.1a specification (#39). MEM.1b investigation, MEM.2a common
address-space/backing work and MEM.2b access/borrowing work have not landed here.
The accepted sequence remains MEM.1b → MEM.2a → MEM.2b → MEM.3 → MEM.4.

The [guest memory specification](../../guest-memory-architecture.md#migration-roadmap)
labels scoped native service borrows and the unified access path as future work.
The current production source agrees: services use `GuestBuffer` and the checked
copy APIs. `forge_rt_resolve_process_scalar` returns an instruction-scoped pointer
for generated managed scalar accesses of at most eight bytes within one eligible
row. It is not a generic string borrow or a way for a service to acquire an
unbounded C string. A wholly accessible crossing scalar is still unsupported;
checked copies and byte-at-a-time `strcmp` can cross rows.

EXEC.2a adds observed terminal fault/effect tests, not exception dispatch,
resumption or a complete architectural context. The current managed process
admits one execution and rejects run/close while that execution is active.
Concurrent access qualification, foreign-thread entry, general callbacks, and
nonlocal control transfer remain separate consumers.

Sources: [guest memory](../../../runtime/src/core/guest_memory.cpp),
[registration](../../../runtime/src/core/registration.cpp),
[managed process](../../../runtime/src/managed_process.cpp),
[EXEC.2a](../managed-fault-effect-qualification.md),
[CONC.1](../concurrent-guest-execution-research.md).

## Current `strcmp` contract

| Aspect | Source-observed contract |
| --- | --- |
| Binding | `msvcrt.dll!strcmp`, exact export name, ordinary Windows x64 convention. The `crtStrcmp` declaration in the shared catalogue is authoritative. No UCRT/API-set alias is implied. |
| Guest arguments | Two 64-bit guest addresses in RCX and RDX. Both are nonoptional, input, unbounded CString parameters. A native address must not be substituted for a guest VA. |
| Result | Signed 32-bit `int` result; the adapter writes an `int32_t` host result slot only on success. The implementation returns exactly `-1`, `0`, or `1`. Guest service lowering owns register-width handling. |
| Invocation | A live instance, thread token and current synchronous invocation are required. The binding itself does not require managed process mode, so the low-level registered-image path is also usable. |
| Guest reads | For offset `i`, read one unsigned byte from the left, then one from the right, using two distinct checked operations. Only after both reads succeed does the comparator test left NUL or inequality. It stops at that decisive pair. |
| Host storage | Each checked read copies into an automatic `uint8_t`. The comparison retains no native pointer, performs no allocation, and requires no common host allocation or alignment for the two strings. |
| Errors | The catalogue promises last-error preservation; the implementation never writes either guest last error or guest CRT errno. Host `errno` is a distinct, incidental object. |
| Fault output | A guest fault writes the fault slot and preserves the result slot. Other errors preserve both. Successful calls preserve the fault slot. A failure does not resume a guest exception handler. |
| Invalid/synthetic inputs | Null pointers, mappings with holes, permission failures and arithmetic overflow have Forge-specific checked outcomes. These are characterized separately from valid Windows C strings. |

The comparison loop lives at `runtime/src/compat/crt/msvcrt.cpp::compare`; the
exported adapter is `forge_rt_msvcrt_strcmp`. `GuestBuffer::locate` checks the
declared extent, rejects null addresses and checks `base + offset` before forming
that address. An overflow fault records the original buffer start, not a wrapped
zero address. Core `GuestRange::fromOffset` independently checks transfer ranges;
a one-byte range at `UINT64_MAX` is representable. The runtime's active mapping,
permission and stack-mark rules still decide whether it can be read.

`accessGuest` holds the instance mutex for the complete preflight and transfer of
each checked operation. It does not hold one lock around the complete `strcmp`,
nor around both reads of one character pair. The current single-execution
contract makes this sufficient for its supported profile; these observations
must not be promoted to a concurrent snapshot guarantee.

Sources: [catalogue](../../../runtime/include/forge/service_signature.h),
[argument locations](../../../compiler/src/lift/service_location.h),
[implementation](../../../runtime/src/compat/crt/msvcrt.cpp),
[typed memory operations](../../../runtime/include/forge/service_memory.h),
[overflow-safe ranges](../../../runtime/include/forge/guest_range.h),
[core copies](../../../runtime/src/core/guest_memory.cpp).

### Existing bulk helpers are not a comparison bridge

`scanString` reads 256-byte checked chunks, falling back to individual reads when
a speculative chunk crosses an inaccessible or protected range. It is used by
string-length consumers; `strcmp` does not call it. `memcpy` validates and stages
its known count. Neither operation establishes that reading both full strings
before comparison preserves `strcmp`'s early-result behavior. Native staging must
account for every added read, allocation, fault and lifetime.

The pinned musl body is a seven-line source file, including the include and
braces. Its loop and final expression dereference ordinary C pointers. The
comparison operands of `*l == *r` have no C sequencing guarantee between them;
the source also contains repeated dereferences. The current Forge implementation
explicitly sequences checked left/right operations and handles their statuses.
Replacing those pointer operations with checked reads would preserve most of the
Forge logic and create a maintained adaptation of the tiny upstream body.
Instruction analysis and execution results, rather than the word "scalar", must
establish any stronger load-order claim for a compiled musl variant.

Sources: [scanner](../../../runtime/src/compat/string_scan.h),
[existing adapter](../../../runtime/src/compat/crt/msvcrt.cpp),
[pinned upstream source](https://github.com/ifduyue/musl/blob/0784374d561435f7c787a555aeab8ede699ed298/src/string/strcmp.c).

## Executed checked-service comparison

[forge_probe.py](forge_probe.py) reads the corpus generator and retained Windows
receipt from RTP.1a. It verifies producer source identity, allowing only the
explicit LF/CRLF checkout forms, validates the complete input vector, and
reconstructs per-case Windows answers only after the reconstructed result vector
has exactly the recorded Windows digest. No Windows runtime file is copied or
executed by this local replay.

[forge_probe.cpp](forge_probe.cpp) loads all input bytes before registration and
places them in one immutable backing. An original, trusted native artifact entry
then runs inside the real managed process lifecycle and calls the unchanged
`forge_rt_msvcrt_strcmp` adapter for every pair. The harness sets the process-owned
CRT errno through a test-private state field and guest last error through the
public API before each call. It captures host errno separately. Production source
and the signature catalogue are unmodified.

This covers the actual runtime service, authoritative checked guest-memory
operations, and managed invocation ownership. It does **not** execute translated
guest instructions or verify the generated guest ABI for these new inputs.
The separate low-level boundary tests use real image registration, thread and
invocation APIs. Their strings are immutable until invocation retirement and
mapping detach.

The [Linux receipt](forge-linux-evidence.json) records GCC 14.2.0, CMake 3.31.6,
all compiled runtime source/header hashes, exact build commands and executable
digests. Its producer may be a later research commit; the production runtime
files retain the audited-main hashes. Both O0 and O2 passed:

| Observation | O0 | O2 |
| --- | ---: | ---: |
| Managed corpus calls | 65,590 | 65,590 |
| Exact result differences from retained Windows vector | 0 | 0 |
| Sign differences | 0 | 0 |
| Guest errno changes | 0 | 0 |
| Guest last-error changes | 0 | 0 |
| Incidental host errno changes | 0 | 0 |
| Boundary cases with exact assertions | 14 | 14 |

The fourteen cases exercise NUL at a mapping end, an equal prefix spanning
distinct host backings, identical pointers, unaligned overlapping read-only
ranges, NUL at `UINT64_MAX`, a difference before an inaccessible tail, left-first
and right-first unmapped failures, a prefix followed by a hole, identical
unterminated pointers, left null, right null after a left NUL, address addition
overflow, and read denial on an execute-only mapping. Every faulting case retains
the result sentinel; every case retains guest last error. The receipt keeps raw
status, result, fault address/access/reason, and input-domain classification.

The case with NUL at `UINT64_MAX` is valid for Forge's synthetic checked address
model, not a claim about an address Windows maps for a C program. Execute-only
read denial is constructible through the low-level C API; this is not a claim
that current managed PE mapping or `VirtualProtect` can produce it. The retained
EXEC.2a report documents that distinction for translated managed loads.

### Reproduction and instrumentation

Use a fresh output directory. CMake and a host C++20 compiler must already be
installed. No dependency download is part of this reproducer.

```sh
python3 -B docs/research/runtime-leaf-qualification/forge_probe.py \
  --output build/tmp/rtp2a-forge-replay --cxx c++ --cmake cmake
```

The script configures the canonical root `FORGE_RUNTIME_ONLY=ON` target twice,
with O0 and O2. If CMake is unavailable, its explicit fallback reads the source
list from `runtime/CMakeLists.txt` and compiles that exact list; it does not keep
a second runtime source inventory. That fallback was not used for the recorded
Linux result. The same original harness is suitable for a native Darwin ARM64
run; platform identity in each receipt is authoritative. On Darwin, the script
queries `xcrun` for the selected macOS SDK path, version and build version. It
passes that path explicitly to both CMake's `CMAKE_OSX_SYSROOT` and the direct
harness compiler's `-isysroot`, and records the selection in the receipt.

The existing four runtime-only CTest tests were additionally built in the O0
directory and all passed: `runtime_contract`, `runtime_process_admission`,
`runtime_sleep_adapter`, and `runtime_c_smoke`. These are broader runtime checks,
separate from the new corpus and boundary assertions. The build emitted existing
GCC `-Wshadow` and ignored-attribute warnings in unchanged production/test code;
no warning policy was altered.

```sh
cmake -S . -B build/tmp/rtp2a-forge-replay/O0/build -DBUILD_TESTING=ON
cmake --build build/tmp/rtp2a-forge-replay/O0/build --parallel 2
ctest --test-dir build/tmp/rtp2a-forge-replay/O0/build --output-on-failure
```

The Linux `--sanitize` attempt used ASan/UBSan with `ASAN_OPTIONS=detect_leaks=1`.
It **failed during compilation**, before any harness execution: GCC 14 rejected
the existing `if constexpr (&service == &win64::initializeCriticalSection)` in
`runtime/src/compat/win32/critical_section.cpp:118` as not a constant expression
for the other critical-section bindings when instrumentation was enabled.
The failure transcript hash and precise command are preserved in
[source-audit.json](source-audit.json). No source or sanitizer flag was weakened
to work around it; no local sanitizer or leak-check pass is claimed.

A supported native compiler may run the exact requested instrumentation in a
new directory:

```sh
python3 -B docs/research/runtime-leaf-qualification/forge_probe.py \
  --output build/tmp/rtp2a-forge-sanitized --cxx c++ --cmake cmake --sanitize
```

That instruments every Forge runtime translation unit and this harness. Host
libc is not instrumented. Any separately retained Darwin receipt and its exact
toolchain own those platform/instrumentation observations.

## Floating-point and guest preservation boundary

The current catalogue has no `fmax` binding. `Value::Float` is an unsupported
service type, with the diagnostic "floating-point values require XMM lowering".
`forge_rt_execution` has integer registers, origin marks, six arithmetic flags
and a direction flag. It contains no XMM array, x87 environment, MXCSR, guest FP
rounding state or guest FP exception-state representation. There is no current
mechanism that establishes the host's FP environment as guest architectural
state. The opaque `__setusermatherr` handler registration retains a guest address
but never calls the handler and supplies none of these missing mechanisms.

Therefore even a perfect host-owned `fmax` result-bit comparison does not admit
an `fmax` native service today. A future consumer must define argument/result
XMM lowering and the minimal guest FP state/effect contract before integrating a
source or host mathematical implementation. This audit does not implement a
general FP context or select another operation to evade that gap.

Source: [catalogue](../../../runtime/include/forge/service_signature.h),
[execution ABI](../../../runtime/include/forge/process.h),
[compiler context](../../../compiler/src/lift/execution_context.h),
[math-error registration](../../../runtime/src/compat/crt/math_error.cpp),
[EXEC state assessment](../guest-execution-state-research.md#11-what-exists-and-where-it-is-authoritative).

DLL entry validation unconditionally rejects `module.dll` with
`ENTRY_DLL`; it must not be bypassed by rewriting the PE header or
renaming a provider as an EXE. A newly built independent single-image EXE may
exercise an embedded musl function body through the existing entry/recovery
rules. Such a fixture establishes only that body and wrapper, not loader or
cross-image provider support. Eligible entries require the existing unwind/range
evidence and supported instructions. FP/SIMD instructions remain outside the
audited lifting profile. Build/inspection must be reported separately from a
successful lift, link and native execution.

Sources: [entry admission](../../../compiler/src/lift/recovery.cpp),
[supported lifting](../../lifting.md), [CLI](../../cli-reference.md).

## Integration cost and follow-up requirements

These are source-derived engineering assessments, not elapsed implementation
time estimates or numerical rankings.

| Route | What Forge still owns | Current conclusion |
| --- | --- | --- |
| Existing checked `strcmp` | Two checked reads per compared pair, explicit status/fault propagation, result normalization, service ABI/state policy and tests | Already implemented and directly exercised; no new dependency or bridge. |
| musl through checked reads | The same checks and statuses, an adapted loop, normalization and upstream refresh qualification | Almost all boundary responsibility stays in Forge; the tiny donor algorithm supplies little removable logic. |
| Unmodified native musl | Complete authorized byte extent, backing continuity, lifetime, host fault containment/profile, normalization and state preservation | No scoped service borrow exists; defer integrated execution to qualified MEM.2b access contracts. |
| Darwin `strcmp` | The same borrow obligations plus OS implementation identity and access/result profile | A host library call is not admitted simply because its signature is familiar. |
| Full-string staging | Extent discovery, allocations, copies, cleanup, and equivalence of all added reads/faults | Unsuitable as a generic early-terminating comparison substitution; characterize the negative case. |
| Preserved guest body | Ordinary guest ABI/instruction/memory qualification, admitted entry and provenance | Bounded EXE body experiments are useful; DLL and multi-image support remain deferred. |
| Native or reused-source `fmax` | Guest XMM ABI, result/NaN/zero policy, FP status/control effects, guest/host state separation and update qualification | Defer production integration until a concrete consumer supplies those contracts. |

The generic provider requirements are identity/provenance, explicit semantic
profiles, the existing ABI/signature authority, effect declarations, one guest
address-space authority, scoped pointer lifetimes, error-state ownership,
stage-specific evidence and negative controls. `strcmp`-specific requirements are
the selected exact integer profile, first-decisive-pair access behavior and
normalization. `fmax`-specific requirements are its selected runtime's NaN,
payload/sign, zero and FP effect behavior. These belong in RTP.3 without creating
a second signature or memory registry.

RTP.2b remains independently actionable: stateful reuse can remove substantially
more implementation responsibility, but must identify one allocation/lifecycle
owner and callback/error-state rules. RTP.2c should reproduce the exact configured
source closure and toolchain inputs. RTP.4a remains the owner of future
multi-image binding/execution. MEM.2b must preserve decisive-read behavior when
adding a borrow or optimized access path; EXEC must retain tagged terminal
propagation and define FP state only for an actual consumer. CONC must separately
qualify access permission, lifetime, mutation completion and read semantics; no
single-threaded experiment here establishes them.

Licensing facts remain in [Forge policy](../../licensing.md) and the retained
upstream records. Musl's audited leaf source is covered by its MIT notice and
requires retaining the relevant notices for incorporation/distribution. A native
source copy, a translated guest body and a separately shipped library each retain
their source provenance. This task introduces original fixtures and numerical
observations only; the licensing inventory is not duplicated and ReactOS is not
reopened.

## Memory and Resource Safety

The harness owns corpus storage, pair offsets and result storage. It completes
corpus loading before creating descriptors; no vector reallocation or byte
mutation occurs while mappings borrow those bytes. A real managed process owns
its execution record, primary guest thread and Windows state. Its trusted native
entry borrows those objects synchronously and clears the test routing pointer
before close. Process close retires mappings before borrowed corpus storage
expires. A C++ exception in that entry becomes the existing runtime failure
outcome; the harness rejects it instead of counting it as a result.

Each boundary case owns its independent native byte vectors and the Session owns
stable descriptors, the instance and opaque tokens. Checked calls copy individual
bytes into local scalar values. The harness leaves the invocation, detaches the
mapping and destroys the thread before freeing backing or descriptors; RAII
preserves owner order on exceptional exits. No guest value is cast to a host
pointer. Read-only aliases are intentional and have no writable claim. The
synthetic high-address image allocates only its small backing vectors, not its
numeric address-space extent.

The tested faults are structured Forge failures; they do not trigger a host
signal or abandon a native frame. Invalid native-pointer access characterization
belongs to the separately isolated host/Windows experiments. The normal Linux
runtime-only tests passed, but the local sanitizer build blocker means these new
calls have no local dynamic sanitizer coverage. Darwin instrumentation, if
executed, is recorded separately. No callback, concurrent guest execution,
mapping mutation during a call, arbitrary native borrow, exception resumption or
upstream provider integration is claimed.
