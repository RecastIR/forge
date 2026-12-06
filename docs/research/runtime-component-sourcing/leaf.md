# Probe A: ReactOS scalar `strcmp` and its musl alternative

Supporting evidence for [RTP.1a](../runtime-component-sourcing-research.md).
Candidate IDs are `ros-strcmp` and `musl-strcmp`. The complete **incorporated
source closure for these configured builds** is in
[provenance-leaf.json](provenance-leaf.json); measurements, source hashes, exact
command arguments, execution environment and clean-replay results are in
[leaf-evidence.json](leaf-evidence.json). The
[reproducer](leaf_probe.py) is original research code, performs no downloads,
and never executes a guest PE.

## Selection and source closure

ReactOS was evaluated first at
`22fb3bb2c1d8196cf501edbb49b3814739f7b016`. Its
[`strcmp.c`][ros-strcmp] includes `string.h` and
[`tcscmp.h`][ros-body]; the latter includes `tchar.h` and supplies the complete
algorithm. The [source-selection file][ros-selection] chooses this C body for
non-i386 targets, including amd64; i386 selects an assembly implementation,
which was not incorporated or qualified here. The CRT target also links other
support libraries in the full upstream build. This experiment selects only this
leaf, not the whole CRT target.

The isolated build replaces the SDK declaration headers with two original
research headers: a `strcmp` declaration, and a narrow-character mapping
`_TCHAR = char`, `_tcscmp = strcmp`. `-nostdinc` prevents unnoticed SDK or libc
header inclusion. Each target's preprocessor dependency receipt confirms the
closure. The two upstream implementation files remain byte-for-byte unchanged;
**their build configuration and declaration headers are adapted**. No upstream
header, inline implementation, generated table or assembly is silently omitted
from the manifest. The manifest distinguishes upstream files incorporated in
code from original generated headers and source-inspected, excluded SDK/build
files.

The single direct alternative is musl v1.2.5
`0784374d561435f7c787a555aeab8ede699ed298`, using its unchanged
[`src/string/strcmp.c`][musl-strcmp] with the same experimental declaration
header. RTP.1 already compiled this algorithm with a larger system-header
closure; this probe additionally tests header-isolated builds, guarded buffer
ends, native and guest artifact identities, and a concrete ReactOS comparison.
The local source comes from the existing RTP.1 `ifduyue/musl` mirror checkout;
the original upstream remains [musl][musl-upstream], not a new implementation.

## Source/configuration result

ReactOS's narrow body subtracts plain `_TCHAR` values. Its upstream
[`tchar.h`][ros-tchar] defines the non-Unicode, non-MBCS type as `char`.
That makes signedness a material build input. The inspected
[GCC configuration][ros-gcc], [MSVC configuration][ros-msvc] and
[CRT definitions][ros-crt] contain no explicit `-funsigned-char` or `/J`
selection. This bounded inspection is **not a full stock RosBE build audit**.
The experiment deliberately builds both signed- and unsigned-char configurations
and attributes results only to those configurations.

| Configured source | Host cases | Sign / exact mismatches against unsigned-byte-difference oracle | Guarded valid-string cases |
| --- | ---: | ---: | ---: |
| ReactOS, `-fsigned-char` | 65,590 | 32,786 / 32,786 | 17 passed |
| ReactOS, `-funsigned-char` | 65,590 | 0 / 0 | 17 passed |
| musl, `-fsigned-char` | 65,590 | 0 / 0 | 17 passed |

The corpus includes all 65,536 ordered one-byte/NUL pairs, equal prefixes at nine
lengths, high-byte differences and bytes after a terminating NUL. Of the signed
ReactOS configuration's mismatches, 32,768 occur in the exhaustive one-byte
set. For example, comparing an empty string with `80 00` produces `+128` in
that configuration; the unsigned-byte-difference oracle produces `-128`.
Changing the configuration to unsigned char removes these corpus mismatches
without an implementation edit. musl makes the unsigned conversion explicitly.
These observations are not a published ReactOS-release regression claim.

