# Callback identities, effects and ownership

This is an evidence map for RTP.2b, not a callable registry or provider API.
The executable fixtures and their existing receipts remain authoritative.
No Forge guest callback was invoked in these experiments.

## Identity and calling contract

A stable fixture identity is the **source-file hash plus function name**. A
particular observation further identifies its compiled artifact and runtime
occurrence through the existing build/reference receipt. An event identifier
labels an observation; it is not a function address or a unique registration.
Duplicate registration intentionally repeats the same callable identity.

| Source | SHA-256 | Authoritative observations |
| --- | --- | --- |
| [native-harness.c](native-harness.c) | `a085206e09350c66a8fe052033cefdeda99d651d7bc86f785ee5dc86e31d4fe5` | [GCC](native-linux-gcc.json), [Clang](native-linux-clang.json); `producer_sources` and each build's artifact identity |
| [reference-fixture.c](reference-fixture.c) | `fb79b37837f6544cbc8bb96f259eedc9213d55cce42f5f2792733991f5beda99` | [Windows](windows-reference.json), [Wine](wine-reference.json), [matched native](native-reference-results.json); `inputs`, producer/build identities and per-case events |

The Windows/Wine fixture declares each registered function as
`static int __cdecl function(void)` and registers it through `_onexit_t`.
Its x64 PE producers use the Windows x64 calling contract. The native fixture
declares actual `static int function(void)` functions; its declaration shim
defines `__cdecl` as empty. Native compilation therefore uses the target's C
calling convention, not a Windows-to-native transition. The matched-native
adapter compiles the reference callback bodies under that same native shim.
All callback arguments are empty and all ordinary declared results are signed
`int` values; the component ignores those results. None is a guest VA converted
to a callable host pointer.

The native adaptation restores `_onexit_t` before calling a stored `_PVFV`.
That is valid for the actual integer-returning functions in these fixtures. The
original source's incompatible void-return invocation remains a source-safety
defect, even where ordinary execution produces the expected trace. See
[source safety](source-safety.md). These declarations do not qualify an actual
void-returning `atexit` callback cast to `_onexit_t`.

## Native ownership-fixture callbacks

`D0` and `D1` below mean the explicit **test domains** in `native-harness.c`,
not detected CRT instances. Each domain has its own allocation ownership tags,
lock state, error slot and callback trace. The normal scenarios use D0. In
`independent_domains_same_code`, D0 registers work for D1 and D1 later executes
`second`; the same function code can therefore have distinct invocation owners.
Two tables within D0 share one allocator/lock domain; two aliases to one table
share the same authoritative table object.

Every call to `record()` checks that the current domain's lock is not held and
updates that domain's trace. For this MinGW source, the running execution owns
the detached callback buffer until its final release. The execution loop retains
and reads the detached entries; it passes no slot pointer to a callback.
Callbacks may access the fixture's in-scope table objects through its globals
and borrow the current test-domain context without owning the enclosing batch.
The following table gives changes beyond the trace update. All listed callbacks
return normally in the successful native source corpus.

| Trace ID | Actual source function | Invocation domain and state effect | Outstanding obligations and result |
| --- | --- | --- | --- |
| `1` | `first` | D0; no table mutation. | Current detached batch stays live; returns 73. |
| `2` | `second` | D0, or D1 in the independent-domain case; no table mutation. | Invoking domain retains its batch; returns 73. |
| `3` | `third` | D0; used for registrations created during a callback or in another table. | Its own drain owns the selected batch; returns 73. |
| `C` | `counter` | D0; used for growth and failed-growth preservation. | Existing batch remains live for remaining entries; returns 73. |
| `4` | `register_active` | D0; registers `third` in the now-empty active table. | Outer detached buffer remains live while a second active buffer is allocated; the later drain must deliver `third` and release that new buffer. Returns 0. |
| `5` | `nested_empty` | D0; executes the same, already-detached empty table. | Inner operation owns no buffer; outer batch remains owned by outer execution. Returns 0. |
| `6` | `nested_new` | D0; registers `third`, then executes that new batch recursively. | Outer and inner buffers coexist; inner execution releases only the new buffer, then outer dispatch resumes. Returns 0. |
| `7` | `register_other` | D0; registers `third` in a separate initialized table. | Original detached and other-table active buffers have separate owners in one allocation domain; another drain releases the latter. Returns 0. |
| `8` | `register_other_domain` | Invoked under D0; temporarily selects D1 only to register `second` in the other table, then restores D0. | No lock crosses the context change. D0's outer batch cannot release D1's active allocation; D1 later drains it. Returns 0. |
| `9` | `reinitialize_detached` | D0; initializes the empty active table while its prior batch is detached. | No active allocation is overwritten in this scenario; outer batch ownership is unchanged. Returns 0. This is implementation characterization. |
| `A` | `fail_registration` | D0; injects failure of the next allocation, then attempts to register `third`. | Registration returns -1, active table remains empty, lock is released, existing detached callbacks remain deliverable. Only the test-domain error slot changes. Returns 0. |
| `B` | `nested_other` | D0; executes a different table while the original batch is active. | Both detached buffers stay live until their respective drains finish; nested release cannot retire the outer buffer. Returns 0. |
| `T` | `simulated_terminal` | D0; sets the host fixture's `terminal_signal` flag. | This function still returns 0. Unchanged upstream dispatch continues to `first`, producing `T1`; ordinary batch release follows. This is not a Forge tagged outcome or nonlocal transfer. |

