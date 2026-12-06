# Explicit provider composition

This is **proposed architecture for RTP.3**, grounded in the source audit in
[RTP.1a](../runtime-component-sourcing-research.md). It is not a Blueprint schema,
an implemented CLI, or an executed resolver. No candidate in this investigation
has a new Forge compatibility qualification.

Follow-up: the canonical specification is the
[runtime provider architecture](../../runtime-provider-architecture.md). This
walkthrough remains the original RTP.1a proposal and its recorded evidence.

## The same guest requirement, two selections

Use one bounded requirement: the `msvcrt.dll!strcmp` import of a particular guest
module/runtime occurrence. Its native binding authority is
[`crtStrcmp` in the service catalogue](../../../runtime/include/forge/service_signature.h).
The selected artifact must also satisfy the *behavioral* profile established for
that boundary; the export name and C signature are insufficient. Other imports,
direct internal calls and mutable cells of the occurrence retain their own
coherent ownership requirements. A one-export experimental DLL is not an MSVCRT
replacement.

The following compositions are illustrative. The first column describes what
would become a default only **after** RTP.2a qualification. There is no currently
qualified musl default. The second is an explicit alternative, representable even
without an official qualification label. File identities are recorded by the
[external-artifact inspection](external-evidence.json); source identities and
build configurations remain in [leaf evidence](leaf-evidence.json).

| Decision | Prospective qualified default | Explicit user-supplied artifact |
| --- | --- | --- |
| Required contract | Existing `crtStrcmp` reference plus an exact behavioral profile and guest occurrence | The same requirement; explicit selection does not rename or weaken it |
| Implementation | Pinned musl scalar implementation (`musl-strcmp`) | Pinned ReactOS scalar implementation (`ros-strcmp`), built externally under the declared probe configuration |
| Selection input | A future qualified composition chooses its locked artifact | An explicit path and expected digest choose one artifact before defaults are considered |
| Observed artifact | Windows AMD64 PE32+ component exporting `strcmp` | Separately inspected Windows AMD64 PE32+ component exporting `strcmp` |
| Ownership | No allocator, FILE, locale, callback registry or mutable CRT data claimed by this leaf | Same bounded absence of state; adding exports/dependencies requires another closure assessment |
| Compatibility | Requires the measured legacy return normalization plus remaining access/fault/error qualification | Unverified behavior remains visible, including configured signedness and the measured raw exact-return mismatch |
| Licensing | Link to source-closure notices and reviewed distribution route | Link to the external artifact's provenance; ReactOS notice/exception questions remain unresolved |
| Present execution | Blocked: no provider selection/multi-image execution, and qualification is unfinished | Blocked by the same execution capabilities, independently of provenance/qualification status |

Selection of an unverified provider can be an explicit future policy decision.
It cannot make an incompatible ABI, unsafe state-owner combination or unavailable
execution mechanism admissible. Nor does an official qualification label itself
grant redistribution rights.

## Minimum record and existing authorities

| Information | Existing authority to reuse / necessary addition |
| --- | --- |
| Guest requirement | Parsed import/export facts from `Module` and dependency edges, plus canonical `ServiceBinding` references for native boundaries. Include name/ordinal, function versus data, forwarders and approved aliases. Extend the catalogue only for a real new native adapter. |
| Guest layout and calling ABI | PE machine/format and the selected guest calling/record layout. A native provider separately identifies its host architecture and Forge adapter ABI; host ARM64 and guest x64 are different fields. |
| Artifact | Exact digest, source revision, ordered patches, build configuration, producer toolchain and target. A source recipe is not itself the produced artifact. Record dependency digests and init/TLS/unwind roots where present. |
| State domain | Explicit runtime-instance/occurrence identity, authoritative guest data, allocator/free family, error/locale/TLS owners, initialization, rollback and teardown. A stateless leaf must declare that limited scope rather than imply a complete CRT. |
| Callback and memory effects | References to existing access/call contracts: borrowed or retained addresses, checked memory, callback targets/signatures, reentry, terminal results and quiescence requirements. No second memory map. |
| Capabilities | Required multi-image binding, imports, instructions, loader events, callbacks, exception/FP behavior, threading and memory support. Admit the actual dependency closure. |
| Behavioral profile | Required and measured behavior, explicit exclusions, oracle OS and DLL hashes, compiler/optimization settings, test receipts and remaining unknowns. Qualification attaches to a combination, not an upstream project's name. |
| Provenance and rights | File-level notices, generated sources, dependency licenses and a separate local-use/distribution assessment. Keep unknowns explicit. |
| Decision evidence | Observed facts, inferred compatibility and user selections remain distinguishable, with the selected artifact/owner and the reason an alternative was rejected. |

The runtime's existing native catalogue is not a universal DLL ABI database.
Guest-to-guest binding should preserve admitted code/data and original ABI
identities; it should not require an invented native signature for every guest
export. Where a bridge is required, reference or extend the existing authority.
Data exports additionally require stable guest storage, layout, mutability,
relocation and lifetime. An accessor does not replace a directly readable cell.

