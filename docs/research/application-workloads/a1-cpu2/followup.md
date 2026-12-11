# A1.CPU.2 follow-up after the first ordinary allocation

Status: locally validated correction; **additional qualification authorization is
pending**. The original approved candidate is
`b1727110d5531178461a11d79794548353d808b9`. Its ordinary run is
[48811927002, attempt 1](https://github.com/RecastIR/forge/actions/runs/48811927002),
with test-merge producer `319ea9974a5feb46f14c8810a38c6c0ffb0b45b2` and
actual main `699f6fab47661722377cbd0d5a6c012d49cde258`.
[The hosted record](hosted-qualification.md) preserves its final outcomes.

The Linux quality job stopped in
`ReviewedManagedScope.test_active_successors_cover_dependencies_without_rewriting_prior_versions`:
its assertion still expected five active managed contracts. A1.CPU.2 intentionally
adds five independently attributable instruction families. The correction checks
the exact five original case identities plus the five new identities, and checks
source coverage for every active successor. All original immutable-digest and
semantic-field assertions remain.

The expanded local quality check found two related stale test assumptions:

- The optional fresh-reference applicability control uses retained original PEs
  without the new exports. It now calls the existing reference owner with
  `memory_operands=False` in its isolated copied-source process. It still executes
  the original seventeen cases and five mutations, proves source change, rejects
  old-contract reuse, and asserts the observed execution remains separately passed.
- The reference-caller isolation control expected fourteen target groups. It now
  checks the exact per-family inventory: the original fourteen groups plus three
  groups for each new form. Failed/unavailable references must still fail the
  owner while all twenty-nine target groups are attempted and retained.

The preset job independently passed Release and Xcode builds, then refused lint
because `tests/unit/memory_operands.cpp` was missing from
`cmake/analysis-owners.json`. The correction registers it as `platform-sensitive`,
matching the adjacent instruction tests and retaining native Darwin analysis.
The complete ownership inventory now covers exactly 156 first-party units. No
observation contract binds this manifest, so this entry requires no additional
observation successor.

Dev completed 85/86 CTest tests. The sole failure was the unchanged
`entry_lifecycle_evidence` multi-producer archive control: repeated construction
of one synthetic producer used filesystem timestamps in its ZIP, producing
different artifact digests across a timestamp boundary. A deterministic local
clock control reproduces the mismatch. The fixture builder now uses fixed
`ZipInfo` metadata when writing synthetic entries. The same control passes;
all 20 archive controls, including conflicting-identity rejection and retained
archive validation, pass. The 59 driver tests pass with four separate
observer-harness tests explicitly skipped. No real producer, archive validator,
retained artifact, process observer or reference implementation changes.

The additional fix is in `tests/differential/reference/test_entry_lifecycle.py`;
it has no current instruction observation source binding. No additional successor
is needed. The three regression-test files and the analysis-ownership entry change
outside qualification records and documentation. No production, instruction fixture,
reference-emitter, process owner, expected instruction result, CI workflow, runner,
watchdog, budget or required selection changes. No test or assertion is disabled.

## Immutable successor review

The two managed regression-test paths belong to the conservative observation source
scopes. [The exact follow-up inventory](followup-transitions.json) appends **ten**
`.a1cpu2.v2` managed objects and retains all **343** approved/historical objects
unchanged. The original [approved transition inventory](contract-transitions.json)
is unchanged, including its historical pre-approval wording. Ordinary contracts
are unaffected. All semantic inputs, configuration matrices, reference roles,
obligations, comparison policies and source-scope members remain unchanged; only
the two test-source hashes change in each managed successor.

Explicit direct mappings cover both the approved candidate and actual PR main:
ten observer and ten form-digest transitions for each review base. They are
review contexts for the same ten new objects. Structural validation passes against
both bases. No successful observation from the original run is silently rebound
to these new successor identities. An additional ordinary allocation requires
maintainer authorization; none is launched automatically.

## Local validation

All sixteen dependency controls pass with the pinned LLVM readobj and Unicorn
available, including actual fresh legacy-reference execution. All nine variant
controls pass with the real LLVM optimizer failure control enabled. The complete
existing Linux qualification association block passed locally: all fourteen command
groups, including 66 evidence adapter tests. Direct actual-main and approved-head
review mappings both pass structural validation; historical replay has no validation
failures. All eighteen style-policy controls pass. The exact analysis-ownership
inventory and Darwin inclusion check pass. The timestamp failure and all corrected
archive outcomes are retained independently.
Earlier failed local observations remain retained with their exact commands.

The source changes add no allocation or ownership mechanism. Temporary reference
processes remain bounded by the existing thirty-second test deadline; their copied
sources and outputs belong to the existing temporary-directory owner. The caller
control continues to distinguish primary reference failure, target attempts and
completion/retirement. New native instruction execution is neither needed nor
claimed for these local test-control checks.

The authorized run settled with a failed gate and no Sanitize runner. The
correction is published with `[skip ci]`, so publication cannot consume a second
allocation. PR #107 remains draft and unmerged. Approval of a second run must
identify the final pushed correction and
these ten successors. A1.EXEC.1 and A1.2 ownership remains unchanged.