The allocation ledger observes these host-owned buffers; it does not model a
second guest address space. Static callback code remains valid for each host
process lifetime. Table locals remain in scope throughout their outer and nested
calls. Failure checks and per-case live/release counts are in the native receipts.
The matched corpus's [leak-free discard negative control](native-reference-results.json)
also proves that balanced allocation counts cannot substitute for delivery of
callback `3` at the required phase.

## Matched reference callback identities

Each reference case runs in its own child process. Tables `A` and `B` use the
same runtime instance loaded by that child. Direct `ucrtbase` and API-set request
routes are identified separately; actual resolved module/file identities are
retained in the Windows/Wine receipts. Those routes are not presumed to create
two independent CRT occurrences. In matched native execution, A and B both use
test domain D0.

The source's `called()` helper increments an **event** count. IDs **7, 9 and 11
are continuation markers emitted by existing callbacks**, not additional
registered functions. The receipt field `callback_count` counts those emitted
events; it must not be interpreted as the number of distinct functions or
registrations executed.

| Event ID(s) | Actual source function | Effects between entry and return | Declared result / observed control outcome |
| --- | --- | --- | --- |
| `1` | `callback_one` | Records its event; no table mutation. | Returns 101 when invoked normally. |
| `2` | `callback_two` | Records its event; no table mutation. | Returns 102 when invoked normally. |
| `3` | `callback_three` | Records its event; may have been registered by another callback. | Returns 103 when invoked normally. |
| `4` | `callback_register` | Registers `callback_three` in A while A is executing. | Returns 104. Windows delivers `3` before `1` in the first pass; MinGW/Wine retain `3` for the later pass. |
| `5` | `callback_cross_register` | Registers `callback_three` in B while A is executing. | Returns 105. B's registrations remain the other table's responsibility until its drain. |
| `6` before, `7` after nested execution | `callback_nested_empty` | Calls execute on A recursively. Event `7` establishes that the nested execute returned to the callback. | Source returns 106 after event `7`; native MinGW/Wine complete. Windows child later reports an access violation after events `6,1,7`; the fixture does not identify the faulting internal instruction or prove the callback's final return completed. |
| `8` before, `9` after nested execution | `callback_nested_registered` | Registers `callback_three` in A, then executes A recursively. | Source returns 108 after event `9`; native MinGW/Wine complete. Windows child reports an access violation after events `8,3,1,9`; precise internal ownership/fault cause remains unobserved. |
| `10` before, `11` after nested execution | `callback_nested_other` | Executes B while A's execution remains outstanding. | Returns 110 after B's execute returns; all compared backends complete this characterization case. |
| `12` | `callback_terminal` | Calls Windows `ExitProcess(37)` after flushing event `12`. | No ordinary return is expected. Windows and Wine children exit with code 37 without the remaining callback or completion event. Matched-native execution excludes this case at entry. |

These effects are event observations, not an assertion that all reentry cases
satisfy Microsoft's documented preconditions. Primary and characterization
classification is retained per case in the existing receipts and
[comparison record](reference-comparison.json).

## What the resource evidence establishes

For matched native MinGW, the source detaches before dispatch and the reused
allocator ledger verifies ownership and release. A nested or cross-table
operation cannot release another execution's detached batch. The original
ownership fixture asserts unlocked state at each `record()` call; the matched
numeric fixture records operations and final ledger state, while the source's
unlock-before-dispatch order supplies the lock-sequencing explanation.

The Windows fixture deliberately treats the table as opaque. It observes actual
module identity, API results, callback/phase events, error slots and process
outcomes. It does **not** inspect or instrument Windows private allocations,
detached storage, lock state or internal ownership. Similar visible traces cannot
establish identical internal resources. Wine references remain independent
observations, with source interpretation stated separately.

`ExitProcess(37)` observes real reference-process termination. It establishes
neither ordinary CRT buffer release nor safe abandonment of native frames in
Forge. Conversely, the returning `T` simulation establishes that a flag alone
does not stop this native loop; it does not test actual guest terminal
propagation. A future guest adapter must retain admitted callable/signature and
runtime-instance identity, release scoped memory borrows before callback entry,
and preserve a tagged terminal outcome without executing remaining callbacks or
silently losing active/detached resource obligations. None of those future
transitions is implemented by this evidence map.
