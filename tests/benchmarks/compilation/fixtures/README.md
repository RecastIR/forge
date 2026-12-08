# Frozen BUILD.0 observation sources

`build0-observation-v1.zip` contains the 16 exact source files selected by
`contracts.py`'s original `SOURCE_CONTRACT`, producer identities, final observer
identity and calibration workflow. The bytes were read from Git revision
`a36f45fc547cafec611944129648a08d11ed9e95`; every member was checked against its
existing recorded SHA-256 before the archive was written. Its SHA-256 is
`eefb449a357599c31c474b5de77164557df2eb4caab92ba993a3ef64b5e3ef8d`.

The ten compiler/driver source identities are the same in all four retained
BUILD.0 captures. The observer and workflow in this snapshot are the final
capture's versions; earlier captures retain their original observer/workflow
contracts and are verified against their own Git revisions.

This snapshot has two uses: declaration-only summaries read the original
diagnostic vocabulary, and hermetic tests construct synthetic historical Git
repositories from the reviewed source bytes. Neither use authenticates an
execution or a committed source revision. `verify.py` still reads the capture's
actual Git objects and checks every original source/producer/workflow digest and
execution record. Missing or altered snapshot bytes fail explicitly; current
compiler sources are never substituted.

Synthetic histories also record five auxiliary summary/validation scripts from
the current test checkout, with their matching hashes, as the existing fixtures
did. Those scripts are outside the measured producer/source contract. Their
synthetic identities do not stand in for any historical capture's Git objects.

The archive contains source only. It adds no benchmark, product, result,
expectation or qualification. HOST.1's target and ABI implementation remains
outside the historical BUILD.0 compiler observation contract. A capture of that
new producer requires a separately reviewed source/producer contract; changing
this v1 snapshot or its old digests cannot grant it historical compatibility.

The archive is reproducible from that revision: write the selected paths in
lexicographic order, preserve their original bytes, use ZIP deflate level 9,
timestamp `1980-01-01 00:00:00`, Unix creator metadata and file mode `0100644`.
`read_source_fixture()` checks both the archive digest and the complete member
inventory and digests. The separate full-history suite checks the real retained
captures; these test snapshots do not replace that gate.
