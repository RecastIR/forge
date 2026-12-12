# Qualification applicability and TOOL.2d proposal

## Current applicability

Integrated base `451cb43ea53a6bb6622287350cacacec411176dc` includes TOOL.2b.1
and the brand assets. A1.EXEC.1 [PR #106](https://github.com/RecastIR/forge/pull/106)
was open at review. Its work and receipts are excluded. See the
[computed identities](applicability.json) and [check](footprint.py).

The pre-change and candidate runs of the existing applicability checker
matched for all original fields. The protected baseline and associations
are byte-identical. Of 353 retained observation objects, 29 are selected,
with 93 distinct active source paths and 32 form digests. Zero selected
observation or form digests changed. The existing assessment recomputed
sources, configuration-specific definitions, manifests and input identities.
The [ownership table](contract.md#ci5-dependency-map) explains why even a
small edit to a Python owner would require review. No successors were created.

The check also compares the shared-scalar scan (21 inputs), compilation
units (20), block recovery including the manifest-selected specimen (21)
and native differential shared sources (101). It checks discovered paths
and bytes against Git. Candidate sources are listed separately. The Go
module file, current consumers, workflows, original corpus and previous
reader bundle were preserved. Replay verifies frozen archives and members
against their recorded identities. The three later A1.CPU.2 members retain
their separate archive and tested producer. No historical producer is
reinterpreted as the shadow executable.

## TOOL.2d handoff

D04 is accepted and F1 is closed. TOOL.2c.1 is complete. The transition
sequence below is ready for separate review. Native qualification, hosted
CI allocation and authority cutover each require separate authorization.
[Maintainer decision](inventory-failures.md#maintainer-decision)

1. Refresh integrated main and inventory every active caller. Verify D01
   against each supported CTest version, host and configuration, including
   namespaces, encodings and failure reports. Before any caller changes,
   trace D02, the fixture-count rule and D04 through shell status handling,
   stderr retention, Python exception handlers and aggregate results.
   Compare exit 1 and exit 3 handling, empty stdout on rejection and the
   different policy and evidence precedence for name, stream and inventory
   failures against the accepted D04 contract. Resolve each active caller's
   compatibility requirements before proposing an authority change.
   [Inventory controls](inventory-failures.md)

2. Review the consumer categories independently.

   | Consumer | Cutover evidence required |
   | --- | --- |
   | Standalone native and Release gates | Run the build-once command against actual Dev, Sanitize and Release reports. Check per-stage exit/diagnostic handling, offline tool availability, complete gating and rejected-report retention. Compare the same adverse and retained inputs under both policies. |
   | CTest filter generation | Check exact native and Release filter bytes, final LF, shell escaping and the actual selected CTest inventory. Verify lazy operation when the lift inventory is inaccessible. |
   | In-process Python projection consumers | Review trial measurement/reread and host comparison independently. Exercise a proposed adapter's full projection decoding, exception/status handling, timeout, path selection and empty stdout on failure. Measure end-to-end Python caller time and memory with a Go child on representative accepted and rejected reports. Standalone Go timings establish only the standalone invocation advantage. |
   | Python producer admission and aggregate verification | Trace configured inventory, deterministic stdout, exact executed-test admission, independent references and aggregate qualification before switching any upstream consumer. Verify record and verification paths still exercise the pinned Python producer contract. Treat any producer migration as a separate authority decision. |

3. Review the source closure before proposing an active switch. Bind the
   build-once executable, compiler, module, parser, policy, inventory,
   caller adapters and active producer. Name successors for the affected
   selected contracts and reconcile referring forms with the protected
   baseline reviewer. Preserve original contracts, intermediate identities
   and failed captures. Recompute dynamic inventories and historical
   replay. Obtain separate runner authorization for native Dev, Sanitize
   and Release gates, trial and supported host comparison, independent
   references and aggregate qualification.

4. Stage independently reviewable changes. First qualify and switch the
   standalone native and Release gate callers, with filter generation a
   separately reviewed exact-selection change. Evaluate in-process
   projection migration in a later change using caller-level compatibility
   and measured cost. Establish a single selection owner and retire the
   temporary generator only after its active users have moved and CTest
   registration and producer validation still agree. Retain Python
   producer admission and aggregate verification through these stages.

5. Pair each approved caller switch with its reviewed evidence and rollback
   path. On drift, missing prerequisites or a failed gate, restore the
   last qualified Python caller and its matching contract selection
   together and preserve both outcomes. Require an explicit rollback
   decision before evaluating a rejected report again. Retire the old
   report path and facts adapter after zero live consumers, successful
   replay, rollback review and qualification-owner sign-off. Preserve
   historical source objects.

This is a proposal for separately authorized TOOL.2d work.
