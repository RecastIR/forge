# Returning-service effects and the legacy comparison

**Architecture accepted. No binding certified.** The owner accepted
the [catalogue design](../../../runtime-architecture.md#returning-service-effects)
at the Stage 1 authorization for revision
`775e55f045275cccb29f6f31fabe07a6dc544c97`. Production work remains on hold.
The [Windows null results](stage1/README.md#returns-faults-and-side-effects)
change the proposed application to `_stricmp`.

## Accepted architecture

Add one trailing `ReturningEffects` value to
[ServiceBinding](../../../../runtime/include/forge/service_signature.h).
Default `Unknown` means that the catalogue supplies no whole-call
preservation guarantee. Existing declarations retain their behavior.
Explicit, individually reviewed `ReadOnlyInputs` certification covers
the following **only on a successful normal return** in the admitted
execution model. Include every guest-visible result published on that
continuation, even when the result indicates a CRT error.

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

## Null returns and mapped errno

All three tested null combinations returned `INT_MAX` and set errno to
22. An exact bridge must publish both effects on a returning path. A
guest CRT error is distinct from a failed bridge call. The generated
continuation would see a successful runtime status and EAX `0x7fffffff`.
At `0x174df` this result takes the branch toward the reload. Testing
EAX for nonzero cannot exclude the error outcome.

The [managed process](../../../../runtime/src/compat/process_state.cpp)
owns a four-byte `crtErrno` cell for the primary guest thread.
[`_errno`](../../../../runtime/src/compat/crt/process_heap.cpp) exposes
its address. Updating it writes mapped guest memory. Even when the
other argument is readable it could point into that cell. A hidden
host errno variable would break guest visibility.

**Keep the two accepted meanings unchanged.** A full binding must stay
`Unknown` under them. The following are recommendations for independent
review before implementation.

1. Prefer a managed `Requirement::Process` binding that handles null
   explicitly. Declare both checked input C strings nullable in the
   [shared catalogue](../../../../runtime/include/forge/service_signature.h).
   After validating process and invocation, handle absent arguments
   before scanning. Use the occurrence's existing errno storage, preserve
   LastError, and publish `INT_MAX` on the observed null cases. Mixed
   null and unreadable inputs were untested. Review their precedence
   before claiming support. Do not silently turn all nulls into faults.
2. To recover a preservation guarantee for this full profile, the
   smallest proposed extension is a separate, individually reviewed
   returning effect within the same catalogue. Permit only declared
   input reads and a possible write to the calling occurrence's exact
   errno cell. Keep every other exclusion above. Require process scope,
   typed checked nullable inputs, LastError preservation, no callback,
   no pointer escape and no returned storage. Reject an unknown write
   target or a wider store. Require implementation review of every path,
   including null, access failure, aliasing and process retirement.
   This additional effect is **unaccepted**.
3. A narrower non-null-only profile could be considered for
   `ReadOnlyInputs` only if null is explicitly excluded from every
   continuing path by a reviewed admission rule. It would omit real
   Windows returns. Neither an input annotation nor the reference-cell
   load into RCX at `0x174c0–0x174ce` establishes that restriction here.
   Never make an exception for qrencode or for this symbol.

Require tests that read the mapped cell through `_errno`, isolate
occurrences, seed both errors, exercise repeated valid and null calls,
and distinguish an absent input from an inaccessible non-null one.
For the latter, keep checked diagnostics and unmodified result storage.
The Windows process statuses establish no guest fault address, read
order or error state after termination. Refuse unreviewed handler and
locale behavior.

## Candidate adapter and ownership audit

This audit from reference preparation describes the **non-null
comparison path only**. The instance-only binding below cannot cover
the returning null path. Apply the managed requirements above to a
full binding. No `_stricmp` binding exists in this change.

1. **ABI and composition.** Declare `forge_rt_msvcrt_stricmp` beside the
   [C byte services](../../../../runtime/include/forge/runtime.h) with an
   instance, thread token, two `uint64_t` guest addresses, native
   `int32_t *` and fault output. Add the [native ABI probe](../../../../compiler/probes/native_abi.c).
   `bind<Value::I32, byteString, byteString>` describes only the strict
   non-null case. Use reviewed nullable descriptors for the full case.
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
   validation and diagnostic rules for ordinary checked reads. The
   observed returning null path needs explicit handling before this loop.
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
   No non-null comparison path selects [mapped crtErrno](../../../../runtime/src/compat/process_state.cpp)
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
There are no stack arguments for this signature. The accepted `Unknown`
default discharges no part of the preservation proof. For an independently certified `ReadOnlyInputs`
service the whole-call guarantee would exclude writes through any alias,
including changes to marks and mapped error state.

For the proposed errno-specific effect, separately prove the live
parameter mapping and its backing disjoint from this activation's
stack bytes and marks throughout the call. Check the unique process
owner, stable address-space registration, no shared backing and no
re-entry or concurrent writer. Only that proof together with the
reviewed write bound could preserve the slot across **both** ordinary
and null returns. Unknown aliasing or effects must still invalidate
the fact. Neither proof establishes the original value or agreement
of every incoming path. No recovery change is authorized.

After approval test a full-width save of the ordinary imported address,
a supported CALL through the still-live register and a **data** read of
the slot compared with a fresh IAT load. Change the slot through an
overlapping checked output as a negative control. Do not dispatch through
the reload. Preserve all [31 historical dispositions](../a2-rec2b/controls/README.md).
Use a new uncatalogued fixture name for a successor missing-binding control
once the real binding changes the original premise.
