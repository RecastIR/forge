# IO.1a resource qualification fixtures

These are original, standalone native reference fixtures and a small ownership
model. They do not link Forge, execute a translated guest, qualify a production
handle table, or change the current process execution restriction. Independent
Forge process occurrences may execute concurrently; the current restriction is
one active managed execution chain **per process occurrence**.

The canonical architectural decisions remain in the
[IO.1a research report](../guest-resource-architecture.md). This directory
supplies the reproducible questions, observations and limitations.

## Experiments

`capture.py` runs one native fixture and the ownership model. Every executable
has a 30-second timeout; the model uses five-second condition-variable deadlines
and the Windows child uses a five-second process wait. Failures preserve the
command, exit status, stdout and stderr in `receipt.json`; a failed assertion
does not print expected facts as though they were observed. The runner requires
the exact expected observation inventory, unique names, matching scenario IDs,
boolean success and a successful process exit. Merely printing a success word
cannot pass capture.

| ID | Question and expected observation | Native Windows fixture | Native POSIX fixture / model | Implication and limit |
| --- | --- | --- | --- | --- |
| IO-R01 | Do duplicated references share a position? Reading through the original then duplicate yields `a`, then `b`. | `DuplicateHandle` on a synchronous disk file | `dup` on an ordinary file | Handle/descriptor identity is distinct from open-instance position. No overlapped-I/O qualification. |
| IO-R02 | Can independent opens identify the same file and have different positions? First reads return `a`; original stays at offset 2. | Compare volume serial + file index | Compare device + inode | Filesystem identity is not open-instance identity. No hard-link, replacement or remote-filesystem stability claim. |
| IO-R03 | Does closing the original invalidate a duplicate? The duplicate reads `c`. | `CloseHandle` | `close` | The surviving reference controls continued access. No pending-operation cancellation assertion. |
| IO-R04 | Does a deliberately reduced duplicate enforce file rights? Read succeeds; write fails with access denied. | Duplicate with `FILE_GENERIC_READ` | Not a POSIX emulation of Windows rights | One qualified disk-file reduction; does not claim every Windows object prohibits duplication with greater rights. |
| IO-R05 | Are closed, NULL, pseudo and wrong-type references interpreted by API context? Closed/NULL lookup and `SetEvent(file)` fail; current-process pseudo-handle can be duplicated. | Real handles and current-process pseudo-handle | Not applicable | Does not call `CloseHandle` on a pseudo/invalid handle under a debugger or turn all-bits-one into a universal invalid value. |
| IO-R06 | Can equal numbers denote new resources? Observe event handle reuse over 1,024 creates; require no particular reuse count. | Bounded observational loop | `dup2` deliberately replaces a descriptor number while a duplicate retains the original open description | Windows reuse timing is not a contract; POSIX replacement is not evidence of Windows allocation policy. |
| IO-R07 | Can a mapping survive handle closure? `abcd` remains readable after all originating file handles and the Windows mapping handle close. | `CreateFileMapping` / `MapViewOfFile` | `mmap` / `close` | View lifetime is separate. No Forge file backing, writeback, truncation, sharing, or mapping-rights qualification. |
| IO-R08 | What controls pipe EOF? An empty pipe remains connected while a duplicate writer exists; EOF/broken pipe appears after its final close. | `CreatePipe`, `PeekNamedPipe`, `ReadFile` | `pipe`, nonblocking `read` | Endpoint references matter. No asynchronous pipe engine or message-pipe qualification. |
| IO-R09 | Which descriptor flags are shared? `O_NONBLOCK` propagates through the duplicated open description; `FD_CLOEXEC` remains local. | Not applicable | `dup`, `fcntl` | Duplicating an embedding descriptor protects its number from closure but does not isolate shared status or position. |
| IO-R10 | Does event state survive closure of an original handle? Set and zero-time wait on a surviving duplicate succeed. | Manual-reset unnamed event | Not applicable | No wait-close race is executed. Closing a handle during a pending Windows wait is undefined. |
| IO-R11 | Which API owns closure after CRT conversion? `fclose` closes the supplied underlying reference; a duplicate survives and later closes independently. | `/MD` UCRT: `_open_osfhandle`, borrowed `_get_osfhandle`, `_dup`, `_fdopen`, `fclose`, `_close` | Native `fdopen`, `dup`, `fclose` | Windows result is specific to recorded UCRT/compiler/OS. No MSVCRT, cross-CRT occurrence, text-mode or buffering-equivalence claim. |
| IO-R12 | Are native resources retired on child exit while writes remain committed? Child intentionally omits close and exits 37; parent reads the written byte. | Reopen succeeds after child's exclusive-share open is retired | `fork`, `_exit`, `waitpid`, reopen | Windows exclusive-open release is observable. POSIX checks committed effect and OS child retirement, not a descriptor leak census. Neither proves Forge terminal ordering. |
| IO-R13 | Does the correct socket family own closure? `closesocket` succeeds for an unconnected Winsock socket; the following numeric-value query is recorded without requiring a particular result. A native duplicate remains live until final close. | `closesocket`, then observational `getsockopt`; no assumption that the retired number remains invalid | `AF_UNIX` `socketpair`, `dup`, final `close` and EOF | Windows allows immediate socket-number reuse, including provider activity outside the fixture's allocation sequence. This does not use `CloseHandle(socket)` as a portable contract, race close with another call, test TCP state, or qualify pending completions. |
| IO-R14 | Are failed acquisition and unpublished ownership bounded? Failed duplicate preserves source without `DUPLICATE_CLOSE_SOURCE`; descriptor exhaustion recovers after closing acquisitions; rejected model publication destroys once. | Invalid target-process duplication, no destructive-transfer flag | Temporarily lower `RLIMIT_NOFILE`, acquire until `EMFILE`, close acquisitions, restore limit, retry; close staged unpublished duplicate; model rejection | No Windows handle-exhaustion experiment. This does not override `DUPLICATE_CLOSE_SOURCE` effects on failure or prove Forge rollback paths. |
| IO-R15 | Does retaining an object and authority snapshot prevent identifier reassociation? A synchronized worker retains the old object/read-only rights while a slot is replaced; old object dies after worker release. | Portable C++ model only | Same model, plus logical negative control resolving the raw slot to the replacement | Demonstrates a minimum lifetime distinction, not the performance, completeness or selection of a production `shared_ptr` design. No UAF is intentionally executed. |

