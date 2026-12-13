# TOOL.R7-Q2a · Differential quarantine and command attribution

**Recommendation for independent review — ACCEPT the bounded correction.**
The decision belongs to maintainers. Disposition D remains in force.

[Control results and attribution](controls.md) · [Offline reproduction](reproduction.md) ·
[Checksums](SHA256SUMS) · [Original Q2 investigation](../tool-r7-q2/README.md) ·
[Operator guidance](../../../../tests/differential/README.md)

## Decision register

| Decision | Recommendation | Evidence and remaining decision |
| --- | --- | --- |
| D-H | Unresolved historical cause | Retain Q2's historical finding. No new incident probe, host inference or reconstruction of unknown membership. |
| D-I | Accept implementation assurance within the reviewed model | The original gaps reproduce. The physical reservation covers negative projects and scratch. Acquisition now identifies the expected invocation, including the graph that authorized each build. Independent review of the implementation, tests and scope is pending. |
| D-F | Continue withholding qualification | D remains in force until explicit maintainer acceptance and separate future authorization. No successor, performance conclusion or production authority follows from these controls. |

### Pinned sources

| Role | Git object |
| --- | --- |
| Main comparison | `827e96d753a96bbbc25a75735c802431c7b38947` |
| Consolidated candidate and PR base | `d2b5e9850d423aacb5df9c34719a29a76c9d3e6c` |
| Measured Q2 producer and correction baseline | `93cb27253d81787677b48e06f60c4bf9cf6ea442` |
| Reviewed Q2 publication and witness checkout | `87512e6b51cfef37b411faffb41148d443f8e1ff` |
| Quarantine change | `a4b7e61ea419a024e1ce23920fea4ce3afca9855` |
| Measured Q2a producer including binding | `6aa3e561faf259dd6cd56a8614bec52921e1a957` |

The publication adds this review bundle separately. It preserves the Q2
directory, its measured source, catalog and observation associations. The
[witness](witness.py) used disposable directories and synthetic receipts.
The original guard rejected the claimed differential directory. It admitted
both the preserved sibling scratch and its product for ownership and
publication. The original reader admitted all six substitutions and the
missing configuration after recomputing the histories. These results
establish limits of the old representation. They say nothing about whether
any historical producer actually made such substitutions.

## Writable locations and authority

The default physical boundary is `BUILD/differential`. A custom ordinary
output takes its own physical output root. A nested run borrows an existing
claim only after verifying that its destination belongs to that root.
The enclosing BUILD directory confers no authority.

| Writes | Owner and lifetime |
| --- | --- |
| windows-x64 configuration directories, lock files, case snapshots, generated IR, shared cmake-workers and selected cmake-worker | The stage reservation covers setup, parallel execution, evidence and teardown. Each worker owns a disjoint case partition and graph. |
| negative-tests, nested failure reports and configuration logs | The negative invocation owns the differential root. Both selected and mandatory tests enter the class reservation before scratch allocation. The stage evidence directory can be reset independently of live class scratch. |
| Temporary PE copies, patched IR, probes, standalone native trees, objects, link maps and reusable projects | A fresh class directory immediately under the differential root contains test temporaries and projects/N. The former sibling BUILD/tmp is no longer used. Successful scopes clean scratch under admission. Uncertainty leaves it in place. |
| Native products, compiler logs, workspace requests, lifecycle and rejection sidecars, stdout and stderr, runtime working directories | Children of the applicable case, variant, control or scratch directory. The harness project transfers products only under admission. Execution HOME and TMPDIR point to the fresh working directory. |
| Startup run folders, PE staging, translated binaries and diagnostics | The startup invocation claims the parent before staging. Negative startup tests borrow the negative reservation. |
| Campaign output, references, generated artifacts, receipts and checkpoints | A new output root is reserved before experiment initialization. Differential batch input uses a bounded file under the claim. Campaign preparation retains its separate existing recorder and producer checks. |
| Helper streams, generated JSON temporary files and compiler temporary space | File-backed helper streams and batch input close at scope exit. Temporary JSON lives beside its destination. Supervised tools inherit the reserved TMPDIR unless supplied a dedicated execution environment. Closing a descriptor grants no reuse authority. |
| Reservation, diagnostics, retirement histories and evidence | The initiating owner holds the directory descriptor and exclusive lock. Diagnostics can survive a failed invocation. An unresolved claim prevents successful publication. |
| Fixture and reference exports, guest and trial claims, tool installations, build roots, hosted timing and summary files | Independently owned. No adoption or release. The wrapper checks destinations before and after the stage. Artifact admission checks the stage tree, disposition, producer and command evidence before upload. |
| External caches, tool-selected system scratch, unrelated writers and detached services | Outside this model. A cooperative private job, immutable inputs and group-contained children remain prerequisites. The guard cannot constrain arbitrary filesystem clients or establish host-wide containment. |