The independent oracle is Python byte arithmetic, **not Windows, Wine or host
libc**. It records both sign and exact difference. Microsoft documents the
negative/zero/positive relationship for [`strcmp`][ms-strcmp]; it does not
promise a particular nonzero magnitude there. Both algorithm builds return
`-25` for `"a"` versus `"z"`. Forge's existing native `compare` implementation
normalizes nonzero results to `-1/+1`; that is source-inspected, not a new Forge
execution result. Consequently matching the oracle exactly establishes this
algorithm's observed output, not exact equivalence to every Windows CRT binary.
The subsequent hosted reference below resolves this particular return-value
question for one exact legacy Windows runtime, without changing this local
experiment's historical receipt.

The guard-page child uses Linux-owned mappings with inaccessible following
pages. Equal NUL-terminated strings end at the last readable byte, with lengths
0 through 255; unequal cases retain valid terminators. All selected native
builds pass. Invalid pointers, nonterminated strings, Windows access faults,
Darwin page behavior and Forge checks are not exercised. No sanitizers were
used for these leaf providers.

## Artifacts and stage boundaries

The native Linux ELF variants link with `-nostdlib`; inspection finds no needed
shared libraries or undefined symbols. Windows x64 provider DLLs are explicitly
defined without an entry point or automatic lifecycle, export only `strcmp`,
and link with `/nodefaultlib`. They contain no import library, compiler-rt or
libgcc code. No application's startup was removed. Compile flags and source
hashes in the evidence identify these new configured artifacts precisely.

| Artifact | File bytes | `.text` virtual bytes | Imports | Unwind entries |
| --- | ---: | ---: | ---: | ---: |
| ReactOS signed-char x64 DLL | 2,048 | 67 | 0 | 0 |
| ReactOS unsigned-char x64 DLL | 2,048 | 67 | 0 | 0 |
| musl x64 DLL | 2,048 | 64 | 0 | 0 |

The script also compiles all three sources into ARM64 Darwin Mach-O objects
without an Apple SDK. It does not link or execute them. A fourth PE DLL uses
the musl implementation but has `IMAGE_FILE_MACHINE_ARM64`; it is a real
wrong-guest-architecture example for the custom-provider walkthrough. Its
2,048-byte size or `strcmp` export cannot make it eligible for a Windows x64
guest requirement. No resolver rejection was executed because Forge has no
provider resolver.

This table describes the original local Probe A and its clean replay.

| Stage | Result and limit |
| --- | --- |
| Source inspection and configured build | Passed; pinned files and actual include closure recorded. |
| Native Linux execution | Passed as an experiment; signed ReactOS configuration fails the unsigned-byte ordering corpus as recorded above. |
| Windows x64 compilation and PE inspection | Passed; no Windows execution follows from this. |
| Darwin ARM64 object compilation | Passed; no SDK, linking, runtime or guest-ABI claim. |
| Windows and Wine reference execution | Not run by this local probe. Subsequent Windows capture is recorded separately below; no new Wine run. |
| Forge translation | Blocked / not executed: no built Forge CLI locally, and current `validateEntry` rejects DLL lifting with `ENTRY_DLL`. |
| Darwin native execution | Not run; this environment is Linux x86_64. |
| Clean replay | Passed; all host observations and all PE/ELF/Mach-O artifact hashes match in a second disposable directory. |

The first source-confirmed Forge barrier is
[`compiler/src/lift/recovery.cpp::validateEntry`](../../../compiler/src/lift/recovery.cpp).
The experiment does not report an unexecuted CLI diagnostic as an observed
translation result. Tiny file/code sizes are evidence about these declared
leaf builds only; they do not estimate full-CRT savings or performance.

## Subsequent hosted legacy Windows reference

