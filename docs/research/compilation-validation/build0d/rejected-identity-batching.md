# Identity batching: rejected alternative review

These are reviewer notes from two small disposable-repository semantic probes,
not performance measurements or native Darwin execution. The probes used local
Git 2.56.1, Python subprocesses with five-second bounds, and repositories owned
by `TemporaryDirectory`. No Forge source file was changed. Hosted logs examined
for runs 48425406448, 48438425888, and 48426558754 also identify Git 2.56.1.

## Motivation

The parent investigation measured repeated `History.object_id` calls in
`compare()` tree applicability checks. Batched identity lookup could reduce Git
launches, but it must preserve literal path identity, overlapping scopes, absent
paths, missing objects, commit requirements, and conservative changed-path
reporting. The current correction leaves this production owner unchanged.

## Probe 1: `ls-tree` is not a direct replacement

The synthetic repository contained `source/a`, `source/b`, `source/nested/x`,
`source/new\nline`, `source space/a\tb`, `literal[*]`, and `source2/a`.
The probe compared each scalar
`git rev-parse --verify --quiet REV^{commit}:PATH` result with:

```sh
git --literal-pathspecs ls-tree -z --full-tree REV -- PATH...
```

Observed behavior:

| Selected paths | Scalar identity behavior | `ls-tree` behavior |
| --- | --- | --- |
| `source` | Returns the directory tree ID | Returns that tree entry |
| `source/a` | Returns the blob ID | Returns that blob entry |
| `source`, `source/a` | Returns both requested IDs | Omits `source` itself and emits its children, including unrequested siblings |
| `source`, `source/nested`, `source/nested/x` | Returns all three requested IDs | Omits both requested directory entries while expanding children |
| `source/` | Returns the `source` tree ID | Expands children |
| `source/.` | No scalar identity | Expands `source` children |
| `./source` | Returns the `source` tree ID | Returns entry named `source` |
| `source//a` | No scalar identity | Normalizes and returns `source/a` |
| Literal wildcard, tab, or newline in filename | Resolves exact filename | Literal pathspecs and NUL output preserve these exact filenames |
| Absent path and `source` | Absent maps to no ID; directory still resolves | Emits only the present directory |
| Empty path | Returns the root tree ID | Fails: empty string is not a valid pathspec |

Thus a simple map from returned names to requested names would change accepted
semantics. An implementation would need explicit treatment of overlap, unusual
path spelling, and the root tree rather than just exchanging one Git command.

## Probe 2: `cat-file --batch-check` conflates absence and missing storage

The second repository contained `source/a` with bytes `a`. Its blob ID was
`2e65efe2a145dda7ee51d1741299f848e5bf752e`; the `source` tree ID was
`b39954843ff6e09ec3aa2b942938c30c6bd1629e`.

NUL-separated requests were sent to each of:

```sh
git cat-file --batch-check -Z
git cat-file '--batch-check=%(objectname)' -Z
git cat-file '--batch-check=%(objectname) %(rest)' -Z
```

All three forms returned a `REQUEST missing` record for both an absent path and
a path whose loose blob object had been deleted. In the latter state, scalar
`rev-parse REV^{commit}:source/a` still returned the committed blob identity
from the containing tree. Requesting only `%(objectname)` did not avoid this
distinction.

After deleting the loose `source` tree object as well, scalar lookup of the
`source` entry still returned its tree ID from the root tree, but lookup of
`source/a` failed. Batch-check reported both as missing. A replacement cannot
blindly interpret every batch-check missing record as an absent path. Per-path
fallbacks would also retain part of the original launch cost.

## Decision

Do not broaden BUILD.0d into a new historical-identity protocol on this evidence.
The selected correction targets measured fixture setup and unnecessary deep
copies, preserving `History`, source-applicability semantics, production evidence
validators, and their existing regression controls. The proposed batching was
not implemented or performance-qualified.