[Admission](../../../../tests/differential/native.py) verifies the directory,
claim inode, single link, random owner bytes, physical ancestry and other
marker names. A missing claim triggers refusal and a non-releasable marker.
A replaced or foreign claim is left alone. Recursive resets, enclosing CMake
clean, Conan replacement and stage publication check nested markers.
A single physical claim avoids a partial multi-root release protocol.
A failed acquisition never authorizes use. The original context alone can
unlink after final verification, no live registrations and no latched failure.
Lock release, elapsed time and loss of visibility confer no reclamation rights.
Preserve an affected tree and start separately in a fresh root.

Workers share the cancellation registry. Short admission and handoff
operations serialize with refusal. The lock does not cover child waits.
The original owner still performs non-consuming observation, reserved
settlement, permanent sealing, one consuming wait, final ESRCH and release.
EPERM and deadline failures remain permanent. No change to one second,
command or stream limits, group membership implementation or AOT semantics.

## Invocation and completeness contract

[Invocation planning](../../../../tests/differential/invocation.py) freezes a
canonical JSON descriptor before construction. Acquisition records its SHA-256
alongside a separately computed digest of the ordered filesystem-encoded
arguments joined by NUL, the PID, owned streams and registration.
The descriptor includes producer digest, explicit operation, test or case,
configuration, variant, graph, per-history position, cwd, ordered arguments
and applicable input digests. The stage producer includes run ID, fresh
attempt, source and output anchors, selected tools, input artifact and
selection details where applicable. Ordinals restart per case or negative
test. Nested histories use offsets in the parent test. Campaign identity,
configuration and first input index distinguish batches.

The [reader](../../../../tests/differential/retirement.py) replays retirement
events, derives the summary, requires registration, and checks both acquisition
bindings. It matches the caller's run and stage, catalog order, worker
partition, selected export, signature, PE, IR, build target, product,
execution arguments, workspace bytes, control order and status. Coverage
also checks the reference, comparison and lifecycle evidence. Publication
checks the original physical directory and PE snapshot. A downloaded
artifact retains producer paths as data. It need not recreate that machine.
A failed launch carries a planned identity and an explicit not-started or
failed-exec disposition. Stage preflight failures can precede any attempt.
Diagnostic reconstruction permits recorded unsuccessful histories. They do
not satisfy a passing command plan.

One successful configure record establishes a graph. Its full record digest,
configuration and physical path authorize later builds. Readers start with an
empty ledger, process the catalog in worker order and require exactly the
configuration needed for the first consumer. Live workers also retain source
and generated-input identities. Negative projects remain keyed by configuration
and effective environment locally. A new generation gets a distinct tree.
The [negative reader](../../../../tests/differential/negative_plan.py) checks
the mandatory test inventory, expected failures and probe vectors, startup
rejections, standalone and shared CMake shapes, graph reuse across tests,
and retained nested results against their parent histories. Stale-reference
rejection has no child. The explicit test-only failure plans do not change
ordinary success criteria.

Some facts originate at runtime. Readers verify the shape and relationships
of random directories, helper locations, diagnostic ranges, disassembly
groups, generated addresses, temporary mutation digests and probe inputs.
They cannot independently regenerate all transient bytes, every data-dependent
decoder retry, the SDK selection or the effective environment after teardown.
The original argv digest and acquisition descriptor bind their recorded
values. No environment dump or reservation token is required. The model
detects inconsistent evidence from trusted producers. It cannot authenticate
a wholly fabricated consistent producer, filesystem or replacement archive.

## Compatibility

| Scope | Q2 → Q2a | Reason |
| --- | --- | --- |
| Differential retirement | forge-differential-retirement-v2 → v3 | Acquisition adds planned identity. Each history entry includes its invocation. |
| Ordinary suite and case | 1 → 2 and 3 → 4 | Stage producer, worker layout, command completeness, graph references and product binding. |
| Mandatory negative suite | 2 → 3 | Producer and per-test histories including nested occurrences and expected failures. |
| Startup case | 2 → 3 | Translation, artifact helpers, execution, input and product identities. |
| Workspace | Case 4 and retirement v3 | Each control has its own role and request. The raw rejection sidecars use the new retirement generation. Lifecycle JSONL, observation wire and request bytes retain their contracts. |
| CPU.3f experiment and observed failure capsule | 4 → 5 and 1 → 2 | Bind generation, revision, ordered input range, stdin and linked executable to each batch. Independent semantic mutation capsules stay v1. |
| Historical results, coverage aggregate, Windows and Wine, qualification catalog | Unchanged | Fresh native readers reject old or mixed retirement generations. Use original readers at the recorded revisions for historical replay. |

The CPU.3f controls exercise transport and replay only. There is no production
Linux visibility provider. Darwin ARM64 remains the native target. No hosted
run, workload, full ordinary or managed campaign, new historical diagnostic,
production transition, successor activation or BUILD.2 work was performed.
All seven BUILD1-NATIVE and both BUILD1-INTEGRATION obligations stay open.
