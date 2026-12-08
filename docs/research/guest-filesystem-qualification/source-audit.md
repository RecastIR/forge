# FS.1 source audit

**Source inspection, not execution qualification.** Audited `main` is
[`34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f`](https://github.com/RecastIR/forge/commit/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f).
The companion [source-audit.json](source-audit.json) records SHA-256 identities of
the inspected production/contract files at that commit. Symbol names below are
the review entry points; links pin the same revision.

IO.1a [PR 61](https://github.com/RecastIR/forge/pull/61) is merged as
`2f27727a35f56a1d9977e38c3af7a4a58bffe594`, an ancestor of the baseline. Its final
review head was `3efe5e9267f9e5207387f4faa869dd0e9e51936e`. Its IO-D01–IO-D16
recommendations, including IO-I15's acquisition/retirement composition, remain
research proposals; merging their report did not implement a handle table.
The baseline includes MEM.2a.2, EXEC.2a, CONC.1, RTP architectural work and CPU.0.
It does **not** contain IO.1b results or a guest filesystem implementation.
FS.1 consumes the supplied IO.1b task as an interface requirement. A later,
separate read-only inspection used IO.1b research head
[`a7b8dd72aa5e9e0f787724b67ce576fcf2bd82f6`](https://github.com/RecastIR/forge/blob/a7b8dd72aa5e9e0f787724b67ce576fcf2bd82f6/docs/research/guest-io-execution-architecture.md),
including its MEM copyback and public terminal-cleanup requirements. That
inspection neither advances this source audit nor claims acceptance of the
parallel proposals. No IO.1b artifact is modified.

## Guest-visible behavior

| Surface | Audited behavior and trace | Missing capability / consequence |
| --- | --- | --- |
| Import admission | [service_signature.h][S01] binds `GetStdHandle`, `WriteFile`, startup and bounded CRT services. Imports must resolve through the catalogue. | `CreateFileA/W`, `ReadFile`, `SetFilePointer[Ex]`, `GetFileSize[Ex]`, `SetEndOfFile`, `FlushFileBuffers`, `CloseHandle`, `DuplicateHandle`, deletion/rename, current-directory and find APIs have no bindings. An absent export is unsupported import admission, not a success-returning filesystem stub. |
| ABI and invocation | [console.cpp][S02] obtains `ServiceInvocation::resolveCurrent`; the catalogue specifies guest argument widths and buffer extents. Native out-result/fault pointers are checked independently of guest addresses. | Reuse these boundaries for new services; do not reinterpret a guest HANDLE or VA as a native fd/pointer. |
| Standard handle selection | `forge_rt_get_std_handle` checks a current invocation and process Windows state; selectors -10/-11/-12 index three stored values. Invalid selector returns the current Windows error convention. [S02] | There is no general ordinary-handle lookup. A later non-owning standard-selection slot must be reconciled with IO.1a, not inferred from current owning slots. |
| Handle ownership | [StandardHandles][S03] owns three optional `darwin::Descriptor` objects. `capture` duplicates available native descriptors 0/1/2, issues distinct bit-63-tagged process values, leaves unavailable streams unassigned and rolls back partially acquired owners by destruction. | Numeric fd equality is not guest identity. Current encoding is a bounded x64 convention, not a cross-width HANDLE ABI decision. No general access mask, handle-attribute table, duplicate API or close API exists. |
| Native descriptor | [Descriptor][S04] is move-only; `capture` uses `F_DUPFD_CLOEXEC`, then `fstat`/`F_GETFL`. Its destructor calls native `close` once. Native output returns `WriteProgress{count,error,inspectionFailed}` and preserves committed prefixes. | Ownership isolation is from closing the embedder's descriptor number only; offsets/status flags remain shared. This is a captured-output wrapper, not already a safe adoption/open/truncate/flush interface. Destructor close errors are not an implemented guest `CloseHandle` policy. |
| `WriteFile` | [S02] rejects non-null `OVERLAPPED`, validates nonzero input through MEM, requires/initializes the DWORD count with a checked scalar store, finds a matching standard slot, rejects stdin/non-writable descriptors, stages up to 16 KiB, writes natively, commits the count, and translates the captured native error. | This route can write to a redirected regular file but cannot open a guest path, read a file, or seek. Its validation and partial-effect ordering are current behavior to preserve, not automatic Windows proof for every future resource family. |
| Output signals | [S04] inspects regular-file size-limit/SIGXFSZ policy and pipe/socket signal conditions. It does not mutate shared descriptor flags or process signal dispositions. | New ordinary-file writes must preserve host signal policy. A regular file may still block or fail after a prefix. |
| Checked buffers | [service_memory.h][S05] checks offsets/overflow and calls `forge_rt_validate_guest`, `forge_rt_read_guest`, `forge_rt_write_guest`. [guest_memory.cpp][S06] protects checked access with the instance lock. | Validation does not create an arbitrary-duration native pointer lease. No standalone filesystem UTF-16 scanner or retained file-I/O buffer capability exists. |
| CRT streams | [LegacyFile][S07] is the explicitly laid out 48-byte legacy-MSVCRT x64 `_iobuf`, with guest VAs and a small `file` field. `CrtStandardStreams` owns the three guest-visible records and buffers; [standard_streams.cpp][S08] validates these addresses and routes bounded writes/formatting through standard handles. | The `file` field is not a general CRT descriptor table. No `_open`, `_close`, `_dup`, `_open_osfhandle`, `_get_osfhandle`, `fopen` or `fclose` guest consumer exists. Do not route guest FILE* to host `FILE*`. |
| Process scope | [WindowsProcessState][S09] owns Windows parameters, captured handles, one selected CRT occurrence's streams/errno, TLS and termination state. | No drive map, per-drive directory, guest current directory, filesystem domain, share registry or persistent Windows attributes exists. Startup command/environment strings are not filesystem path interpretation. |
| Registration and terminal cleanup | [LoadedProcess][S10] stages state before READY. `forge_rt_process_run` sets RUNNING under the lifecycle lock, runs outside it, finishes eligible CRT output, retires captured descriptors, then publishes terminal result. `process_close` refuses RUNNING. | Existing synchronous pins allow a first synchronous file consumer without async cancellation. New pending acquisition/retirement protocols are proposals for future overlap, not permission to loosen RUNNING. |
| Memory/backing | [AddressSpace][S11] owns allocation, backing and view identity. Checked accesses/retirement use core. [guest-memory-architecture.md][D01] records MEM.2a.2 storage/view boundaries and open future consumers. | No file-backed storage, mapping coherence, truncation-to-view or external-I/O retention contract is implemented. File identity must not become a second VA registry. |

## Host filesystem use is a separate pipeline

| Host consumer | What exists | Why it is not guest filesystem support |
| --- | --- | --- |
| PE input | [InputFile][S12] opens the host input once (`O_RDONLY|O_CLOEXEC|O_NONBLOCK`), obtains regular-file status and physical identity from that fd, and reads a snapshot through it. [input.cpp][S13] closes failed construction and normal ownership. | Useful pattern: bind reads and identity to the acquired capability. Its host path/LLVM `UniqueID` and snapshot semantics do not implement DOS paths, Windows access/share rules, or persistent guest file objects. |
| Dependency discovery | [dependencies.cpp][S14] resolves host DLL locations for compiler inspection. | Loader/compiler search paths do not define guest drive mappings or Windows current-directory rules. |
| Output publication | [publication.cpp][S15] coordinates host destinations for generated artifacts, with compiler diagnostics and replacement checks. | Compiler output publication and a guest `CreateFileW` have different effects and failure contracts. Reusing a blanket temporary-file/rename strategy would change file identity and hard-link behavior for truncation. |
| Startup/build tooling | [startup.cpp][S16], CMake, Python and Go tooling consume native environment/configuration and host paths. | Native `std::filesystem` calls and build temporary directories do not establish a translated program's namespace. |

## Existing validation machinery and concurrency limits

[runtime_write.cpp][T01] checks captured descriptor ownership, interruption,
partial counts and signals. [runtime_console_process.cpp][T02] checks process
capture, host redirection, wrong/foreign handles, resource exhaustion, late
registration rollback and terminal release. Its invalid-image-backing cleanup
case occurs **before** descriptor capture; use the actual later registration
failure cases for late rollback, as IO.1a's audit already records.
[runtime_process.cpp][T03] exercises independent managed occurrences, not multiple
guest threads in one address space. [runtime_process_admission.cpp][T04] supplies
focused allocation/admission failure injection. These are inspected assertions;
fresh executions are listed separately in this package's validation record.

At this baseline, one managed occurrence runs once on its admitted primary native
thread. Close rejects RUNNING; independent occurrences may execute concurrently.
The lower-level embedding ABI has its own caller lifetime obligations. Instance
mutexes protect registries/copies, not all native work or all translated execution.
Thus a filesystem domain shared by two occurrences needs synchronization even
before general guest threads are implemented. [S10], [D02], [D03]

Use the existing [historical-evidence mechanism][E01]: `History` reads recorded
Git objects; integrity, current source applicability and new qualification are
different operations. FS.1's Go orchestration retains the existing Python
revision/semantic-validation helpers where they are reusable. Producer source
identity is independent of this audit baseline. Native failures and missing
environments stay in the ledger; neither Linux execution nor the model qualifies
Darwin or a production filesystem implementation.

[S01]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/runtime/include/forge/service_signature.h
[S02]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/runtime/src/compat/win32/console.cpp
[S03]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/runtime/src/compat/win32/standard_handles.cpp
[S04]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/runtime/src/platform/darwin/io.cpp
[S05]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/runtime/include/forge/service_memory.h
[S06]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/runtime/src/core/guest_memory.cpp
[S07]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/runtime/src/compat/crt/standard_streams.h
[S08]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/runtime/src/compat/crt/standard_streams.cpp
[S09]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/runtime/src/compat/process_state.h
[S10]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/runtime/src/managed_process.cpp
[S11]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/runtime/src/core/address_space.h
[S12]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/compiler/src/pe/input.h
[S13]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/compiler/src/pe/input.cpp
[S14]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/compiler/src/pe/dependencies.cpp
[S15]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/compiler/src/output/publication.cpp
[S16]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/runtime/src/startup.cpp
[T01]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/unit/runtime_write.cpp
[T02]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/unit/runtime_console_process.cpp
[T03]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/unit/runtime_process.cpp
[T04]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/unit/runtime_process_admission.cpp
[D01]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/docs/guest-memory-architecture.md
[D02]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/docs/runtime-architecture.md
[D03]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/docs/research/concurrent-guest-execution-research.md
[E01]: ../evidence-revisions.md
