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

## Proposed transition, subject to separate approval

1. Refresh integrated main, including any application-track changes.
   Review every Dev, Sanitize and Release producer, trial/host comparison,
   producer verification and aggregate caller. Verify D01 against each
   supported CTest version, host and configuration, including namespaces,
   encodings and failure reports. Inventory any consumer of Python exception
   text, argparse output or in-process functions. Obtain owner disposition
   for the deliberate diagnostic and fixture-count differences at cutover.
2. Establish a single selection owner. Promote the reviewed Go definitions
   and retire the temporary generator when all active readers use them.
   Keep group registration and test execution consistent with the single
   CI.5 inventory. Retain producer-side in-memory checks and independent
   references. Maintain Python ownership of configured inventory, every
   executed status, deterministic nonempty stdout and aggregate evidence.
   Define a reviewed adapter for Python callers to consume the complete
   projection, including failure and partial-output handling, before
   switching any caller.
3. Review the source closure of the build-once executable, compiler,
   module, parser, policy, inventory, caller adapters and active producer.
   Name successors for every affected selected contract and reconcile
   referring forms (29 at this base) with the protected baseline reviewer.
   Preserve every original contract, intermediate identity and failed
   capture. Recompute the dynamic inventories and historical replay.
   Never substitute new source hashes for earlier identities.
4. Obtain separate runner authorization for real native Dev, Sanitize and
   Release gates, trial and supported host comparison, independent
   references and aggregate qualification. Compare new evidence against
   pinned behavior and adverse controls. Confirm resource budgets, offline
   tool availability and actual callers on each supported platform.
5. Switch only approved callers with their corresponding reviewed evidence.
   On drift, missing prerequisites or a failed gate, restore the last
   qualified Python caller and its matching contract selection together.
   Preserve both outcomes. Never silently retry a rejected report through
   a weaker gate. Retire the old report path and the facts adapter only
   after zero live consumers, successful replay, rollback review and
   qualification-owner sign-off. Preserve the historical source objects.

This proposal authorizes no transition, native allocation or workflow change.
