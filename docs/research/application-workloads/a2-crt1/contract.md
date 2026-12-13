# Proposed returning-service effects

**Pending RTP, CRT, MEM and recovery review.** This is a proposed amendment
to the [existing runtime contract](../../../runtime-architecture.md#from-pe-import-to-native-call).
It grants no preservation fact in this revision.

## Decision requested

Add one trailing `ReturningEffects` value to
[ServiceBinding](../../../../runtime/include/forge/service_signature.h).
Default `Unknown` means that the catalogue supplies no whole-call
preservation guarantee. Existing declarations retain their behavior.
Explicit `ReadOnlyInputs` would certify the following **only on a successful
normal return** in the admitted execution model.

* The only guest data reads are through declared input extents. All temporary
  borrows end before return. No guest pointer is retained or escapes.
* There is no guest write through any alias, implicit output, mapped CRT
  cell, heap, stack, page-state transition or backing realization. Guest
  errno and thread LastError retain their values. No callback, registration,
  deferred work, guest allocation or guest synchronization occurs.
* Native service status, private result and diagnostic buffers, validation
  metadata and the core mutex belong to the bridge. Guest CALL mechanics
  and result register effects remain separately modeled by the compiler.

Use an explicit consteval opt-in that reruns `ServiceBinding::error()`
after setting the field. For this narrow profile require fixed Windows x64
convention, instance scope, returning control, no callback or returned
process storage, preserved LastError, integer scalar result and checked,
nonoptional input strings only. Reject any incompatible declaration,
unknown enum value, unchecked address, write or in/out argument. Keep the
exact arity and result width in the individual binding. Test each invalid
shape and an unmarked input-only service. Type checks establish consistency.
A reviewed implementation and its reachable helpers must justify the opt-in.

Argument directions alone omit implicit writes. For example,
[CRT streams](../../../../runtime/src/compat/crt/standard_streams.cpp)
can set mapped errno independently of the input buffer. The
[current group analysis](../../../../compiler/src/lift/group_analysis.cpp)
invalidates declared outputs, handles selected special effects, drops
callback spill facts and accounts for return slots **after** recovery.
Its treatment of an input cannot authorize a new discovery rule. Use no
symbol allowlist, secondary registry or change to existing invalidation.
A future consumer needs an actual resolved, authoritative binding for this
attempt. Rejection, unknown effects, fault, unsupported outcome or terminal
transfer supply no successful-return evidence.

## Candidate adapter and ownership audit

The following traces existing mechanisms and the conditions for a future
adapter. There is no `_stricmp` binding in this change.

1. **ABI and composition.** Declare `forge_rt_msvcrt_stricmp` beside the
   [C byte services](../../../../runtime/include/forge/runtime.h) with an
   instance, thread token, two `uint64_t` guest addresses, native
   `int32_t *` and fault output. Add the [native ABI probe](../../../../compiler/probes/native_abi.c).
   Use `bind<Value::I32, byteString, byteString>` for this exact name.
   Append the entry to `services` because [registration](../../../../runtime/src/managed_process.cpp)
   uses a catalogue index and 16-byte stride for opaque addresses. Check
   reservation growth, identity, rebasing and resource selection. A
   returning read-only service would require no process-only initialization.
2. **Invocation.** [checkedCall](../../../../runtime/src/compat/crt/msvcrt.cpp)
   rejects missing native outputs and stages result and fault separately.
   Its stack-local [ServiceInvocation](../../../../runtime/include/forge/service_memory.h)
   captures the [current invocation](../../../../runtime/src/core/registration.cpp)
   for the instance and owning thread. An invalid token or foreign execution
   chain fails before input access. Typed buffers borrow the invocation and
   keep addresses as integers. The caller owns disjoint native result and
   fault storage outside guest backing and metadata. Generated allocas
   satisfy this requirement. A hostile embedder aliasing these outputs is
   outside the guarantee.
3. **Extent and comparison.** Share the checked left-then-right scalar loop,
   parameterizing comparison only. Read one `uint8_t` per operand per
   position. Continue through case-only differences. Stop on the first
   folded difference or common NUL. Widen before arithmetic according to
   reviewed observations. Preserve the existing normalized `strcmp` and
   `strncmp` results, `strlen` scanning and `memcpy` staging. Avoid
   speculative chunk reads. For an unbounded CString the existing
   `UINT64_MAX` ceiling keeps the loop counter finite. The locator checks
   remaining extent by subtraction, rejects null and detects VA addition
   overflow before addition. Null and overflow use the existing token
   validation and diagnostic rules. A returning legacy invalid-parameter
   path would need separate reconciliation before admission.
4. **Checked transfer.** [forge_rt_read_guest](../../../../runtime/src/core/guest_memory.cpp)
   passes only a host destination to `accessGuest`. Under
   [withInstance](../../../../runtime/src/core/instance.h), each transfer
   revalidates the live association, range, mappings, logical permissions,
   active stack owner, byte marks and callback limits. The ordinary read
   path excludes uninitialized and saved-only stack bytes. Readable
   overlapping inputs and identical pointers need no special case. Even
   identical pointers must pass access checks. A missing terminator can
   fault at the next required byte. Keep the first failing operand's
   address, read access and reason. No eager scan of an unused suffix.
5. **Effects.** Read transfers never set the host source. Staging a write
   and updating stack marks both require that source. The empty realization
   stage reaches [prepareRealization and publishRealization](../../../../runtime/src/core/address_space.cpp)
   with zero additions. Capacity already covers current size and neither
   insertion loop executes. Transfer copies into the private scalar only.
   The proposed comparison needs constant scratch and linear checked reads,
   no per-string allocation or lock across the call. The instance mutex
   serializes individual reads. No whole-string atomic snapshot is implied.
   No path selects [mapped crtErrno](../../../../runtime/src/compat/process_state.cpp)
   for output or calls a last-error setter. A string can itself name readable
   mapped bytes. That does not grant write permission.
6. **Publication and retirement.** [ServiceLocation](../../../../compiler/src/lift/service_location.h)
   supplies the first two integer registers. [Lowering](../../../../compiler/src/lift/lift.cpp)
   checks service status before consuming the 32-bit output. Only OK publishes
   the result. Only a guest fault copies diagnostic detail. Invalid invocation,
   unsupported callback-stack access and resource failures remain distinct.
   Propagate the existing managed outcome. No pointer, worker, process
   resource or cleanup action would outlive the synchronous call. Ordinary
   occurrence retirement remains authoritative.

This reasoning relies on [MEM](../../../guest-memory-architecture.md),
[EXEC](../../managed-fault-retirement-qualification.md) and
[INT2-D03–D06 and D09–D12](../../architecture-integration/int2/decision-register.md),
including the single active guest execution chain and backing ownership
requirements. It cannot support concurrent writers or a new provider
without renewed review.

## The eight saved bytes

For caller RSP S the [observed store](../a2-rec2b/README.md) occupies
`[S+56,S+64)`. The push writes `[S−8,S)` and home space is `[S,S+32)`.
There are no stack arguments for this signature. The proposed whole-call
guarantee would exclude a service write even through an input alias,
including changes to marks and mapped error state. With the current
execution restrictions and an unchanged frame this discharges the service
part of preservation. It proves neither the original stored value nor
agreement of every incoming path.

After approval test a full-width save of the ordinary imported address,
a supported CALL through the still-live register and a **data** read of
the slot compared with a fresh IAT load. Change the slot through an
overlapping checked output as a negative control. Do not dispatch through
the reload. Preserve all [31 historical dispositions](../a2-rec2b/controls/README.md).
Use a new uncatalogued fixture name for a successor missing-binding control
once the real binding changes the original premise.
