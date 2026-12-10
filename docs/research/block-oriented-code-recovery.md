# REC.1 — Block-oriented guest code recovery

## Status, scope and recommendation

**Research proposal for architectural review. No production recovery, admission,
lowering, runtime or ABI change.** The implementation target remains Windows x64
on macOS ARM64. The experimental decoder and graph below are deliberately isolated
from Forge's production selectors and CPU qualification accounting.

**REC.1a qualification correction:** the D1–D11 architectural direction is
accepted for this follow-up; its decision text remains unchanged. The
[correction record](block-recovery/rec1a.md) separates the original observations
from the new indirect-candidate experiment and stronger validation of the retained
production specimen. This does not begin REC.2 or adopt a production change.

**INT.2b acceptance:** the [accepted BUILD handoff](#int2-accepted-build-handoff)
records explicit approval of INT2-D01's shared source, proof-context and native
realization mapping. The original REC pilot results and D1–D11 text are unchanged.

**Recommend a hybrid representation:** immutable, context-bound instruction
identities underpin a shared block graph; function and region views organize that
graph without owning each instruction exclusively. Keep a function's entry,
calling convention, unwind evidence and activation contract where those facts
are needed. Removing exclusive function ownership from recovery does not remove
the need to prove those execution obligations.

The bounded question is whether this representation can retain shared code and
partial control-flow knowledge without silently accepting ambiguity or missing
execution evidence. It is not whether any newly recovered block is already safe
to execute. The pilot establishes structural results only. It emits no LLVM IR
and supplies no new instruction-form qualification.

**Investigation baseline:** `9860bc2bac5a7536ffa863abd8b00b4685ccf24b`, fetched
from `main` on December 8, 2026, America/New_York. Production source observations
and inherited-contract comparisons refer to this revision. Producer commits,
input hashes, actual commands and retained outcomes are recorded separately in
the [experiment ledger](block-recovery/README.md). Later repository changes do
not retroactively requalify these observations.

| Evidence label | Meaning |
| --- | --- |
| **Current source** | Inspected implementation or test assertion at the baseline; an assertion is not an executed test result. |
| **Established owner contract** | A requirement explicitly adopted by its authoritative document, including still-unimplemented requirements. |
| **Measured** | A retained execution of the named bounded experiment, with input and producer identities. |
| **Derived** | Reasoning from identified facts, with its assumptions stated. |
| **Proposed REC** | A recommendation awaiting architectural acceptance. |
| **Unqualified / open** | Required evidence or an owning decision is absent. |

The [current architecture assessment](block-recovery/baseline.md),
[existing rejected specimen](block-recovery/specimen.md),
[controlled fixture contracts](block-recovery/fixtures/README.md) and
[experiment ledger](block-recovery/README.md) supply the detailed evidence.

## 1. Why this investigation has a concrete consumer

The existing `test_inferred_leaf_boundaries_and_effects` regression constructs
two inferred leaf entries that jump to the same final `RET`. The critical bytes
are `eb 06 cc cc eb 02 cc cc c3`: entries at offsets 0 and 4 both reach offset 8.
The intervening `cc` bytes are not on either selected path. Production recovery
expects an `overlaps decoded function` rejection in either call order.
[Existing regression](../../tests/integration/test_functions.py)

This is **shared instruction ownership**, not two inconsistent decodings of
one byte interval. Both paths identify the same one-byte `RET` at the same
instruction boundary. Changing the return's function owner would not establish
its incoming state or return authority; retaining one source instruction with
both incoming edges can express the observation without that ownership conflict.

CPU.0 proposed REC.1 but did not retain a particular real-world failed binary.
The selected input is an existing repository regression, not a commercial game
or a newly invented success substituted for a missing real-world failure.
The [specimen record](block-recovery/specimen.md) states the acquisition,
production reproduction, exact diagnostic, controls and any environment limits.

The hypothesis is deliberately narrower than a production architecture change:
**exclusive function membership is unnecessary for representing these bytes and
edges.** Whether one shared native body, duplicated native tails, or another
qualified arrangement best preserves their execution is a separate CPU/EXEC/BUILD
question.

## 2. Existing assumptions and their proper scope

The baseline already recovers basic blocks, follows direct calls, recognizes
bounded indirect transfers and infers some leaves without unwind records. It
is not a simple linear sweep or a requirement that every function have debug
symbols. The material boundary is how those blocks, proofs and translated bodies
are attached to a recovered function and its admitted entry.

The [baseline audit](block-recovery/baseline.md) traces all six requested
assumptions through parsing, analysis, CFG recovery, group recovery, analysis and
emission. Its findings separate:

- Required source/entry evidence from an incidental requirement for one exclusive
  function owner.
- Recorded metadata extents from inferred leaves' bounded decode windows and
  actually claimed instruction extents.
- A recoverable graph from an admitted execution closure.
- Logical function bodies from the current single-module compilation choice.
- Guest call/return obligations from the native calls that presently implement
  supported guest transitions.

Current `GuestBlock`, `Step`, `ResolvedCallSite`, `RecoveredFunctionGroup` and
`GroupAnalysis` remain their production owners. A later REC implementation must
adapt their proven contracts instead of registering a second authoritative
decoder, address map or instruction-admission table.
[CFG](../../compiler/src/lift/cfg.h) ·
[Recovery](../../compiler/src/lift/recovery.h) ·
[Design guide](../design-guide.md)

## 3. Recovery-model comparison

These are architectural comparisons, not benchmark results. The pilot tests the
hybrid candidate's structural mechanisms; it does not implement four production
engines or establish a performance ranking.

| Criterion | Function oriented | Block oriented | Region oriented | Hybrid: instruction anchors, shared blocks, derived views |
| --- | --- | --- | --- | --- |
| Recovery completeness | Convenient when reliable entries and boundaries exist; shared fragments can conflict. | Retains locally known code without a complete function. | Can retain connected fragments, but region limits need a separate rule. | Local graph facts survive incomplete function knowledge; closure is explicit. |
| Control flow | Natural call graph plus per-function CFG; cross-boundary jumps need special treatment. | Interprocedural edges have one representation. | Internal edges are easy; external region edges remain necessary. | Shared edges remain canonical; function views retain ABI interpretation. |
| Ambiguity | Can confuse ownership overlap with conflicting decoding. | Can record competing streams, but must still reject ambiguous admission. | A broad region may contaminate unrelated local evidence. | Conflict scope is explicit and independent of view membership. |
| Translation eligibility | Existing function entry/proof model fits. | Requires explicit incoming/outgoing state obligations. | Requires a coherent region entry/exit contract. | Keeps current function admission initially; future local admission is separately qualified. |
| Identity stability | Function boundaries can change discovery identity. | Block ends change after a new interior entry. | Connectivity changes can rename large regions. | Instruction versions remain stable under seed growth; block/view revisions change. |
| Incremental discovery | Reopens callers, callees and function analyses. | Worklist naturally adds destinations and splits blocks. | Can require merging or splitting whole regions. | Append knowledge, then recompute dependent views and revoke affected proofs. |
| Invalidation | Coarse function invalidation is simple but misses caller-dependent facts if byte-only. | Fine granularity is possible, with significant dependency cost. | Simple coarse invalidation, potentially expensive. | Start conservatively with snapshot invalidation; precision needs dependency evidence. |
| Compilation scalability | Whole-body units can be large; many tiny bodies also cost. | One LLVM unit per block can create excessive interfaces. | Regions can grow to image scale. | BUILD chooses partitions independently; REC does not promise bounded LLVM memory. |
| Optimization | Familiar intraprocedural and interprocedural analyses. | Cross-block dataflow stays possible; arbitrary native boundaries inhibit it. | Large regions expose optimization scope and increase live state. | Keep optimization and native cloning choices separate from source identity. |
| Diagnostics | Good function names, weaker fragment/conflict explanations. | Precise instruction, edge and missing-target diagnostics. | Good extent summaries, potentially coarse failures. | Names plus exact evidence and source anchors, at higher metadata cost. |
| Guest extensibility | Assumes a useful function model for each guest. | Requires architecture-specific decode and transfer rules. | Still needs those same guest mechanisms. | Common evidence/state categories; architecture owns bytes, mode and transfer semantics. |

Upstream designs support the representational distinction, not Forge's execution
qualification. GTIRB describes shared byte storage, code/data blocks and possible
overlap; its function helper uses auxiliary function information rather than
making functions the fundamental byte owner. Its proxy endpoints explicitly
represent external or unknown targets. rev.ng documents a large initial lifted
representation followed by separate CFG collection and function isolation.
These are **design precedents only**: no external engine, semantics implementation,
fixture or compatibility claim is adopted. [GTIRB representation][gtirb]
[GTIRB functions][gtirb-functions] [Proxy endpoints][gtirb-proxy]
[rev.ng artifacts][revng]

## 4. Recovered-code identity and provenance

### 4.1 Position, content and derived structure

The following are proposed logical identities, not a public schema or another
memory authority. The immutable input snapshot owns bytes. At runtime, MEM owns
the image occurrence, backing, mapping and current authority. REC names those
inputs; it cannot confer execute permission by allocating an identifier.

| Entity | Identity and version requirements |
| --- | --- |
| Image interpretation | Immutable image content, format/load interpretation, guest architecture/mode and decoder contract. Distinguish the artifact image from each runtime occurrence. |
| Source position | Image interpretation plus checked image-relative location. This is a location, not proof that an instruction exists there. A guest VA is resolved using the owning image/load context, never a native pointer. |
| Instruction interpretation | Position, exact consumed bytes/extent, relevant decoding context and rule/version. Conflicting interpretations remain separate candidates with an explicit conflict relationship. |
| Instruction version | A stable identity for the same bytes and interpretation as entry knowledge grows. Changed content or interpretation produces a new version. A physical path or numeric RVA alone is insufficient. |
| Entry evidence | Target instruction anchor, origin kind, origin location/record, scope, producer rule and source identity. Multiple origins must coexist without last-writer wins. |
| Block view | Ordered instruction identities, boundary/exit definition and graph revision. Splitting a block changes its view identity; references to source positions and instruction versions can remain meaningful. |
| Function/region view | Derived membership, entry set and purpose, with supporting metadata and its own revision. Shared membership is allowed; neither view supplies exclusive byte ownership. |
| Edge evidence | Source instruction, transfer class, destination/expression, ordinal when required, provenance, continuation and assumptions. Parallel edges must remain distinct even if they share a destination. |
| Recovery snapshot | All admitted discovery inputs, roots, annotations, rules, graph facts, conflicts, unresolved obligations and scope of completeness. Its version changes when knowledge relevant to a proof changes. |

An illustrative split starts with instructions `A, B, C` in one block. Discovering
an independently evidenced entry at `B` derives blocks `[A]` and `[B, C]`.
The instructions retain their versions; both block views, entry reachability and
incoming-state summaries are reassessed. An entry in the **middle of B's bytes**
creates a decoding conflict; it is not this harmless boundary split.

The pilot hashes its complete bounded byte window for conservative source
invalidation and derives instruction/block identifiers deterministically.
That is a bounded experiment, not a recommendation to hash an entire large image
once per instruction or a promise of minimal invalidation. Its annotation and
root-set identity does not grant those annotations trusted authority.
Its block identifier binds source, bounds and instruction sequence; a separate
recovery key binds graph knowledge. An unchanged block identifier therefore does
not authorize reuse of an old incoming-edge or effect analysis.

REC.1a also binds externally supplied indirect-candidate inventories to that
recovery key: the originating transfer, candidate locations, all evidence origins
and unsupported completeness assertions are discovery inputs. Changing any of
those facts invalidates dependent recovery evidence while unchanged source
instructions retain their identities. This is knowledge invalidation, not a byte
change or newly established CPU qualification.

### 4.2 Minimum provenance

Each recovery result must retain the image/snapshot identity, guest mode,
checked byte extent, exact selected roots, their evidence origins, the decoder
and recovery rule versions, all consumed metadata/annotations, and the status
of every required edge. A derived branch restriction also needs the proposition,
positive prerequisites, absence assumptions and affected consumers.

Observed bytes, parsed metadata, inferred targets and requested annotations are
different evidence classes. An annotation can introduce a candidate entry or
constrain a reviewed interpretation, but cannot assert CPU qualification,
erase contradictory evidence or manufacture a return capability. A name-only
debug annotation need not invalidate decoding; an entry, mode, extent or control
claim must invalidate the graph and affected analysis. PATCH owns transformation
identity and ordering; REC consumes the applicable record and records conflicts.
[PATCH boundaries](binary-modification-contracts.md)

### 4.3 BUILD identity reconciliation

BUILD.1's earlier proposal included image/body identity in each instruction and
body-relative regions. **INT2-D01 now accepts an interpretation-qualified source
instruction anchor, with body membership retained as an analysis view.** The
[accepted BUILD amendment](compilation-unit-contracts.md#int2-accepted-source-and-native-identity-amendment)
supersedes those earlier requirements within that owner, preserving their original
rationale and provenance. Entry-specific proof contexts and logical-body identities
remain valid concepts; source sharing does not establish proof interchangeability.

BUILD's unique native-definition rule can still hold: a native definition has one
owner even when several definitions are qualified realizations of the same source
tail. Source deduplication does not require native deduplication, cross-function
LLVM branches or one module per block. A future artifact must distinguish source
identity from context-specialized emission identity.
[BUILD identities](compilation-unit-contracts.md#22-recovered-code-and-evidence)

## 5. Control flow and incomplete knowledge

### 5.1 Edge kinds and destination status

Represent a transfer's **kind** separately from the **knowledge about its target**.
A branch can have a known address without a decoded or admissible destination.
A successful lookup is not an execution mechanism.

| Transfer | Required representation and unresolved obligation |
| --- | --- |
| Sequential execution | Exact next-instruction location and extent. Falling off the admitted window is an open boundary, never an implicit return. |
| Conditional branch | Taken and fallthrough edges, condition identity and any reviewed pruning proof. Neither edge disappears because a fixture happened not to take it. |
| Direct jump | Exact decoded destination and source evidence. Crossing a function view is not itself a decoding failure. |
| Direct call | Callee edge and a separate possible-return continuation obligation. A decoded fallthrough location alone does not prove that the callee returns. |
| Tail candidate | Direct/indirect transfer plus any evidence for a tail contract. A JMP across a conventional function boundary does not prove stack balance or native `musttail` legality. |
| Indirect call/jump | Target expression/origin, known target inventory if any, its completeness proof and an explicit unknown remainder. A partial target set cannot masquerade as exhaustive. |
| Return | A continuation requirement with caller/activation provenance, not an arbitrary statically guessed target or a native return address. |
| External/imported target | Image/import/service identity and unresolved or selected binding evidence. A name can exist before a provider or qualified adapter exists. |
| Terminal instruction/service | Explicit terminal kind and its effect/result contract. Terminal decoding does not qualify an exception or process-exit implementation. |
| Unresolved target | Known expression or pending address plus the exact missing evidence. Retain its source edge. |
| Unsupported target | Known reason admission cannot proceed, such as the mode or region lying outside the selected profile. |
| Ambiguous target | All conflicting interpretations/provenance and their affected source ranges. Do not select one by discovery order. |

Each relevant destination progresses through separately reportable facts:
**referenced/known location → decoded → structurally recovered → CPU and
translation qualified → execution mechanism admitted**. These are not a single
success boolean. An import can have no instruction bytes in this image but an
eventual service mechanism; a return is inherently activation-dependent. The
progression is an evidence checklist, not a rule that all targets have identical
storage or decoding stages.

The pilot retains sequential instruction edges as well as block-exit edges in
its reports. Its known call fallthrough is a **potential continuation**, not a
production normal-return proof. Symbolic returns and indirect transfers remain
visible. The pilot's static-closure label covers its selected roots and finite
decode vocabulary only; it never asserts whole-image completeness.

### 5.2 When a partial graph is valid

A recovered graph can truthfully say that it contains all currently justified
local facts and still have unresolved outgoing edges. This is useful for
diagnostics, incremental discovery and planning. Its status must include the
unresolved frontier and the scope of completed work. Unvisited executable bytes
are **unclaimed**; they are not proven data or globally unreachable instructions.

Global execution of a selected entry needs a closed, admitted execution policy
for every possible reachable transfer. Existing bounded indirect proofs and
terminal outcomes can satisfy their own contracts. This investigation adds no
dispatcher, interpreter, JIT, speculation or trap-based substitute for a missing
destination. An unresolved continuation therefore remains a blocker to a new
execution claim, even if unrelated local blocks can be retained as valid facts.

### 5.3 Partially resolved indirect inventories

The original R06 observation contains an indirect transfer with **no known
candidate destinations**. It demonstrates an explicit unresolved transfer and
does not establish a partially resolved target inventory. REC.1a preserves that
observation and adds independent R06a–R06g variants.

The corrected research input may supply bounded candidate evidence for a
particular recovered indirect instruction. A canonical candidate edge retains
its originating transfer, destination and the union of its independent evidence
origins. Destinations keep individual recovered, outside-region,
decode-unavailable or ambiguous classifications. Supplying the same destination
through several evidence records does not create several instruction identities.

The unresolved indirect edge remains present alongside the candidate edges.
Inventory metadata records an explicit unknown remainder and unestablished
completeness. Decoding every supplied candidate does not prove that the set is
exhaustive; an externally supplied exhaustive assertion is retained as an
unsupported claim and cannot close the graph. Invalid evidence associations or
contradictory evidence identities reject the research input explicitly.

This is a representation of supplied recovery knowledge. No target discovery,
jump-table analysis, symbolic execution or execution-admission mechanism is
implemented. The [correction record](block-recovery/rec1a.md) identifies the
independent fixtures, negative controls and evidence lifecycle.

## 6. Partial translation: necessary guarantees, not a new admission route

An independently recovered block can be a **translation candidate** without a
complete surrounding function. Actual eligibility is conditional on all of the
following obligations being satisfied by their owners:

1. **Input and boundary integrity:** exact image interpretation, instruction
   extents and legal entries; no unresolved overlapping interpretation in the
   admitted scope; content and metadata remain applicable.
2. **CPU qualification:** exact instruction forms, widths, prefixes, definedness,
   effects, faults and sequence obligations are admitted through the existing
   CPU-D9 contract. A decode-success label supplies none of this evidence.
3. **Incoming architectural state:** every admitted predecessor establishes the
   consumed registers, flags, origins and frame/stack facts, or a qualified entry
   contract carries those facts explicitly. A new entry can invalidate an old
   dominance or caller-dependent proof without changing bytes.
4. **Outgoing obligations:** all edges retain their conditions, continuation
   semantics and qualified mechanisms. A separately compiled artifact can have
   unresolved native relocations during staging, but final assembly cannot have
   unadmitted guest destinations.
5. **Memory and effects:** preserve MEM authority, borrow scope, event width,
   partial commitment and fault ordering. A block boundary is not automatically
   a memory-authority boundary or an architectural safe point.
6. **Exceptional and terminal transitions:** preserve the current tagged result
   and effect contract. A generic RIP field or a saved register array does not
   supply resumption, Windows exceptions or arbitrary unwinding.
7. **Provider and continuation integration:** calls and callbacks use the
   catalogue's declared ABI/effects and EXEC's invocation/activation rules.
   Shared return bytes do not share the callers' protected return capabilities.

The first two conditions can be investigated locally. Conditions three through
seven can depend on the surrounding graph and current execution profile. Thus
**local recovery validity is necessary but insufficient**, and block boundaries
do not eliminate interprocedural analysis. LLVM IR verification remains a later,
separate requirement. All pilot cases retain explicit unqualified CPU/translation/
execution status; none is promoted by a successful structural comparison.
[CPU qualification](../instruction-qualification.md) ·
[Managed effect qualification](managed-fault-effect-qualification.md) ·
[Program execution contracts](../program-architecture.md)

## 7. Ownership and cross-track handoffs

| Owner | Established input preserved | REC responsibility / proposed handoff | Open dependency |
| --- | --- | --- | --- |
| ARCH | Guest addresses, mode and ABI differ from native target layout; no second guest admitted. | Name architecture/decode context on each interpretation. | Exact mode/profile identifier and future mixed-mode consumers remain ARCH work. |
| MEM | Canonical snapshot/backing authority, checked addresses, sealed-image and content/mapping distinctions. | Reference input content and admissible code extents; report stale content evidence. | Runtime code invalidation, authority revocation and execution retirement are not supplied by a REC hash. |
| CPU | Production selectors/proofs plus adopted CPU-QD and CPU-D9 qualification. | Present recovered instruction/sequence obligations and missing evidence. | Qualify shared-entry state and effects before new production admission. |
| REC | Existing compiler recovery owns source structure and target evidence. | The REC.1a-accepted D1–D11 direction specifies shared instruction/block graph, provenance, frontier/conflict states and revisions. | Production representation and its execution qualification remain future work. |
| EXEC | Current native activation/protected-return and tagged terminal propagation. | Describe transfer and continuation requirements without selecting scheduling or resumption. | Shared-tail activation proof, exceptional exits and any future block entry mechanism. |
| BUILD | Current emission/publication owners; proposed semantic snapshots, units and dependency records. | Publish recovery facts/invalidations to the BUILD-owned dependency model. | Implement and qualify the accepted INT2-D01 source/proof/native-realization mapping; native cloning and partitioning retain their gates. |
| PATCH | Current input snapshots; proposed original/derived identities and fail-closed annotations. | Consume applicable annotations as evidence; preserve their conflicts and provenance. | Annotation trust, precedence and transformation-stage schema remain PATCH-owned. |
| RTP | Shared service catalogue and adopted provider ownership direction. | Keep imported destinations as bindings and effect obligations. | Provider composition cannot be inferred from recovered names or addresses. |

No detailed EXEC/CONC lease, carrier, context-capture or resumption proposal is
adopted here. Merged BUILD/ARCH/PATCH research retains its original proposal
status outside explicitly accepted INT.2 scopes in the respective owner documents.
The newer MEM implementation state at this baseline does not rewrite
older investigations' historical observations.

**Recovery and compilation units may differ.** BUILD can group several recovered
regions, retain whole admitted bodies in its first implementation, or later split
a qualified body. REC must not choose that partition or duplicate BUILD's
dependency authority. Recovery evidence independent of host lowering can be
reused across native optimization settings when its own inputs match, but CPU
qualification and EXEC/BUILD artifact compatibility remain configuration-bound.

## 8. Invalidation, correctness and failure policy

### 8.1 Invalidation causes

| Change | Facts that require reassessment | Authority and limit |
| --- | --- | --- |
| Executable bytes or image interpretation | Instruction versions, overlapping streams, affected edges, analyses and native consumers. | Input/PATCH identity feeds REC; MEM/EXEC handle any active runtime authority. No self-modifying-code support is introduced. |
| Architecture, mode or decoder rules | Consumed interpretations and all dependent recovery. | ARCH/CPU own the relevant profile. |
| New root, edge, callback origin or target inventory | Block segmentation, reachability, caller facts and negative proofs, even with unchanged bytes. | REC publishes changed knowledge; analysis/BUILD propagate dependencies. |
| Semantic recovery annotation | Corresponding candidates, conflicts, closure and analysis. | PATCH owns applicability and ordering; REC does not accept a flag that waives validation. |
| Metadata, relocations or load interpretation | Any decoding/target/address conclusion that consumed it. | Parser/image-plan authority; equal raw instruction bytes need not imply equal meaning. |
| CPU admission or semantic contract | Translation qualification and dependent semantic summaries. | Decoded structural facts may remain useful; their qualification does not. |
| Execution/provider contract | Incoming/outgoing obligations and final execution eligibility. | EXEC/RTP own those contracts; a REC graph can remain historically valid. |
| Native options, toolchain or partition | Corresponding native artifacts and configuration-dependent evidence. | BUILD owns reuse decisions; purely structural REC facts need not be recomputed. |

Start with conservative immutable snapshots and explicit invalidation. A fine
dependency graph and compatible-snapshot reuse are future optimizations. Hash
equality checks identity; it does not prove semantic compatibility. Historical
integrity, applicability to current sources and fresh qualification remain three
different operations. [Evidence policy](evidence-revisions.md)

### 8.2 Proposed invariants

| ID | Required invariant |
| --- | --- |
| REC-I1 | Every consumed byte/range and address resolves through the admitted source owner; no unchecked wrap, synthesized mapping or host-pointer substitution. |
| REC-I2 | A byte sequence is code only under an evidenced entry/path and a named decode context. Executable permission alone is insufficient. |
| REC-I3 | Every admitted instruction interpretation has a canonical version; shared references do not clone source identity or erase provenance. |
| REC-I4 | Every possible structural transfer is retained, or a named applicable proof justifies its exclusion. Parallel edge identity survives. |
| REC-I5 | Unknown, unsupported, conflicting and incomplete are distinct statuses; none is represented by an empty successful graph. |
| REC-I6 | Discovering an interior instruction boundary splits a view; discovering a competing stream records a conflict and blocks affected admission. |
| REC-I7 | Recovery status never asserts CPU semantics, execution availability, protected return authority or provider compatibility. |
| REC-I8 | New entries/edges invalidate incoming-state and absence assumptions even if instruction identities survive. |
| REC-I9 | Published evidence binds inputs, producer, interpretation, annotations and completion scope; stale evidence is rejected for current use. |
| REC-I10 | Source identity, analysis views and native emission ownership remain separate, with dependencies passed to the existing owning tracks. |

### 8.3 Failure scope

| Finding | Recovery action | Translation/execution consequence |
| --- | --- | --- |
| Malformed extent, arithmetic overflow, missing required input identity | Reject the input operation before decoding. | No artifact admission. |
| Unknown/truncated encoding at a reached location | Retain prior valid facts and explicit decode frontier, where the report contract permits a partial result. | Selected closure remains incomplete. |
| Decodable but unsupported CPU form | Retain structural instruction with its missing admission status. | CPU qualification/admission blocks the affected path. |
| Target outside the admitted region | Retain exact outgoing edge and unsupported/unresolved destination. | Needs additional admitted region evidence; never silently falls through. |
| Shared identical instruction on two paths | Keep one source interpretation and both provenance paths. | Incoming-state/continuation proofs still required. |
| Conflicting instruction interpretations | Retain conflict evidence and reject admission of the affected conflict closure. | No arbitrary first-entry winner. Unrelated regions can remain diagnostic facts. |
| Indirect target set not exhaustive | Keep known targets and unknown remainder. | Global selected-entry execution is blocked unless an already-qualified policy covers the remainder. |
| New root invalidates a branch or effect proof | Reopen/recompute dependent discovery and analyses. | Do not publish a mixed old/new semantic snapshot. |
| Missing/corrupt retained evidence | Explicit verification failure or incomplete evidence, according to its cause. | No qualification or current-applicability success. |

Conflict closure is an architectural obligation, not a claim that the small
pilot computes optimal regional isolation. Its reports can conservatively mark
the selected recovery graph ambiguous. No production failure is weakened.

## 9. Experimental findings and scalability boundary

The [experiment ledger](block-recovery/README.md) records the production
shared-tail rejection, the pilot's S01 representation, all R01–R12 outcomes,
independent instruction-disassembly checks, negative controls, identity
invalidation and measurements. The [fixture contracts](block-recovery/fixtures/README.md)
explain expected graphs independently of the pilot. Tests distinguish a matching
structural result from admitted translation and execution.

The original production observer's success check covered status and diagnostic
prose but did not enforce every structured observation reported here. REC.1a adds
one independently specified contract used by fresh capture and retained-output
validation, including the disjoint graph counts, wrapped CALL context and nested
shared RET/overlap context. Revalidating the historical output is a separate
verification event, not a new production execution or a retroactive claim about
the original observer. Its production source baseline remains the original
recorded revision despite subsequent integration of other tracks.

The experiment compares canonical instructions, block partitions, edge kinds and
targets, unknown destinations, conflict classification and evidence changes. It
does not execute these fragments, translate them through a new LLVM path, certify
x86 decoding generally, or benchmark a game. The independent disassembler checks
the selected byte/length/control evidence; it does not certify CFG completeness,
CPU semantic equivalence or correct guest return behavior.

Preliminary measurements report elapsed recovery work, available process/memory
metrics, instruction/block/edge counts, unresolved destinations, decode work and
evidence size with their exact scope. Production rejection and a small bounded
pilot do not perform equivalent work, so their timings cannot be advertised as
a speedup. Missing comparable production measurements are recorded explicitly.

**Scalability deductions, not measurements:** source-level deduplication can
avoid repeated decoding of the shared tail, but graph/provenance metadata has a
cost. A node per instruction plus per-instruction JSON can dominate small inputs.
The pilot hashes the fragment once per recovery, tracks byte ownership in a
per-byte map, scans the bounded byte window for unclaimed ranges and sorts the
recovered instructions. Byte-count-sized storage/scanning, whole-graph rebuilding
and rehashing on later entry discovery, and repeated provenance canonicalization
at high-indegree instructions are growth risks. The pilot bounds its inputs and
records those choices. Production would need measured indexing,
interned immutable source identities, worklist convergence and compact owned
records before selecting storage or caching strategies. BUILD's LLVM live-memory
problem remains separate from REC graph memory.

## 10. Decision recommendations D1–D11

The entries below retain their original REC.1 recommendation wording and bounded
evidence. REC.1a accepted their D1–D11 direction; INT2-D01 additionally accepts the
BUILD identity handoff in §4.3. References below to a proposed or future BUILD
amendment preserve the original decision rationale and now resolve to that
accepted mapping. Implementation and qualification remain separate; confidence
is not an execution-support label.

### D1 — Fundamental recovery unit

**Recommend:** shared blocks organized around immutable instruction anchors,
with function/region views. Alternatives are retaining exclusive functions,
using only flat blocks, or using connected regions as identity. The existing
shared-tail rejection and S01/R02/R03 favor separating source ownership from
function membership. Pure blocks discard useful entry/ABI structure; regions
change with connectivity and can become large. The hybrid costs more explicit
view/dependency bookkeeping. **Dependencies:** existing recovery owner, D2/D3
and CPU/EXEC entry proofs. **Confidence:** high for representing the bounded
case, medium for a production replacement. **Open:** corpus-scale benefit and
the smallest compatible extraction from current recovered groups.

### D2 — Recovery identity

**Recommend:** image/context instruction versions plus versioned derived blocks
and views; exact root/annotation/provenance sets bind recovery evidence.
Alternatives are raw VA, `(function, offset)`, block start alone or opaque IDs
without input bindings. R07/R12 and the shared-tail consumer expose their
instability or ambiguity. Content-sensitive identity is conservative and costs
hashing/storage; a whole-image change need not ultimately invalidate every
unaffected instruction, but fine-grained reuse is not demonstrated. **Dependencies:**
ARCH, input/MEM identity, PATCH and BUILD's accepted INT2-D01 identity amendment.
The [earlier proposed dependency and rationale](https://github.com/RecastIR/forge/blob/9d5c1b6a19c83015917cdc4da493b66acdd75c69/docs/research/block-oriented-code-recovery.md#d2--recovery-identity)
remain historical; this changes the dependency's acceptance status only.
**Confidence:** high for the distinctions, medium for the final schema.
**Open:** relocation/context granularity and exact dependency records.

### D3 — Function representation

**Recommend:** derived, possibly overlapping views with explicit entry contracts;
functions are not a universal prerequisite for structural recovery. Alternatives
are exclusive ownership or eliminating functions entirely. S01 and R02–R05 show
why exclusive membership loses useful structure; current call/return and unwind
analysis show why entry semantics remain necessary. Supporting several function
views complicates diagnostics and analysis caching. **Dependencies:** CPU/EXEC
entry and return proofs, BUILD logical bodies. **Confidence:** high for recovery,
medium for migration. **Open:** unwind/exception entries and conflicting metadata.

### D4 — Control-flow representation

**Recommend:** typed edges with independent target-knowledge states, explicit
unknown remainder and continuation obligations. Alternatives are untyped address
sets, dropping unresolved edges, or rejecting all partial discovery. R06/R08/R11
and existing table/return contracts support the richer model. It retains useful
partial facts but requires every consumer to respect status and scope.
**Dependencies:** CPU transfer rules, REC provenance, EXEC continuations and RTP
bindings. **Confidence:** high. **Open:** canonical expression representation and
parallel table-edge identities beyond the bounded pilot.

### D5 — Partial recovery

**Recommend:** retain locally valid facts with an explicit frontier; classify
global selected-entry closure separately. Alternatives are all-or-nothing
diagnostics or treating local decode success as complete recovery. R06/R09–R11
demonstrate the necessary distinctions. Partial reports improve diagnosis but
can mislead callers unless completion scope is mandatory. **Dependencies:**
status-aware REC consumers and BUILD snapshot validation. **Confidence:** high
for representation. **Open:** useful region-level rejection isolation in larger
graphs; the pilot remains conservative.

### D6 — Translation eligibility

**Recommend:** separate proof-derived eligibility, requiring CPU-D9 plus incoming
state, outgoing mechanisms, memory/fault and continuation contracts. Alternatives
are using decoder success, LLVM verification, or complete function membership as
the single gate. R10 and the adopted CPU contract rule out the first two; S01
shows the third is overly restrictive for structure but does not qualify its
replacement. Local eligibility may require nonlocal facts and limits incremental
compilation. **Dependencies:** CPU, EXEC, MEM, RTP and BUILD. **Confidence:** high
for the gate; unqualified for new shared-tail execution. **Open:** a retained
end-to-end sequence observer proving the proposed relaxation.

### D7 — Ambiguity

**Recommend:** retain conflicting interpretations and reject affected admission;
do not confuse identical shared instructions with overlapping decode streams.
Alternatives are first-discovered wins, speculative overlap support or rejecting
the entire image for every unrelated conflict. R03 versus R08 establishes the
distinction. Conservative selected-graph rejection can discard independently
usable regions; finer isolation needs complete dependencies. **Dependencies:**
architecture decoder semantics and REC conflict scope. **Confidence:** high for
fail-closed policy, medium for optimal scope. **Open:** deliberate overlapping
code remains an unsupported future consumer.

### D8 — Provenance

**Recommend:** retain origin-classed evidence for roots, instructions, edges,
excluded paths and annotations, bound to source/rule identities. Alternatives
are names/addresses alone or one overwritten origin. The production specimen,
R02/R03 and replay mutation controls require traceability. Metadata adds storage
and lifetime work, especially when serializing currently borrowed MC/source data.
**Dependencies:** parser ownership, CPU evidence policy, PATCH applicability and
BUILD owned summaries. **Confidence:** high. **Open:** compact canonical encoding
and lifetime-owning snapshot handles; no new public serialization API is selected.

### D9 — Invalidation

**Recommend:** immutable graph/evidence revisions, initially conservative
recomputation, with both positive and absence dependencies passed to BUILD.
Alternatives are byte-only keys, mutating published graphs, or introducing a REC
artifact cache. R07/R12 and current caller-dependent branch proofs show that new
knowledge can invalidate effects without changed bytes. Coarse snapshots are
simple and can repeat work; precision needs evidence. **Dependencies:** PATCH
input changes, REC graph, CPU/EXEC contracts, BUILD dependency authority.
**Confidence:** high for correctness rules, medium for practical granularity.
**Open:** compatibility across snapshots and bounded incremental algorithms.

### D10 — Compilation integration

**Recommend:** separate recovery identity from BUILD partition/emission identity;
allow many source regions per unit and qualified native realizations of shared
source code. Alternatives are one module per block, one region per module or
forcing deduplicated native tails. Current monolithic emission and BUILD.1's
owned-summary plan support separation, but the pilot performs no lowering.
Interfaces/state materialization can cost optimization and stack complexity.
**Dependencies:** BUILD identity amendment and unique native-definition ownership,
CPU/EXEC proofs, canonical shared state. **Confidence:** high for separation,
medium for mechanisms. **Open:** whether source sharing should first compile as
cloned tails or a shared qualified body.

### D11 — Extensibility

**Recommend:** common identity/provenance/status contracts with architecture-owned
decoding, control-flow and entry semantics; retain the sole Windows x64 profile.
Alternatives are x86 byte-pattern logic in generic owners or an immediate universal
ISA/plugin framework. ARCH.1 and the pilot's explicit mode rejection support the
boundary; no second architecture was exercised. Mode/alignment, delay slots and
special entry mechanisms can change block construction and must be qualified by
a concrete future consumer. **Dependencies:** ARCH and CPU. **Confidence:** medium
as a future design, high that native layout cannot choose guest mode. **Open:**
the first additional guest profile and its exact transfer/identity requirements.

## 11. Incremental implementation and migration proposal

This is a **proposal**, not authorization to begin REC.2 or change production.
Keep the accepted MEM sequence and independent BUILD/EXEC/ARCH work moving.

| Slice | Bounded change after architectural acceptance | Gate |
| --- | --- | --- |
| REC.2 — Shared-tail obligations and consumer contract | Specify image-scoped source anchors, graph/view revisions, typed edge status, incoming-state and protected-return obligations for the existing S01 consumer. Reconcile the explicit BUILD identity amendment. | Reviewed contract plus independently specified positive/negative execution observations; no production admission relaxation merely to complete a representation refactor. |
| Representation extraction | Add shared immutable source records behind the existing recovered-group owner while preserving current admission and emitted artifacts. Keep function views as compatibility consumers. | Existing recovery/CLI/differential behavior unchanged; lifetime and deterministic identity checks; no duplicate decoder or byte owner. |
| One qualified shared-tail expansion | Admit only the chosen identical-stream sharing case after CPU/EXEC proofs and reference/target observations cover both entry orders and state/return negative variants. | CPU-D9 instruction/sequence obligations, current supported native configurations, no weakened neighboring ambiguity rejection. |
| BUILD integration | Consume owned REC records/summaries and separate native artifact membership using BUILD's accepted implementation plan. | Snapshot compatibility, cross-unit state/continuation checks and BUILD's production qualification gates. |
| Broader partial discovery | Expand indirect-frontier diagnostics, metadata/entry provenance and regional invalidation for a concrete rejected workload. | Named specimen and bounded qualification; no general dispatch or speculative execution. |

REC.2 should answer whether shared source identity can preserve both callers'
register/flag definedness, opaque origins, memory effects and activation-specific
return authority. A useful observer must distinguish a wrong predecessor, lost
flag, altered return slot, dropped terminal effect and stale root/annotation
evidence. Native cloning is a legitimate alternative to shared native tails and
must be compared without assuming either representation is semantically free.

Remaining investigations include call-dependent branch pruning after new roots,
unwind and exception entry facts, jump-table edge multiplicity, imported/tail
adapter bindings, region-specific conflict closure, source-to-native debug maps,
large-image metadata/memory costs and true incremental recovery. None is closed
by the bounded structural pilot.

## 12. Source and evidence index

The [source inventory](block-recovery/sources.json) pins the inspected Forge files
to the investigation baseline and records external pages consulted on December
8, 2026. External documentation is mutable design context, not an execution
receipt or a promise of current API compatibility. No upstream code is copied
into the experimental decoder.

- [Production architecture assessment](block-recovery/baseline.md)
- [Rejected specimen and production controls](block-recovery/specimen.md)
- [Controlled fixture expectations](block-recovery/fixtures/README.md)
- [Experiment reproduction, scenario outcomes and measurements](block-recovery/README.md)
- [Pilot implementation](../../tools/block-recovery/)
- [CPU.0 REC handoff](guest-cpu-architecture.md#rec1--bounded-block-oriented-code-recovery)
- [CPU qualification authority](../instruction-qualification.md)
- [Memory authority](../guest-memory-architecture.md)
- [EXEC investigation](guest-execution-state-research.md)
- [BUILD contracts](compilation-unit-contracts.md)
- [PATCH boundaries](binary-modification-contracts.md)

[gtirb]: https://grammatech.github.io/gtirb/md_binary-representation.html
[gtirb-functions]: https://github.com/GrammaTech/gtirb-functions
[gtirb-proxy]: https://grammatech.github.io/gtirb/md__proxy_block.html
[revng]: https://docs.rev.ng/references/artifacts/

<a id="int2-proposed-build-handoff"></a>
<a id="int2-build-handoff"></a>

## INT.2 accepted BUILD handoff

**Accepted INT2-D01 (INT-R001/R012), December 9, 2026 (EST).** The
[explicit maintainer approval](https://github.com/RecastIR/forge/pull/97#issuecomment-7572871576)
accepts the shared source, proof-context, native-realization and unique-definition
mapping in [BUILD's owning identity contract](compilation-unit-contracts.md#int2-accepted-source-and-native-identity-amendment).
It resolves §4.3's former pending architectural handoff; implementation and
qualification remain open. REC D1–D11's accepted direction and pilot evidence stay
unchanged. This does not adopt the remaining BUILD1 proposals, require native
deduplication or authorize cross-snapshot reuse. The
[decision record](architecture-integration/int2/decision-register.md) retains
the remaining obligations and empirical questions.

REC owns admitted instruction interpretations, graph/view revisions, entry
origins and unresolved/conflicting edges. Analysis owns context-qualified proof
facts. BUILD consumes those facts to name and uniquely own native realizations;
REC does not allocate native definitions. A new root or split preserves
unchanged source instructions but invalidates affected graph/proof consumers.
A body projection is not exclusive ownership of its source bytes.

Source sharing permits separate native realizations for distinct incoming-state
proofs. Native deduplication, cross-function LLVM branches and one-unit-per-block
are not requirements. Conflicting interpretations stay explicit and block
ambiguous admission; finite observed targets do not prove an exhaustive target
set. New incoming evidence must revoke omitted paths before a new coherent
snapshot can authorize emission.

This future shared recovery is independent of a bounded serial unit
implementation retaining today's exclusive-body admission. Both routes retain
the same CPU/EXEC/MEM correctness gates, exact-snapshot rule and independently
qualified production execution obligations. Model graph success is not native
semantic qualification.