A dedicated, temporary research workflow ran the
[Python-only reference producer](windows_reference.py) on the repository's
existing `windows-2022` host profile:
[run 47585960386, job 145880907825][windows-job], source commit
`974bdc9dc90e5314474dc10bf013d503d69b3f58`. The producer uses an absolute
`GetSystemDirectoryW` path, verifies the actual loaded DLL path and resolves
the real `strcmp` function pointer with explicit Windows x64 argument and
int32 result types. The [unchanged receipt](windows-reference.json) records
Windows Server 2022 Datacenter build `20348`, UBR `5870`, runner image
`20261129.381.1`, and legacy MSVCRT file version `7.0.20348.5756`, SHA-256
`dde047f12a6b954773284e058631d9939ed1ef1d0f853d4343c320774129ab6e`.
Python is pinned to 3.12.10 in the [workflow recipe](windows-reference-workflow.yml).
No proprietary implementation bytes or DLL artifact are retained.

**Measured Windows result:** all 65,590 cases match the expected unsigned-byte
ordering, but **64,797 exact return values differ from the unnormalized byte
difference**. This runtime returns `-1` for `"a"` versus `"z"`, `+1` for the
reverse, `-1` for an empty string versus `80 00`, and zero for equal strings.
Its complete ordered int32 return-vector digest matches an independently
computed `-1/0/+1` normalization of the unsigned-byte sequence. The recorded
input-vector digest also matches the source-probe corpus, including order.

The [comparison driver](compare_windows.py) verifies the Windows producer's
source bytes, the captured input/result digests, and all existing ELF artifact
hashes before executing any native function. Only after independently generated
normalized values match the captured Windows vector digest does it use that
sequence for per-case comparison. Results are retained in
[windows-comparison.json](windows-comparison.json).

| Linux source function compared with captured Windows returns | Raw exact mismatches | Exact mismatches after sign normalization | Normalized vector matches Windows |
| --- | ---: | ---: | --- |
| musl | 64,797 | 0 | Yes |
| ReactOS, unsigned `char` | 64,797 | 0 | Yes |
| ReactOS, signed `char` | 64,808 | 32,786 | No |

**Decision consequence:** unchanged source return values are not an exact
substitute for this legacy Windows artifact. A sign-normalizing result adapter
is supported by this return-value corpus for musl and the unsigned ReactOS
configuration. Forge's existing normalization rule is consistent with this
reference; replacing it with the raw musl difference would lose that agreement.
The experiment does not execute Forge's adapter, the configured provider DLLs
on Windows, or any translated provider on Darwin. It establishes neither
cross-version exact behavior nor access/fault equivalence.

The Windows capture records the script's **CRLF checkout bytes**. The Linux
comparison records both its local LF hash and the specifically derived
LF-to-CRLF hash, and verifies that the latter matches the original receipt.
The source was unchanged; no receipt or historical stage status was rewritten
to hide this representation difference. Existing production workflow commands,
fixture expectations and regression gates remain unchanged.

## Provenance and licensing decision

ReactOS's [README][ros-readme] expressly points to GPL 2.0, and
[COPYING][ros-license] contains that text plus a final runtime-linking exception.
Those grants must be considered; the lack of an individual header is not proof
that the file is unlicensed. Conversely, the existence of `COPYING.LIB` does not
designate this pair LGPL, and the mixed Wine provenance described in the
[CRT README][ros-crt-readme] does not establish this algorithm's origin.
The bounded history follows the header's [2007 move][ros-move] to an
[earlier file-addition commit][ros-add], without identifying a separate original
upstream or a more specific grant. SDK `tchar.h` carries a public-domain
MinGW-origin notice, but it is excluded from the experimental build and cannot
license the algorithm body by association.

**Confirmed text:** GPLv2 project statement, the ReactOS runtime-linking
exception, no individual grant in the two algorithm files, and the distinct
MinGW header notice. **Engineering assessment:** do not equate the exception
with permission to relicense extracted code or assume it resolves arbitrary
static/AOT fusion. **Project recommendation:** defer `ros-strcmp` as the default
sourcing choice pending component origin/grant and exact integration-form
review. **Legal question:** how the exception and applicable grants cover
extraction, separate native libraries and derived translated combinations.
This is neither blanket approval nor blanket prohibition of ReactOS reuse.

