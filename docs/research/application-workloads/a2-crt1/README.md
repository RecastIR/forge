# A2.CRT.1 · Legacy MSVCRT byte comparison

**A2.CRT.1c hosted qualification passed.** The managed
legacy binding returns the signed difference of ASCII-folded unsigned
bytes. All 4,120 returning comparisons match the two C groups and
returning boundary cases in the [accepted Windows capture](stage1/README.md).
Null returns `INT_MAX` with errno 22. The [errno amendment](contract.md)
limits possible guest writes to the current occurrence’s four-byte cell.
A null paired with an unreadable address follows Forge’s null-first
policy and has no Windows qualification. Recovery has no new rule.

[Results and reproduction](implementation.md) · [Native receipts](native/receipts.json) ·
[Application admission](native/admission.json) · [Hosted qualification and replay](hosted/README.md)

[Reference preparation](validation.md) and the
[producer identity](evidence/producer.json) remain historical records.

## Evidence boundary

The base is integrated main `d162439b4e30b2feffe8c388c75e24e6527afcff`,
the merge of [#124](https://github.com/RecastIR/forge/pull/124).
The [A2.1 inventory](../a2-1/readiness.md) and
[A2.REC.2b investigation](../a2-rec2b/README.md) establish the need for
the exact export. A caller testing only zero cannot establish the whole
return value. A service selected by the catalogue can also be reached
from other callers.

| Subject | Specification and probe design | Stage 1 result on legacy MSVCRT |
| --- | --- | --- |
| Interface | Microsoft declares two narrow string pointers and an `int` result. Under the [x64 convention](https://learn.microsoft.com/en-us/cpp/build/x64-calling-convention), RCX and RDX carry the addresses. Observe all 32 result bits in EAX as signed. | `A` against `z` returned −25 and the reverse returned +25. Unused RAX bits have no comparison meaning. |
| Ordering | [Microsoft's comparison documentation](https://learn.microsoft.com/en-us/cpp/c-runtime-library/reference/stricmp-wcsicmp-mbsicmp-stricmp-l-wcsicmp-l-mbsicmp-l) describes ordering after lowercase conversion under LC_CTYPE. It specifies the sign. ASCII 91–96 distinguish lowercase from uppercase comparison. | All 2,058 C results matched first folded difference or common NUL. The observed range was −255 to +255. |
| Locale | [Microsoft documents C at startup](https://learn.microsoft.com/en-us/cpp/c-runtime-library/reference/setlocale-wsetlocale). The fixture enters without linked CRT startup. | Initial and explicit C agreed. Selecting English .1252 changed 272 results. |
| Validation | The current documentation describes an invalid-parameter handler for nulls, with EINVAL and a special return if execution continues. The [CRT was reorganized into the UCRT](https://learn.microsoft.com/en-us/cpp/c-runtime-library/crt-library-features). | Nulls returned with errno 22. Required inaccessible bytes gave four access-violation statuses. The handler setter was absent. |
| Side effects | A const pointer constrains ordinary source use. It cannot establish global effects. | All returns preserved LastError and the two observed windows. Only null cases changed errno. Hidden effects remain unmeasured. |

### Supplementary Wine evidence

The [pinned provider audit](../../../crt-provider-feasibility.md#inputs-and-provenance)
identifies Debian Wine 8.0~repack-4, DLL SHA-256
`3e11c9af5a4b04da3e6b6626f181233a583ce173ce74910da4aad9742fcb585f`.
The [export ledger](../../wine8-msvcrt-bindings.tsv#L811) places the code
at RVA `0x555e0`. In [upstream Wine 8](https://github.com/wine-mirror/wine/blob/wine-8.0/dlls/msvcrt/string.c#L3123-L3182)
this export shares a count-limited comparison path. Its default-locale
branch folds ASCII uppercase, ends at disagreement or NUL, and subtracts
the compared values. Plain char promotion there makes high-bit results
sensitive to compilation. The other locale path uses explicit unsigned
byte conversion. The null guard returns an error value. These source
observations supply test discriminators only. No Wine code was incorporated
and no Wine or Windows behavior was inferred from the other backend.

## Locale boundary

A fixed C profile is representable in the current closed service set.
[Process assembly](../../../../runtime/src/managed_process.cpp) selects
resources from recovered imports. [WindowsProcessState](../../../../runtime/src/compat/process_state.h)
owns the occurrence's CRT and Win32 state. Its
[parameters](../../../../runtime/src/compat/crt/crt_parameters.cpp)
prepare startup bytes and CRT cells. Copying environment strings does
not select a guest locale. Neither the state nor the supported data
exports expose an LC_CTYPE table, handle or locale switch. There is no
guest locale input to a standalone instance either.

The [catalogue](../../../../runtime/include/forge/service_signature.h)
offers no `setlocale`, `_wsetlocale`, thread locale configuration,
multibyte code-page setter, locale-specific comparison or dynamic
provider resolver. A reached unknown service prevents complete admission.
Guest callbacks remain inside this same closure. Both frozen import tables
include locale queries, including `localeconv` and `___lc_codepage_func`,
but no locale setter. Unresolved queries remain outside this binding.
An incomplete application graph cannot prove the behavior of all future
providers.

The Windows evidence supports a fixed mapping for non-null comparisons
with ASCII A–Z converted to a–z and all other byte codes unchanged.
Widen as unsigned before subtraction into signed I32. Do not consult
the host locale. The non-C control shows why locale changes must stay
excluded. Reopen the decision before admitting locale mutation,
writable conversion data, a new provider or broader callback authority.

## Handoff to A2.REC.2b.1

Release resolves the ordinary call at `0x174dd` through IAT slot
`0x253b0` with `ReadOnlyInputsExceptErrno`. The reload-dependent call
at `0x17901` still fails. Debug retains both main guards and stops at
`atoi`. These are partial static results. The
[distribution hold](../../../../tests/differential/workloads/qrencode/README.md#distribution-hold)
continues for both private images.

The implementation and effect declaration were accepted for the managed
contract in A2.CRT.1c. Final independent review remains pending on the
draft PR. A2.REC.2b.1 requires separate authorization. Before using a resolved
binding in a future proof, establish the occurrence and disjointness
invariants for that call, the full-width store, its origin, the same
live frame and slot, all intervening writes and outgoing arguments, and
agreement at every join and late edge. Invalidate on unknown effects,
unproved aliases or targets. Recheck target membership and continuation
independently. Keep the [predecessors](../a2-rec2b/controls/README.md)
and [new missing-symbol cases](native/successors.json). A data read
cannot authorize pointer dispatch or application execution.