The two fixtures cover different native APIs. Identical scenario IDs identify a
question; they do not imply identical observable semantics. In particular,
`ERROR_BROKEN_PIPE` and a zero-byte POSIX read both establish the tested final
writer condition, but are retained as different observations.

## Recorded results

The successful Windows, Darwin and Linux captures below tested the committed producer
revision **`80fda348d65009ccc80e17779408183e2ecdd51e`** on 2026-12-07. The source
audit baseline remains `9f19919e39b1c236339aaa8182a42477f34cd2a6`.
[`captures.json`](captures.json) is the canonical ledger of receipt hashes,
capture revisions and hosted run, job and artifact identities. These are
observations of the standalone fixtures at their recorded revision; they do not
qualify a later Forge runtime implementation.

Earlier schema-v1 successes at `b25ea30b18134c3f2c28824c7eedcf48c3ac6614`
remain available as [Windows](evidence/windows.json),
[Linux normal](evidence/linux-release.json), and
[Linux sanitizer](evidence/linux-sanitize.json) receipts. The corrected v2
producer was recaptured instead of relabeling those historical results.

| Capture | Recorded native profile | Result and retained evidence |
| --- | --- | --- |
| Windows reference | Windows Server 2022 Datacenter, AMD64, build `20348.5870`; runner image `win22` / `20261129.381.1`; MSVC `19.44.35230`, VC tools `14.44.35207`, Windows SDK `10.0.26100.0` | **Passed: 13 native observations and 3 model observations.** [Receipt](evidence/windows-v2.json), [run 47914359525 / job 146960075584](https://github.com/RecastIR/forge/actions/runs/47914359525/job/146960075584). |
| Darwin ARM64 normal | macOS `26.7.2` build `25G332`, Darwin `25.6.0`; actual page size 16,384 bytes; runner image `macos26` / `20261130.0538.1`; Xcode `26.6` build `17F113`, Apple clang `21.0.0` (`clang-2100.1.1.101`), SDK `26.5` build `25F70`; `-O2` | **Passed: 11 native observations and 3 model observations.** [Receipt](evidence/darwin-release.json), [host record](evidence/darwin-host.json), [run 47914359799 / job 146962370742](https://github.com/RecastIR/forge/actions/runs/47914359799/job/146962370742). |
| Darwin ARM64 ASan/UBSan | Same Darwin/compiler/SDK profile; `-O1 -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer`; `UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1`, empty ASan/LSan option overrides | **Passed: the same 14 observations with the two fixture translation units instrumented.** [Receipt](evidence/darwin-sanitize.json). This is exercised-path memory instrumentation, not a resource leak census. |
| Linux portability | Linux `6.18.64`, x86_64, actual page size 4,096 bytes; GCC/G++ `14.2.0` (Debian `14.2.0-19`); Python `3.12.16`; `-O2` | **Passed: 11 native observations and 3 model observations.** [Receipt](evidence/linux-release-v2.json). |
| Linux ASan/UBSan | Same Linux/compiler profile; `-O1 -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer`; `ASAN_OPTIONS=detect_leaks=0`, `UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1` | **Passed: the same 14 observations with the two fixture translation units instrumented.** [Receipt](evidence/linux-sanitize-v2.json). No leak-detection result is claimed. |

The Windows fixture loaded `C:\Windows\System32\ucrtbase.dll`, version
`10.0.20348.5756`, with SHA-256
`d06d0a421398fb663c6c49586e09774143460fdb1dce489aa9844846b9398555`.
The `/MD` build and actual loaded-module identity are both recorded; this is a
UCRT observation, not qualification of every Windows CRT family.
[Windows receipt](evidence/windows-v2.json)

### Observed scenario outcomes

All applicable rows below passed their recorded assertions. The handle/socket
reuse rows are characterization observations: their particular numeric outcomes
are not required on another run. Each platform's raw JSON lines and exit status
remain in its receipt; the following table is a readable projection of those
records, not a substitute for them.
[Windows](evidence/windows-v2.json) · [Darwin normal](evidence/darwin-release.json) ·
[Darwin sanitizer](evidence/darwin-sanitize.json) · [Linux normal](evidence/linux-release-v2.json) ·
[Linux sanitizer](evidence/linux-sanitize-v2.json)

| ID | Observed Windows result | Observed Darwin and Linux results, normal and sanitizer |
| --- | --- | --- |
| IO-R01 | Original read returned `a`; duplicate read returned `b`. | Same byte sequence through duplicated descriptors. |
| IO-R02 | Independent open identified the same filesystem object, read `a`, and did not change the original open's position of 2. | Same filesystem identity; independent position 1, original shared position 2. |
| IO-R03 | Closing the original left the duplicate able to read `c`. | Surviving duplicate also read `c`. |
| IO-R04 | Reduced-rights duplicate read successfully; its write failed with error 5 (`ERROR_ACCESS_DENIED`). | Not applicable: the POSIX fixture does not emulate Windows access masks. |
| IO-R05 | Closed and NULL handles and the file passed to `SetEvent` failed with error 6 (`ERROR_INVALID_HANDLE`); the process pseudo-handle was valid in its documented context. | Not applicable. |
| IO-R06 | All 1,024 event creations reused the observed numeric value. The fixture required **no particular reuse count**. | Forced `dup2` replacement made the reused descriptor read `B`; the retained original reference still read `A`. |
| IO-R07 | View remained readable after both the file handle and mapping handle closed. | Mapping remained readable after the last originating descriptor closed. |
| IO-R08 | Pipe was connected and empty while the duplicate writer lived; final writer close produced error 109 (`ERROR_BROKEN_PIPE`). | Empty read would block while a writer lived; final writer close produced EOF. |
| IO-R09 | Not applicable. | Duplicated descriptors shared `O_NONBLOCK`; they did not share `FD_CLOEXEC`. |
| IO-R10 | Surviving event duplicate could be signaled and observed signaled. | Not applicable. |
| IO-R11 | `_get_osfhandle` returned the borrowed original handle; `fclose` closed that handle; `_dup` survived; `_close` closed the duplicate's handle. | `fclose` closed the supplied `fdopen` descriptor; a duplicate survived and read the flushed byte. |
| IO-R12 | Child exited 37, its exclusive open was released, and its committed byte remained readable. | Child exited 37 and its committed byte remained readable after native process retirement. |
| IO-R13 | `closesocket` succeeded. The subsequent observational query returned `-1` / error 10038 (`WSAENOTSOCK`); that reuse-sensitive query outcome was **not an assertion**. | A duplicated socket remained usable; final close delivered EOF to its peer. |
| IO-R14 | Duplication with an invalid target process failed with error 87 (`ERROR_INVALID_PARAMETER`) and left the source valid. The model destroyed rejected unpublished ownership once. | Real `EMFILE` exhaustion was followed by cleanup and successful retry; the staged duplicate closed. The model also destroyed rejected unpublished ownership once. |
| IO-R15 | Model retained original identity and authority across slot replacement, then destroyed the old object after operation release. Logical raw-ID control detected reassociation without undefined memory access. | Same retained-reference and raw-ID model assertions passed in all four Darwin/Linux profiles; publication rollback is recorded separately under IO-R14. |

The model results do not establish native Windows asynchronous lifetime,
cancellation or concurrent guest semantics. IO-R14 does not establish Windows
handle-exhaustion behavior, and the source-preserving duplication case does not
use `DUPLICATE_CLOSE_SOURCE`.

### Darwin qualification and scope

Both Darwin profiles completed at the exact producer revision above. Each
recorded `sysctl.proc_translated=0`; `lipo` identified both compiled executables
as `arm64`. The SDK-path probe and both `-isysroot` operands agree. Normal and
sanitizer observations were identical to each other and to the corresponding
Linux fixture observations; those are independent captures, not a substitution
of Linux results for Darwin evidence.

The ordinary `macos-dev` allocation supplied these two captures. Temporary
active workflow steps were removed after retaining the receipts; reproduction
recipes remain in [darwin-ci-steps.yml](darwin-ci-steps.yml) and
[windows-ci.yml](windows-ci.yml). Artifact ZIP bytes were checked against their
recorded GitHub SHA-256 digests when downloaded, then receipt bytes were retained
without rewriting their raw output.
Windows receipts retain their original CRLF line endings. Directory-local Git
attributes prevent newline conversion of evidence JSON and recognize those line
endings while retaining ordinary whitespace checks; their recorded hashes must
continue to match the original downloaded bytes.

This closes the native-reference obligation IO-V01 for the bounded scenarios
actually listed above. It does not close the future-consumer obligations
IO-V02–IO-V12 or qualify a Forge implementation of the proposed handle table.

### Preserved failed attempts

The failures are retained beside the successful captures; a retry does not
rewrite their outcome.

| Attempt | Observed failure and correction | Evidence treatment |
| --- | --- | --- |
| Windows preflight at `a253aa7c2a7edff1034f9cfa3c9f3b1e698efb55`, [run 47909504248](https://github.com/RecastIR/forge/actions/runs/47909504248) | Checkout converted all six producer/helper files from LF to CRLF. The first producer also recorded four source paths with Windows separators. The source-integrity guard rejected the capture before fixture compilation or execution. The correction disabled checkout conversion and recorded canonical Git paths with `as_posix()`. | [Rejected receipt](evidence/windows-rejected.json), under `rejected_captures`. Validation checks every historical LF-to-CRLF digest, normalizes path spelling only for this diagnosed rejection, checks collisions and the exact raw dirty-path list, and establishes that no fixture ran. It is never a qualified observation or applicability subject. |
| Windows compilation at `7c31b61fe1841988121960b59ad195b116302c8e`, [run 47909966545](https://github.com/RecastIR/forge/actions/runs/47909966545) | MSVC stopped with C4701, reporting `independent_identity` as potentially uninitialized. Explicit initialization of Win32 output structures corrected the fixture while preserving `/W4 /WX` and the semantic assertions. The subsequent `b25ea30b...` capture passed. | [Failed compilation receipt](evidence/windows-compile-failed.json), with raw compiler stdout, exit code 2 and zero observations. Historical validation preserves this as a failed committed-source attempt. |
| Darwin normal and sanitizer compilation at `b25ea30b18134c3f2c28824c7eedcf48c3ac6614`, [run 47910292255 / job 146947626281](https://github.com/RecastIR/forge/actions/runs/47910292255/job/146947626281) | The explicit Apple Clang executable was invoked without an SDK sysroot; both compiles stopped at `errno.h` with "file not found". This was a fixture build failure before any resource observation. Producer revision `80fda348d65009ccc80e17779408183e2ecdd51e` introduces schema v2, recording the SDK-path lookup and passing that exact path with `-isysroot` to both Darwin compiles. | [Normal failure](evidence/darwin-release-compile-failed.json), [sanitizer failure](evidence/darwin-sanitize-compile-failed.json), and ancillary [host record](evidence/darwin-failed-host.json). Both failed committed-source attempts remain failed; their original v1 command profiles are not retroactively changed. |

The separate [Linux development LeakSanitizer diagnostic](evidence/linux-development-lsan-failed.json)
records the environment's fatal LSan report that it cannot operate under ptrace.
Its producer files were uncommitted, so it is retained as a development
diagnostic outside the qualified capture ledger, not as historical qualification
or an applicability observation. The later committed Linux ASan/UBSan capture
explicitly records `detect_leaks=0`; it exercises instrumented memory accesses
without claiming leak detection or hiding the earlier failed attempt.

## Reproduction

### Repository checks kept separate from reference qualification

The following checks exercise the existing Forge sources or this research
package. Production sources remain identical to the audited baseline. They do
not turn the standalone native fixtures into translated-guest differential
tests.

| Check | Command / result |
| --- | --- |
| Linux runtime-only configuration and build | `cmake -S . -B build/tmp/io1a-runtime -DFORGE_RUNTIME_ONLY=ON -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON`, then `cmake --build build/tmp/io1a-runtime --target runtime_contract runtime_process_admission runtime_sleep_adapter runtime_c_smoke --parallel 4`: **passed** with GCC 14.2 and CMake 3.31.6. |
| Existing runtime CTests | `ctest --test-dir build/tmp/io1a-runtime --output-on-failure -R '^(runtime_contract\|runtime_process_admission\|runtime_sleep_adapter\|runtime_c_smoke)$'`: **4/4 passed**. Linux does not exercise the Darwin-only branches identified in the source audit. |
| Existing native Darwin Dev suite | **50/50 CTests passed** in the native-test step of [run 47910292255 / macos-dev job 146947626281](https://github.com/RecastIR/forge/actions/runs/47910292255/job/146947626281), before the separate research compilations failed. That step's result does not make the whole job successful. |
| Whole-tree formatting | `cmake -DFORGE_RUNTIME_ONLY=ON -DACTION=format-check -P cmake/quality.cmake`, with clang-format 23.1.5 on PATH: **passed**. The direct local `make format-check` entry could not configure without the full pinned LLVM installation. |
| Isolated fixture formatting | clang-format 23.1.5 `--dry-run --Werror` over `windows.c`, `posix.c` and `retention.cpp`: **passed**. These research files are outside the ordinary production-source inventory, so this check is explicit. |
| Static analysis and presets | Local `make lint` could not configure the unprovisioned lint preset. Provisioned macOS `make lint` and the Release/Xcode preset checks **passed** in [run 47910292255 / macos-presets job 146946606948](https://github.com/RecastIR/forge/actions/runs/47910292255/job/146946606948) at research head `b25ea30b18134c3f2c28824c7eedcf48c3ac6614`. |
| Research package | Python syntax, retained JSON syntax, relative documentation links, recipe YAML syntax and `git diff --check`: **passed**. Historical validation and its corruption controls are described below. |

The ordinary CI capture run is not a passing repository-wide result:
[run 47910292255 / windows-fixtures job 146945941510](https://github.com/RecastIR/forge/actions/runs/47910292255/job/146945941510)
recorded 163/164 Wine references passing, with a Windows loader startup failure
`0x0000054f` for `memory/widths [release]`. That job executes existing production
fixtures; the separate IO.1a Windows run passed. Subsequent checks on the final
documentation-only head are reported on [PR #61](https://github.com/RecastIR/forge/pull/61).

### Native capture commands

Start from a committed research revision and use a new output directory for each
capture. `--expected-revision` must be that complete 40-character revision. The
receipt records the actual operating system, architecture, compiler output, SDK
where relevant, build flags, binary hashes, raw results and source SHA-256s. The
Windows fixture records the path of **the UCRT it actually loaded**; capture
hashes that file and reads its version using the existing research helper.

On a native Darwin ARM64 host:

```sh
python3 -B docs/research/guest-resource-qualification/capture.py \
  --expect-platform darwin --expected-revision "$SOURCE_REVISION" \
  --output build/tmp/io1a-darwin-release
python3 -B docs/research/guest-resource-qualification/capture.py \
  --expect-platform darwin --expected-revision "$SOURCE_REVISION" \
  --output build/tmp/io1a-darwin-sanitize --sanitize
```

Capture checks ARM64 both in the Python process and with `lipo` on the two native
executables, rejects Rosetta, and records the actual page size and SDK version.
Schema v2 also records `xcrun --sdk macosx --show-sdk-path` and passes that exact
SDK directory to both compiler invocations using `-isysroot`.
The regular profile uses `-O2`; the sanitizer profile uses `-O1`, ASan and UBSan,
nonrecovering sanitizer failures and frame pointers. Both original translation
units are instrumented and exercised; Forge and native system libraries are not.
Effective ASan/LSan/UBSan options appear in every sanitizer receipt. Sanitizer
success alone is not a resource leak census.

On native Windows x64, first select the Visual Studio x64 developer environment
(`vcvars64.bat`), then run:

```powershell
python -B docs/research/guest-resource-qualification/capture.py `
  --expect-platform windows --expected-revision $env:SOURCE_REVISION `
  --output build/tmp/io1a-windows
```

This uses MSVC `/W4 /WX /O2 /MD`, C11 for the API fixture and C++20 for the lifetime
model. The captured executable must be AMD64 PE32+. This profile makes no Windows
sanitizer claim. A later Windows release, CRT binary or compiler is a new native
profile and needs its own receipt; a runner label alone is not a pinned semantic
profile.

For a Linux portability check, use `--expect-platform linux`. Linux results
must remain labeled Linux, even when all POSIX assertions pass. The same source
can run on a different native host, but that does not replace Darwin evidence.

During local development only, `--allow-dirty` permits producer files which are
not yet committed. The receipt lists them and reports
`passed-uncommitted-development`; it cannot claim exact committed-source
qualification. A failed capture remains `failed` and may not be overwritten by
a retry. For example, this execution environment's Linux LeakSanitizer failed
because it runs under ptrace. A separate explicitly labeled ASan/UBSan run with
`ASAN_OPTIONS=detect_leaks=0` can test exercised memory accesses, but provides no
leak-detection evidence and does not erase that failed attempt.

## Historical integrity and applicability

Use the retained receipts and the Git history containing their recorded
revisions. These commands do not download artifacts or execute native binaries:

```sh
python3 -B docs/research/guest-resource-qualification/validate.py \
  historical --self-check
python3 -B docs/research/guest-resource-qualification/validate.py \
  historical --require-native --self-check
python3 -B docs/research/guest-resource-qualification/validate.py \
  applicability --revision HEAD
```

The first command validates historical integrity. A valid recorded failure
remains a failure in the output; passing integrity does not turn it into a
successful experiment. The second additionally requires passing native Windows,
Darwin normal and Darwin sanitizer profiles. The retained corpus satisfies that
requirement. The third
compares the recorded producer/helper identities with the requested revision;
commit work before comparing `HEAD`. It reports `unchanged`, `changed` or
`unknown`, separately from every capture's original outcome. A later unchanged
source scope does not establish new execution evidence or current Forge runtime
qualification. On the evidence-publication revision, the five v2 profiles from
`80fda348d65009ccc80e17779408183e2ecdd51e` have unchanged producer/helper scope;
earlier v1 attempts report changed scope because the capture harness was corrected.

`historical --require-native --self-check` passed with eight successful
schema/platform/instrumentation profiles. Six Windows/Linux profiles each
detected ten controls; the two Darwin v2 profiles each detected fourteen.
Historical failures remained failed, and the checkout rejection remained
excluded from qualification and applicability.

Exit 0 means the requested integrity operation passed. Exit 1 identifies
contradictory evidence or an unsatisfied requested qualification requirement.
Exit 2 identifies missing evidence/history or an unknown applicability result.
For shallow checkouts, fetch the exact ledger revisions or use
`--history /path/to/complete/forge`; historical checks never substitute current
working-tree files for missing Git objects.

The validator checks the receipt digest, source scope and exact historical Git
bytes, audited-baseline ancestry, recorded producer baseline/inventories,
workflow head and job binding, native architecture, compiler and runtime
profiles, and raw-versus-normalized observations. Complete compile commands are
checked, including full source paths, compiler identity probes, every flag and
library token, output/execution paths and architecture-probe inputs. A later
`-fno-sanitize=all` argument therefore cannot pass merely because an earlier
sanitizer flag is present.

The ten common `--self-check` controls alter in-memory copies of a valid receipt
and recompute its outer digest. They must reject a schema differing from its
historical producer, a wrong requested revision, changed
source digest, missing normalized row, duplicate raw rows, a failed process
misreported as success, an unrecorded full source path, a compiler disconnected
from its identity probe, and a later sanitizer-disabling override. A separate
missing-receipt control must classify the evidence as incomplete. These controls
test evidence rejection; they are not additional resource-semantic experiments.
For Darwin v2, four more controls remove the sysroot, disconnect its compiler
operand from the lookup, alter the normalized SDK path, or inject multiple SDK
lookup lines. The command selects one successful receipt per schema, native
system and instrumentation profile, reporting per-capture `self_checks` and the
deduplicated aggregate `negative_controls_detected`.

The receipt cannot choose its own historical command rules. Validation reads
the schema declared in the hash-checked producer AST and requires receipt
equality before selecting the exact v1 or v2 profile. Earlier v1 Windows,
Linux and Darwin failures continue to use their original command contracts.

Run/job/artifact metadata bind a retained receipt to the recorded hosted capture;
the ledger distinguishes the tested branch head from a synthetic pull-request
merge SHA. Offline validation checks those recorded relationships. It does not
independently authenticate that GitHub executed the claimed steps, download or
rehash expired artifacts, or verify native binary bytes that have not been
retained. Binary hashes, environment details and raw command output remain
available in the receipts for inspection.

## Evidence boundaries

The runner uses [`History`](../evidence_revisions.py) to bind each producer and
helper to its recorded revision. Retained evidence must also be checked for
capture ancestry, workflow/head binding and later applicability through the
shared [research evidence mechanism](../evidence-revisions.md). Working-tree
hashes alone are insufficient for a historical qualification claim.

Windows is the reference for Windows contracts; Darwin supplies observations
of native host mechanisms; the C++ model supplies evidence only for its explicit
ownership scenario. Source-audited Forge tests are separate implementation
evidence and must not be described as executed by this harness. Native future
consumers still need synchronous/overlapped profiles, cancellation/draining,
memory authority, policy, resource-specific close behavior and concurrency
qualification.

In particular, this corpus does not test Windows asynchronous retention,
IOCP/APCs, mutex abandonment, inheritance/cross-process duplication, adversarial
filesystem replacement, stale guest memory access, guest execution admission,
or an actual Forge handle table. Those remain named verification obligations in
the main report. The negative model control demonstrates reassociation without
intentionally dereferencing freed storage or asking the native OS to define
undefined behavior.
