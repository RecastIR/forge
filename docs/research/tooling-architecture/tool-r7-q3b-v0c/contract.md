# V.0c · Frozen marker challenge

The [V.0a publication](../tool-r7-q3b-v0a/verification.md) at
`9dc48a0f94ab58269c339a4b346ae0425e78fedc` binds its reader at
`92cd1076d4f29f696e762a831fca5e13fc7396f0`. Keep those sources,
inputs, verdicts and manifests intact. Verify hashes first and run
[challenges](challenge.py) only on private data. No live credit.

Each of controls, unit, full-first and full-repeat must accept all 22
ordinary operations and 17 faults before every mutation. Count 297
checkpoints per pass, with 291 present strings and six absent markers at
released closes. Change all nine T04.1 digests to empty strings together,
including the retained close. V.0a must accept them. A single different
well-formed held digest must fail with `marker digest`.

The catalogue in `CASES` freezes the exact zero-based coordinates, values
and both expected outcomes before the correction. Require a full ASCII
`[0-9a-f]{64}` match for every present digest after shape validation
and before continuity. Use `marker digest syntax` only for malformed
strings. Preserve the shape, absence, continuity, disjointness, ordinal
and release checks. Substituting one different valid value throughout
must remain indistinguishable to these identity checks.

Per pass expect nine syntax failures, five other refusals and one accepted
substitution. Require the same 230 amendment labels and reasons as the
retained controls. Count them once within the historical 1,564. Compare
two independent private replays byte for byte, excluding resource samples.
No hash, parse or unrelated failure qualifies as a negative control.
