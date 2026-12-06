# Open-source runtime components, licensing and custom providers

Follow-up: [RTP.2a leaf qualification](runtime-leaf-qualification.md) reuses the
musl provenance and retained Windows corpus below, and adds exact result,
memory/fault/error and floating-point comparisons. The independent RTP.2b
[stateful qualification](runtime-stateful-qualification.md) has also completed.
[RTP.3 — runtime provider architecture](../runtime-provider-architecture.md) is
the canonical specification that consumes these findings. The observations and
proposals below keep their original scope.

**RTP.1a — bounded source audit and feasibility investigation.** Audited Forge
`main`: [`11f12a049d34cc0cc1fdca556bdd47ca418baeb3`](https://github.com/RecastIR/forge/commit/11f12a049d34cc0cc1fdca556bdd47ca418baeb3),
December 5, 2026. This includes the merged [RTP.1 investigation](runtime-provider-bootstrap-research.md).
The current report adds original probes, source/provenance inventories and
proposed integration requirements. It implements no runtime provider, Blueprint,
service, loader or new execution permission.

## Decision

**Keep qualified open-source components as the default sourcing direction. Start
RTP.2a with the musl scalar `strcmp` alternative and RTP.2b with the complete
MinGW onexit-table family. Neither is qualified for production substitution by
this investigation.** Preserve the existing working native adapters while those
comparisons run.

ReactOS received first evaluation priority and supplied a concrete built source
closure, rather than only a project-level survey. Its selected `strcmp` closure
has unresolved file-level provenance/licensing and a build-setting-sensitive
plain-character comparison. The simpler musl alternative is the better next
qualification input. This is a decision about these files and configurations,
not a rejection of ReactOS components generally. [Leaf findings](runtime-component-sourcing/leaf.md)

The MinGW family is a coherent unit: initialization, registration, allocation
growth, detached-batch execution and release. It is more useful than importing a
registration setter alone. However, its table API and snapshot lifecycle differ
from Forge's existing legacy MSVCRT `_onexit/_cexit` owner. Its source also has
compiler/ABI assumptions requiring explicit review. Select it for a bounded
contract comparison; do not present it as a replacement legacy termination
implementation. [Stateful findings](runtime-component-sourcing/stateful.md)

The subsequent [RTP.2b qualification](runtime-stateful-qualification.md) selects
the UCRT table contract, resolves the bounded source concerns and records fresh
ownership, lifecycle and independent reference evidence. The observations below
retain their original RTP.1a scope and provenance.

User-supplied alternatives remain representable independently of an official
qualification label. The proposed contract distinguishes technical admission,
behavioral evidence and licensing. An explicit selection must not silently fall
back to another provider when it fails. A real external-artifact walkthrough uses
the same guest requirement and includes a wrong-machine counterexample.
[Provider composition](runtime-component-sourcing/provider-walkthrough.md)

### Accepted direction and proposed details

The task's accepted direction is open-source defaults, coherent component reuse,
separate guest/Windows/runtime/provider/artifact identities, an external-provider
route, retention of existing adapters and the established MEM/CONC/EXEC sequence.
The candidate recommendations, profile record, resolution rules and integration
boundaries in this report are **proposals for their existing follow-up tasks**.
They do not alter canonical architecture or Forge's
[`Apache-2.0 WITH LLVM-exception` license](../../LICENSE).

## Scope and evidence authority

The [candidate inventory](runtime-component-sourcing/candidates.json) is the
authoritative shortlist and decision index: eight candidates, two deep primaries
(`ros-strcmp`, `mingw-onexit`), and one deep direct alternative (`musl-strcmp`).
It references the file-level provenance records and probe receipts rather than
duplicating their measured values. The other candidates are explicitly
shortlist-only; no complete licensing or dependency audit is claimed for them.

| Record | Authority |
| --- | --- |
| [Leaf closure and provenance](runtime-component-sourcing/provenance-leaf.json) | Exact ReactOS/musl files, notices, experimental headers/configurations and build-only inputs |
| [Leaf evidence](runtime-component-sourcing/leaf-evidence.json) and [reproducer](runtime-component-sourcing/leaf_probe.py) | New Probe A compilation, host observations and PE/Mach-O inspection |
| [Windows reference](runtime-component-sourcing/windows-reference.json) and [comparison](runtime-component-sourcing/windows-comparison.json) | Fresh legacy MSVCRT return values and the matching source corpus; the component DLLs were not executed on Windows |
| [Stateful closure and provenance](runtime-component-sourcing/provenance-stateful.json) | Exact implementation, actual included headers, import archive, upstream-update comparison and terms |
| [Stateful evidence](runtime-component-sourcing/stateful-evidence.json) and [reproducer](runtime-component-sourcing/stateful_probe.py) | New Probe B lifecycle/build observations and attempts |
| [External evidence](runtime-component-sourcing/external-evidence.json) and [reproducer](runtime-component-sourcing/external_probe.py) | Copies of actual artifacts and independent PE inspection; no provider resolver |
| [Reproduction and verification](runtime-component-sourcing/README.md) | Commands, local check results, environment limits and final review scope |

**Measured** means executed in this investigation; **source-inspected** means
established from the audited code; **historical** refers to a retained prior
receipt; **documented** refers to an upstream contract; **derived** is an
engineering inference; **proposed** is a future design; **unverified** means the
needed evidence does not exist here. A compile result is not a Windows reference,
Forge translation or Darwin execution result.

No complete ReactOS tree, C++/Rust/Go bootstrap, broad replacement CRT, provider
registry, downloader or plugin system was investigated or implemented. Generated
PEs, native libraries, downloaded sources and proprietary runtime binaries are
excluded from the PR. Reproducers take explicit local inputs and write to
disposable output directories; ordinary builds/tests acquire nothing new.

## Current-source audit and roadmap

The audited `main` adds RTP.1 documentation to its production baseline. Rechecking
the existing catalogue inventory still finds 43 bindings and 16 name matches
among the historical Wine provider's 153 direct imports. This inventory does not
prove that Wine's data layouts, initialization or behavior are supported.
[Existing audit reproducer](runtime-provider-bootstrap/audit_catalogue.py)

| Boundary | Implemented authority | Missing or still planned |
| --- | --- | --- |
| PE/dependency facts | [`Module` and detached dependency reports](../../compiler/src/pe/dependencies.h), with ordered directory search and visible ambiguity/incompatibility | Executable export/data/forwarder binding, API-set policy and provider resolution |
| Native signatures and service effects | [`ServiceBinding` catalogue](../../runtime/include/forge/service_signature.h); `crtStrcmp` already identifies the legacy import | General CRT family/version/profile and provider-instance selection; no second catalogue is justified |
| CRT state and data | [`WindowsProcessState`](../../runtime/src/compat/process_state.h) owns the current CRT subset; [`crtDataExport`](../../compiler/src/lift/executable.cpp) recognizes `_acmdln`, `__initenv`, `_fmode`, `_commode` | General provider data exports and multiple independently owned runtime occurrences |
| Memory | Core [`Instance`](../../runtime/src/core/instance.h), [`guest_memory.cpp`](../../runtime/src/core/guest_memory.cpp), catalogue-based [`GuestBuffer`](../../runtime/include/forge/service_memory.h) | General allocation/page/backing foundation and scoped provider borrows remain MEM work |
| Calls and callbacks | One recovered image; bounded same-image initializer/termination dispatch borrows the managed invocation and runs outside the instance lock | DLL lifting, cross-image calls/callbacks, arbitrary callback signatures, foreign-thread entry and nonlocal transfers |
| Loader/startup | Existing admitted original-entry and publication checks | General loader initialization/rollback/detach, static TLS and supported exception dispatch. Embedded `RT_MANIFEST` still triggers an unsupported-startup path in [`validateExecutableResources`](../../compiler/src/pe/pe.cpp) |
| Thread/FP/context state | Managed primary-thread TLS subset, bounded same-owner critical sections, current generated execution state | Contended/concurrent execution, complete TEB/PEB, complete fault-resumption context and broad FP/SIMD qualification |

`validateEntry` in [`recovery.cpp`](../../compiler/src/lift/recovery.cpp) explicitly
rejects DLL lifting with `ENTRY_DLL`. This is a **source-confirmed barrier**, not
a diagnostic captured by executing Forge in this environment. Independently
lifting exports would not establish a shared image, data or lifecycle owner.
Every original eager import and reachable handler remains subject to the existing
publication gates. An unobserved path does not become removable.

The current MEM.1a contract, CONC.1 and EXEC.1 research, and EXEC.2a qualification
remain in force. The accepted sequence is still **MEM.1b → MEM.2a → MEM.2b → MEM.3
→ MEM.4**, as stated by the [guest-memory architecture](../guest-memory-architecture.md).
At the status check, [PR #44](https://github.com/RecastIR/forge/pull/44) was open at
`d1d5a4e7f6be0e52c318a6554d958aaa4803ea8d`; its MEM.1b.1 resolver/cache measurements
were pending work, not an implemented memory foundation in this audited revision.
Provider source/reference experiments can proceed alongside that sequence.
General multi-image execution remains RTP.4a after its stated prerequisites.

Blueprints are conceptual here. The mention of Blueprint infrastructure in the
license's scope is not evidence of an implemented parser, resolver or CLI option.
The report uses proposed decision tables instead of an invented configuration
schema.

## Source choices and coherent reuse boundaries

### ReactOS first, then the simpler leaf alternative

The primary closure is the narrow `strcmp.c` wrapper and its included `tcscmp.h`
body at the pinned ReactOS revision. Relevant build-selection, header and root
license material is recorded separately from the files actually compiled by the
configured probe. The experiments preserve the implementation body while using
explicit original compatibility headers and signed/unsigned character settings;
they are not a stock ReactOS CRT build. The direct alternative is the pinned
musl scalar `strcmp`, already a useful RTP.1 input.

The observed ReactOS result depends on how plain `char` is interpreted. The
unsigned configuration and musl agree with the independent unsigned-byte
subtraction oracle on the tested corpus. The signed configuration does not agree
on high-byte cases. This establishes a configuration-sensitive contract, not a
claim that an untested ReactOS release binary behaves incorrectly. The probe also
separates result **sign** from exact integer value. Forge's current adapter
normalizes mismatches; the reusable subtraction loops can return other nonzero
integers. [Detailed outcomes and source-build selection](runtime-component-sourcing/leaf.md)

This leaf owns no allocator, descriptor/FILE, locale object, errno cell, callback
table or persistent runtime state. Its coherent boundary is nevertheless larger
than a familiar function name: ordered byte reads, termination, result bits,
preserved error state and fault behavior are observable. The chosen scalar
comparison has no Unicode, codepage or locale-table dependency; that conclusion
does not extend to case-insensitive or wide-character helpers.

**Fresh Windows reference:** the same 65,590 valid-string cases were run against
the actual loaded system MSVCRT on the repository's Windows Server 2022 runner.
The Windows results agree in sign with musl and unsigned ReactOS, but differ in
exact magnitude from the unsigned-subtraction oracle on **64,797 cases**.
For example, Windows returns `-1` for `"a"` versus `"z"`, while those source
implementations return `-25`. This supports the existing Forge normalization for
this corpus and makes **raw source substitution unsuitable for this exact legacy
result profile**. Sign normalization is a candidate adaptation, subject to the
remaining memory/fault/error qualification. No original source expectation or
production implementation was changed to obtain agreement.
[Reference run](https://github.com/RecastIR/forge/actions/runs/47585960386)
and [source comparison](runtime-component-sourcing/windows-comparison.json)

**Native source route:** use authorized host-owned data or an explicitly qualified
guest-memory bridge. Casting a guest VA to `char *` is invalid. Copying both full
strings before comparing is also not automatically faithful: it can touch bytes
after the first difference and fault where the original operation would already
have returned. A proven no-fault range, correctly scoped borrow, or guest-aware
incremental access needs its own qualification. Host compiler vectorization and
builtin replacement must not introduce unqualified over-reads. Guard-page tests
of this build do not prove every optimization or guest access pattern safe.

**Guest PE route:** the body retains Windows-width pointer/call behavior, but
still requires admitted instructions, image lifetime, callable identity and core
memory lowering. These component DLLs were designed without initialization; this
does not authorize removing original application or arbitrary DLL startup.

**Existing adapter:** remains the production behavior and checked-memory owner.
For a loop this small, the access bridge may dominate the maintenance work.
There is no measured reason to replace the working adapter solely to reduce its
line count. RTP.2a should decide whether source reuse actually removes work after
the Windows and fault contracts are established.

### Complete termination-table family

The primary stateful candidate is MinGW's three-operation onexit table, including
its allocator, lock and callback relationships. ReactOS's shortlisted
`stdlib/atexit.c` contains only `__dllonexit` growth/append logic and identifies
Wine origin. Taking that file alone would leave dispatch, reentry and cleanup
ownership unresolved; it was not expanded into a second deep alternative.
[Candidate rationale](runtime-component-sourcing/candidates.json)

The MinGW table's owner must control initialization, all registration and growth,
the active table, any detached execution batch, callback dispatch, freeing,
failure rollback and teardown. The Windows object retains `_lock`, `_unlock`,
`calloc`, `realloc`, and `free` dependencies. The three exported operations are
not a standalone allocator or a complete process-termination implementation.
At the audited revision, the catalogue has bounded `calloc` and `free` bindings,
but no `realloc`, `_lock` or `_unlock` binding. Name availability for two imports
does not qualify their use by this provider; the complete allocator/lock owner
still has to be established. These are additional concrete gaps after DLL
admission, not a reason to implement three names independently of the component.

For the host probe, table pointers, allocated arrays and callbacks are **host**
values. For a guest provider, the table and entries are guest data and callback
identities. A native bridge cannot pass those arrays directly to unchanged native
source. An opaque host table is an option only where the original guest ABI
permits opacity and callers do not directly depend on its representation.
Otherwise the bridge must preserve canonical guest storage, validated reads and
writes, and admitted callbacks. Core continues to own backing; the CRT domain
owns its allocation policy and release obligations.

No FILE, environment or locale implementation is included. Thus no claim about
stdio flushing, process `exit`, quick exit, DLL detach or thread-exit cleanup
follows from the table tests. Allocator error state and lock semantics remain
dependencies. Native host TLS cannot silently stand in for future guest-thread
state. During callbacks, the owner must preserve outstanding allocation
obligations, release/reacquire the appropriate execution/memory authority and
propagate terminal outcomes. Throwing callbacks, longjmp and abandoned native
frames are outside current evidence and require EXEC support.

Separate tables remain separate even when they share implementation code.
Conversely, an original shared CRT instance must not acquire two independent
registration or free authorities. Mixing MinGW registration with Forge's legacy
drain is not a supported substitution. The current legacy owner intentionally
drains a live stack, whereas the selected source detaches a batch before invoking
callbacks. Historical Windows/Wine cases already show that reentry decisions
are observable. [Legacy references](../../tests/differential/fixtures/startup/termination/README.md)

## Probe outcomes and what they establish

The linked receipts contain source hashes, toolchain identities, commands, flags,
inputs, artifact sizes/digests and execution environments. The experimental PE
producer is LLVM-mingw 20240619 / Clang 18.1.8, distinct from Forge's required
LLVM 23.1.5. Source-provider execution observations come from Linux x86_64;
the supplementary reference calls the installed legacy DLL on Windows x64.
Compilation for a target does not constitute running on that target.

| Stage | Probe A: leaf closure | Probe B: table closure |
| --- | --- | --- |
| Source/build inspection | **Passed**, with explicit configured-header and character-signedness variants; provenance uncertainty retained | **Passed**, complete selected implementation/includes/import archive enumerated; source/compiler assumptions retained |
| Native host execution | **Passed as a comparison experiment**: musl and unsigned ReactOS agree with the independent oracle; signed ReactOS yields recorded counterexamples | **Passed** for ordinary/failure/lifecycle/independent-table scenarios; additional provider-specific reentry behavior characterized |
| Windows x64 component build and PE inspection | **Passed**: separate single-export DLLs, no imports or automatic initialization roots | **Passed**: complete three-operation DLL with five retained MSVCRT imports and unwind records |
| Additional target | Darwin ARM64 object compilation/inspection and a Windows ARM64 wrong-machine control **passed** | No additional execution platform qualified |
| New Windows reference execution | **Passed capture/comparison**: loaded legacy MSVCRT, exact DLL/OS/source identities and 65,590 valid-string cases. Source-return differences retained; no component DLL executed | **Not run**: historical legacy references and current table API documentation are separate evidence |
| New Wine reference execution | **Not run** | **Not run** |
| Forge translation | **Blocked/not run**: no local built CLI; source also rejects DLL lifting | **Blocked/not run** for the same reason, plus state/callback/import qualification remains |
| Native macOS ARM64 execution | **Not run**: this is a Linux host | **Not run** |

Probe B reuses the nine RTP.1 host scenario groups and adds bounded nested-drain,
allocation-failure-during-drain, cross-table and explicit-reinitialization cases.
The additional cases make detached storage lifetime observable. Successful
provider-specific behavior outside Microsoft's documented table-use preconditions
is recorded as characterization, not API conformance. Sanitizer attempts and
their environment limits are preserved in the [stateful receipt](runtime-component-sourcing/stateful-evidence.json).

The required external-artifact walkthrough copies actual generated open-source
DLLs to a separate input directory, verifies identities and invokes the pinned
LLVM PE inspector. The ARM64 artifact still exports `strcmp`; it cannot satisfy
the x64 requirement. That is a structural counterexample and an expected future
admission decision, not an executed rejection by a nonexistent resolver.
[Commands and observations](runtime-component-sourcing/external-evidence.json)

No throughput, end-to-end compatibility, percentage of reusable CRT functionality
or overall maintenance savings is inferred from these component builds.

## Windows/runtime versions and qualification identity

| Identity | Information that must remain distinct |
| --- | --- |
| Guest contract | Actual DLL/API-set identity, export or ordinal, function/data identity, ABI/layout, return and memory effects, error and state relationships |
| Windows behavioral profile | API/loader/version behavior relied upon by the application; requested manifests/settings and measured OS behavior are different evidence |
| Runtime family and instance | Legacy system MSVCRT, versioned CRT or UCRT; exact shared versus private occurrence and its heap, error, table and lifecycle ownership |
| Provider implementation | Upstream/original provenance and the selected source/adaptation route |
| Artifact | Source revision, patches, configuration, target, producer tools and content digest |
| Qualification environment | OS edition/build, actual runtime DLL versions/hashes, inputs, test settings and independent receipts |

PE metadata establishes machine/format, import names/ordinals and structural
directories. It does not establish all hidden calling conventions, exact
comparison return values, callback-reentry policy or CRT sharing. A manifest may
express a request, but cannot prove the requested behavior is implemented; Forge
does not currently interpret embedded manifests as profile selectors. Imported
runtime names, version resources and producer versions are useful evidence, not
interchangeable version numbers. A Wine version-reporting override would not
establish a matching Windows behavioral implementation.

For `strcmp`, unsigned byte ordering and NUL termination are a stable comparison
target for the bounded contract. The new legacy Windows corpus establishes
specific normalized return values; exact behavior outside that corpus,
over-reads/fault order, target optimizations and other runtime implementations
still need qualification. One
source implementation could serve several profiles only after those observable
requirements are shown compatible. The signedness result is a **provider build
configuration** difference, not a Windows-generation difference. Wide strings,
locale and NLS versioning are explicitly outside this leaf.

For the table, Microsoft documents an opaque representation that may change and
requires initialization before use and reinitialization after execution. That
prevents inferring a universal table ABI from three familiar pointer fields.
The MinGW fallback's selected CRT build branch and its exposed operations must
be pinned; its behavior cannot be assigned to every legacy or modern CRT.
[Microsoft table contract](https://learn.microsoft.com/en-us/cpp/c-runtime-library/execute-onexit-table-initialize-onexit-table-register-onexit-function)

The existing initial Windows oracle remains the repository's recorded **Windows
Server 2022 build 20348**, system MSVCRT **7.0.20348.5756**, DLL SHA-256
`dde047f12a6b954773284e058631d9939ed1ef1d0f853d4343c320774129ab6e`.
The new `strcmp` capture observes that same DLL digest/version on runner image
`20261129.381.1`, OS revision `20348.5870`, using Python 3.12.10 at source commit
`974bdc9dc90e5314474dc10bf013d503d69b3f58`. This is new reference execution;
the earlier termination/stream observations remain historical. Their exact
environment and producer identities remain in the
[existing termination archive](../../tests/differential/fixtures/startup/termination/README.md)
and [Windows metadata](../../tests/differential/fixtures/startup/amsg-exit/windows-observations.json).
Wine 8 observations remain separately identified.

A modern table-contract comparison would justify one additional exact runtime
environment once RTP.2b chooses its target family/layout and reference driver.
That comparison was not performed; the fresh legacy `strcmp` capture does not
qualify the table APIs. No additional OS generation or runtime family is claimed.

## Licensing: findings, routes and unresolved questions

The provenance JSON files distinguish **confirmed source notices** from
**engineering assessment**, **project recommendation** and **unresolved legal
questions**. Source files, included headers, generated declarations, import
thunks and separately linked dependencies do not automatically share a license.
An upstream badge and a successful link are insufficient artifact classifications.

For the ReactOS leaf, the selected implementation files lack individual grants or
origin notices. The root contains GPLv2 text and a runtime-linking exception; a
nearby MinGW-derived header has different terms. This does not justify labelling
the complete selected implementation public domain or assuming the exception
covers copying it into Forge and AOT/LTO fusion. The root exception also must not
be ignored by making a blanket claim that every possible use is prohibited.
Resolve file provenance and exception applicability before adoption; prefer the
clearer musl source path for the immediate leaf comparison. [Exact evidence](runtime-component-sourcing/provenance-leaf.json)

The musl source has the pinned project grant/notices recorded with the relevant
file. It is the simpler examined source-distribution route, subject to preserving
the applicable copyright and permission notices in a shipped component or port.
This does not confer rights to unrelated runtime code or to the translated
application. For MinGW, the implementation's public-domain notice is only one
part of the actual closure: included headers and the generated import archive
retain their own identified terms. The import archive describes dependencies;
it is not a static copy of Microsoft's MSVCRT implementation.
[Actual table closure](runtime-component-sourcing/provenance-stateful.json)

### Assess the actual integration and distribution form

| Form | Engineering assessment and project decision |
| --- | --- |
| Incorporate source in Forge's native runtime | Keep Forge-authored adapters and upstream source/notices separately identifiable. The musl leaf and the audited MinGW closure are candidates subject to their precise notices, modifications and semantic qualification. ReactOS leaf incorporation waits on its missing provenance/exception assessment. No incorporation occurs in this PR. |
| Separate open-source provider library | Preserve matching source, build/patch records and applicable notices. Separation assists auditing; it does not itself establish license compatibility or a working replacement route. Identify whether guest or native, static or dynamic, and whether it is actually distributed. |
| Translate a guest PE and include generated code | Translation does not erase the input's license. Track generated code back to the source closure and retain notices. For copyleft candidates, determine the corresponding-source and recombination requirements for the resulting artifact, including any LTO boundary. |
| Locally use a supplied provider | Record the exact artifact and intended activity separately from technical/behavior status. Local possession, permission to run and permission to transform are different questions for proprietary inputs. Open-source local experiments do not constitute a general clearance for distribution. |
| Distribute a completed port | Inventory the application, provider, Forge runtime and actually incorporated dependencies together. Retain applicable notices and satisfy the selected source/relink/replacement route. This investigation neither releases a provider binary nor authorizes a new distribution. |

For Wine-derived LGPL candidates such as the shortlisted ReactOS stdio file,
the established [Forge distribution policy](../licensing.md#third-party-runtime-source-and-distribution)
already records source, notice, modified-file, relinking and replacement routes.
An AOT static combination would need the covered source and changes, interface
definitions/build scripts, and adequate application objects or other permitted
materials to rebuild with a modified library. Cross-boundary LTO may require
retaining inputs before fusion, the relevant toolchain and a demonstrated
recombination procedure. A nominally separate dylib is insufficient if signing,
packaging or load policy prevents practical replacement. These are engineering
requirements for review, not a legal certification or a claim that LGPL prohibits
static linking. [Pinned LGPL text](https://github.com/wine-mirror/wine/blob/6677c044abb711f423fadfb61f2c9a37da6ff686/COPYING.LIB)

Build-only compilers, linkers and interpreters are recorded by version and role;
their full implementation trees are not imported into the component inventory.
Headers, startup objects, import members or generated tables actually entering an
artifact require their own assessment. The probes use original small generated
shim headers with recorded generators; they do not hide a copied SDK behind a
toolchain label. No source patch or generator may silently replace a rights gap.

Microsoft-specific acquisition, local transformation and redistribution questions
remain open for an explicitly supplied artifact. They are not prerequisites for
the open-source recommendations. See the [bounded external-provider discussion](runtime-component-sourcing/provider-walkthrough.md#microsoft-specific-route-stays-open).

## Maintenance cost and next work

The source-level unit that may be removed from Forge's responsibility is concrete:
a byte comparison loop, or a table family's allocation growth and lifecycle logic.
Guest addressing, original function identity, state ownership, callback/terminal
transitions, reference qualification and update review remain Forge work. Keeping
the source unchanged reduces patch drift but does not make the integration free.
The ReactOS leaf needs more provenance/configuration work than the musl alternative;
the table has more meaningful reusable policy but a much larger semantic bridge.

For a promising update rehearsal, Probe B compares the selected MinGW v12 input
with pinned v13. The implementation is unchanged between those pins and the
host lifecycle observations agree. The actual header/compiler/import inputs are
still locked independently, so this does not qualify arbitrary future toolchains
or eliminate upstream-update review. [Update evidence and limits](runtime-component-sourcing/stateful.md)

| Existing task | Consumer, prerequisite and smallest reviewable scope | Acceptance / recommended model |
| --- | --- | --- |
| **RTP.2a — comparative leaf qualification** | Use `musl-strcmp` against the existing `crtStrcmp` boundary, carrying forward the new Windows return corpus and required normalization. Extend memory/fault/error and independent Wine evidence; optimize native borrowing only after MEM.2b. Keep the separate FP comparison already required by RTP.1. | Exact integers versus sign, high bytes, first-difference/NUL boundaries, faults/access order, error preservation and negative substitutions; independent receipts. Decide source reuse, retain adapter or defer. **GPT-6.2 Sol, high** for fixtures; **Astra, high** for semantic review. |
| **RTP.2b — stateful qualification** | Use `mingw-onexit` as one complete named table contract. First settle the intended CRT/export/layout profile and source/compiler assumptions; reuse existing legacy references as a contrast. Host/source/reference work can start now; guest execution waits for admitted callbacks and required image support. | Initialization/reinitialization, allocation failure/rollback, reentry, terminal callback effects and distinct instances; explicitly reject mixed owners. Do not replace legacy cleanup based on similar names. **GPT-6.2 Astra, high**. |
| **RTP.2c — reproducible provider build** | Consumer is an accepted RTP.2a/b candidate. Turn this opt-in recipe/closure into a locked build only after its behavioral and rights disposition is established. | Two clean artifact builds, source/config/toolchain digests, imports/exports/data/init roots, notices, dependency provenance and an update rehearsal; no ordinary-build downloads. **GPT-6.2 Sol, high**. |
| **RTP.3 — provider architecture specification** | Consume the two real routes and external-artifact walkthrough plus stable MEM ownership contracts. Specify the smallest metadata and binding/lifecycle boundary. | Existing signature authority reused; distinct runtime occurrences, data/function identity, explicit selection conflicts/failures, separate technical/behavior/rights status, no silent fallback. Documentation PR, no registry/loader implementation. **GPT-6.2 Astra, high**. |

No additional task is justified by these findings. Required multi-image work is
already RTP.4a; broader exceptions, concurrency and memory remain separately
sequenced. Each implementation or specification follow-up should commit, push
and open its own focused PR, report its exact head/checks, and leave merging to
maintainer review.

## Memory and Resource Safety

Leaf probes borrow host buffers owned by the Python/ctypes harness; guard-page
fixtures own and release their host mappings. No guest address is dereferenced
by native source. Linux guard pages exercise selected host over-read boundaries,
not Forge's guest resolver or Darwin VM behavior. Native source is trusted host
code and is not sandboxed by this investigation.
The Windows reference likewise borrows valid host-owned buffers and holds the
verified system module live across its calls; it exercises return values only,
without guard faults, error-state, concurrency or guest execution claims.

Stateful probes give each table one allocator/release authority and track active
and detached allocations across callbacks. Callbacks borrow that host state;
failure and nested execution cases verify outstanding allocations are released
under the examined normal-return semantics. Independent tables do not exchange
allocation ownership. The stateful record identifies precisely which source and
harness were instrumented, failed sanitizer attempts, and the leak-check limit.
Guest callbacks, abandoned frames and multithreaded use remain unexercised.

External inspection owns only disposable copied files and subprocess results; it
does not load or call the selected provider. The production memory, state, tests,
expectations and publication gates remain unchanged. The final verification
record distinguishes local probe coverage from repository/hosted checks.
