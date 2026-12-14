# A receipt must account for a planned observation

[Overview](README.md) · [Authority map](authorities.md) · [Successor gates](migration.md)

## One expectation, independent evidence

Use one reviewed, versioned view of obligations composed from the current
owners. Keep [ordered CTest selections](../../../../tools/ctest-junit/selections.json),
configured fixture dependencies, lift and process inventories, test
assertions, independent reference definitions, qualification associations
and negative plans with their owners. Link an obligation to the authoritative
source and comparison rule. Do not copy expected bytes into a second Go
catalogue. For suites lacking independent coverage records, add reviewed
occurrence definitions to their existing Python inventory path first.
Where an expectation exists only inline, factor it once for the driver and
reader under separate review. Preserve independently generated reference
data. Historical traces cannot supply missing expectations.

```mermaid
flowchart LR
    R[Reviewed definitions and reference inputs] --> P[Bound plan]
    P --> O[Operation owner]
    P --> D[Semantic driver]
    D --> O
    O --> J[Acquisition and settlement journal]
    D --> S[Ordered assertions and effects]
    C[CTest and stage producer] --> A[Raw artifacts and timing]
    R --> V[Independent Python verification]
    J --> V
    S --> V
    A --> V
    H[Host admission history] --> V
    K[Independent commitment and operator bindings] --> V
    V --> X[Resource disposition]
    V --> G[Producer and aggregate eligibility]
```

These are proposed interfaces. They change no current wire format.

| Boundary | Required binding and source of truth |
| --- | --- |
| Plan before launch | Reviewed revision, tree and source closure, tool and observer identities, configuration, preset, unfiltered and selected graph, fixtures, ordered method and nested subtest occurrence, variant, base, mutation, reference, expected terminal and output policy. Bind conditional non-launch paths and shared producers explicitly. |
| Operation request and acquisition | Plan digest, grant and run, driver and suite instance, unambiguous ordinal and parent slice, physical cwd, ordered filesystem argv digest, relevant environment, stream roles, tool, input and published product identities. Reuse [Q2a descriptors](../../../../tests/differential/invocation.py) where applicable. Keep secrets outside records. |
| Execution facts | Distinct planned, refused, constructing, acquired and terminal events. Record primary exit or signal, expected refusal, timeout, cancellation or observation failure separately from cleanup exit. Bind both stream lengths, digests and exact bytes, routing, file effects, diagnostics, postconditions and signed terminal observations. |
| Ownership and consumption | Grant, queue and permit history, inherited expiry, elapsed times and clock domain, stop sequence, first terminal, authority checks, drain, seal, consuming wait, absence, outstanding family and borrowed-storage dispositions. Bind CPU and memory samples with coverage and uncertainty, work sums and wall intervals. |
| Producer close and download | Run, event, attempt, job, base/head/tested merge and tree, actual checkout, executable and archive identities, manifest, counts, bytes, digests, raw inventories, JUnit and logs. Reopen applicable files from the downloaded bundle, verify their exact producer and record exclusions. Never resolve a producer path against unrelated local files. |

## Independent reconstruction

1. Start from reviewed inputs and the actual tested source. Independently
   discover the registered graph and semantic partition. Compare order and
   exact membership with the expected configuration. Reject an omitted
   plan entry even when the producer omitted its execution too.
2. Build a ledger keyed by producer, suite, ordered occurrence and planned
   variant. Within each driver require exact order, repeated labels by
   ordinal and one terminal per required occurrence. Across workers verify
   the dependency order and partition instead of inventing a global test
   order. Verify each shared configuration once before its consumers.
   Reject duplicate, unexpected, reordered, cross-run and orphan evidence.
3. Match acquired commands to required inputs and outputs. Independently
   compare actual bytes, effects and terminal state with the reference.
   A planned compile rejection requires the right failure and no forbidden
   publication. A trap needs the specified signal. An expected timeout
   control still needs timely confirmed retirement. A watchdog failure of
   the enclosing suite can never satisfy that control.
4. Replay [settlement](settlement.md) from raw events and [admission](admission.md)
   from both [authoritative stores](history-integrity.md) and operator
   bindings. A frozen matching archive establishes historical consistency
   only. Live availability needs current evidence. Check time arithmetic and
   [cumulative limits](budgets.md) without resetting clocks. Require
   completed driver teardown, artifact publication and original CTest
   outcomes for qualification. Keep resource disposition independently
   decidable when semantic evidence is missing but safety evidence is
   complete. Missing safety evidence prevents ordinary host release.
5. Reconcile manifests from scheduled artifacts, including nested results
   and modified inputs even when absence would leave a self-consistent
   subset. Apply [Q2a.1 retention rules](../tool-r7-q2a1/README.md).
   Transient artifacts need explicit applicability and bound acquisition
   facts. Label the trusted-producer limitation where bytes cannot be
   independently reconstructed. Never silently reclassify required files
   as transient. Reject truncation, alias substitution, missing terminal
   records or a damaged tail even with passing summary fields.
