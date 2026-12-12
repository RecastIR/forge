# TOOL.2c · Experimental native-oracle policy

**Reconciliation update.** The [current 57-name selection and A1.EXEC.1 corpus](../junit-integration/reconciliation.md) keep Python authoritative. Run historical 54-name comparisons and mutations in the [accepted 2b.1 checkout](https://github.com/RecastIR/forge/commit/00e7906d8ec7bc1a27661a16a4cc4ddbbdb7e6ec).

[TOOL.2c.1 inventory reproductions and D04 acceptance](inventory-failures.md)

The existing CTest reader now has an opt-in mandatory gate and evidence
projection. Python remains the sole active authority. These commands do
not perform producer admission, CI qualification or a native test run.

[Policy contract and approved ownership](contract.md) ·
[Equivalence, controls and reproduction](validation.md) ·
[Performance and resources](performance.md) ·
[Applicability and TOOL.2d proposal](cutover.md)

## Build and use

Build once from the repository root with the [TOOL.2b offline instructions](../junit-reader/README.md#build-and-run).
Use the local Go 1.27.4 toolchain. The command uses only the standard
library. No Python interpreter or additional executable is required at runtime.

```sh
reader=build/tools/bin/ctest-junit
"$reader" -- report.xml
"$reader" --policy -- report.xml
"$reader" --policy --suite release -- release.xml
"$reader" --policy --suite native --ctest-regex
"$reader" --policy --suite release --ctest-regex
"$reader" --evidence -- report.xml
```

Use the mode first and options before the filename. Both new modes accept
`--root DIR` (default current directory) for the trusted Forge checkout
containing [the inventory](../../../../tests/integration/lift-inventory.json).
Report paths remain relative to the caller. Use `--` to protect a leading
hyphen. Parser-only mode still accepts a bare path and emits the existing
[version 1 schema](../junit-reader/README.md#version-1-json).

| Mode | Output on success |
| --- | --- |
| `--policy` | Silent exit 0 when all selected mandatory oracles succeeded and required diagnostics are complete. Default suite is native. Release selects seven names and still checks truncation for every native required name. |
| `--policy --ctest-regex` | One anchored expression plus LF, no input report. Neither selection needs the lift inventory for this operation. |
| `--evidence` | One JSON document and LF matching the native Python projection. Successful construction says nothing about the success of individual cases. There is no Release projection override. |

The evidence fields are exactly `cases`, `behavior`, `stderr` and
`missing_oracles`. The parser supplies each occurrence's decoded attributes,
direct marker flags and nullable first-stream text. Policy produces stable
name-sorted `[name, status, failure, skipped, error]` rows (absent status
is null), two maps with only present deterministic streams, and the ordered
native missing list. Object key order is immaterial. Duplicate rows remain
distinct. Check exit status and complete output before consuming either
JSON format. An empty missing list is insufficient to publish evidence.

| Exit | Meaning |
| ---: | --- |
| 0 | Completed the requested operation, including an evidence projection with unsuccessful cases. |
| 1 | Policy rejection. The standalone gate keeps Python's exact missing-oracle or truncation text on stderr. Projection truncation uses a `policy/truncated` diagnostic. Both modes use `policy/missing_name` instead of a traceback when a name lookup fails. |
| 2 | Invalid invocation, `invocation/usage`. |
| 3 | `input_access/read_report` or `input_access/lift_inventory`. An unreadable or invalid inventory blocks evaluation. The message identifies the inventory path. |
| 4 | Existing XML failure category, code and original byte offset under D01. |
| 5 | Output or diagnostic write failure. Discard partial output. |

Typed errors use the parser's version 1 diagnostic envelope on stderr.
For example, a report with a valid first testcase and an anonymous second
one yields `testcase[1] is missing the 'name' attribute` and the report path.
An empty string is an actual name. Invalid lift output contributes the
affected group to the missing list. No report is published on a projection
error.

## Implementation assessment

[Command](../../../../tools/ctest-junit/main.go) →
[typed facts](../../../../tools/ctest-junit/parse.go) →
[policy](../../../../tools/ctest-junit/policy.go) →
[bounded result check](../../../../tools/ctest-junit/lift.go).
A single process reads the report once. The two policy operations share
predicates and preserve their own failure order. Stable sorting operates
on new rows. It never reorders the facts used for stream selection.
The projection reads the inventory lazily, once per evaluation, only if
an eligible lift group exists. No state survives across evaluations.

The 211-line result checker is longer than the corresponding Python
functions. Its additional responsibilities are explicit record shape,
ordered decoding, integer validation and input errors. The pinned
standard library's jsontext decoder rejects duplicate names, including
escaped aliases. Typed json/v2 decoding preserves group case order through
a custom ordered slice. The validator checks one record at a time and
requires EOF after each array. Splitting recognizes Python line boundaries
without a scanner token limit. Validated decimal digits retain precision
above 64 bits, including Python's default 4,300-digit limit and integer
negative zero. Only disassembly uses a minimum. Approval of the stricter
fixture count applies to the candidate alone.

Both languages consume [the canonical ordered selections](../../../../tools/ctest-junit/selections.json).
[The current comparison](selection_checks.py) checks exact ordered contents and regex bytes
against the integrated incumbent. The [original generator](https://github.com/RecastIR/forge/blob/cd3a0bbe59dfc94000d8213194b713c0bbe07333/docs/research/tooling-architecture/junit-policy/selections.py)
and [generated declarations](https://github.com/RecastIR/forge/blob/cd3a0bbe59dfc94000d8213194b713c0bbe07333/tools/ctest-junit/selections.go)
remain available at the recorded revision.
[Candidate reproduction and scope](../junit-integration/selection.md)
