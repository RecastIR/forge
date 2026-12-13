# Returning-service effects and the legacy comparison

The [runtime contract](../../../runtime-architecture.md#returning-service-effects)
includes the errno amendment accepted for A2.CRT.1b. A2.CRT.1c accepted
the implementation and its declaration for managed execution at
`7c949ee04479f457a87716c8d2975cf1d6be36f3`. Compiler consumption and
saved-pointer recovery require separate authorization.

## Accepted architecture

[ServiceBinding](../../../../runtime/include/forge/service_signature.h)
owns one trailing field. All 43 earlier entries remain `Unknown`, including
`strcmp`. No preservation follows from argument direction, an export name
or a successful observation. For example, [CRT streams](../../../../runtime/src/compat/crt/standard_streams.cpp)
can set errno independently of their buffers. The existing
[group analysis](../../../../compiler/src/lift/group_analysis.cpp) runs
after recovery and cannot justify a discovery rule.

* `ReadOnlyInputs` requires instance scope and nonoptional checked input
  strings. It excludes every guest write including errno.
* `ReadOnlyInputsExceptErrno` requires process scope and checked nullable
  input strings. It permits a write only to the calling occurrence’s
  exact four-byte mapped errno cell.
* Both allow reads only within declared input extents. They preserve
  LastError and exclude mapping, permission, backing, realization and
  stack-mark changes. Neither allows pointer escape, callbacks or
  registration, deferred work, guest allocation or guest synchronization.
  Both apply to **every successful bridge return** that resumes the guest,
  including a CRT error. Unknown, unresolved, refused, faulting and
  terminal paths supply no such evidence.

`bind` checks the typed prototype. `withReturningEffects` requires explicit
opt-in and rechecks `ServiceBinding::error()`. Both declarations require
fixed Windows x64, returning control, no callback or process-storage
result, an integer scalar result, preserved LastError and at least one
string. The [declaration controls](../../../../tests/unit/runtime_memory.cpp)
exercise both valid shapes, unknown enum values, mismatched scope and
nullability, direction, unchecked and fixed extents, result types, control,
callback, storage, convention and error policy. None of this verifies a
helper’s implementation.

## Null returns and mapped errno

[All three Windows null combinations](stage1/README.md#returns-faults-and-side-effects)
returned `INT_MAX` and set errno to 22. These are successful runtime
returns with EAX `0x7fffffff`. At `0x174df` this takes the nonzero branch
toward the reload. The test cannot exclude a CRT error.

**Mixed inputs are Forge policy.** After validating the invocation, a
null operand takes precedence over an unreadable peer in either position.
[Managed tests](../../../../tests/unit/runtime_process.cpp) pair null with a
freed address. The Windows rows did not test that combination. Neither a
Windows fault address nor access order follows from the four process
statuses. The two [staged cases](native/supplement.json) use the existing
probe’s null and guard offsets. The immutable producer has no spare case
span. In a later authorized campaign, insert these two singleton groups
before the optional handler groups in a separately identified derivative,
moving the handler selectors accordingly. Keep the same DLL and lifecycle
checks and raw before, return or termination records. Review the new
header, PE, decoder and ledger first. Never send these selectors to the
old binary. Preserve any contradiction and request review. No allocation
or extension of the Windows claim is proposed here.

## Implementation and helper audit

1. **Composition.** The [native declaration](../../../../runtime/include/forge/runtime.h)
   and [ABI probe](../../../../compiler/probes/native_abi.c) pass instance,
   thread, two guest VAs, I32 result and fault storage. The catalogue binds
   exactly `msvcrt.dll!_stricmp` with two nullable strings. [Registration](../../../../runtime/src/managed_process.cpp)
   already initializes process parameters and the primary thread. No
   stream, argument vector, handler or other optional resource is selected
   for this import. The function address reservation, when present, grows
   from 688 to 704 bytes. The 16-byte stride and former indices 0–42 are
   unchanged. Index 43 is appended. These are opaque identities relative
   to the reservation placed for each occurrence. No fixed VA across
   different layouts is promised.
2. **Admission.** [checkedCall](../../../../runtime/src/compat/crt/msvcrt.cpp)
   rejects missing native outputs and stages local result and detail.
   [ServiceInvocation](../../../../runtime/include/forge/service_memory.h)
   resolves the thread’s current token through
   [registration](../../../../runtime/src/core/registration.cpp). An absent
   thread, inactive token or other executing chain fails. The typed views
   borrow this stack-local context and hold integer addresses. Testing
   `absent()` never touches guest bytes.
3. **Only possible store.** `admitComparison` takes the
   [instance lock](../../../../runtime/src/core/instance.h).
   [checkPendingExecution](../../../../runtime/src/core/process.cpp)
   requires managed execution, its matching thread and active invocation,
   and no prior result. Standalone, foreign, expired or already completed
   executions cannot change errno. Under that same lock, an absent input
   assigns 22 to `owner.windows->crtErrno` and stages `INT32_MAX`. There
   is no fallible work between that assignment and the OK return. The
   other argument can alias the cell or its interior. Its overlapping
   bytes **can change**. No input-preservation guarantee applies there.
4. **Non-null loop.** After releasing the lock, `compare` reads a
   `uint8_t` on the left then right at each offset. It must read even
   identical addresses. `foldedDifference` maps ASCII A–Z to lowercase,
   widens unsigned bytes to I32 and subtracts in [−255,255]. A zero
   difference continues unless both are NUL. No unused suffix is read.
   `normalizedOrder` retains the −1/0/+1 behavior of `strcmp` and
   `strncmp`. The count limit prevents counter wrap. `GuestBuffer`
   checks remaining extent by subtraction and VA overflow before
   addition. Arithmetic faults validate the captured token first.
5. **Transfers.** `readScalar` calls
   [forge_rt_read_guest](../../../../runtime/src/core/guest_memory.cpp).
   Each `accessGuest` revalidates the live invocation, range, mappings,
   permissions, stack owner, marks and callback limits under the mutex.
   Uninitialized or saved-only stack bytes cannot be read as ordinary
   bytes. A required failing byte supplies the checked read address and
   reason. Read transfers supply only a private host destination. No
   write staging or stack-mark update runs. The empty realization stage
   needs no added capacity and [publishes no additions](../../../../runtime/src/core/address_space.cpp).
   No service path calls a LastError setter, host locale or host errno.
   The loop uses constant scratch and linear checked accesses. Per-read
   locking gives no whole-string snapshot under concurrent mutation.
6. **Publication.** Only OK copies the staged I32. Only a guest fault
   copies the fault detail. Other outcomes preserve both private slots.
   [ServiceLocation](../../../../compiler/src/lift/service_location.h)
   supplies RCX and RDX. [Lowering](../../../../compiler/src/lift/lift.cpp)
   checks status before using the result or continuing. The embedding ABI
   requires valid private outputs disjoint from guest storage and metadata.
   Generated allocas meet that condition. All borrows end synchronously.
   The bridge’s mutex, private outputs and guest CALL mechanics remain
   separate from the declared guest effects.

## The eight saved bytes

The managed occurrence owns [WindowsProcessState](../../../../runtime/src/compat/process_state.h)
and its stable `int32_t` cell. [mapParameters](../../../../runtime/src/compat/process_state.cpp)
excludes both the image and the primary stack
`[0x70000000,0x70001000)` when placing the parameter range.
`rows[errnoRow]` at parameter base + 65,536 is a four-byte read/write
view of that object. [The _errno adapter](../../../../runtime/src/compat/crt/process_heap.cpp)
returns that row’s guest start. The common TIB claim word protects
registration of three separate backing objects. It does not equate their
storage. The execution context separately owns stack bytes and marks.
The address space checks overlapping registrations and backing claims.
The [registration tests](../../../../tests/unit/runtime_address_space.cpp)
check guest ranges, distinct identities, host address, size and alignment.

The loaded process pins these objects for the active execution. Only
one guest execution chain owns the invocation. No callback or deferred
work can re-enter from this adapter. A foreign chain cannot act on the
token. Retirement removes the invocation and stack before process storage
can be reclaimed. These conclusions rely on the [backing and host
ownership contract](../../../guest-memory-architecture.md) and existing
[retirement rules](../../managed-fault-retirement-qualification.md).
Reopen for shared backing, concurrent writers, multiple guest threads or
a changed provider.

With RSP S, the [observed save](../a2-rec2b/README.md) covers
`[S+56,S+64)`, outside the push at `[S−8,S)` and home area `[S,S+32)`.
There are no stack arguments. The permitted store cannot reach those
stack bytes or their marks under the invariants above. The
[synthetic fixture](../../../../tests/fixtures/executable-stricmp.s)
checks both returning paths as data and replaces the save through a real
overlapping output as a negative control. It never dispatches through
the reload. Preservation through this one service cannot prove the
saved value, all other writes or every incoming path.
