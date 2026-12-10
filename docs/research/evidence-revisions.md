# Historical evidence and current applicability

Research tasks keep observations that were captured at one source revision. These
observations must stay verifiable as Forge changes. Three questions about such
evidence are kept apart, because each needs different evidence:

| Question | Operation | Evidence |
| --- | --- | --- |
| Is the retained evidence internally consistent and bound to the revisions it records? | Historical integrity | The retained records and the recorded revisions' Git objects |
| Do the sources an observation depended on still match at a given revision? | Applicability | The recorded source identities, compared with that revision |
| Has the current implementation been qualified? | Requalification | A new observation, captured and retained for that implementation |

A passing historical check says nothing about later revisions. An applicability
result compares identities only. It is not a semantic-equivalence analysis, and
it does not re-establish qualification.

[`evidence_revisions.py`](evidence_revisions.py) provides the shared mechanism, and
its [tests](test_evidence_revisions.py) run in CTest as `research_evidence`. The
first validator to use it is [RTP.2a's](runtime-leaf-qualification/README.md#verification).

## Historical integrity

`History` reads a file exactly as a recorded revision committed it, with
`git cat-file`. It never reads the working tree. A validator uses it for every
file outside its evidence directory: production sources, build files and the
provenance authorities a record cites. Files inside the evidence directory, such as
receipts, producers, harnesses and fixtures, are the evidence under test. They are
checked against the digests the records state.

For validators that bind several files together, `History.read_many` resolves
the requested revision once and reads all distinct blobs in one Git batch.
The returned read-only mapping contains immutable bytes from that commit and
belongs to that call's consumer. The reader retains no source or revision
cache; later calls read again. It rejects incomplete, malformed, non-blob or
content-identity-mismatched responses before returning any mapping.
Callers can set `History(..., timeout=seconds)` to bound each Git operation;
deadline expiration is unavailable history. BUILD validation supplies a
five-second bound. Existing callers that omit it retain their own execution
policy.

The validator also binds each recorded revision to the rest of the evidence. For
example, a receipt's revision must be the head of the capture run that produced it,
and every capture must descend from the audited revision. A receipt therefore
cannot borrow an unrelated revision whose files happen to match.

Outcomes:

- **Passed:** every recorded identity matches the objects of its recorded revision.
- **Failed (exit 1):** a recorded identity contradicts the evidence, for example a
  changed digest, receipt, stage, PE identity or revision binding.
- **Incomplete (exit 2):** a revision or record is missing. The validator names
  the missing revision and never substitutes current files.

## Shallow clones and missing revisions

CI checkouts are shallow, and capture commits often exist only on a pull-request
head. A missing revision is reported as incomplete, not as a contradiction. In a
shallow repository, an ancestry check that cannot reach the older revision is also
incomplete. Fetch the history the record names, for example:

```sh
git fetch --unshallow origin main refs/pull/46/head:refs/remotes/origin/rtp2a \
  refs/pull/48/head:refs/remotes/origin/prefixed-nop
```

Omit `--unshallow` in a clone that is already complete. Alternatively, pass
`--history PATH` to read objects from a complete clone.
GitHub also serves an individual reachable commit with `git fetch origin <sha>`.

## Applicability

An observation's scope comes from its own record where possible: the files and
SHA-256 digests a source audit or receipt lists. Some records name no files. A
validator can then declare a directory scope, which is compared by Git tree
identity. RTP.2a does this for guest translation, which depends on the Forge
implementation as a whole.

| Status | Meaning |
| --- | --- |
| `unchanged` | Every recorded or declared source identity matches at the target |
| `changed` | At least one identity differs. The report lists the changed paths. The historical observation stays valid for its own revision |
| `requalified` | The original scope changed, but a later retained observation of the same subject is `unchanged` at the target |
| `unknown` | A revision needed for the comparison is unavailable |

Toolchains, hosts, dependencies outside the scope and execution conditions are
not compared. `unchanged` and `requalified` are therefore necessary for applying
an observation to a revision, but not sufficient for current qualification.
The target defaults to `HEAD`, so commit work before assessing it.

## Expired hosted artifacts

Ledgers record workflow, job and artifact IDs and archive digests. Hosted artifacts
expire. Validators never download or rehash them, and a passing result makes no
claim about binaries that are not retained. Retained text receipts carry the
digests that the records bind.

## Recording a new observation

- Capture from a committed revision, and record that revision with each receipt.
  A locally captured HEAD with uncommitted edits does not identify its producer,
  so also record the digest of each producer and each production source.
- Keep new receipts beside, not over, the historical ones: use a separate
  directory or file name, with its own capture record. Never rewrite a historical
  digest, outcome or receipt to satisfy validation.
- Name the historical observation that a follow-up responds to, as
  [`prefixed-nop/capture.json`](runtime-leaf-qualification/prefixed-nop/capture.json)
  names the RTP.2a O2 rejection. The validator then checks both: the historical
  failure stays a failure, and the follow-up must succeed at its own revision.
- Extend the existing validator with the new record's bindings, and offer the new
  observation to applicability as a later observation of the same subject.
- Keep research validation opt-in. Only the hermetic mechanism tests run in CTest.

<a id="int2-proposed-cross-owner-reporting-and-restoration-contract"></a>
<a id="int2-cross-owner-reporting-and-restoration-contract"></a>

## INT.2 accepted cross-owner reporting and restoration contract

**Accepted on December 9, 2026 (EST), within INT2-D09/D10's documented scopes
and exclusions; INT-R009/R010/R011.** The
[maintainer approval](https://github.com/RecastIR/forge/pull/97#issuecomment-7572871576)
supersedes the pending status of the
[prepared amendment](https://github.com/RecastIR/forge/blob/9d5c1b6a19c83015917cdc4da493b66acdd75c69/docs/research/evidence-revisions.md#int2-proposed-cross-owner-reporting-and-restoration-contract)
only for common reporting/restoration vocabulary and investigation of dependency
precision. Existing validators remain the evidence authorities; no validator,
registry, CI gate or historical store changes in INT.2b. The accepted vocabulary
describes their results without treating similarly named commands or exit codes
as identical. No implementation, empirical observation or current qualification
is supplied by architectural acceptance.

| Dimension | Required distinctions |
| --- | --- |
| Historical integrity | Valid retained record; contradictory record; incomplete because a record/producer object is missing |
| Original observed result | Passed, failed, incomplete, unavailable or not executed, exactly as retained; historical validation success does not rewrite this result |
| Source applicability | Unchanged, changed, requalified, unknown, or unsupported assessment when the owner provides no applicable operation |
| Environment applicability | Required guest/native architecture, OS, toolchain/configuration, runtime/ABI, observer/reference and stage identities established or outstanding |
| Required execution availability | Available and consumed, missing/expired, unavailable-required or not requested; no execution inferred from preparation |
| Observation completeness | Required inventory/configurations/comparisons complete or explicitly incomplete; a narrowed inventory cannot make an old claim pass |
| Contradiction | A false identity or inconsistent observation stays distinct from absent history or legitimately failed behavior |
| Current qualification | Derived only by the existing owner from applicable complete required observations; never a manually assigned green status |

CPU, MEM and EXEC retain their claim/receipt/comparison semantics. IO/FS retain
their explicit historical/applicability operations; NET's generic failure exit
and lack of a target-applicability operation require an explicit reporting
adapter or an unsupported-assessment result. BUILD, HOST and PATCH retain
their exact producer/build/ABI/transformation scopes. A cross-owner consumer
must not interpret exit 1 universally as semantic contradiction or historical
exit 0 as current native qualification.

Prefer documentation of these mappings first. Add a small adapter only when an
actual aggregate consumer needs it; do not replace semantic validators, recode
old evidence schemas or create another qualification ledger.

### Minimal restoration guidance

Use the existing History mechanism, exact Git objects, registered producer
inventories, and already retained bundles. A convenience restoration inventory,
if justified, contains only producer object IDs, their existing owner record,
available fetch/ref or committed bundle path/digest, and the existing historical
validation command. It contains no duplicate observations and grants no
applicability waiver. Verify exact object identities after restoration, then
validate historical integrity and source applicability separately.

A missing-object check in a disposable clone followed by restoration should
change incomplete history into an inspectable record while preserving recorded
failures. An unreachable producer cannot be replaced by current sources or a
nearby merge. INT.2's
[qualification reconciliation](architecture-integration/int2/qualification-reconciliation.md)
records the actual resource/IO restoration and full retained inventories.

### Precision without loss of provenance

A whole-file dependency may be conservative yet valid. Narrowing it requires
owner-reviewed complete consumer dependencies, including semantic sources,
observer/comparator logic, compiler/toolchain identity, configuration and build
recipe. Candidate improvements are stable owner-specific build recipes, scoped
fixture-generation dependencies, explicit consumer inventories, shared immutable
source identities, and derived indices. They are alternatives to measure, not
permission to delete inconvenient source entries.

Measure contract-transition fan-out, digest/registry size, validation time/RSS,
review effort, recapture/runner cost and relevant-change detection. Demonstrate
relevant semantic/observer/compiler/configuration/build edits still invalidate
while genuinely unrelated edits do not. Preserve every historical contract,
explicit successor transition and current execution gate. INT2-D10 accepts the
investigation boundary only: no source-scope dependency is removed or narrowed.
Any later narrowing requires separate owner approval supported by complete
dependency review, relevant-change controls and preserved historical replay.