musl's pinned [COPYRIGHT][musl-license] explicitly applies MIT terms to original
files without per-file notices, which includes this selected `strcmp` body.
Its reviewed MIT route requires retention of copyright, permission and warranty
notices in distributed substantial copies; it does not add corresponding-source
or relinking obligations. The public-header exception is not needed and must
not be misapplied to this implementation file. Source incorporation, a separate
library, a translated component and a completed port all retain this source's
notice requirement; other input/dependency terms still need their own review.
Local use and redistribution remain separate decisions. No provider artifact
or third-party implementation source is distributed in this research PR.

## Coherent boundary and next qualification

These selected bodies have no allocations, FILE/fd tables, mutable globals,
callbacks, TLS, locale, NLS, errno, FP state, TEB/PEB access or automatic
initialization. The complete substitution unit is one byte-string comparison
operation plus its access/result contract. No shared CRT state must move merely
to reuse this algorithm. Its stable functional core is ordinal byte comparison;
exact return bits, fault/access behavior and optimized code can differ by
runtime artifact. No new OS profile can be inferred from an export name,
PE version field, ReactOS compatibility goal or successful compilation.

A native adapter remains trusted host code. It may not dereference a numeric
guest VA as a host pointer. It must use the canonical Forge memory authority
and a qualified borrowing/access strategy; checks on translated guest loads
do not sandbox native adapter accesses. Whole-string pre-copying is also not
automatically equivalent: reading beyond the first unequal byte can introduce
an access fault the comparison would never reach. A safe bounded native borrow
or checked traversal requires its own access/fault qualification. The current
checked adapter remains the baseline while that choice is investigated.

**Recommend `musl-strcmp`: qualify next in RTP.2a.** It has explicit unsigned-byte
behavior, a smaller header/dependency adaptation and a clearer source grant.
The fresh Windows receipt establishes return-value evidence for one exact
legacy CRT and requires result normalization for this proposed substitution.
The next acceptance boundary is baseline/O2 guest/native execution using that
profile, with bounded memory access/fault cases and any further runtime profiles
qualified separately. The guest DLL route additionally needs multi-image
admission/binding; the native source route needs the memory boundary above.
Neither is an accepted replacement today. Reusing one small comparison loop
would remove only maintenance of that loop, while provenance, the bridge and
qualification remain Forge's work; no broad maintenance saving is claimed.

## Reproduction

