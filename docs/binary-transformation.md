# Binary identity and reproducible transformation contracts

**PATCH.1 with PATCH.1a corrections — bounded INT.2 identity/adoption scope
accepted; remaining PATCH.1 proposals retain review status; no production patch support.**
This remains the authoritative PATCH owner. INT2-D01/D02/D12 accept only the
[identity and adoption clarification below](#int2-accepted-identity-and-adoption-clarification);
they do not adopt the entire PATCH-D01–D16 register or the proposed PATCH.2 profile.
The initial implementation remains PATCH.2 work. Windows x64 → macOS ARM64 is
the sole production target; the research model below admits no executable.

A transformation produces a new, explicitly identified guest input. It never
mutates an existing analyzed image, bypasses ordinary admission, or changes the
correctness contract of the original program.

The [PATCH.0 investigation](research/binary-modification-preservation.md),
[source audit](research/binary-modification-contracts.md) and
[ecosystem assessment](research/binary-modification-ecosystem.md) remain historical
research. This document records the PATCH.1 recommended dispositions below and
the separately accepted INT.2 scope. Their original
experiments and [PATCH.0a replay](research/binary-modification-replay-validation.md)
are unchanged. New bounded specifications, retained observations and reproduction
commands are in [the PATCH.1 experiment guide](research/binary-modification/patch1/README.md).

## 1. Baseline and authority

The exact baseline is
[`9860bc2bac5a7536ffa863abd8b00b4685ccf24b`](https://github.com/RecastIR/forge/commit/9860bc2bac5a7536ffa863abd8b00b4685ccf24b).
It contains the accepted PATCH.0/PATCH.0a investigations and COMP.2/HOST.0
research. Acceptance of research does not adopt every proposal it contains.
The source audit against PATCH.0's `800a1d745473c676c4ab978b728bf84ac67e60b2`
finds the relevant PE input/parser, recovery, image-memory, publication and
runtime memory/VirtualProtect implementations unchanged. Later owner research
and CPU qualification infrastructure retain their own revisions and scope.

PATCH.1a continues from reviewed PR head
`9a3a1a770b0b8c5a5fa6fd0235464c1737d0fc67` and reconciles main through
`49405676941d95289b7e6fd7d3993eed2519ae0f` (ARCH.2 guest composition and CPU.3d
sequence qualification).
Those changes do not alter the audited production PE, recovery, publication or
runtime memory implementations. Their guest/target and CPU qualification owners
remain authoritative. The original PATCH.1 producer, capture, case inventory and
observations retain their historical identities; the corrected capture is
separate. PATCH.1a fixes independent qualification provenance and bounds work
before input acquisition without expanding the transformation profile.

| Owner | Implemented behavior at this baseline | Requirement or proposal consumed here |
| --- | --- | --- |
| PE input/parser | `InputFile` owns one descriptor, physical identity and snapshot. `ParsedImage` owns the snapshot and borrowing COFF object. Its public constructor accepts `InputFile`, not an arbitrary immutable buffer. | PATCH.2 must extend this owner with a distinct owned derived-input path and original publication protections; it must not reopen the original filename or invent a physical identity for memory. [Input](../compiler/src/pe/input.h), [image](../compiler/src/pe/image.h), [parser](../compiler/src/pe/pe.cpp). |
| Analysis/REC | Analysis owns its parsed input; recovery owns admitted CFGs and borrowed call/byte facts. Recorded and inferred-leaf rules differ. | Fresh recovery of each completed derived image; exact snapshot-bound instruction evidence. Broader REC proposals remain downstream. [Analysis](../compiler/src/analysis/analysis.h), [recovery](../compiler/src/lift/recovery.cpp). |
| CPU | Existing instruction selectors/proofs and CPU-D9 qualification authority. CPU.3c adds independent-reference infrastructure, not blanket instruction qualification. | Both encodings and all affected observations must satisfy the existing owner; no PATCH instruction ledger. [Qualification](instruction-qualification.md). |
| MEM | Adopted sealed-image contract; managed PE-entry startup rejects writable executable sections. Function/embedded paths retain G10. | Every enabled PATCH artifact mode needs qualified immutable executable content, with uncovered modes excluded. G10 is not resolved by this contract. [Sealed images](guest-memory-architecture.md#sealed-image-contract). |
| EXEC/CONC | Existing managed invocation, protected return and tagged terminal outcomes; current managed-chain restriction. | Compilation-time edits grant no execution, callback, continuation, concurrency or resumption authority. Broader EXEC/CONC research stays proposed. [Runtime ownership](runtime-architecture.md#resource-ownership-and-borrowing). |
| BUILD | Current emission/publication is monolithic. BUILD1-D designs are explicitly Proposed. | Preserve BUILD's artifact/dependency authority and conceptual identity distinctions; no claim of an implemented partition manifest, canonical cache key or reuse API. [Decision status](research/compilation-unit-decisions.md#authority-and-evidence). |
| HOST/RTP | Current macOS ARM64 emission and native service catalogue; target configuration/general provider composition are separate owner work. | Guest transformations carry guest interpretation; native target, ABI, providers and toolchain remain HOST/RTP/BUILD inputs. [HOST](research/host-platform-portability.md), [RTP](runtime-provider-architecture.md). |
| Output publication | Destination checks protect the captured input physical identity and directory entry; completed output replaces the destination through the existing publication owner. | Carry all original protections through derived input lifetime; failure before publication preserves the previous native output. [Publication](../compiler/src/output/publication.cpp). |

**Implemented**, **required by this contract**, and **downstream proposal** are
different statuses throughout. The model demonstrates bounded contract behavior;
it supplies none of the missing production integrations in this table.

## 2. Decision dispositions

“Adopt” in the historical PATCH.1 table below records a recommended bounded
architectural requirement, subject to its PATCH.1 review gate. The explicit
INT2-D01/D02/D12 acceptance is limited to source/content/proof/native identity
separation, original/derived/ordered-plan provenance, consumed startup naming and
demand-driven adoption with all existing correctness obligations preserved.
It does not promote every PATCH-D01–D16 row, select the full PATCH.2 profile or
supply production implementation/native qualification. The identifiers retain
their PATCH.0 meanings; no parallel decision numbering replaces them.

| Decision / disposition | Authoritative owner and scope | Invariant and failure behavior | Evidence | PATCH.2 or later obligation |
| --- | --- | --- | --- | --- |
| **PATCH-D01 — adopt bounded pre-lifting edits** | PATCH plans; PE/REC/CPU admission; one exact PE32+ AMD64 input | Transform private bytes before fresh parse/recovery. Unsupported profile rejects before publication. | Existing snapshot seam; E2–E4 | Implement only §4; retain full ordinary validation. |
| **PATCH-D02 — adopt distinct identities** | PATCH owns operation/plan/stage/provenance; input, REC, MEM and BUILD own their domains | Content, interpretation, occurrence, recovery and native artifacts cannot substitute for each other. Wrong domain or stale identity rejects. | §3; E1/E5 | Typed owner integration; original publication protection survives derived storage. |
| **PATCH-D03 — adopt fail-closed selection** | PATCH resolution | Every selected operation must apply exactly. Missing/ambiguous/wrong bytes fail the whole transaction; excluded optional rows remain excluded. | COMP.2 missing-target finding; E2/E4 | No success-shaped skip path. |
| **PATCH-D04 — adopt exact locators only** | PE mapping and REC boundaries, consumed by PATCH | Exact image plus file offset/RVA and expected full extent. Locator agreement is necessary, not authorization. | Current `mapRva`; E2/E3 | Prove region ownership and instruction boundaries independently; signature/fuzzy matching deferred. |
| **PATCH-D05 — preserve separation; defer annotations** | REC facts and PATCH edits | No annotation can replace source evidence or CPU admission. Unknown annotation operation rejects. | Program fact/override contract | No recovery annotation API in PATCH.2. |
| **PATCH-D06 — defer function substitution** | REC/CPU/EXEC/MEM/RTP | No replacement function, native call or original-body continuation is admitted by a byte plan. | Existing invocation/continuation rules | PATCH.3 must establish complete invocation/effect/ownership contracts. |
| **PATCH-D07 — defer replacement adapters** | HOST/RTP/EXEC | Guest bytes are not a native executable implementation. Native replacement operations reject. | Service catalogue and HOST audit | Separate target-qualified bridge and lifetime evidence in PATCH.3. |
| **PATCH-D08 — adopt immutable admitted code** | MEM sealing; REC proofs; EXEC activation | Derived executable bytes must agree with compiled semantics for every active execution. An uncovered artifact mode is not admitted. | MEM G10 audit; PATCH.0 E4 | Close or explicitly exclude each §10 path with owner evidence. |
| **PATCH-D09 — adopt ordered stages only** | PATCH | Explicit finite order, preceding selected prerequisites and conservative full-target overlap rejection. Failure has no published candidate. | E4/E5 | No rich DAG, inferred commutativity or semantic conflict solver; PATCH.4 owns expansion. |
| **PATCH-D10 — adopt private transaction** | PATCH candidate; PE validation; output publication | Original immutable; only a fully validated result can enter compilation. Failed candidates never produce success receipts. | Existing publication boundary; E4 | Test real parser/recovery and publication failures; no filesystem durability claim from this model. |
| **PATCH-D11 — adopt ownership and conservative invalidation** | BUILD, with REC/CPU/MEM/RTP dependencies | Regenerate the complete derived compilation request. A local byte diff cannot authorize artifact reuse. | BUILD consumed dependencies; §11 | Integrate owner identities when implemented; no second BUILD key/cache. |
| **PATCH-D12 — adopt separate qualification** | CPU and application qualification owners | Intended difference AND all declared preservation observations required. Original evidence cannot relabel itself as modified evidence. | COMP.2 observer controls; E6 | Separate Windows original, Forge original, Forge modified and independent modified oracle configurations. |
| **PATCH-D13 — defer instrumentation** | CPU/EXEC/application observer owners | Observer changes require their own identified configuration; instrumentation is unsupported by the initial edit profile. | Reviewed observation contract | No diagnostic-hook implementation in PATCH.2. |
| **PATCH-D14 — adopt data-only trust boundary** | PATCH resolver and embedding owner | Resolving descriptions grants no code execution, filesystem discovery or network authority. Unknown operations and limits reject. | §13; E3/E4 | Bounded decoding and owned data; no scripts/hooks/native loaders. |
| **PATCH-D15 — retain distribution boundary; defer policy** | Application/distribution maintainers | Identity/provenance does not grant redistribution rights. No input image need accompany a recipe/receipt. | Existing licensing policy and PATCH.0 assessment | No legal clearance or distribution mechanism is adopted here. |
| **PATCH-D16 — adopt identity separation only** | PATCH guest plan; HOST/RTP/BUILD native configuration | Identical derived bytes can have different native target/provider artifacts. Target identity never authorizes guest mutation. | HOST audit; §11 | Only the current macOS ARM64 target; future target admission remains owner work. |

## 3. Identity domains

### Content, interpretation and original input

`ContentIdentity` is the exact byte length and SHA-256 of every byte in the
immutable file snapshot, including headers, padding and other uninterpreted
bytes. Hash text uses lowercase hexadecimal; identity references encode that
canonical 64-character string with the string length prefix. The caller must
still compare lengths and validate the supported
identity algorithm/version. Filenames, timestamps, paths and application labels
are provenance metadata, never substitutes for content identity.
An explicitly selected or path-derived guest-visible startup name is separately
bound where consumed under INT2-D02; it does not become a content digest or replace
the original physical publication protection.

`ImageIdentity` binds content, executable/module role, observed PE32+ format,
AMD64 machine, and selected Windows x64 guest interpretation. The selected
interpretation cannot override contradictory observed facts. The first profile
has exactly one executable role, with no module graph or guest DLL execution.
Parser/admission contract versions are consumed dependencies; loaded address,
selected base and runtime occurrence belong to their downstream owners.

An original input is the owning snapshot plus its `ImageIdentity`, the original
open-file identity and captured directory-entry protection. Two physical files
with identical bytes can share content and image identity while having different
publication hazards. Replacing bytes at the same filename changes content even
when the path label remains the same. The memory-backed derived snapshot has no
fabricated inode/device identity; it retains links to every protected original.

### Resolved operation, plan and stage

A resolved operation identity binds the versioned operation kind, actual stage
input image identity, guest interpretation, exact target region,
address domain and resolution mechanism, checked offset/RVA/extent, expected
complete original bytes, replacement bytes, prerequisites, and applicable
profile/validation contract. Human names identify selection references only;
their spelling does not replace this identity.

A resolved plan identity binds original image identity, contract/profile and
canonical limits, the complete ordered selection inventory, prerequisites and
resolved operations. Optional selections are explicit; selected and excluded
are distinct outcomes. Every fact required to execute is owned by the immutable
plan. No stage consults the environment, reopens source paths or scans for another
target during execution.

A stage identity binds its ordinal, actual input identity, resolved operation
identity, actual output identity and validation result. Stage zero consumes the
original; each later stage consumes exactly the predecessor output. A later
request may refer explicitly to the original or previous stage; a declaration
of the original is checked against the actual stage input and rejects after a
prior edit changes it. It is never silently rebound. Even disjoint edits have
different stage input identities when their order changes.

### Derived and downstream identities

The derived content identity hashes exact final guest bytes with the same content
algorithm as the original. “Original” and “derived” are roles, not different hash
algorithms. In general a declared no-op can have equal content and distinct
provenance. **This first profile rejects every no-op operation and an empty
selected plan**; it does not encode inequality as a universal identity law.

Two plans can produce identical derived bytes, for example one two-byte data
replacement versus two ordered one-byte replacements. They have different plan
and stage provenance, equal final content, and no implied BUILD reuse decision.

| Domain | Owner and identity inputs | Consequence of a byte edit |
| --- | --- | --- |
| Original/derived file content | Input snapshot plus exact digest/length | New content is separately retained; original reference stays available. |
| Guest image interpretation | PE/admission owner: content, machine, guest profile, observed loader facts, contracts | Reparse the complete derived image; do not reuse observations from the original. |
| Loaded image/occurrence | MEM/runtime: interpretation, load configuration, mappings, occurrence and lifetimes | Content digest is not an allocation/backing/view identity or execution capability. |
| Source instruction | REC: admitted interpretation, checked location, exact consumed extent/bytes and decoding/semantic context | Changed source inputs change interpretation; adding a root alone need not rename unchanged source. |
| Recovered graph/function projection | REC: roots, entry kinds, graph membership, edges and evidence; analysis owns incoming-state and other proof contexts | Same RVA or unchanged instruction bytes do not establish equivalent graph knowledge, proofs or native realizations. |
| Semantic analysis snapshot | Analysis: complete recovery, caller/proof/effect dependencies and completeness | Recompute; unchanged bodies can receive different caller facts. |
| Compilation unit/native object/link artifact | BUILD with HOST/RTP: snapshot, plan, target, providers, toolchain, dependencies, exact products | Whole-request regeneration initially; no PATCH artifact key. |
| Qualification configuration | CPU/application owners: exact original/derived input, applicable plan and successful receipt, transformation contract, artifact, state, observer, references and comparison policy | Original and modified observations are separately applicable; equal derived content does not erase provenance requirements. |

## 4. First finite transformation profile

The profile is **one exact, immutable PE32+ AMD64 executable**, a finite ordered
list of fixed-length replacements, no change to image size or layout, and
immutable executable content throughout admitted native execution. Applicability
always binds the entire stage image. PATCH.2 begins with synthetic/open inputs
whose ownership facts can be established by existing owners.

| Operation | Exact admitted scope | Independent validation/owner | Qualification obligation |
| --- | --- | --- | --- |
| **Ordinary data** | Nonempty fixed-length bytes wholly within one file-backed, readable, non-executable, non-discardable ordinary guest-data region. Read-only or writable data may be supported only with explicit owner classification. | PE owns checked mapping and the complete metadata exclusion inventory. Analysis owns code/data claims. A section name or absence from top-level data directories is insufficient. | Observe changed bytes and all declared unchanged guest state, memory effects and resource behavior; revalidate and compile the whole image. |
| **Bounded instruction immediate** | Complete **five-byte `B8 imm32` (`mov eax, imm32`) → `B8 imm32`** replacement at one independently recovered instruction start; immediate must differ. Same opcode/form/length and no prefixes, control transfer, memory operand or altered boundary. | REC proves the complete instruction and conflicting-entry absence on the actual stage; CPU admits both encodings normally. PATCH's shape restriction can only narrow these authorities. | Exact EAX result/RAX zero extension, unaffected registers/flags/memory, normal control/completion and required configurations under CPU-D9/application owners. No broad MOV support claim follows. |

The instruction scope is narrower than generic equal-length non-control-transfer
replacement. Equal lengths alone do not prove decoding, preserved effects,
boundary stability or valid recovery. Changing only one encoded immediate byte
still requires the complete five-byte instruction as expected and replacement
data. A one-byte interior target rejects. PATCH.2 must exclude an instruction
outside this form even when the existing compiler supports it.

For data, reject headers, section tables, padding/unbacked tails, directory
records, import/export/relocation records and their referenced payloads, IAT/ILT,
TLS data/callbacks, unwind payloads/handlers/chains, entry metadata and all other
loader-owned or structurally interpreted bytes. Transitive payloads can lie
outside top-level directory extents. The current parser does not expose a complete
“all ordinary data” certificate: PATCH.2 must establish a bounded owner-produced
classification for its selected fixture/profile or leave that operation disabled.
Unknown ownership rejects. The model uses an independently authored, exact
three-section specimen with a known complete metadata inventory; it is not a
general classification algorithm.

Both operations exclude instruction insertion/removal, section changes,
imports/exports/relocations, entry/TLS/unwind changes, control-flow redirection,
function substitution, runtime writes, guest DLL/ASI plugins, executable scripts,
native rewriting, signature scanning and fuzzy cross-version matching. A
structural validator passing does not make any excluded operation admissible.

## 5. Applicability and target resolution

An authored description declares original or previous-stage applicability,
the exact expected image identity, an explicit address domain, target extent,
expected complete bytes, replacement bytes and operation kind. A file-offset,
RVA or combined locator is supported. VAs, native pointers and unspecified
domains are not accepted. A combined locator must independently map to the same
complete extent in both directions.

Resolution is deterministic and uses this order:

1. Validate constant-size contract/profile/guest and resource-policy values,
   then input length and bounded description inventory before acquiring content
   identity. Reject unsupported policies and oversized input without hashing,
   parsing, copying, candidate allocation or target resolution. Validate explicit
   selections and preceding selected prerequisites within the admitted bounds.
2. Acquire exact original content identity only after its byte bound passes;
   then inspect observed machine/format and selected guest facts. A malformed but
   bounded input may have acquired content identity without an admitted image.
3. For each selected stage, check the declared identity against the actual
   privately prepared stage input; do not resolve against a stale original.
4. Check nonzero equal byte lengths and extent limits before indexing or copying.
   Use `length <= limit - start` after checking `start <= limit`; never rely on
   overflowing `start + length`. Check the 32-bit RVA domain independently of
   file-offset host integer width.
5. Require unique section/mapping ownership of the entire interval, agreement
   of combined locators, initialized file-backed bytes and no raw/virtual alias.
   Reject unbacked virtual tails, section crossings and padding.
6. Check owner classification/permissions and all prohibited metadata extents.
   For an instruction, require the complete recovered extent and both supported
   encodings. Check expected bytes against the actual stage input.
7. Reject overlap of **complete target extents**, including unchanged instruction
   bytes; count them conservatively against the byte budget. Require prerequisites
   to have completed and retain all resolution observations.
8. Prepare that stage privately, recompute its image identity and validate the
   profile's structural invariants before resolving the next stage.

“Missing target”, “ambiguous mapping”, “wrong image”, “wrong bytes”, “overflow”,
“out of bounds”, “unbacked bytes”, “unsupported region”, “invalid instruction
boundary”, “unsupported encoding”, “overlap”, “missing prerequisite”, “resource
limit” and “final validation failure” are distinguishable causes. The internal
model's concrete codes are retained with each case; production codes belong in
the existing diagnostic owner when PATCH.2 adds a consumer.

A locator supplies a candidate. Neither an exact address, matching bytes,
maintainer label nor a future signature hit is independent permission to modify
that candidate.

## 6. Descriptions, selections and immutable plans

Keep five values distinct: authored description, explicit selection, resolved
plan, execution result and retained receipt. The first two are input data, the
plan is validated owned execution authority for this transformation only, and a
receipt records what actually happened. No public manifest schema is adopted.

The resolved plan contains contract/profile and identity version, original image
and guest interpretation, ordered inventory including excluded optional rows,
exact stage inputs and outputs, resolved target observations, complete expected
and replacement bytes, selected prerequisites, resource limits, required
validation contracts and expected outcome classifications. Defaults are resolved
before identity calculation. Descriptive labels and source paths are separate
diagnostic metadata. Dependency references resolve to explicit preceding
inventory positions; no environment-selected optional edit remains undecided.

Selected optional edits have the same failure behavior as required edits. An
unselected optional row is not applied and is recorded as excluded; it cannot
satisfy a selected operation's prerequisite. No implicit reordering, duplicate
selection, forward/cyclic prerequisite or missing selected prerequisite is
accepted. Rich dependency graphs and semantic composition are PATCH.4 work.

Plan storage owns defensive copies of bytes, selections and dependencies. Caller
mutation after resolution cannot change execution. Receipt and returned derived
bytes do not expose mutable aliases into the original or private plan. A
caller-provided callback is not a production plan capability; the model's final
validation injection exists only to test rollback and is passed a separate copy.

## 7. Canonical transformation identity

The model provides an explicit versioned reference encoding for these PATCH
identities, not a public manifest or a BUILD cache key. Its implementation and
fixed-vector tests are part of the contract review.

- SHA-256 is used with distinct content, image, operation, plan, stage and
  receipt domains. Content hashes exact raw bytes; all other identities encode
  an explicit domain/version before their fields.
- Strings are exact UTF-8 byte sequences with an unsigned 64-bit big-endian
  byte length. Byte arrays are length-prefixed raw bytes. Numbers are unsigned
  64-bit big-endian values after domain/range validation. Booleans/optional
  values have explicit presence tags, so absent and zero are not aliases.
- Field order is fixed by the versioned typed encoder. List count and order are
  explicit; no map iteration, decimal formatting, host integer layout or JSON
  key order contributes. Digest references are length-prefixed canonical
  lowercase 64-character hexadecimal strings, never host-formatted numbers.
- Full inventory order and explicit selected/excluded states are identity
  bearing. Prerequisites in the internal model are strictly ascending, unique
  preceding inventory positions; noncanonical index lists reject. An authoring
  frontend may normalize differently ordered source names to those positions
  before resolution; no canonical source-manifest formatting is required.
  Resolved defaults have one representation. A source label used only to locate
  a dependency is discarded after resolution to its position.
- Address resolution mechanism is identity bearing: exact offset, exact RVA and
  independently agreeing combined locators are deliberately distinct resolved
  contracts even when they point at the same bytes.
- Stage validation outcomes and versioned validation dependencies are identity
  bearing. Paths, timestamps, display names, host pointers and physical source
  identity are not semantic PATCH identity fields.
- Unknown versions reject. Any change to field meaning, defaulting, encoding or
  admission interpretation requires a new contract/identity version. An old
  receipt remains evidence of its old version; a new validator must not silently
  reinterpret it under changed semantics.

PATCH.1a retains `PATCH.1/model-v1` and `PATCH.1/identity-v1` for successful
transformation identities: their admitted profile, canonical fields, ordering and
successful receipt meaning do not change. Existing fixed vectors remain valid.
Qualification configuration gains independently required and observed original,
derived, plan, successful-receipt and transformation-contract identities, so its
contract and observer use explicit v2 successors. Failure processing uses
`PATCH.1a/processing-v2`; unavailable identities and phase/work observations are
not silently substituted into historical v1 records. The corrected report and
case inventory also use v2 schemas. These model versions do not version or
replace any CPU, application qualification or BUILD authority.

Equivalent resolved inputs produce identical canonical bytes/identities despite
different source paths and descriptive metadata. Material changes to bytes,
kind, input interpretation, address mechanism, order, prerequisites or selection
change the plan's semantic identity. Different provenance may yield identical
final content. Collision resistance is an identity assumption, not a proof of
publisher trust, semantic correctness or execution attestation.

## 8. Transformation transaction and publication

| Transition | Owner and retained state | Failure rule |
| --- | --- | --- |
| Check request and input extent | PATCH validates fixed policy values and bounded lengths before content-dependent processing. | Record observed length and pre-admission phase; content identity is unavailable. No hash, parse, candidate or resolution work. |
| Acquire original | `InputFile`/snapshot owner captures bytes and publication protections from the same descriptor. | No candidate or success receipt. Preserve source/path observations. |
| Resolve selections | PATCH reads immutable original and prepares private bounded stages; plan owns copies. | Keep classified failed resolution observations; destroy candidates. No partially prepared candidate is published to ordinary downstream compilation. |
| Prepare execution | PATCH rechecks original and plan identities; creates private candidate. | Original remains unchanged; no derived publication. |
| Apply each operation | Check stage input, prerequisites, expected extent and identity; apply exact bounded replacement; validate stage output. | Discard entire candidate on any late failure. Earlier prepared stages remain failed-attempt evidence only. |
| Revalidate final image | PE → analysis/REC → CPU/MEM gate owners validate the complete immutable derived input using normal rules. | No usable derived-input handle, successful receipt, compilation evidence or replacement output. |
| Publish derived input internally | Transfer one fully validated immutable owner plus its applicable successful receipt and actual resolved plan to the ordinary compilation request. | Caller receives either a complete result or failure, never a partially initialized owner or a caller-asserted plan identifier. |
| Compile and publish native output | Existing generation/output owners retain original protections and BUILD dependencies. | Translation/link/write/close/rename failure preserves existing native output under current publication guarantees. |
| Retain outcomes | PATCH receipt links actual transformation; downstream owners attach their own results. | Failed evidence stays failed; missing retention cannot be called a fully retained successful transformation. |

Each intermediate candidate must retain image length, protected metadata/layout,
unique mapping and the finite operation profile, with stage identity checks.
Full production analysis/recovery/admission is required on the completed candidate
before compiler use. Prior original-bound instruction evidence may support
resolution only if the owner proves its applicability after preceding edits;
otherwise recover the actual stage again. Nonoverlap alone cannot carry a proof.
An owner validator may inspect a private stage only to establish applicability;
those observations remain provisional until the complete transaction succeeds.
They are never published as reusable recovery or qualification evidence.

Original/derived parsed owners are separate. No mutation is permitted behind a
`ParsedImage`, `AnalyzedImage`, recovered group, COFF borrow, function range,
call-site pointer or compiled proof. The original owner or an independently owned
original snapshot remains available for original qualification.

The model establishes **in-memory all-or-nothing result publication**. It does
not test filesystem replacement, concurrent hostile path changes, crash durability
or a transaction covering native binary plus receipt. The existing output owner
provides its documented single-file temporary/close/rename behavior. PATCH.2 must
define receipt/output association without claiming atomic multi-artifact publish;
if complete durable retention is required, publish through a separately specified
BUILD owner protocol. Never promise a rollback of already visible output based on
this byte-buffer model.

## 9. Ordinary production integration boundary

PATCH.2 adds a bounded pre-parse input preparation path to the existing compiler
owners. A private candidate may be parsed for validation, but it is not exposed as
an admitted input until its validation gates complete. All downstream observations
derive from its own immutable storage and identify its content/provenance.

Required revalidation includes PE structure and guest machine, section extents
and mapping, permissions, imports/exports, relocations, entry metadata, TLS/unwind,
code/data classification, function eligibility, instruction boundaries, recovered
control flow, CPU admission and guest-memory requirements. The first profile's
structural exclusions reduce the edits permitted; they do not waive these gates.

The existing `ParsedImage(InputFile, ...)` interface is not already an immutable
buffer admission API. The smallest owner change is an owned snapshot representation
shared by file-origin and derived inputs, with explicit original publication
protection records. Keep the COFF object's borrowed storage alive through parsing
and analysis, and preserve move/destruction order. Do not create an independent
Go parser/compiler path, write an intermediate PE and reopen it implicitly, or
manufacture a source `UniqueID` to fit the old signature.

Normal recovery and CPU selectors decide if an encoding is admitted. A PATCH
annotation cannot turn unsupported bytes into an admitted instruction; successful
model decoding, equal length and LLVM verification are insufficient. No instruction
support is expanded by PATCH.1, so there are no new CPU-D9 form claims or hosted
`--require-qualified` selections in this change. PATCH.2 must use actual affected
owner claims and independent original/modified evidence.

## 10. Executable-content coherence and MEM.G10

The [MEM sealed-image contract](guest-memory-architecture.md#sealed-image-contract)
owns executable storage authority. Original file bytes, derived file bytes,
relocated/loaded guest storage, admitted instructions, emitted native behavior
and active execution are distinct. A content digest identifies a template; it
does not grant write permission, prove current mapping, or authorize an entry.

| Artifact/access path | Baseline observation | Required PATCH.2 disposition |
| --- | --- | --- |
| Managed PE-entry artifact | Startup invokes `validateExecutableLayout`, rejecting writable executable sections. | Candidate initial artifact mode only after the complete reachable/access-path sealing matrix is qualified; PE-entry rejection alone is insufficient evidence. |
| Recorded function root / embedded process root | `validateEntry` does not universally reject writable executable code. | **G10 open.** Exclude these PATCH artifact modes, or require owner fix plus qualification before enabling them. |
| Ordinary direct callee | `validateCallee` can admit recorded writable executable sections; some leaf/tail/indirect paths have stronger restrictions. | Audit every reachable callee/entry in the selected artifact. A protected root or a stronger special case does not close this path. |
| Static/direct translated stores and code-as-data reads | Image planning rejects some immutable writes and selects readable executable snapshots. | Check derived instruction/content identity agrees with readable bytes; no write/alias can change admitted code while native behavior stays fixed. |
| Runtime checked guest buffers | MEM core owns address-space access, backing/view identity and ceilings. | Include service writes, retained accesses, aliases and mapping lifetime in owner negative controls; PATCH creates no second memory map. |
| `VirtualProtect` and mapping changes | Bounded private non-executable data operations; no general Windows executable mutation mechanism. | Prove no protection/remap path makes admitted code writable or stale; unsupported attempts must fail through existing tagged outcomes. |
| Embedder/native retained pointers | Host authority and lifetime are separate from a guest page's label. | Exclude unqualified mutable backing/borrow paths or qualify sealing through MEM/embedding ownership. |
| Active invocation/continuation | EXEC holds protected frame/return authority. | Do not swap code versions under active execution. No runtime mutation, recompilation, quiescence or continuation manufacture. |

**MEM.G10a status.** The baseline column above records the PATCH.1 revision. The correction
implements shared immutable-backing admission and completes focused diagnostic and target-gate
controls. Required fresh native qualification remains outstanding; G10 is not globally closed. Its
[contract](guest-memory-architecture.md#executable-content-stability-contract) and
[per-path evidence](research/mem-g10-executable-coherence.md) record the exact revision,
tests and limitations:

- **Roots and callees.** Recorded and embedded-process roots, direct and register-call
  callees, and inferred leaves reject writable executable code.
- **Rows and aliases.** Executable borrowed rows require a null writable claim. Internal
  sources must establish immutable artifact-template backing. An RX view over mutable backing
  is insufficient. No writable row, view or stack may overlap executable native byte ranges in
  one instance; unrelated writable data remains valid.
- **Process artifacts.** Executable artifact rows must view the immutable template.
- **Existing behaviour that already met the contract.** Code-as-data reads use immutable
  relocated bytes, and `VirtualProtect` changes only exact read-write data.

The trusted host must prevent external mutation, incompatible aliases across instances and
distinct native mappings of one storage object, and keep descriptors/backing stable until all
borrows are drained. Address comparisons cannot discover all physical-storage aliases.

| Artifact mode | Owner guarantee consumed by PATCH.2 | Current production disposition |
| --- | --- | --- |
| Runtime-free or plain-runtime function | Region-specific REC admission, compiler-owned immutable code and image content for the module lifetime | Exclude until fresh applicable G10a native qualification; then still require PATCH original/derived evidence |
| Checked function, explicit or lazy registration | Same REC policy plus shared MEM backing/alias admission and EXEC activation lifetime | Same qualification exclusion; no separate PATCH registration checker |
| Embedded process artifact | Region-specific REC policy plus immutable managed templates, shared MEM admission and managed EXEC lifetime | Same qualification exclusion; v1–v8 descriptors share the backing contract |
| Managed PE-entry executable | Same guarantees plus stricter whole-image startup rejection | Candidate PATCH.2 mode remains conditional on the complete native sealing matrix |
| Writable/self-modifying code, runtime replacement, new execution modes | No applicable admitted execution guarantee | Explicitly excluded |

Validated derived images enter the original image's admission path. PATCH.2 adds no executable
stability tracker, writable-code rejection mechanism, alias checker, code invalidation or
replacement of compiled instructions. PATCH.1 owns transformation identity and provenance;
REC owns recovered code identity, MEM backing stability, EXEC lifetime and BUILD compatibility.
Closing G10 supplies one prerequisite and never independently qualifies transformation support.

The derived image identity must be retained with the admitted image template and
all owner proofs that depend on executable content. Any loaded initialization
dependency (relocation/loader writes or placement) belongs to the loader/MEM
interpretation and must agree before sealing. This is not a new code-version
counter, executable-memory implementation or runtime invalidation protocol.

Both proposed operation classes depend on this gate: even a data-only patch
executes compiled guest instructions. PATCH.1 can complete with G10 open; PATCH.2
cannot enable an artifact/access path without qualified enforcement or explicit
exclusion. Record the owning implementation revision and actual negative evidence,
not merely a research document's acceptance.

## 11. BUILD consumption and conservative invalidation

PATCH owns transformation identity and provenance. BUILD retains native artifact
identity, dependency validity, compatibility and publication policy. The current
BUILD.1 designs remain proposals; this contract does not adopt their entire
manifest, partitioning or cache architecture. The narrow INT2-D01/D02
[accepted mapping](research/compilation-unit-contracts.md#int2-accepted-source-and-native-identity-amendment)
governs source/proof/native identity and consumed startup naming within that owner.

| Consumer | Required derived-input dependency | Initial invalidation rule |
| --- | --- | --- |
| Loader/image interpretation | Exact derived bytes, parse/admission contract, guest configuration, placement and observations | Recompute all observations. |
| Recovery/control-flow proofs | Derived interpretation, exact roots/entry modes, complete positive and negative target/caller evidence | Recover and converge from the completed image; no reuse by equal RVA. |
| CPU obligations | Recovered instruction forms, definedness, effects, decoder/selector and semantic contracts | Reassess affected obligations under existing CPU authority. |
| MEM proofs/image plan | Derived code/data content, permissions, loader writes, selected ranges, aliases and sealing | Rebuild all applicable memory/proof inputs. |
| Semantic snapshot | Complete recovery, caller-dependent facts, summaries and proof completeness | A new coherent snapshot; do not splice original facts into derived analysis. |
| Compilation units/objects | BUILD request/snapshot/partition policy, exact consumed dependencies, HOST target and toolchain | Regenerate the complete native request initially. |
| Runtime providers/support | Imported identities, catalogue signatures/effects, provider ABI, shared image resources | Revalidate owner requirements; unchanged import spelling alone does not prove compatibility. |
| Linked artifact | Exact object/support inventory, execution contract, native link configuration and output identity | Relink and validate; protect existing output until completed. |
| Qualification | Input/artifact/configuration, original vs modified role, observer and reference identities | Original evidence stays original; new modified observations required. |

One changed instruction can invalidate caller facts, code-as-data constants,
negative target evidence, shared image support and other bodies. A one-function
diff is not a dependency proof. Original artifacts become inapplicable whenever
any consumed identity or required contract differs; unchanged content alone does
not establish that all consumed facts agree.

If two plans produce equal derived content, retain both provenance chains.
Do not automatically require distinct native code or automatically permit reuse.
BUILD decides from its complete consumed-dependency contract, including any
provenance/qualification inputs its consumer actually requires. The initial
implementation conservatively regenerates regardless. No production cache,
incremental algorithm or extra PATCH artifact key is introduced.

## 12. Receipts and separate qualification

### Transformation receipt

A successful receipt binds contract/profile/identity version, original image,
resolved plan and complete selection inventory, explicit ordering/prerequisites,
every stage input/operation/output identity, target address domain and checked
mapping/owner observations, expected and observed full original bytes, replacement
bytes, exact changed-byte intervals, stage and final validation outcomes, final
derived image, selected guest interpretation, and downstream identity links when
those owners produce them. “Not yet produced” is explicit; a model receipt cannot
invent a native compilation or qualification identity.

Changed-byte intervals describe actual byte differences, not merely declared
targets. For a five-byte instruction with one changed immediate byte, both the
complete five-byte target and one-byte difference are retained. Verification
reconstructs the selected chain against independently supplied original/plan
authority; checking a self-consistent receipt hash alone is insufficient. Missing,
reordered, contradictory or fabricated stage identities reject. Missing required
evidence stays incomplete rather than silently passing.

A failed attempt retains only observations actually acquired within its admitted
bounds: observed length, processing phase, optional original/plan identity,
completed private stages, attempted target and classified failure. Before
identity acquisition, identity is explicitly unavailable; an empty-input digest
is not a substitute. An unchanged-original claim requires the relevant original
content observations. A bounded private candidate's acquired hashes remain
diagnostic only. No failed attempt exposes a successful derived handle or success
receipt or establishes reusable compilation/qualification evidence.

Receipts need not redistribute complete original/proprietary images. They retain
the byte extents needed for the declared transformation, identities and references
to separately owned inputs. Content integrity is not authorization to distribute
the original, modified image, native output or embedded third-party bytes.
Reproducible transformation does not imply reproducible native compilation.

### Qualification configurations

Expected qualification, actual transformation and actual observation are separate
authorities. The expected contract selects the role, required input/provenance,
initial state, intended difference, preserved observations, observer and comparison
policy. It supplies no facts that the observation is required to establish.

For modified behavior, the model's owned validated transformation result binds
the independently supplied original, actual resolved plan, applicable successful
receipt, final image identity and owned derived bytes. Construction reconstructs
the transformation through the existing plan/receipt verifier, checks the actual
plan and final bytes, and rejects failed, missing, unrelated or contradictory
receipts. A caller-supplied plan identifier is insufficient. This boundary uses
the existing transformation receipt; it adds no second receipt authority.

The original observation path independently identifies original bytes and carries
no modified provenance. The modified observation path consumes the validated
result and derives its observed provenance from that result. Neither path receives
the expected contract as a source of observed facts or silently changes role.
Assessment compares actual provenance and actual observer/initial/final state with
the independently selected contract. Relabeling visible identifiers without valid
underlying result evidence cannot authorize modified qualification.

The applicable modified configuration binds original image, derived image,
resolved plan, successful transformation receipt and transformation-contract
version. Two valid plans can yield identical final bytes while retaining distinct
plan and receipt identities. Their observations pass their own configurations and
fail cross-plan substitution even when the observed behavior is identical.
Any future evidence reuse is an explicit CPU/application/BUILD owner policy;
PATCH.1a establishes no semantic equivalence between plans.

| Configuration | Independent purpose and expectation |
| --- | --- |
| Original Windows execution | Original exact input, original behavior contract and reference environment. Preserve this baseline. |
| Unmodified Forge recompilation | Same original input/defined observations under an identified native configuration. Compare with the original reference. |
| Modified Forge recompilation | Derived image plus plan/provenance and native configuration. Observe intended changes and all required preservation properties. |
| Independently established modified expectation | Reviewed specification/reference independent of the transformed implementation. It must not read the produced result and call that the expected value. |

Declare input domain, initial architectural state, intended behavioral difference,
all preserved registers/defined flags/memory/stack effects, control-flow and
completion requirements, API/resource effects, definedness, normalization and
required observation completeness before running a modification. Missing required
observations reject; exact integers and typed state cannot be hidden by a general
numeric tolerance or by suppressing pointer-looking values.

The bounded E6 specimen changes `mov eax,40` to `mov eax,42`. Its independent
expected values are fixed at 40 and 42, not inferred from whichever image is
presented. It observes modeled RAX zero extension, all other declared GPRs,
defined flags, memory/guard bytes, modeled memory/API/resource events, next PC
and completion. The deliberately defective result still returns 42 but changes
preserved state, and must fail. Incorrect immediate, absent observation and
relabeling original evidence as modified also fail.

These are explicit Go state fields, not physical register captures or execution
of the PE in Forge/Windows. Normal instruction, platform and application evidence
owners must supply native PATCH.2 observations. PATCH does not gain its own
authoritative instruction-support ledger, and an intentionally changed result
never justifies rewriting the original expectation.

## 13. Trust, work and storage limits

The initial representation is declarative, owned, data-only and finite. Resolution
does not load native libraries, run hooks/scripts/shell commands, download bytes,
discover files, execute plugins or write original application files. The research
runner accepts no arbitrary recipe or file-transformation command.

| Bound | Initial value / calculation |
| --- | --- |
| Immutable input extent | At most **1 MiB**; the research specimen is exactly **2 KiB**, with a stricter authored structural profile. |
| Inventory | At most **32** total rows, including excluded optional entries; at least one selected. |
| Individual target | **64 bytes** maximum; complete instruction target is exactly five. |
| Total selected target bytes | **1,024 bytes**, conservatively counting full expected/replacement extents, not only differing bytes. |
| Resolved canonical plan | **64 KiB** conservative budget: encoded plan plus owned expected/replacement bytes, prerequisite entries and a fixed per-operation allowance; check before retaining/publishing it. This is not a public serialized-manifest size. |
| Resolution work | No scanning or graphs: at most 32 ordered stages and bounded metadata/section inventory. Target resolution, stage validation, plan reconstruction, execution and final validation each perform bounded inspections/copies; the work witnesses distinguish these calls. Arithmetic and allocation bounds precede work. |
| Retained transformation receipt | **64 KiB** fixed conservative storage budget, with selection/stage counts bounded by the applicable operation policy; identity/metadata strings, hex byte observations and changed-extent counts are bounded before hashing, cloning or comparison. A reduced canonical-plan budget restricts planning, not this separate receipt ceiling. |
| Retained diagnostic text | **4,096 bytes** per failure; structured stage/selection records bounded by the same 32-row and byte limits. No unbounded input echo. |

Limit values belong to the contract version. A lower resource policy may reject
before resolution; silent truncation or implicit fallback is forbidden. Counts,
lengths and sums use checked arithmetic and bounded storage; unknown enum/kind,
negative/out-of-domain numbers, contradictory locators and malformed dependency
references fail explicitly. Changing a limit changes the resolved contract rather
than silently applying a different host policy to an allegedly identical plan.

The model's fixed metadata inventory bounds its parsing work. A production
implementation must additionally bound section/directory/record traversal and
diagnostic retention before applying this profile to arbitrary untrusted PE
files; the 1 MiB byte bound alone does not qualify a general parser. This remains
PE owner's validation, not a new PATCH parsing framework.

### Pre-admission and failure work

Processing follows explicit boundaries: fixed request/policy validation; input
length and description bounds; original content identity; structural inspection;
private candidate preparation; resolution/execution; and result retention.
Length reads are permitted before admission. Complete-input hashes, PE parsing,
metadata traversal, candidate allocation/copy, target resolution and full-input
diagnostic serialization are not. Unsupported policies reject before these
operations, including policies supplied to execution or receipt reconstruction.

Failure retention cannot restart prohibited input work. Pre-acquisition failures
record identity as unavailable and make no independently verified unchanged-byte
claim. Later failures distinguish acquired original content from admitted image
interpretation, and private candidate observations from published output. Work on
bounded candidates may be retained only when it actually occurred; final validation
failure still produces no successful receipt or derived publication.

Narrow internal model witnesses count complete-content hashes, PE inspections,
candidate allocations/copies and target resolution. Deterministic negative controls
require zero such work for pre-admission rejection, rather than comparing timings.
The research harness can independently construct or identify its own bounded
fixture; those harness observations do not claim that a rejected transformation
path hashed an inadmissible input. The counters describe this finite model and
do not establish general production parser complexity or resource accounting.

## 14. Bounded specifications and evidence

The research package is isolated under
[`docs/research/binary-modification/patch1/`](research/binary-modification/patch1/README.md).
It uses independently authored synthetic bytes and standard-library Go. Its
limited PE reader and MOV grammar are explicit models, never a production
admission authority. It changes no compiler/runtime source, CMake target, workflow,
CPU ledger or old evidence.

| Inventory | Required positive and negative observations |
| --- | --- |
| **E1 identity** | Equal bytes/different physical source; changed bytes/same filename; original/derived separation; different plans/equal final content; wrong input rejects. |
| **E2 target** | Exact file offset, exact RVA, agreeing combined locator; contradiction, wrong domain, missing/ambiguous/out-of-bounds/overflow/unbacked extent, wrong original bytes and interior instruction rejection. |
| **E3 profile** | Ordinary data and whole MOV edit; unsupported opcode, changed length, control transfer, metadata and structural-image changes reject. |
| **E4 atomicity** | One and multiple independent operations; overlap, prerequisite, late stage identity/applicability and post-preparation validation failure; original and published result preserved on every failure. |
| **E5 reproducibility** | Equivalent resolved identities; changed semantic identities; deterministic bytes; complete chain; missing/contradictory/reordered stage rejection; path independence and owned plan bytes. |
| **E6 qualification** | Separate original/modified success; intended fix plus preservation regression; incorrect edit; missing observation; original-evidence relabel rejection. |
| **F1 provenance correction** | Original observer accepts crossed plan provenance for equal final bytes; corrected original/result boundaries, reconstructed provenance, own-plan acceptance, both cross-plan rejections and missing/failed/contradictory receipt controls. |
| **F2 bounded-work correction** | Original oversized-failure path hashes rejected input; corrected policy/length/contract/profile rejection performs zero prohibited work; later bounded failures retain only acquired observations and no successful publication. |

The retained record fixes exact baseline and committed producer, source
identities, contract versions, complete case inventory, synthetic input and
resolved plan/stage identities, expected versus actual outcomes, negative controls,
failure classes and unavailable integration lanes. Validation logs identify actual
commands and toolchain. Historical integrity is distinct from applicability and
current requalification under the existing
[evidence policy](research/evidence-revisions.md). Later changes must keep this
record and create a separate capture; matching current source is not the definition
of historical correctness.

The successor historical verifier reads each inventory and source contract from
the independently selected producer Git objects. Original v1 capture integrity
remains valid even when current applicability changes. Corrected evidence retains
and checks substantive plan/receipt/content/provenance relations and bounded-work
phase/counter relations, in addition to complete case IDs and raw test outcomes.
Contradictory records reject even when a mutation recomputes artifact digests.
No historical producer executable or receipt-supplied command is run during replay.

Unavailable here: ordinary Forge admission of original/derived PE, Windows
reference execution, macOS ARM64 original/modified native execution, real
filesystem publication rollback, crash durability and MEM sealing qualification.
They remain explicit PATCH.2 obligations, never inferred from model test success.

## 15. PATCH.2 implementation and admission handoff

PATCH.2 is a dedicated production change against the then-current main, with an
exact re-audit of this baseline and all relevant owner changes. Its first public
consumer may expose only an internal/test-selected plan until syntax and error
ownership are reviewed. It need not invent a general public manifest.

1. **Input owner:** add owned immutable derived snapshots while retaining all
   original physical/path publication protections. Test source lifetime, path
   replacement, same-bytes/different-files, hardlink/symlink aliases, move and
   borrowed COFF/analysis lifetime. Never overwrite the original.
2. **Profile and mapping owner:** implement exact image applicability, bounded
   ordered plan resolution and private staging. Begin with this fixed MOV form
   and only data ranges with a complete owner-certified metadata exclusion
   inventory. Keep unsupported data classification disabled. Qualify offset/RVA
   agreement, overflow, ambiguity, unbacked extents and every excluded neighbor.
   Apply fixed policy and length checks before hashing, parsing or allocating;
   qualify absence of prohibited work on rejected inputs and preserve explicit
   unavailable identity in early failure diagnostics.
3. **REC/CPU:** resolve complete instruction boundaries on applicable stage inputs;
   admit both encodings normally; parse/analyze/recover the complete result.
   Test changed decoding, conflicting entries, malformed original/derived inputs
   and missing semantic evidence. No annotation-based admission override.
4. **MEM/REC/EXEC gate:** choose the artifact modes explicitly. The candidate
   default is managed PE-entry only; exclude function/embedded modes until their
   G10 paths are fixed and qualified. Cover reachable callees, direct/checked
   writes, loader writes, code-as-data, aliases, protection/remapping and embedder
   borrows. Record the implementation and native evidence that close each path.
5. **Transaction/publication:** run actual late resolution, parser/recovery/CPU,
   compilation, link and output failure controls. Verify original bytes and the
   previously published native destination remain intact. Retain failure records
   without success artifacts; state receipt/output durability separately.
   Bind the owned completed result to its actual original, resolved plan and
   successfully verified receipt before qualification or downstream use.
6. **BUILD/HOST/RTP:** regenerate all derived dependencies conservatively, consume
   existing owner target/provider identities, preserve the current platform and
   execution contract. Add no cache, partition policy or native extension path.
7. **Qualification:** execute original Windows, unmodified Forge and modified
   Forge cases with independent changed-behavior expectations and required
   preservation observations. Include a fix that succeeds while preserved state
   regresses. Use CPU/application evidence owners and actual configuration gates.
   Acquire observed provenance independently from the completed result, bind the
   required original/derived/plan/receipt/version configuration, and reject
   equal-content cross-plan substitution or manufactured expected provenance.

Admission is blocked until every applicable owner prerequisite is implemented
and qualified. Contract/model completion, a merged research PR or passing
unrelated CI does not open that gate. Function substitution, richer composition,
runtime mutation, plugins, new targets and commercial workloads remain outside
this handoff.

<a id="int2-proposed-identity-and-adoption-clarification"></a>
<a id="int2-identity-and-adoption-clarification"></a>

## INT.2 accepted identity and adoption clarification

**Accepted INT2-D01/D02/D12 (INT-R001/R019/R021), December 9, 2026 (EST).**
The [explicit maintainer approval](https://github.com/RecastIR/forge/pull/97#issuecomment-7572871576)
accepts the bounded separation of original input, immutable derived input,
ordered plan and provenance, the source/proof/native mapping, consumed startup
naming and demand-driven expansion. A concrete transformation consumer must
justify implementation; no correctness obligation is waived. This supersedes
the former pending INT.2 status and limits broader adoption wording in the
original PATCH.1/1a text to its review scope. It does not adopt the full
PATCH-D01–D16 register. The original rationale and provenance remain at the
[common audit baseline](https://github.com/RecastIR/forge/blob/9f292d082051d93e8e5ef4d34335fce8ecc363fc/docs/binary-transformation.md)
and in the unchanged historical research. General substitution, instrumentation,
runtime executable mutation and unsupported profiles remain excluded. The
[decision record](research/architecture-integration/int2/decision-register.md)
retains remaining implementation, qualification and empirical obligations.

Use the [accepted BUILD mapping](research/compilation-unit-contracts.md#int2-accepted-source-and-native-identity-amendment):
same bytes under the same admitted interpretation can retain content/source
identity, while different transformation plans retain distinct provenance.
A location shared by different recovery roots does not imply interchangeable
native realizations. Recompute graph/semantic proofs whenever their incoming
knowledge, roots, bindings or negative dependencies change, even where the
modified plan leaves particular instruction bytes unchanged.

The derived input has its own owned immutable bytes and ordinary parser/
admission path. Preserve the original captured physical publication protections;
do not invent a physical file identity for an in-memory result. Keep
guest-visible startup naming as a separately selected semantic dependency.
Regenerate under one exact semantic snapshot until a stronger BUILD dependency/
reuse contract is implemented and qualified.

MEM.G10's current admission enforcement and applicable bounded CI observations
are reconciled in [INT.2 qualification](research/architecture-integration/int2/qualification-reconciliation.md).
The original §1 baseline table and historical experiments remain historical;
they are not evidence of an unfixed current writable-callee admission defect.
Conversely, G10 does not supply a production PATCH stage or transformed/native
equivalence evidence. No model receipt closes those obligations.

The first unmodified application has no PATCH dependency. A selected static edit
later requires exact original/derived identities, independent intended effects,
preserved unrelated observations, normal executable sealing, and negative
applicability/rollback controls. An application requiring mutable executable
content stays rejected; a byte-edit recipe cannot waive that strategic boundary.
