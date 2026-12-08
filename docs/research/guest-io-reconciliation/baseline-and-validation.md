# IO.2a baseline, source applicability and validation

This is the evidence record for the [canonical I/O recommendation](../../guest-io-architecture.md), not a replacement for any historical investigation. The recommendation remains pending maintainer acceptance. Source inspection, historical native observations, logical model results and future production qualification are different evidence classes throughout this record.

## Reconciliation baseline and dependency status

The reconciliation starts from `main` at **`d506ded76d20c8575bbf78373a9eb147659e0770`**, fetched on December 8, 2026. This is the merged NET.1/NET.1a revision. The local architecture branch is `design/io-2a-reconciliation`. All current-source statements below refer to that exact commit; a source path link is an inspection aid, not a claim about a later revision.

| Package | Final reviewed research revision | Inspected merged PR head | Merge revision on `main` | Acceptance status |
| --- | --- | --- | --- | --- |
| IO.1a / IO.1a.1, [#61](https://github.com/RecastIR/forge/pull/61) | `3efe5e9267f9e5207387f4faa869dd0e9e51936e` | Same | `2f27727a35f56a1d9977e38c3af7a4a58bffe594` | Merged research with corrections; proposed decisions await IO.2a acceptance. |
| IO.1b / IO.1b.1, [#64](https://github.com/RecastIR/forge/pull/64) | `4b34481cb6ade9bbe7697699ddb8a7e92b913b98` | `b9b3afd91607ce2b1d7a911dd2823c32d5a0cb8f` | `3ffe6a11a83e39018089deffb89769ef93601ea8` | Merged after integrating then-current main. Research package is byte-identical to the reviewed revision; integration did not accept its proposals. |
| FS.1 / FS.1a, [#66](https://github.com/RecastIR/forge/pull/66) | `71fa3ac0694c0d2ecc54efdaeffe43dc25eb42d6` | Same | `ba7b67f806896349065ead040185287b59294144` | Merged research with corrected lifecycle and historical-contract qualification; production FS gates remain open. |
| NET.1 / NET.1a, [#71](https://github.com/RecastIR/forge/pull/71) | `2acfa54b2b2b97edf7746152d05b5ee338d04590` | Same | `d506ded76d20c8575bbf78373a9eb147659e0770` | Merged research with strengthened source/model/diagnostic qualification; production Winsock gates remain open. |

Git ancestry checks establish that all four merge revisions are ancestors of the reconciliation baseline. GitHub PR metadata was separately read for merge state, heads and merge identities. The metadata's historical body text sometimes says “leave unmerged”; the live `merged` field and exact merge ancestry establish the state above. Neither merging nor a passing research validator accepts the architectural recommendations.

For each package, `git diff --name-only REVIEWED BASELINE -- ARCHITECTURE_FILE QUALIFICATION_DIRECTORY` is empty. The complete package inventories at the baseline are:

| Package scope | Files | SHA-256 of exact `git ls-tree -r BASELINE -- PATHS` output |
| --- | ---: | --- |
| `guest-resource-architecture.md` and `guest-resource-qualification/` | 34 | `8fd184cd9cb055a5d1ca085041d3ac8b4146d75e020d2accdbe6355af89349f3` |
| `guest-io-execution-architecture.md` and `guest-io-qualification/` | 63 | `e93705d6c54c0d0ba4e12c108009e9b1323f54df9611899a1adca0016e7d5356` |
| `guest-filesystem-architecture.md` and `guest-filesystem-qualification/` | 81 | `e72be510b4bb80261ba32744acf9a2acbb6c9735e3128f42694385fb2bacd26a` |
| `guest-networking-architecture.md` and `guest-networking-qualification/` | 119 | `3c09afbe5278c93edbfc0b32221bfb323262fa946bc0b6d6e53a47fa6d0abce8` |

All paths in that table are beneath `docs/research/`; counts include historical evidence and correction documents. IO.2a changes none of these files. The table records preservation, not a new evidence format or execution attestation.

## Historical identities stay historical

| Investigation | Original production audit | Relevant retained producer identities | Interpretation |
| --- | --- | --- | --- |
| IO.1a | `9f19919e39b1c236339aaa8182a42477f34cd2a6` | Native v2 `80fda348d65009ccc80e17779408183e2ecdd51e`; independent lifecycle `757d94396132aa2e3ddf1b669ed12c7ffd48bc53` | Earlier v1 results, three compile failures and the separate rejected checkout remain in the original ledgers. |
| IO.1b | `2f27727a35f56a1d9977e38c3af7a4a58bffe594` | Initial published producer `cd499a625a7c893a57c5d2d51e3e5991765d8aba`; corrected Windows `a7b8dd72aa5e9e0f787724b67ce576fcf2bd82f6`; corrected model traces `ced36e5e2c058d83439199dcc8b3ac57db0a4698` | Archived local producer `24d45a344e4a854b9370bf47aac42720afa3ce8e` has the same tree as the initial published producer, not its identity. The failed Windows closure predicate remains failed. |
| FS.1 | `34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f` | Corrected native capture family `1462b8028bf65d3974fb23c1f60a63d743751041`, final Darwin cases `5cddc7fdd21fb25b0730420e57e9074e05f58c53`, causal model `edf15423810f906d481ff1f681840d4a9e53dcb4` | Windows NTFS and Darwin APFS case-sensitive/case-insensitive observations are bounded native evidence; the model is logical replay. Four failed receipts retain their original stages. |
| NET.1 | `20b0d8d984ec8a35e253c034d59194d252bf93bb` | Original `f4cfc249ea77f25c4431c8571d36a0ea489fad23`; corrected Windows `1bb869aef76ee64ef7f4260243d65ec5bba1a964`; qualified Darwin `4c8fdb42c71f4bb07a7f857620c34bd5ce498108`; strengthened model `b7dafb6b1232479bf12e2825f3f1fdcc8d13e80a` | Five failed receipts stay failed. The schema-3 model's success is not concurrent socket execution or translated API qualification. |

The authoritative full inventories remain the [resource capture ledger](../guest-resource-qualification/captures.json), [resource lifecycle ledger](../guest-resource-qualification/lifecycle-captures.json), [operation ledger](../guest-io-qualification/captures.json), [filesystem ledger](../guest-filesystem-qualification/captures.json), and [networking ledger](../guest-networking-qualification/captures.json). IO.2a does not copy those inventories into a competing authority.

Retained remote evidence refs were fetched, including `evidence/io1b-producers-4b34481`, `evidence/fs1a-producers-71fa3ac`, NET's three original event refs and its qualified-publication/model refs. The IO.1b local producer was restored from its unchanged committed bundle. A squash merge can preserve source blobs while dropping producer ancestry from `main`; retaining and explicitly fetching the evidence refs is necessary for independent historical validation.

## Source applicability against the reconciliation baseline

Every hash in IO.1b's 36-file audit, FS.1's 23-file audit and NET.1's 47-file audit was checked against the source bytes at its **original** audit revision. All matched. Those same path scopes were then compared with the reconciliation baseline without editing the historical manifests.

| Source audit | Changed paths at the reconciliation baseline | Assessment |
| --- | --- | --- |
| IO.1a's inspected runtime boundary | MEM.2a.3 and MEM.2a.4 changed core address-space/page/publication and related registration/service code after the original audit. | Reinspect current owners and current memory capabilities below. Existing standard-handle encoding, descriptor ownership, output staging and terminal cleanup direction still apply. |
| IO.1b, 12 of 36 paths | `compiler/src/lift/lift.cpp`; `docs/guest-memory-architecture.md`; `docs/runtime-architecture.md`; `runtime/src/core/address_space.cpp`; `runtime/src/core/address_space.h`; `runtime/src/core/guest_memory.cpp`; `runtime/src/core/process.cpp`; `runtime/src/core/process_image.h`; `runtime/src/managed_process.cpp`; `tests/unit/runtime_address_space.cpp`; `tests/unit/runtime_console_process.cpp`; `tests/unit/runtime_process_admission.cpp` | Allocation/backing ownership, sparse page state and transactional publication now exist. They do **not** supply retained original-binding authority, a blocking quiescence protocol or an async engine. IO.1b §5.4's two alternatives remain necessary. |
| FS.1, 8 of 23 paths | `compiler/src/output/publication.cpp`; the two architecture documents above; `runtime/src/core/address_space.h`; `runtime/src/core/guest_memory.cpp`; `runtime/src/managed_process.cpp`; `tests/unit/runtime_console_process.cpp`; `tests/unit/runtime_process_admission.cpp` | Compiler output publication changed independently; it remains a build-machine owner and is not a guest file API. Current MEM and registration changes need consumer qualification, but no ordinary file/namespace/share/cursor implementation appeared. |
| NET.1, 1 of 47 paths | `.github/workflows/ci.yml` | Audited production source scope is unchanged. Workflow changes do not rewrite historical workflow/capture contracts. No Winsock production implementation appeared. |

MEM.2a.3 is merged as `b2a44e51a89b0093dcbe1584e7ca401eb0993846`; MEM.2a.4 is merged as `42b8012257599681e17d3b3e7fe399e049f898f6`. The latter's complete-write preflight, fallible realization preparation and commitment accounting are material to I/O publication: stable mappings alone cannot guarantee that a later checked write will succeed. An allocation failure after native progress still preserves the native effect and must not cause replay.

Research-producer applicability has a separate meaning:

- IO.1a's five primary v2 native source scopes and both independent lifecycle profiles remain unchanged. Earlier v1 harness changes remain reported as changed rather than requalified.
- IO.1b's corrected Windows, Darwin and final model-trace scopes remain unchanged. Original model and initial model-trace scopes remain changed, as already explained by IO.1b.1.
- FS.1's native specimen observations remain historical; its broader producer scopes report changes from the already-reviewed validator/revision/driver corrections. The causal model-v2 scope is unchanged. A changed validation helper is not fresh native execution.
- NET.1a's source and evidence files are byte-identical to the reviewed revision. The complete strengthened historical validator and preservation tests pass; no new native capture is claimed.

No inspected source change invalidates the recommended separation of memory, execution, resource-family semantics and native ownership. The changes do invalidate any reading of the older audit as a complete description of today's memory implementation. They also leave the first-consumer gates in the canonical architecture unresolved until their implementations are qualified.

## Current production contract audit

The following are source-observed facts at `d506ded76d20c8575bbf78373a9eb147659e0770`. A source-observed mechanism is distinguished from an unimplemented extension even when an owning architecture already describes that extension.

| Owner and inspected source | Available contract | Consequence for IO.2b |
| --- | --- | --- |
| Managed occurrence: [`managed_process.cpp`](../../../runtime/src/managed_process.cpp), `LoadedProcess`, `forge_rt_process_run`, `forge_rt_process_close` | A stable occurrence owns Windows state and core image. Registration stages before READY. RUNNING pins that occurrence; another run or close returns BUSY. No lifecycle lock spans guest execution. | Extend this owner for resources; do not introduce another process lifetime authority. A scoped synchronous operation can rely on the admitted run's occurrence lifetime. |
| Public terminal boundary: same file, after `ProcessImage::run()` | Invocation retirement is followed by native CRT stream finishing for RETURNED/EXIT_PROCESS only, then standard-handle reset on every outcome, then public EXITED/FAULTED and result publication. | Native descriptors needed by provider flush survive until that flush settles. No detached I/O may outlive the existing public terminal return. Fault cleanup releases owners without executing guest cleanup. |
| Core execution: [`instance.h`](../../../runtime/src/core/instance.h), [`process.cpp`](../../../runtime/src/core/process.cpp), [`registration.cpp`](../../../runtime/src/core/registration.cpp) | Managed primary invocation and native carrier are validated. `checkPendingExecution` and tagged result publication close further guest execution. Lower-level host entry has distinct admission rules. | Distinguish internal tagged cutoff from public terminal publication. Do not generalize a managed-only synchronous proof to arbitrary host invocations. |
| MEM: [`address_space.h`](../../../runtime/src/core/address_space.h), [`address_space.cpp`](../../../runtime/src/core/address_space.cpp), [`guest_memory.cpp`](../../../runtime/src/core/guest_memory.cpp) | One address space owns allocation/backing identities, views, page-state runs and realization. A checked copy preflights and transfers under the instance mutex. Backing records borrow storage; distinct borrowed BackingIds do not prove disjoint bytes. | Use MEM's checked access and error channel. No service-local map or native-pointer lease. Host aliases and mapping/content mutation remain explicit profile assumptions. |
| Synchronous service buffer: [`service_memory.h`](../../../runtime/include/forge/service_memory.h), `ServiceInvocation`, `GuestBuffer` | Stores instance/thread/invocation and guest VA/extent; each read/write checks bounds and resolves current memory. It captures **no original allocation/backing binding** for a later mutable access. | Whole-call stability (IO.1b §5.4 A) is the available first-profile route, subject to consumer qualification. Alternative B requires a focused MEM contract and implementation, not merely saving the VA or an owner reference. |
| MEM publication: `guest_memory.cpp::stageWrite`, checked writes and multi-output preparation | Output realization preparation can allocate after successful range preflight. Each checked transfer has its own publication boundary. Host source/destination/diagnostic spans have disjointness preconditions. | Stage owned native buffers; prepare avoidable failure points before native work where supported. Account for partial multi-output publication and late resource exhaustion without erasing or replaying native effects. |
| Standard handles: [`standard_handles.h`](../../../runtime/src/compat/win32/standard_handles.h), [`standard_handles.cpp`](../../../runtime/src/compat/win32/standard_handles.cpp) | Three slots, each with an opaque 64-bit handle and optional native owner. Capture uses bit 63 plus a never-recycled core-issued token; zero and all-ones are excluded. No general table, access-mask or duplicate/close service exists. | Preserve existing values and embedding behavior through migration. Reuse ownership patterns, not an imaginary general handle-table implementation. |
| Native descriptors: [`io.h`](../../../runtime/src/platform/darwin/io.h), [`io.cpp`](../../../runtime/src/platform/darwin/io.cpp) | A move-only Descriptor owns a close-on-exec duplicate. `capture` preserves the host's original fd, captures native error, and owns partial acquisition. Destructor closes once. Constructor is private; capture is its only public acquisition path. | Bounded open/adopt/accept owner construction is a required extension. Existing destruction is safety release, not a universal guest close, flush, linger or durability contract. Shared offset/status state is not isolated by duplication. |
| Current `WriteFile`: [`console.cpp`](../../../runtime/src/compat/win32/console.cpp) | Rejects OVERLAPPED, validates input, initializes a DWORD count, resolves a standard slot, stages up to 16 KiB, performs concrete writes and publishes count/error. It preserves output signal policy and native prefixes. | Preserve this API-specific validation order. New ordinary-file and socket adapters need their own bounded profiles and native outcome translation, not a context-free error or close rule. |
| CRT: [`process_state.h`](../../../runtime/src/compat/process_state.h), [`standard_streams.h`](../../../runtime/src/compat/crt/standard_streams.h), [`standard_streams.cpp`](../../../runtime/src/compat/crt/standard_streams.cpp) | One native legacy-MSVCRT occurrence owns errno, FILE records and buffers. Standard streams borrow the standard-handle owner for native output; they do not own a second descriptor. | Keep FILE/fd ownership with the provider; split per runtime occurrence only when a second provider exists. Provider finishing must remain ordered before its borrowed native owners are released. |
| Thread-facing error: `Thread::lastError` in `instance.h`, [`runtime.cpp`](../../../runtime/src/core/runtime.cpp) | Core owns one 32-bit cell per guest thread; Win32 chooses update rules. CRT errno is a separate current occurrence cell. | The measured Winsock/Win32 alias can use that same physical last-error cell with Winsock-specific update rules. Separate logical error domains do not require duplicated physical cells. |
| ABI and services: [`service_signature.h`](../../../runtime/include/forge/service_signature.h), [`service_memory.h`](../../../runtime/include/forge/service_memory.h) | Typed Windows x64 service catalogue is shared with lowering and buffer adaptation. Native C ABI, guest values and native pointers are distinct. Mutation/blocking/retention effects are not a complete implemented catalogue contract. | Add concrete signatures and layouts with each consumer. Bound integer conversion and explicit Windows structures remain mandatory; no generic host struct reinterpretation. |

### Cross-track contract applicability

All documents in this table were read at the reconciliation baseline. Their original audits and evidence retain their stated dates and identities.

| Track / authority | Most recent baseline change of named document | Boundary preserved; concrete handoff |
| --- | --- | --- |
| [MEM](../../guest-memory-architecture.md) | `42b8012257599681e17d3b3e7fe399e049f898f6` | Current allocation/backing/page/publication authorities are reusable. First-call A qualification must cover mapping, backing, permissions, relevant content and stack lifetime. Original-binding access under mutation requires MEM's own binding token/revalidation ordering, rights, range and revocation contract. Do not block a qualified immutable-call profile on later VM/concurrency work. |
| [EXEC](../guest-execution-state-research.md) and [managed fault/effect qualification](../managed-fault-effect-qualification.md) | EXEC research document `6b6c6714160061b1969efb3c4fdab07ef82e4f6d`; current implementation checked separately above | Current synchronous return and tagged terminal propagation are available. `Sleep` releases the instance lock but supplies no general quiescence acknowledgment. Potentially blocking file calls need explicit managed-profile admission and eventual-return assumptions; retained waits need cutoff, cancellation/drain and cleanup independent of guest execution. |
| [CONC](../concurrent-guest-execution-research.md) | `6b6c6714160061b1969efb3c4fdab07ef82e4f6d` | Current single managed guest chain does not eliminate independent occurrences, host aliases or kernel progress. Shared FS domains need narrow lookup/admission/share ordering immediately. Future same-address-space guest races and wait publication require CONC's reviewed memory-event/progress contract; ordinary registry mutexes do not provide it. |
| [RTP](../../runtime-provider-architecture.md) | `f76e1826e2765e6fa4bf674e1e96f33871ed52b1` | Provider state domains and guest-visible cleanup belong to RTP; native cleanup must always release without guest execution. Internal terminal cutoff precedes host finishing, public terminal publication follows native resource settlement. Do not invoke guest DLL/CRT callbacks from destructors or defer descriptor flush behind owner destruction. |
| [ARCH](../guest-architecture-extensibility.md) | `9ace454c1d59d037589c77b853e04d4f00e264c8` | Internal identities/extents remain width-independent. Windows x86 handle/pointer encoding and ABI are future specialization; a 64-bit internal identity is not a 64-bit guest pointer promise. No second target or new public descriptor ABI is introduced. |
| [HOST](../host-platform-portability.md) | `e6349176a8e8a75a597769cedb9b0edcb5e79032` | Guest policy and concrete host mechanisms remain separate. Reuse concrete Darwin capabilities now; a future Windows host provides its own owners and consumed/not-consumed results without bypassing guest/MEM/EXEC rules. Compiler-host path and process tooling is not guest filesystem authority. |
| [CPU](../../instruction-qualification.md) | `c75ee7fdc8ca70f7236541d273f80a058785761b` | Preserve CPU-D9 for any expanded instruction support. I/O adapter qualification covers actual guest argument/result widths, stack offsets, structures and output effects. No new instruction or concurrent guest-memory ordering is admitted by this PR; future completion/synchronization needs CPU/CONC ordering evidence. |
| [BUILD](../compilation-unit-architecture.md) and [`runtime/CMakeLists.txt`](../../../runtime/CMakeLists.txt) | BUILD architecture `800a1d745473c676c4ab978b728bf84ac67e60b2` | Keep runtime independent of compiler; existing `forge_runtime`/`forge_startup` archives and service catalogue remain boundaries. Initial synchronous adapters do not depend on compilation partitioning or a provider/plugin linker. Only a concrete new compiled artifact may introduce such a dependency. |

## Validation commands and observed results

The following checks ran on the unchanged production/evidence tree at the reconciliation baseline in a Linux x86-64 environment, with Python **3.12.16** and the existing Go **1.26.5** distribution at `/workspace/scratch/64187f086668/review-tools/go/bin/go`. `/usr/bin/go` is an unrelated program on this host and was not used as a Go compiler. No Windows or Darwin native program was recaptured for IO.2a.

Commands are from the repository root unless `-C` selects the networking tool. `go` in the reproducible commands below means the verified Go 1.26.5 executable. Historical producer identities and toolchains are verified from their own receipts, not replaced by these validator-host versions.

```sh
git fetch origin '+refs/heads/*:refs/remotes/origin/*' \
  '+refs/pull/61/head:refs/remotes/pulls/61/head' \
  '+refs/pull/64/head:refs/remotes/pulls/64/head' \
  '+refs/pull/66/head:refs/remotes/pulls/66/head' \
  '+refs/pull/71/head:refs/remotes/pulls/71/head'
git fetch docs/research/guest-io-qualification/evidence/local-producer.bundle \
  refs/heads/research/io1b-local-producer

python3 -B docs/research/guest-resource-qualification/validate.py \
  historical --require-native --self-check
python3 -B docs/research/guest-resource-qualification/validate.py \
  applicability --revision HEAD
python3 -B docs/research/guest-resource-qualification/lifecycle.py \
  historical --require-profiles --self-check
python3 -B docs/research/guest-resource-qualification/lifecycle.py \
  applicability --revision HEAD --require-profiles

python3 -B docs/research/guest-io-qualification/validate.py historical \
  --require-profiles --require-model-traces --self-check
python3 -B docs/research/guest-io-qualification/validate.py applicability \
  --revision HEAD --require-profiles --require-model-traces

python3 -B docs/research/guest-filesystem-qualification/validate.py historical \
  --evidence docs/research/guest-filesystem-qualification/evidence \
  --require-native --require-model-v2 --self-check
python3 -B docs/research/guest-filesystem-qualification/validate.py applicability \
  --evidence docs/research/guest-filesystem-qualification/evidence \
  --target HEAD --require-native --require-model-v2

GOENV=off GOWORK=off GOFLAGS= GOROOT= go \
  -C docs/research/guest-networking-qualification/tool run . validate \
  --ledger ../captures.json --self-check --require-native --require-strengthened-model
GOENV=off GOWORK=off GOFLAGS= GOROOT= go \
  -C docs/research/guest-networking-qualification/tool test -count=1 -v ./...
GOENV=off GOWORK=off GOFLAGS= GOROOT= go \
  -C docs/research/guest-networking-qualification/tool vet ./...
```

| Check | Actual result | What it establishes / limit |
| --- | --- | --- |
| IO.1a required historical native gate | **Passed**, exit 0: 11 receipts, eight successful and three failed; 47 rejection controls and four accepted characterization controls. | Historical failed profiles remain failed; the independent rejected checkout is not promoted to a capture. |
| IO.1a independent lifecycle gate | **Passed**, exit 0: normal and ASan/UBSan model receipts, eight schedules per profile. | Logical ownership/publication model only, not concurrent Windows races or Forge execution. |
| IO.1b required historical/native/model-trace gate | **Passed**, exit 0: 12 receipts, eleven successful and one failed; 566 rejection controls and 35 accepted variations. | Original Windows closure failure remains a failed profile with a validated historical rejection predicate. |
| FS.1a required historical native/model-v2 gate | **Passed**, exit 0: 24 receipts, twenty successful and four failed; required NTFS/APFS case-insensitive/APFS case-sensitive observations, instrumented APFS observation and causal model are present. | Linux portability never substitutes for Windows/Darwin; historical failures retain their original producer contracts. |
| NET.1a strengthened historical gate | **Passed**, exit 0: 12 receipts, seven successful and five failed; 362 controls, comprising 332 rejections and 30 accepted variations. | Both required native and strengthened-model flags were used; no future API behavior is certified. |
| Three Python applicability routes, plus IO.1a lifecycle applicability | **Passed**, exit 0. | Preserve the changed/unchanged distinctions above; “passed command” does not mean every old producer is current. |
| NET Go tests and `vet` | **Passed**, exit 0; test output ends `ok recastir.local/net1qualification 10.971s`; vet has empty output. | Includes historical preservation, model and source-input/diagnostic contracts. No new native execution. |
| Historical source manifests and package inventories | **Passed**, zero mismatches; every reviewed package blob unchanged. | Source/integrity assessment only. |

### IO.1b fresh-history restoration limitation and explicit-ref check

The unmodified command below was also run:

```sh
python3 -B docs/research/guest-io-qualification/preserve_history.py \
  --output /workspace/scratch/35ad4a0fc908/io2a-validation/io1b-preservation-result.json
```

**Failed, exit 1.** Its temporary bare repository fetches only current `HEAD`, imports the local bundle, then expects published producer `cd499a625a7c893a57c5d2d51e3e5991765d8aba` to be present. After the squash merge this producer is reachable through the retained evidence branch, not current-main ancestry. The failing command is `git rev-parse cd499a625a7c893a57c5d2d51e3e5991765d8aba^{tree}` in that temporary repository. This is an accurately retained limitation of the old helper, not a failing semantic observation. IO.2a does not alter it or substitute current source bytes.

A separate fresh bare-repository check repeated its restoration with the required retained history explicitly fetched:

1. Fetch current `HEAD` **and** `refs/remotes/origin/evidence/io1b-producers-4b34481` from the inspected checkout. Confirm the retained ref resolves to `4b34481cb6ade9bbe7697699ddb8a7e92b913b98`.
2. Confirm archived local producer `24d45a344e4a854b9370bf47aac42720afa3ce8e` is absent before importing the bundle. Verify and import the unchanged committed bundle.
3. Compare its restored tree with published `cd499a625a7c893a57c5d2d51e3e5991765d8aba`; verify the type, size and Git object hash of all **35** archived inventory objects.
4. Run the unchanged IO.1b historical validator with `--history` pointing at that fresh bare repository and `--require-profiles --require-model-traces --self-check`.

**Passed, exit 0.** The bundle SHA-256 remains `61dea2dbc4072ba5bb7908cf443f3e10eb31e5979b4a2f41fe6cce44e81145f4`. The producer was absent before import, the restored tree matched, all 35 objects verified and the full historical validator passed. This explicitly scoped reproduction does not change the failed outcome of the original helper or justify assuming future clones possess every historical producer automatically.

### Repository checks and final-head CI

The final PR records the exact publication head and the observed hosted checks. Historical dependency CI is not the IO.2a final regression gate. The maintainer's existing exception permits completing research without waiting for the known unrelated compilation-scalability CI problem; it neither declares the final gate passed nor weakens its tests/timeouts. IO.2a does not investigate that unrelated failure.

Local repository checks used the existing CMake **4.5.1**, GNU C++ **14.2.0** and LLVM/clang-format **23.1.5** installations. CMake and the formatter were not on the default `PATH`; explicitly selecting those already-present tools resolved that environment issue without downloading or changing dependencies.

```sh
cmake -S . -B build/tmp/runtime-only -G "Unix Makefiles" -DFORGE_RUNTIME_ONLY=ON
cmake --build build/tmp/runtime-only -j 4
ctest --test-dir build/tmp/runtime-only --output-on-failure
cmake --build build/tmp/runtime-only --target format-check
LLVM_CONFIG=/workspace/scratch/bd13824c319e/llvm23/bin/llvm-config make format-check
LLVM_CONFIG=/workspace/scratch/bd13824c319e/llvm23/bin/llvm-config make lint
```

For these commands, `PATH` was prefixed with `/workspace/scratch/9fbb274d3252/net1-tools/cmake/data/bin`; the runtime-only formatter target additionally used `/workspace/scratch/9fbb274d3252/net1-tools/clang_format/data/bin`. These are validator-host tool locations, not repository build requirements.

| Repository check | Result and limitation |
| --- | --- |
| Runtime-only configure/build | **Passed.** Existing GCC shadow warnings remain; production C++ was not changed. |
| Runtime-only CTest | **Passed, 5/5**, 13.60 seconds: `runtime_contract`, `runtime_process_admission`, `runtime_memory_qualification`, `runtime_sleep_adapter`, `runtime_c_smoke`. Linux native runtime tests only; no translated Darwin/Windows or new sanitizer claim. |
| Whole-tree `make format-check` | **Passed**, exit 0, using the exact pinned formatter version. |
| Runtime-only `format-check` target | **Passed**, exit 0, through the supported standalone CMake target with clang-format 23.1.5. |
| `make lint` | **Could not run.** Exit 2 from Make; workflow diagnostic: `Run make provision PRESET=lint BUILD_DIR=/workspace/scratch/35ad4a0fc908/forge/build/lint first.` No provisioned lint compilation database is present. No lint pass, suppression or weakened rule is claimed. |
| Documentation structure and traceability | **Passed.** All seven changed/new documents: 433 local links, including 303 Markdown anchor links; 65 tables with consistent cell counts; balanced code fences and no trailing whitespace. All 199 numbered source decisions/invariants/risks/gates have a disposition, alongside 70 indexed unnumbered FS/NET proposals and all 13 consumer walkthroughs. External URLs and Mermaid rendering were not checked by this local structure check. |
| Independent source/composition review | **Completed.** Reviewed canonical MEM/EXEC/RTP, standard-stream, native-owner and terminal statements against the inspected source; checked consolidated source-ID mappings and aligned the readiness sequence with the selected file profiles. This is design/source review, not new execution evidence. |
| Production diff / historical package preservation | **Passed.** Changes are confined to these seven documentation files; production code and all four historical package scopes remain unchanged. `git diff --check` passes. |

The PR's exact final-head CI observation supersedes earlier in-progress status. An unavailable or still-running hosted job is reported in that state, separately from the local checks above.

## Evidence and safety limits

No new production implementation, public ABI, native API capture, lifecycle engine, memory authority or guest target is introduced. The design walkthroughs are composition checks, not translated execution evidence. Existing native sanitizer receipts cover their standalone instrumented fixtures and executed paths; they do not instrument kernels, system libraries, the proposed I/O architecture or unimplemented concurrent execution. Leak detection disabled in historical captures remains disabled and explicitly limited in those receipts.

Offline validators check retained producer/command/profile/evidence consistency and semantic predicates; they do not independently authenticate historical execution or recover unavailable artifact bytes. Source equality preserves applicability of the recorded source scope, not equivalence of all runtime environments. First file and socket consumers still need their own native-reference, translated, ownership-failure and terminal-cleanup qualification before support is claimed.