Acquire the pinned source trees and LLVM-mingw archive explicitly using the
[RTP.1 toolchain recipe](../runtime-provider-bootstrap/experiments.md#reproduction).
For ReactOS, a normal checkout at the pinned commit or a verified file snapshot
with the same relative paths is sufficient: the script checks all incorporated
file hashes, not the checkout's branch name. Retain the license/build evidence
listed in the manifest when assessing a distribution; it is not needed to
execute the isolated compiler experiment.

```sh
git clone --filter=blob:none --no-checkout https://github.com/reactos/reactos.git build/tmp/rtp1a/reactos
git -C build/tmp/rtp1a/reactos checkout 22fb3bb2c1d8196cf501edbb49b3814739f7b016
python3 docs/research/runtime-component-sourcing/leaf_probe.py \
  --reactos build/tmp/rtp1a/reactos \
  --musl /absolute/path/to/pinned-musl \
  --toolchain /absolute/path/to/llvm-mingw-20240619-ucrt-ubuntu-20.04-x86_64 \
  --output build/tmp/rtp1a/leaf-output
```

Use a new output directory for replay. The script writes actual preprocessor
dependencies, PE/ELF/Mach-O inspection, native observations, complete command
transcripts and results beneath it. It rejects altered incorporated source
bytes, reused output directories and Python optimization that disables probe
assertions. The checked-in evidence keeps command arguments and output hashes;
full raw transcripts can be regenerated with the command above.

On Windows x64, run `windows_reference.py --output <new-json-path>` from a
checkout of the investigated source. The workflow supplies
`--expected-source-sha` to verify its explicitly checked-out PR head. The probe
rejects other operating systems, a wrong architecture, stale output receipts,
missing exports, unexpected module identity and incomplete corpora. The hosted
receipt is not regenerated by Linux reproduction. To compare freshly reproduced
and hash-matching local ELF artifacts with the retained Windows receipt:

```sh
python3 docs/research/runtime-component-sourcing/compare_windows.py \
  --artifacts build/tmp/rtp1a/leaf-output \
  --output build/tmp/rtp1a/windows-comparison-replay.json
```

### Memory and Resource Safety

CPython owns the test buffers through synchronous ctypes calls; no pointer is
retained by the leaf. Each guard test owns its mappings until the last native
call and unmaps them afterward. Provider library handles outlive calls. The
child process isolates any guard-page crash from the build driver, which treats
a nonzero exit as failure. ELF providers have no allocation or teardown owner;
the host loader owns their mappings. This establishes source-harness lifetimes,
not guest address admission, scoped Forge borrows, concurrent revocation or
Darwin execution safety.
The Windows reference similarly owns its input and metadata buffers through
synchronous calls; module handles outlive every resolved function invocation.
The comparison adapter changes only the returned integer and retains no buffer
or function pointer beyond its owning library's lifetime. No Windows fault or
provider lifecycle qualification is inferred from these calls.

[ros-strcmp]: https://github.com/reactos/reactos/blob/22fb3bb2c1d8196cf501edbb49b3814739f7b016/sdk/lib/crt/string/strcmp.c
[ros-body]: https://github.com/reactos/reactos/blob/22fb3bb2c1d8196cf501edbb49b3814739f7b016/sdk/lib/crt/string/tcscmp.h
[ros-selection]: https://github.com/reactos/reactos/blob/22fb3bb2c1d8196cf501edbb49b3814739f7b016/sdk/lib/crt/string/string.cmake
[ros-tchar]: https://github.com/reactos/reactos/blob/22fb3bb2c1d8196cf501edbb49b3814739f7b016/sdk/include/crt/tchar.h
[ros-gcc]: https://github.com/reactos/reactos/blob/22fb3bb2c1d8196cf501edbb49b3814739f7b016/sdk/cmake/gcc.cmake
[ros-msvc]: https://github.com/reactos/reactos/blob/22fb3bb2c1d8196cf501edbb49b3814739f7b016/sdk/cmake/msvc.cmake
[ros-crt]: https://github.com/reactos/reactos/blob/22fb3bb2c1d8196cf501edbb49b3814739f7b016/sdk/lib/crt/crt.cmake
[ros-readme]: https://github.com/reactos/reactos/blob/22fb3bb2c1d8196cf501edbb49b3814739f7b016/README.md
[ros-license]: https://github.com/reactos/reactos/blob/22fb3bb2c1d8196cf501edbb49b3814739f7b016/COPYING
[ros-crt-readme]: https://github.com/reactos/reactos/blob/22fb3bb2c1d8196cf501edbb49b3814739f7b016/sdk/lib/crt/README.txt
[ros-move]: https://github.com/reactos/reactos/commit/375959c2062dddb103222ff4a7fa29afc853ca74
[ros-add]: https://github.com/reactos/reactos/commit/17dd2f5904692aa457b303108c18935046249895
[musl-upstream]: https://git.musl-libc.org/cgit/musl
[musl-strcmp]: https://github.com/ifduyue/musl/blob/0784374d561435f7c787a555aeab8ede699ed298/src/string/strcmp.c
[musl-license]: https://github.com/ifduyue/musl/blob/0784374d561435f7c787a555aeab8ede699ed298/COPYRIGHT
[ms-strcmp]: https://learn.microsoft.com/en-us/cpp/c-runtime-library/reference/strcmp-wcscmp-mbscmp
[windows-job]: https://github.com/RecastIR/forge/actions/runs/47585960386/job/145880907825
