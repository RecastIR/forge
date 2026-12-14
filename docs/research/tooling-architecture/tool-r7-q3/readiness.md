# Consolidated integration readiness · TOOL.R7-Q3a

[Accepted decisions](decisions.md) · [Qualification ledger](integration.md#contract-and-dependency-impact) · [Q4a specification](q4a.md)

**Review scope, December 14, 2026.** Prepare an offline documentation
integration. Keep both PRs draft and unmerged. The maintainer accepted
the two inputs independently. Review of this combined tree is a separate
decision. The external receipt identifies the exact proposed #135 head,
trees and preview commits. Record independent findings against those
identities on [#135](https://github.com/RecastIR/forge/pull/135) when
publishing. This report supplies no integration or execution authority.

## Frozen inputs

| Role | Commit | Tree |
| --- | --- | --- |
| Tooling base | `5419b91e1f55d9ddf07887530ccdb79bff8d933e` | `de679255adce3be304d37a1d87499282757c84c9` |
| [#134](https://github.com/RecastIR/forge/pull/134) operational acceptance | `116b412630bb2e2c623538c56f4952b28a230b15` | `5b24c0603fd37ce242bf9058314dcafc78accb8b` |
| [#135](https://github.com/RecastIR/forge/pull/135) reviewed architecture | `d631527753f1c3b1f5802366b5d93568787e38d0` | `76685ac71be9aa2c729137a53cb10454370c0803` |

At preparation, the local refs, remote branches and draft heads agreed.
Both PRs targeted `codex/tool-r2-r3-base`. GitHub test merges
`9ac3136d21e91213cdc20e522e4b5fc83ea7d46f` and
`d141593e0475ebffecca43a9ba8cebd49f6cf632` had the tooling base first,
their respective head second and the corresponding head tree.
These were independent test merges. Neither included the other PR.

## Current-status audit

Locations refer to the [reviewed architecture](https://github.com/RecastIR/forge/tree/d631527753f1c3b1f5802366b5d93568787e38d0/docs/research/tooling-architecture/tool-r7-q3).
The [accepted #134 decision](decisions.md#operational-clearance) controls
current eligibility. Original observations, failed checks, historical
review requests and rules for future ambiguous owners retain their scope.

| Source at review | Reconciliation |
| --- | --- |
| Overview lines 3–14 and 20–26 | Replace the pending recommendation, affected-host hold and future operator decision with acceptance. Preserve both exclusions. |
| Settlement lines 7–21 and 36–41 | Scope the allocation hold to its producer. Supersede the unestablished environment and pending review with the verified restart and bounded clearance. Retain the exceptional procedure for future incidents. |
| Admission lines 25–30 and history integrity lines 38–44 | Inventory both historical claims. Remove their unconditional host veto. Require the administrative record, continuing isolation and fresh checks. Missing proof still blocks admission. |
| Migration lines 61–84 and 113–135 | Replace outstanding acceptance, host unavailability, pending recovery and the old clearance gate with links to the current contracts. Retain estimates, crosswalk and conditional application path. |
| Decisions lines 5–31 | Close F1–F3. Replace the outstanding Q3.0 operator decision with H/R/E/A and CUST-01. Keep separate future permissions. |
| Integration lines 44–53, 63–68 and 155–160 | Date the sibling hold and original publication instructions. Keep the 509039b discovery and exact-parent replay at their original pins. |
| Shared index and existing #135 description | Supersede pending Q1/Q1a and proposed Q3 status in the combined index. Replace “Both historical holds remain unresolved” as current PR guidance. Retain older publication text only under explicitly historical headings. |

Do not edit the four Q3.0/Q3.0a bundles or their manifests. Operational
clearance cannot fill either missing owner record. No private roots,
operator records or native workspace are needed for this comparison.

## Reproduce the preview

The [patch](integration-preview.patch) and [verification manifest](integration-preview.json)
are temporary integration artifacts. They extend #134's existing index,
roadmap and matrix. Only the resulting [roadmap](../roadmap.md) and
[responsibility matrix](../tool-r7/transition.md) govern sequence and
authority. The standalone architecture branch still has the earlier
shared pages. Inspect the reconciled pages in the preview.

#135 originally added one index paragraph. Its discovery links and current
status are incorporated in the patch against **#134's index**. Import only
the complete Q3 research subtree from #135 before applying that patch.
Applying the patch over the ordinary merged index would use the wrong
preimage. Compare the ordinary merge separately.

Use Git 2.56.1 and Python 3.12.16 with an isolated, trusted local object
source containing the frozen revisions and proposed publication. Use the
full external receipt values for `PR_HEAD` and `PREVIEW_TREE`. Run the
following in Bash with `SOURCE` set to the absolute repository path.
Use a fresh directory outside protected resources. Do not fetch or push.

```bash
set -euo pipefail
umask 077
: "${SOURCE:?}" "${PR_HEAD:?}" "${PREVIEW_TREE:?}"
export PR_HEAD PREVIEW_TREE GIT_NO_REPLACE_OBJECTS=1
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_OBJECT_DIRECTORY GIT_ALTERNATE_OBJECT_DIRECTORIES
scratch=$(mktemp -d)
export GIT_OPTIONAL_LOCKS=0
git clone --quiet --local --shared --no-checkout "$SOURCE" "$scratch/preview"
cd "$scratch/preview"
python3.12 -B - <<'PY'
import hashlib, json, os, re, subprocess

def check(ok, detail):
    if not ok:
        raise SystemExit("REFUSE " + detail)

def git(*args, data=None):
    return subprocess.check_output(["git", *args], input=data)

def value(*args):
    return git(*args).decode().strip()

def digest(data):
    return hashlib.sha256(data).hexdigest()

def tree(rev):
    return value("rev-parse", rev + "^{tree}")

def changed(a, b):
    return set(git("diff", "--no-renames", "--name-only", "-z", a, b).decode().split("\0")[:-1])

def merge(label, result, left, right):
    rev = value("commit-tree", result, "-p", left, "-p", right,
                "-m", "Local preview " + label + " [skip ci]")
    check(value("show", "-s", "--format=%P", rev) == left + " " + right, "parents")
    check(tree(rev) == result, "merge tree")
    return rev

base = "5419b91e1f55d9ddf07887530ccdb79bff8d933e"
host = "116b412630bb2e2c623538c56f4952b28a230b15"
arch = "d631527753f1c3b1f5802366b5d93568787e38d0"
head = os.environ["PR_HEAD"]
expected = os.environ["PREVIEW_TREE"]
check(all(re.fullmatch("[0-9a-f]{40}", v) for v in (head, expected)), "receipt")
for rev, want in [(base, "de679255adce3be304d37a1d87499282757c84c9"),
                  (host, "5b24c0603fd37ce242bf9058314dcafc78accb8b"),
                  (arch, "76685ac71be9aa2c729137a53cb10454370c0803")]:
    check(tree(rev) == want, rev)
check(value("merge-base", "--all", host, head) == base, "common base")
check(value("show", "-s", "--format=%P", head) == arch, "publication parent")
root = "docs/research/tooling-architecture/"
q = root + "tool-r7-q3/"
pages = [root + p for p in ("README.md", "roadmap.md", "tool-r7/transition.md")]
check(all(p.startswith(q) for p in changed(arch, head)), "update scope")
check({p for p in changed(base, head) if not p.startswith(q)} == {pages[0]}, "index overlap")
m = json.loads(git("show", head + ":" + q + "integration-preview.json"))
patch = git("show", head + ":" + q + "integration-preview.patch")
check(m["schema"] == "forge-q3a-preview-v1" and m["tooling_base"] == base and
      m["baseline_commit"] == host and m["baseline_tree"] == tree(host) and
      m["reviewed_architecture"] == arch and m["patch_sha256"] == digest(patch), "manifest")
check([e["path"] for e in m["pages"]] == pages, "page inventory")
for rev in (arch, head):
    check(value("rev-parse", rev + ":" + pages[0]) == m["architecture_index_blob"], "index")

os.environ.update(GIT_AUTHOR_NAME="Offline preview", GIT_COMMITTER_NAME="Offline preview",
                  GIT_AUTHOR_EMAIL="preview@example.invalid", GIT_COMMITTER_EMAIL="preview@example.invalid",
                  GIT_AUTHOR_DATE="2026-12-14T23:59:00Z", GIT_COMMITTER_DATE="2026-12-14T23:59:00Z")
first = merge("#134", tree(host), base, host)
git("read-tree", first)
git("read-tree", "--prefix=" + q, head + ":" + q[:-1])
before = value("write-tree")

def verify(rev, key):
    for e in m["pages"]:
        path = e["path"]
        check(e["mode"] == "100644" and value("ls-tree", rev, "--", path) ==
              "100644 blob " + e[key] + "\t" + path, key + " " + path)
        if key == "postimage":
            check(digest(git("show", rev + ":" + path)) == e["sha256"], "bytes " + path)

verify(before, "preimage")
git("apply", "--cached", "--check", "--whitespace=error-all", "-", data=patch)
git("apply", "--cached", "--whitespace=error-all", "-", data=patch)
result = value("write-tree")
verify(result, "postimage")
check(changed(before, result) == set(pages), "patch scope")
check(value("rev-parse", result + ":" + q[:-1]) == value("rev-parse", head + ":" + q[:-1]), "Q3")
ordinary = value("merge-tree", "--write-tree", first, head)
check(changed(ordinary, result) == set(pages), "ordinary merge delta")
check(changed(base, result) == changed(base, host) | changed(base, head), "path union")
git("diff", "--check", base, result)
second = merge("#135", result, first, head)
check(result == expected, "combined tree")
print("source", head, tree(head))
print("first", first, tree(first))
print("ordinary tree", ordinary)
print("second", second, result)
PY
```

Compare all printed IDs with the receipt. The fixed preview authorship
and timestamps are synthetic. No preview commit belongs on a remote.
Inspect with `git show SECOND:docs/research/tooling-architecture/roadmap.md`
using the printed second commit in place of SECOND. Repeat for README.md
and tool-r7/transition.md. The clone has an index only. To materialize
its contents in this fresh clone, use `git checkout --detach SECOND`
followed by `git checkout-index --all`. An invalid pin, unexplained path, differing
preimage, dirty application, changed output or conflict stops reproduction.
Never fall back to three-way application, regenerate the patch or accept a
different tree. Keep the artifacts through the tree comparison. Removing
them later would change the reviewed tree and requires separate review.

## Offline evidence and limits

- Check `git diff --check` and inspect the diff on the publication and
  both preview steps. Compare recursive Git path, mode and blob maps.
  The base-to-#134 delta has 20 paths. The updated #135 delta has 17.
  Only the tooling index overlaps. Require their exact 36-path union,
  including the unchanged 17 #134 bundle files, the 16-file Q3 subtree
  and exactly three reconciled pages. All changes stay in tooling research.
- Check SHA-256 manifests from their directories with
  `shasum -a 256 -c SHA256SUMS`. The nine R7 and BUILD manifests have
  194 entries, including 45 R7 entries beyond the original eight-manifest
  check. #132 has 67. The four #134 bundles have 6, 4, 2 and 1.
  Compare each bundle to its publication. Keep historical failures intact.
- Use detached clean copies for the [public controls and adjacent replays](https://github.com/RecastIR/forge/blob/116b412630bb2e2c623538c56f4952b28a230b15/docs/research/tooling-architecture/tool-r7-q3-0/reproduction.md#public-evidence)
  and [recovery comparisons](https://github.com/RecastIR/forge/blob/116b412630bb2e2c623538c56f4952b28a230b15/docs/research/tooling-architecture/tool-r7-q3-0a-recovery/verification.md#public-replay).
  The 12 incident controls plus retained incident, 14 recovery cases,
  23 adverse tests, 48 observations, 101 methods and three profiles matched.
  Q1/Q1a summaries matched byte-for-byte and Q2/Q2a replay preserved the
  historical denial. No capture, live host inspection or private replay.
- Run the [original Q3a block](integration.md#offline-replay) at its exact
  correction commit. Timing, table arithmetic and source comparisons
  matched. The previous independent review and 2,496 paper cases remain
  design evidence only.
- Verify the three [BUILD archive hashes](../../compilation-units/integration/README.md#receipt-boundary)
  and compare the archived audit, capture and replay. Eight experiment
  rows remain, both configurations stayed unrun and native qualification
  was blocked. The original local bootstrap was unavailable at the
  recorded location. No fresh verifier run, rebuild or archived executable
  invocation. The original exit 2 and standalone refusal remain historical.
- Reconstruct all 28 archived membership sets by applying the Q2a.1
  deltas to Q2a. Check all 1,942 reviewed hashes, sealed roots, workflow
  selectors, 459 direct contracts and 339 shared prospective inputs.
  Recompute each of the 29 stale projections and 36 form links against
  the resulting files. Require no new intersection and zero successors.
  Preserve the [exact ledger](integration.md#contract-and-dependency-impact)
  including nine coverage failures, four evidence failures, the separate
  A1.2 mismatch, all seven native and two integration BUILD obligations
  and Disposition D.
- Check links and anchors in the standalone and combined views, crosswalk,
  controls, dependency edges, redaction and whitespace. The earlier TOOL.2d.1
  commit link was absent locally and verified separately by its full GitHub
  commit ID. Do not treat external web pages as offline evidence. Challenge all
  three preimages, a changed patch, reapplication and a wrong final tree.
  Preserve commands, results and omissions with the external receipt.

These comparisons cover documentation integration. Production source,
workflows, qualification policy, callers, workers, watchdogs, job budgets
and engineering targets must remain unchanged. No native build, sanitizer
campaign, differential workload, timing experiment or hosted CI is part
of this review.

## Decisions after preparation

1. Obtain independent maintainer-provided findings on the exact combined
   tree and proposed #135 head. Recheck changes against a new receipt.
   After review publish only the documentation head to #135 with
   `[skip ci]`. Record the review scope, findings, residual risks and
   preview identities separately from the standalone GitHub test merge.
   Verify branch, draft, ordered parents, trees and zero new workflow runs.
2. Seek separate approval to integrate #134 first with ancestry preserved.
   Verify the landed candidate's exact approved parents and #134 tree.
   Stop for drift. Keep the original #134 commit as the patch authority.
3. In a separately authorized reconciliation, bring that candidate into
   #135 without rewriting either history. Use the verified three page
   postimages from the clean #134 reconstruction in place of the ordinary
   merged pages. Require exact combined-tree equality, including the
   patch and manifest, before seeking approval to integrate #135 second.
   A different merge commit ID does not excuse a different tree.

Neither step authorizes Q4a, heavy work, a production switch, application
thaw or qualification. [#129 and #133 remain frozen](migration.md#application-prerequisites).
