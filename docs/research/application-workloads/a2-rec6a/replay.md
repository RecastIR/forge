# Offline replay and critical review

[Results](README.md) · [Reasoning](proof.md) · [Frozen criteria](plan.md) ·
[Expected output](expected.txt)

The [proposal](https://github.com/RecastIR/forge/blob/3cab1da3877ce75a62a54ecd8612e1040a0c1454/docs/research/application-workloads/a2-rec6/README.md#L84-L103) and repository
[instructions](https://github.com/RecastIR/forge/blob/3cab1da3877ce75a62a54ecd8612e1040a0c1454/AGENTS.md) are pinned to
`3cab1da3877ce75a62a54ecd8612e1040a0c1454`, tree
`e0f612e43d6f1c904d4c3ea03e1181c230c9638e`. The planning commit
`ac478837b00b50fc805ae9855e343bd817451320` is its direct child.
The experiment uses only the five JavaScript files here. It has
no dependency on the prior application archive, an installed Forge,
unmerged code from another draft, packages or network access.

## Reproduce

In an isolated offline non-Mac checkout of this draft, use Bash,
Node.js 18 or newer, GNU timeout and diff. From the repository root
run this single observer.

```sh
cd docs/research/application-workloads/a2-rec6a
timeout -k 1s 29s bash -eo pipefail -c '
  cat fixture.js effects.js proof.js reference.js replay.js |
    node - |
    diff -u expected.txt -
'
```

Expect exit 0 with no diff. To inspect the report directly, read
[expected.txt](expected.txt). The exact concatenation above is a
single ECMAScript program. It uses only language built-ins and one
`console.log`. A failed assertion aborts before printing the report.
A timeout, nonzero exit or mismatch invalidates the replay. Do not
rewrite the expected output to hide a difference.

| Bytes | SHA-256 |
|---|---|
| Concatenated program in command order | `fff71d36ed4c27c9ad382a94f06d3019fd0d539c9efb0c353223bed153248ff2` |
| `expected.txt` including final LF | `5ba7e6838afa9780d91384616b56bae5bd92abef30591dc7ada97908db0acfce` |

## How to inspect the result

* [Fixture and meter](fixture.js) fix the input, two bases, cold
  trial boundaries and a hard check before inspection 17.
  [Effects](effects.js) check the immutable image and local frame
  tokens. Only the eight indexed bodies enter the target counter.
  Helper work is explicit.
* [Proof](proof.js) carries state through the exposed graph.
  It drops all graph-derived facts when the inventory changes.
  A worklist longer than 512 queued records, including processed
  records, aborts the observer. No partial answer is emitted.
* [Reference](reference.js) checks the fixed shape, traces the saves
  backwards and enumerates the tree of score choices separately.
  It has a path length guard of 128. It shares input facts and the
  meter, with no access to candidate outputs. A difference in judgment,
  witness, slots, targets, results, helper facts or final return
  records fails the run.
* [Replay](replay.js) checks the deltas between fixtures, reconstructs
  live continuations from the event stream and compares both orders.
  It checks the full normalized states and transitions across orders
  and bases, and checks work and history across bases for each order.
  The matrix records every trial. Subsequent tables collapse only
  quantities already checked for equality.

No counts from cold repeats are pooled. Each trial charges eight
first inspections and eight independent checks. Lookups in later
revisions include cache hits. The synthetic path tree shares prefix
visits, so `safe_reads` counts each common read once. Counting the
same access on every complete path would overstate the work.
The graph work count includes
revisits in different revisions. It excludes construction of the
input, the observer’s ordering checks and printing.

The output uses tab-separated fields within named sections. A dash
denotes an empty set or absent witness. A final `read(9)` denotes
arrival **before** the failed check. `I` and `T` denote unchanged
incoming RSI and R15. In the lifetime stream, `B` starts a revision,
`+` issues a provisional return, `U` consumes it, `F` drops its
dependent, `-` retires it, `S` closes the inventory with the indicated
judgment and `P` retains a checked return. An ID is scoped to the
current revision. The monitor also checks the version on every event
before the compact timeline is printed.

## Checks and limitations

**Passed.** The exact concatenated program ran serially in an isolated
V8 workspace. Repeated fresh evaluations and a separate direct
evaluation matched the expected bytes. Each observer finished within
30 seconds. A separate check of the emitted tables reconstructed
the slot arithmetic, graph sizes, work and lifetimes. The original
eight trials issued 288 provisional returns, retired 224 and retained
64. Including the controls gives 372 issued, 308 retired and the
same 64 retained. All 308 corresponding dependent facts were removed.
There were zero stale uses or publications.

The 13 deliberate rejections challenge the observer itself. They
cover an old revision left alive, a dangling dependent, reuse of an
old ID, publication or retention on refusal, an incomplete edge
inventory, a writable alias, a partial fixup, a changed high half,
absence of a seed, index eight, a changed return address and an
attempt beyond the work ceiling. Each must fail at its named check.
These are separate probes of guards and records. They contribute
no additional indexed target inspections or matrix trials. The isolated
read guard uses one extra helper inspection outside the matrix.

**Review corrections.** An early version hid the new incoming path
but still exposed its disconnected block. Graph views now contain
only disclosed blocks. The counter reads the predecessors of the
comparison itself. In the direct-only view it sees zero. The next
view has one and the adverse final view has two. Return VAs are
checked against separate successor records. The checker compares
the full settled relation in addition to its printed summary.
Replaying after these changes preserved the four proofs, four
concrete refusals and four missing-evidence refusals.

**Not run.** The native shell, Node and diff pipeline above was not
invoked. The JavaScript itself ran with output captured in memory.
No compiler, formatter, sanitizer, guest, PE reader, Windows reference,
hosted CI, provisioning or qualification ran. GitHub was used for
pinned repository reads and draft publication. The self-review is
the author’s own.

The inputs are intentionally small. The reference calculation shares
the closed fixture assumptions. Its agreement cannot establish
unseen predecessors, executable coverage, instruction fidelity,
complete fault behavior, real helper effects or a sound invalidation
algorithm for arbitrary recursive graphs.
