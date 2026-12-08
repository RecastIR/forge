# Deferred native experiment recipes

These are **unexecuted recipes**, not working Windows backend code. The declared
[configuration](config.json) keeps E2–E5 in the expected inventory. The initial
producer can run E1 only. It must never promote a recipe, static assembly or a
cross-compiled object to native success.

## E2 — Link and execute a Windows x64 product

Use a real Windows x64 reference runner, an explicitly identified Windows SDK,
the selected native linker and Forge's pinned LLVM version. First repeat E1 with
that version under a new producer contract; LLVM 19 artifacts are preliminary
mechanism evidence. Retain `clang-cl`/`lld-link` or MSVC identities, complete
command lines, SDK/runtime import identities and PE section/import inspection.

Compile a small independently authored C caller which defines
`uint64_t host0_external(uint64_t x) { return x * 2; }` and declares
`host0_sum6` with six `uint64_t` parameters. Link it with the Windows COFF object.
Two calls with arguments `1,2,3,4,5,6` must return **49**, then **91**: initial
state 7 becomes 49, then 91. Read `host0_state` after each call; it must agree.
Also validate `host0_slot` points to that native global in this **standalone
mechanism** product. This is not permission to publish native pointers to a
Forge guest.

Use normal CRT-owned startup and process termination for this bounded probe.
If a later experiment uses a custom entry point, terminate explicitly through
the selected process-exit contract. A return from a PE entry point must not be
silently treated as equivalent to process termination; CI.4 investigates that
distinction. Keep an external process deadline and retain output, exit status
and cleanup evidence. Neither successful linking nor native execution of this
handwritten IR would establish recovery, lifting or provider integration.

## E3 — Reservation, commitment, protection and aliases

Use one bounded process with a 30-second external deadline. Query native page
size and allocation granularity with `GetSystemInfo`; record both. Never assume
the guest page size equals either. For every API operation record inputs,
return, immediate meaningful error state and `VirtualQuery` observations. A
failure terminates that case after cleanup; it is not a skipped success.

### Private reservation case

1. Reserve two allocation-granularity units with `VirtualAlloc` and `MEM_RESERVE`,
   `PAGE_NOACCESS`. Verify the result is allocation-granularity aligned and the
   queried state is reserved. A null return is a capture failure.
2. Commit one native page at the reservation base with `MEM_COMMIT` and
   `PAGE_READWRITE`. Write/read a fixed byte pattern.
3. Protect the committed page with `VirtualProtect(PAGE_READONLY)`, query the
   protection and read the pattern. Do not write through read-only memory in the
   ordinary probe: recovery from native faults is a separate admitted test.
4. Restore the original protection; change/read the pattern.
5. Decommit that page with `VirtualFree(MEM_DECOMMIT)`, observe reserved state,
   recommit and observe zero initialization before rewriting.
6. Release the complete reservation using the original allocation base, size
   zero and `MEM_RELEASE`. Query the previously occupied range and record the
   result without claiming that address reuse is impossible.

Keep one owner of the reservation, record commitment separately and release it
on every exit. Native reservation/commit counters are observations, not Forge
guest commitment accounting.

### Shared-section alias case

1. Create a pagefile-backed section with `CreateFileMapping` using
   `PAGE_READWRITE` and a bounded size of two allocation-granularity units.
2. Map two read/write views of the same section offset using `MapViewOfFile`.
   Require distinct native addresses; record offset and length. Both views and
   the section handle have explicit separate owners.
3. Write a fixed pattern through view A and observe it through B. Write through
   B and observe through A. This establishes shared storage for this specimen.
4. Change one native page in A to `PAGE_READONLY`; query A and B independently.
   A write through B followed by a read through A checks that protection is a
   view property in this case. No intentionally faulting access is required.
5. Restore A's protection, unmap A, and verify B retains the content. Unmap B,
   then close the section handle exactly once. On intermediate failure clean up
   only the resources already acquired, in reverse ownership order.

This does **not** qualify arbitrary guest view offsets, overlapping guest
protection changes, `SEC_RESERVE` commitments, per-view decommit, copy-on-write,
executable aliasing or transactional replacement after partial native failure.
Those are additional cases against MEM's backing/view contracts. An API that
offers aliases does not itself implement MEM's independently owned backing,
view incarnation, logical page state or failure-atomic publication.

### Width and placement extension

In a separately declared case, constrain guest addresses to a 32-bit guest
domain while allowing native backing addresses above 4 GiB. Verify translation,
checked range arithmetic and guest-width wrapping independently. Do not make
success depend on obtaining native addresses numerically equal to guest VAs.
The current Forge runtime and this probe do not implement that extension.

## E4 — Actual Windows x64 ABI witnesses

E1's assembly can show chosen register moves, stack argument loads, spill slots
and unwind sections. Actual preservation needs a native witness. Use a small
reviewed assembly caller which owns an aligned frame and Windows shadow space,
sets distinct sentinels in the integer nonvolatile registers and the preserved
128-bit portions of XMM6–XMM15, calls the generated function, and checks the
sentinels and original stack pointer before restoring its caller's state.

Use a separate callee witness for entry-stack alignment and the exact values of
all six arguments. Check the first four integer arguments in RCX/RDX/R8/R9 and
the fifth/sixth in the correct entry-stack locations. Add an independent mixed
integer/floating-point fixture rather than assuming the integer case qualifies
XMM argument assignment, variadics, aggregates, vectorcall or return layouts.
Return values must be compared through the native ABI and with the independently
computed 49/91 sequence from E2. Retain assembly, COFF relocation and unwind
metadata; execute exception/unwind scenarios only after selecting the permitted
native exception boundary.

The witness must preserve the caller's own nonvolatile state even when reporting
a failed comparison. Do not recover by jumping across C++ lifetimes or ignoring
the Forge execution-transition protocol. E4 is a native mechanism test, not a
guest ABI or architectural-register preservation certificate.

## E5 — Three actual integration paths

Select admitted, deterministic guest fixtures and record their original PE bytes
once. Independently collect the original native Windows reference even if Forge
translation or either target fails. Then capture Windows and Darwin Forge
products through the ordinary semantic recovery/lifting path. The Windows path
does not yet exist; E5 remains blocked on HOST.2c.

Use the CPU owner's exact form, obligation, configuration, initialization,
definedness and observation contracts. Compare each target and each required
optimization configuration against the independently captured reference.
Classify original execution, recovery, lifting, native build, target execution,
timeout and mismatch separately. Return values alone cannot establish flags,
non-destination registers, memory, thread state or partial effects. No reference
or target success compensates for another required path's failure or absence.

These recipes introduce no new CPU qualification ledger. Applicable future
execution evidence belongs in the existing instruction qualification owner
contracts; this directory retains only HOST mechanism evidence.