### Requirements by provider form

| Form | Required inputs beyond a path |
| --- | --- |
| Prebuilt guest PE | Machine/ABI, immutable bytes/digest, exports and forwarded/data identities, complete dependencies and loader/TLS/unwind roots, admitted code/callback targets, guest instance ownership and behavioral profile. Preserve its original declared lifecycle. |
| Native adapter | Supported host/Forge C ABI, reviewed catalogue bindings, checked guest accesses, explicit state/lifecycle and callback bridges, error/terminal effects, trust and distribution assessment. A dylib that merely exports a familiar C name is not an adapter. |
| Source-build recipe | Locked source/dependency/patch/configuration/toolchain inputs and provenance; reproducible output plus all admission requirements of the produced guest or native form. A successful source build does not authorize execution. |

Native adapter code executes inside the host process. Forge's guest checks do not
sandbox it: an incorrect adapter can access host memory or resources. User-supplied
native adapters therefore need an explicit host-code trust decision as well as
technical ABI admission. A guest PE follows the translator's admitted execution
and checked-memory mechanisms; that is a distinct boundary, not a license claim.

## Resolution order and contradictions

**Proposed order:** preserve observed requirements; apply explicit selection for
the named occurrence/contract; detect competing selections and ownership
conflicts; validate artifact and capability closure; evaluate behavioral policy;
then select a qualified default only for still-unselected requirements. Validate
the completed composition, including every default, against the same technical,
behavioral and ownership requirements. A default must not conflict with an
explicitly selected state owner. Record provenance and rights disposition
separately for the intended activity. Do not silently try another provider when
an explicit selection fails.

| Contradiction | Expected architectural outcome | What was actually exercised here |
| --- | --- | --- |
| Missing `strcmp` export | Reject satisfaction of this requirement; identify artifact and missing function/data identity | Proposed rule; no missing-export rejection executed |
| Wrong guest architecture or calling/layout ABI | Reject before execution; report required and observed ABI | A real ARM64 PE exporting `strcmp` was inspected against the x64 requirement; the rejection itself and other ABI checks remain a walkthrough |
| Registration from one table provider and drain/free from another | Reject mixed owner/representation unless an explicit compatible transfer contract is qualified | Source analysis plus stateful host isolation tests; no mixed-provider Forge execution |
| Guest DLL selected while DLL lifting/multi-image binding is unavailable | Report unsupported execution capability; preserve the explicit choice without native fallback | Source-confirmed `ENTRY_DLL` barrier; Forge CLI was unavailable locally |
| Two explicit providers for one occurrence/export | Report ambiguity/conflict; no path-order winner | Proposed rule; no resolver exists |
| Technically eligible but unverified behavior | Require explicit policy acceptance and retain unverified status; never issue a qualification receipt | Proposed rule; neither leaf was admitted or run by Forge |
| Unknown distribution rights | Keep the rights question and intended activity explicit; do not infer clearance from successful inspection | Provenance audit; no provider binary is distributed by this PR |

An exported name alone cannot prove a function's ABI, absence of data aliases,
safe ownership, or compatibility. In particular, a PE's AMD64 machine field does
not prove every entry uses the public Win64 C convention. Conversely, different
upstream revisions with equivalent qualified behavior need not require different
Windows profiles.

## What current inspection can do

Current `forge inspect <image> --dll-path <directory> --format json --strict`
can inspect PE/dependency facts. Search order is documented in
[inspection](../../inspection.md): a winning incompatible file is reported rather
than silently falling through to another directory; same-directory case
collisions are ambiguous. API-set/forwarder and export binding limits still apply.
This is useful precedent for visible failures, not a production provider resolver.

The current environment has no built Forge CLI. The external-artifact walkthrough
therefore uses the available pinned LLVM PE inspector and records that narrower
stage. The original source of each copied artifact and the copy's digest must
match. The negative control is an actual separate ARM64 PE with the requested
export present but the wrong machine; its rejection is an expected architectural decision, not an executed
Forge admission test. See [commands and results](external-evidence.json).

Current implementation gaps preventing either composition are: no provider
selection/Blueprint schema, no general export/data/forwarder binding, DLL lifting
rejection, no multi-image occurrence/lifecycle plan or cross-image call identity,
and unfinished behavioral/memory qualification. The table component additionally
needs an explicit table ABI, allocator/lock owner and cross-image callback bridge.
The `strcmp` leaves do not themselves require callbacks. No production code is
changed to bypass these gaps.

## Microsoft-specific route stays open

The same model can represent a user-supplied proprietary artifact without
hardcoding an approved vendor list. This investigation neither installs nor
translates one. Acquisition, local transformation/use, distributing an original
DLL, and distributing a translated or combined port are separate questions.
Microsoft's [redistribution guidance](https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files)
points to the applicable product license terms; the availability of an installer
does not settle each of those activities. An exact product/version, acquisition
terms, intended transformation and distribution plan would be needed to assess
that route. It remains open and outside the default open-source qualification
decision.