6. Require the original independent host, reference, coverage and gate
   readers. Report separate execution, settlement, completeness, capacity
   and qualification decisions with reasons. The final aggregate may only
   combine complete applicable producers. No diagnostic prefix, later
   rerun or aggregate success closes an earlier failed attempt.

Preserve the 1 MiB CTest output bounds. Cost a separate bounded per-run
artifact channel for full traces and streams before approval. Specify
sizes from measured worst cases, compression limits and upload selection.
Reserve capacity before dispatch. Keep partial files on overflow and fail
closed while continuing bounded cleanup. A digest cannot replace missing
mandatory bytes. Full output required by existing JUnit consumers remains
there until reviewed migration. Include archive readback cost in the job.

### Minimum application reconciliation

Use the [parent requirements](https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/docs/research/application-workloads/a2-rec2b1/hosted.md)
and [successor delta](https://github.com/RecastIR/forge/blob/828095c8554852159a90d307a2edf708375686f3/docs/research/application-workloads/a2-rec2c/hosted.md)
at their own producers. The following checkpoints do not replace those
inventories.

- Dev 89, Sanitize 89 and selected Release seven plus Xcode Debug and
  Release. Keep 27 lift cases, 244 subtests and 528 direct launches.
  [Guest inventory](../../../../tests/integration/process_inventory.py)
  requires ordinary 27 methods, 162 subtests, 64 batches, 623 calls,
  146 products, 424 occurrences and managed 1, 88, 29, 281, 58, 206.
  Preserve 36 retirement records and ten managed families with 31
  references and five mutations. Release selects ordinary only.
- Preserve #129's 52 controls, 13 omissions, 34 saved refusals,
  `recovery_contract`, `guest_imports`, service ABI 4,120 returns and
  four checked faults per applicable preset. Reopen the [saved-dispatch
  reader](https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/docs/research/application-workloads/a2-rec2b1/receipts.py)
  on each Dev, Sanitize and Release executable stream. Require 15 modes
  × two bases × baseline/O2, 60 exits of 42 and four separate mutations
  returning 125 with exact control-fault output. Preserve all negative,
  startup, stream, isolation and publication assertions. Add #133's
  [separate work](budgets.md) only on its own applicable tree.
- Keep Debug/Sanitize and Release/Dev differential evidence, mandatory
  negatives, 100 references per configuration, 82 function comparisons
  in both variants, 16 reference-only rows, two termination exclusions
  and 26 negative controls. Keep independent Windows, Wine, Unicorn,
  workspace, memory and lifecycle evidence. Check the [24 ordered
  selections](../../compilation-validation/ci6c3/preflight.json), all
  five gate reports, 19 ordinary and five managed claims, and the
  deliberate exit-2 control with passing independent reference.

## Correctness-control matrix

These are required successor tests. Q3 executes no process controls.
Every negative test needs an intact positive twin and a check of the
specific rejecting authority. Recompute dependent hashes when testing
contradictions so a superficial checksum rejection cannot mask the defect.

| ID | Perturbation or scenario | Required observation and disposition |
| --- | --- | --- |
| C01 | Two roots and sessions race for one domain, third task enters | One heavy grant, at most two tasks, recorded denials. Aliases cannot create a second domain. |
| C02 | Lost acknowledgement, torn transition, replacement, dead owner, prior external hold | Replay only a complete verified decision. Block uncertain grants, preserve markers and deny automatic recovery. |
| C03 | Nested build borrows, sibling tries release, stale generation or cancellation races construction | Reject foreign release. No new work after stop. Every prior intent yields non-start or acquired settlement. |
| C04 | Driver interrupted before request, after intent, after spawn, while draining or before close | Surviving owner records exact prefix and settles known children. No fabricated method completion. Unknown acquisition keeps hold. |
| C05 | Delayed writer, live descendant, detached identity, denied observation or missing final lookup | No early stream finalization. Reject absent proof, preserve scratch, deny clearance. |
| C06 | Terminal zero changes to signal, disappears or conflicts with consumed status | Reject settlement even with matching aggregate and final absence. Preserve original primary outcome. |
| C07 | Lost waiter, repeated close, attempted request after seal, reused identity | No second consume or post-seal destructive action. Lost authority or ambiguous absence remains unconfirmed. |
| C08 | Expected trap, broken pipe, merged streams, timeout negative and successful cleanup after real watchdog | Compare exact scheduled effects. Reject unexpected dispositions. Cleanup cannot change failure into success. |
| C09 | Queue starvation, overrun in companion, external split resets clock, job cap exhausted | Stop admission, retain original elapsed account, reject capacity claim. |
| C10 | Skip, reorder, duplicated ordinal replacing missing case, dropped setup or teardown, partial successful XML | Reject at discovery, ordered reconciliation or complete-stream check despite green aggregate. |
| C11 | Wrong revision/tree, run, attempt, interpreter, command, fixture, reference, variant or executable | Reject foreign producer or input before claim credit. Include equal bytes from a different required occurrence. |
| C12 | Swap baseline/O2, remove modified IR or nested result, splice shared configuration, truncate archive | Reopen files, verify command slices and scheduled presence. Repeat after moving the download to a different root. |
| C13 | Observation failure with complete safe retirement versus missing retirement with passing assertions | First may release capacity after review but fails qualification. Second blocks both. Neither grants root reuse. |
| C14 | Historical generation read at its pin, then relabeled or mixed with new records | Preserve original verdict at the pin. Reject the splice and retain attributable prior failures. |
| C15 | New verifier agrees on successes but accepts a contradiction or loses diagnostics | Block migration. Require independent malformed, omission, ordering, failure, limit and resource parity before replacement. |

Keep version dispatch explicit. Q1 v2 stays at its old producer and Q1a
uses trial v3. Retain BUILD v4/v2 and v5/v3 as coupled generations.
Current differential retirement v3, case v4, suite v2, startup v3 and
negative v3 keep their own readers. Preserve earlier differential and
campaign generations at their pins. A future cross-owner envelope must
reference the native evidence by digest and generation. Never rewrite
or up-convert old evidence to make missing fields appear observed.

### Reservation history witnesses

Extend C01–C03 and C13 in [TOOL.R7-Q4a](q4a.md). These are specifications only.
Use synthetic stores, fixed enrollment, two tasks and distinct request IDs.
Start from an available generation (G0), acquire for task A (G1), close
dispatch (G2), then release with independently verified settlement (G3).
Attempt a competing grant for B at each cut. The independent reader
derives the expected state from the fixture plan, raw commitments and
obligations, without trusting the writer's summary. Check the specific
reason, capability count and retained records as well as admission.

Each row starts with its intact counterpart. For semantic mutations
rebuild every dependent digest in the altered stream, preserving the
independent witness being challenged. In particular a restored prefix
must pass standalone chain verification. Exercise torn bytes separately.

| ID | Intact witness | Change and required independent observation |
| --- | --- | --- |
| C16 | G0 matches its anchor and passes ordinary policy | Add an external hold with both stores intact. Admission policy denies despite agreement. |
| C17 | G1 and its anchor replay A's grant | Substitute the complete G0 history only. Reject the internally valid prefix against the newer commitment. |
| C18 | G1 contains A's reservation | Remove the latest decision but keep its independent receipt. Reject the missing transaction even if all surviving files hash correctly. |
| C19 | Independently readable G0 anchor at the pinned identity | Remove it, deny access or substitute another store. Refuse before granting or creating state. |
| C20 | G1 matches the committed anchor | Restore the anchor to G0 only. History ahead, hold pending reconciliation. |
| C21 | G3 matches both stores | Restore history to G1 with the G3 anchor. Anchor ahead, hold even though the anchor reports release. |
| C22 | G1 binds A's exact request | Replace it with a different valid request at G1 and recompute history. Refuse the equal-generation fork by head and transaction binding. |
| C23 | A receives one acknowledged G1 grant, B is excluded | Interrupt acquisition at every cut below. No competing grant while pending or committed. A proven untouched G0 permits only a new ordinary decision. |
| C24 | A settles and commits G3, B may request admission | Interrupt release at every cut or remove the close witness. No reuse without definite commit, readback and independent settlement. A lost reply alone cannot reopen A's grant. |
| C25 | G3 replay includes the verified release | Restore both records to G2. The surviving closing state excludes B even without knowledge of G3. Do not infer retirement. |
| C26 | Explicit operator enrollment binds genesis and both stores | Empty, replace or reseed either store under a new epoch without approval. Reject the identity or enrollment gap. |
| C27 | Same host incarnation and intact G0 pair | Change incarnation with both stores unchanged. Refuse and require the separate recovery procedure. |
| C28 | Original G0 with no contrary evidence is eligible | Restore both stores to G0 after G1. A retained external grant or known restore must veto it. Remove every independent clue and demonstrate identical reader inputs to the original G0. Record undetectability, never claim rejection in that case. |
| C29 | Clean release with known final barriers and readback | Model writer loss after C becomes visible but before directory sync. Give B no crash indication. Require fresh barriers, independent replay and locked comparison. Failed proof keeps the hold. |
| C30 | G0 before any intent | Restore the anchor alone between P and H. Hold for review if intent survives or the restore is known. With no trace, show equivalence to G0 and prove no dispatch, grant or release could have escaped. |

For C23 and C24 expand the [interruption table](history-integrity.md#interruption-table)
across P, H and C. Pair each cut with a clean pass of the same request.
Model missing, partial and complete staging bytes, visible unsynchronized
names, barrier errors, readback failure, restart and lost delivery. Verify
reconstruction cannot launch work, promote a pending release, repeat a
grant or clear a quarantined root. A known administrative clearance with
historical quarantine intact is the positive twin for an attempted rewrite
of failed retirement. Reject the rewrite independently of current capacity.
