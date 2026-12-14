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

The table covers every hunk of `git diff -U0` from that pin to the proposed
head for the existing Q3 pages. "After" marks an insertion following that
line. This page, the [Q4a specification](q4a.md), the patch and the manifest
are new and have no preimage. Q3.0-A, E and R refer to the
[accepted #134 register](decisions.md#operational-clearance) at `116b412`.

| Page and lines at review | Change | Source |
| --- | --- | --- |
| README 3–9, 11–14, 16 | Replace the pending recommendation with the acceptance record. Link the register, preview, Q4a, shared roadmap and matrix, and the later amendments. | `d631527` acceptance |
| README 19–26 | Replace the affected-host hold and future operator decision with the accepted clearance. Preserve both exclusions and former scratch. | Q3.0-A, Q3.0-E |
| README 48, 79, 92 | Accepted design boundaries heading, application F2 label and navigation row. | Editorial |
| Settlement 7, 12 | Scope the allocation hold to its producer and link current eligibility. | Q3.0-A |
| Settlement 38–41 | Replace the unestablished environment and pending review with integrity established within scope after the verified restart. | Q3.0-E, Q3.0-R |
| Settlement 74 | The administrative procedure describes future enrolled resources. The Q3.0a clearance creates no registry transaction. | Q3.0-A |
| Admission 7, after 12 | Accepted design wording. Attribute the enrollment and hold rules to the later amendments. | `d631527` acceptance, Q3.0-A |
| Admission 25–27 | Inventory both claims. Bind the clearance and continuing exclusions as separate inputs. The markers alone no longer veto capacity. Unknown obligations or missing clearance still block admission. | Q3.0-A |
| Admission 47–48 | The initial held state applies to blocking external obligations. | Q3.0-A |
| Admission 69–70 | The request check names outstanding capacity obligations and refuses unknown, new or changed obligations. | Q3.0-A |
| Admission 131–132 | Uncertainty about current safety or about settlement needed for ordinary release keeps the host held. | Q3.0-A |
| Authorities 3, 10 | Navigation label and pointer to the matrix amendment. | Editorial |
| Decisions 1–32 | Consolidated register. Close F1–F3, note the later amendments, separate application F2 and replace the outstanding Q3.0 decision with H/R/E/A and CUST-01. The remaining decisions name the consolidation review, Q4a approval and TOOL ownership of the extracted Q3b mechanism. | `d631527` acceptance, Q3.0, maintainer direction for this revision |
| Decisions 54 | The accepted Q3.0a clearance leaves the historical unknowns unresolved. | Q3.0-H |
| Evidence 164 | Link the Q4a specification. | Editorial |
| History integrity 5 | Accepted design status and pointer to the later enrollment amendment. | `d631527` acceptance |
| History integrity 40 | Bind the administrative clearance separately from the continuing exclusions. Never seed records for a historical producer. | Q3.0-A |
| Integration after 4, 45, 52–53, after 56, 63–66, 68 | Mark the ledger historical. Date the sibling hold, the correction scope and the original publication. Keep the 509039b discovery at its pin. | Editorial, `d631527` acceptance |
| Integration 155–161, 188 | Point the original publication steps to this procedure. Run the original replay only at the detached correction commit. | Editorial |
| Migration 20 | Record acceptance of option B. | `d631527` acceptance |
| Migration 61–93 | Replace the package table and old gates with links to the shared roadmap, matrix and register. Keep the estimates and crosswalk. Replace the Q4a estimate. | Q3a F2, [Q4a specification](q4a.md) |
| Migration 109–138 | Keep the critical-path graph at the reviewed pin. State the two application routes as alternatives. | Q3a F2 |
| Migration 142 | The earlier Python route includes the applicable Q6 and Q7 evidence. | `d631527` graph edge from Q7 to that route |
| Shared index and existing #135 description | Supersede pending Q1/Q1a and proposed Q3 status in the combined index. Replace “Both historical holds remain unresolved” as current PR guidance. Retain older publication text only under explicitly historical headings. | `d631527` acceptance, Q3.0-A |

## Changes after architectural acceptance

The maintainer accepted the design at `d631527`. The following amendments
change its meaning and are not covered by that acceptance. They need
acceptance with the consolidated review.

| Amendment | Pages | Source |
| --- | --- | --- |
| The two historical markers no longer veto host capacity on their own. Enrollment binds the accepted clearance and both continuing exclusions as separate inputs. Unknown, new or changed obligations, missing clearance evidence or an inability to isolate either quarantine still block admission. | Admission 7, after 12, 25–27, 47–48, 69–70 and 131–132. History integrity 40. | Q3.0-A |
| Environmental integrity is established within the inspected scope. No further recovery is required. The administrative procedure applies only to future enrolled resources. | Settlement 38–41 and 74 | Q3.0-E, Q3.0-R |
| The earlier Python route to #129 includes the applicable Q6 and Q7 evidence. | Migration 142 | The `d631527` graph edge from Q7 to that route |
| The shared roadmap and R7 matrix replace the local package table and graph. TOOL owns the extracted Q3b reserved-wait mechanism, and BUILD owns its policy adapter. | Migration 61–138, decisions, [patch](integration-preview.patch) | Q3a F2, maintainer direction for this revision |
| The maintainer authorized the private synthetic Q4a implementation and offline validation with one development slot, no heavy allocation and the installed Homebrew Go 1.27.4 distribution for its private tests. No merge, sealed or platform qualification follows. | Decisions, Q4a row. [Roadmap](../roadmap.md#native-qualification-prerequisites) Q4a row. | Maintainer authorization recorded with #136 |

All other changes in the table above are editorial or restate the
`d631527` acceptance.

## Review response

The [review of `b664a8e`](https://github.com/RecastIR/forge/pull/135#issuecomment-7705763143)
recommended conditional readiness and raised six findings. This revision
addresses them as follows. The maintainer has not accepted the amendments.

| Finding | Response |
| --- | --- |
| F1 · Medium | Complete hunk inventory above, separate list of amendments after acceptance, and pointers from the register, overview, admission and history integrity. The admission request check refuses unknown, new or changed obligations. |
| F2 · Low | The procedure requires the accepted pin as an ancestor, a linear update and Q3-only changes in every commit since that pin. |
| F3 · Low | The blank-context encoding of the patch is documented below. |
| F4 · Low | The external packet publishes digests of the three regenerated diffs. |
| F5 · Low | TOOL owns the extracted reserved-wait mechanism. BUILD owns its policy adapter and reviews BUILD parity. |
| F6 · Nit | Application F2 wording separated from Q3a F2. The patch and manifest are a frozen reconstruction record. |

Do not edit the four Q3.0/Q3.0a bundles or their manifests. Operational
clearance cannot fill either missing owner record. No private roots,
operator records or native workspace are needed for this comparison.

## Reproduce the preview

The [patch](integration-preview.patch) and [verification manifest](integration-preview.json)
form a frozen reconstruction record. They remain in the integrated tree.
Removing them requires separate review. They extend #134's existing index,
roadmap and matrix. Only the resulting [roadmap](../roadmap.md) and
[responsibility matrix](../tool-r7/transition.md) govern sequence and
authority. The standalone architecture branch still has the earlier
shared pages. Inspect the reconciled pages in the preview.

#135 originally added one index paragraph. Its discovery links and current
status are incorporated in the patch against **#134's index**. Import only
the complete Q3 research subtree from #135 before applying that patch.
Applying the patch over the ordinary merged index would use the wrong
preimage. Compare the ordinary merge separately.

The stored patch has no trailing whitespace. Each blank context line is an
empty line without the leading space that `git diff` emits. `git apply`
reads an empty line as an empty context line. `patch_sha256` binds these
stored bytes. Before comparing a freshly generated diff with the patch,
replace each line consisting of a single space with an empty line.

The proposed head may add several documentation commits after the accepted
architecture pin. The history from that pin must stay linear, and every
commit in it must change only the Q3 subtree.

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
check(subprocess.run(["git", "merge-base", "--is-ancestor", arch, head]).returncode == 0,
      "publication ancestry")
updates = value("rev-list", "--reverse", arch + ".." + head).split()
check(updates and not value("rev-list", "--merges", arch + ".." + head), "linear update")
root = "docs/research/tooling-architecture/"
q = root + "tool-r7-q3/"
pages = [root + p for p in ("README.md", "roadmap.md", "tool-r7/transition.md")]
for rev in updates:
    check(all(p.startswith(q) for p in changed(rev + "^", rev)), "update scope " + rev)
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
