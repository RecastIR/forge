# Hosted qualification proposal

**[Hosted qualification accepted](hosted/closure.json).** The
[campaign record](hosted/README.md) reconciles the selected jobs, producer
outputs and receipts for the one authorized attempt. No further hosted
qualification is required for A2.REC.2a. The original proposal follows.

After independent review and separate authorization, allow at most one
ordinary `pull_request` attempt using unchanged [Forge CI](../../../../.github/workflows/ci.yml).
No retries, manual captures or workflow changes. The [A2.REC.1 closure](../a2-rec1/hosted/closure.json)
belongs to run `49019439309` attempt 1, producer
`eea828987befec3327db63cbe03960076b18e428` and tree
`3f624affba95a272b9c95e3e770a50dc20633f09`. Its 14 passes, two policy
skips and 24 accepted claims remain historical. No allocation carries over.

## Selection for this change

Base `02fd39b6a05bc034179c6054aa9e26334de2f6ac` is an ancestor of
implementation `c5e4788b575a93ec2484998903948d6db78e4578`. Its integration
tree `4831a6e38276b3dbf044cedbbe4cb52167b58b87` changes only the table
recognizer and three test inputs. The publication adds documentation and local
evidence. Record its final head and integration tree in the draft PR so the
record itself does not change that tree.

The Dev step's two `git diff --quiet` comparisons both exit 0. No paths match
the 24 compatibility or 30 query pathspecs. Both request flags are false.
Expect 14 executions and two policy skips when producers succeed.

| Jobs | Required behavior for a non-cancelled attempt |
|---|---|
| `runners`, `dynamic-tls-windows`, `critical-section-windows`, `matherr-windows`, `quality-linux`, `windows-fixtures` | All six must execute and pass. |
| `dynamic-tls-wine`, `critical-section-wine` | Each requires its corresponding Windows producer's nonempty SHA-256 and artifact ID. Missing either skips that job and leaves required evidence missing. |
| `macos-dev`, `macos-sanitize`, `macos-presets` | Each runs on successful runner selection. A runner failure blocks acceptance. |
| `windows-integer-reference` | Runs with a Dev CPU3c or executable input artifact ID, or successful Windows fixtures. Without all three alternatives it skips and blocks acceptance. |
| `windows-executable-reference` | Requires the Dev executable input artifact ID. A missing ID blocks acceptance even if the job skips. |
| `legacy-windows-capture` | Expected skip. Either Dev request flag selects it. Selected termination, abort and query stages require their respective artifact IDs. |
| `wine-query-capture` | Expected skip. Runs only with the query flag and query artifact ID. A requested but missing artifact fails review. |
| `regression-gate` | Always runs. Require success and inspect both acceptance reports and producer receipts. |

Require **every applicable job** to pass. Reconcile the actual integration,
job outcomes, request flags, producer outputs and artifact identities before
acceptance. Skips supply no evidence. Stop on unexpected skips, missing or
mismatched inputs, cancellation, timeout or any failure. Preserve the evidence
and require a separate decision before any further allocation.

## Claims and limits

Require all [24 existing selections](../../compilation-validation/ci6c3/preflight.json)
in their existing order, 19 ordinary and five managed. Preserve the tested
native executable and fresh run, attempt and integration identities with
each receipt. The historical records cannot qualify this candidate.

Keep three macOS allocations, three build workers, Dev/Sanitize CTest defaults
of three/two and Release's one-worker default. Retain the process, managed,
combined and Release watchdogs of 95/65/160/95 seconds and engineering targets
of 75/50/125/45 seconds respectively. The 40 policy inputs match the previous
campaign. No CPU-D9 selection, process limit or service changes are proposed.
No qrencode execution or fresh A1 campaign is included.

## Exact tree check

Follow the [preflight contract](../../../testing.md#hosted-qualification-preflight).
Run from the candidate checkout with the exact base, head and fetched PR
merge as `BASE`, `HEAD_SHA` and `MERGE`. This bounded check assumes the
reviewed workflow and a base already integrated into the candidate. Stop and
reassess on drift. Repeat the evaluation for any changed base, candidate,
integration or trigger before launch.

```bash
python3 -B - "$BASE" "$HEAD_SHA" "$MERGE" <<'PY'
import hashlib, json, re, shlex, subprocess, sys

def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()

base, head, integration = sys.argv[1:]
tree = git("rev-parse", integration + "^{tree}")
assert git("merge-base", base, head) == base and tree == git("rev-parse", head + "^{tree}")
ci = git("show", tree + ":.github/workflows/ci.yml") + "\n"
assert hashlib.sha256(ci.encode()).hexdigest() == "2016ef76ba7e7ecef4904debd8695eb4f9212a295d2f5e97a963812dfa2ec43a"
policy = json.loads(git("show", tree + ":docs/research/compilation-validation/ci6c3/preflight.json"))
jobs = re.findall(r"^  ([\w-]+):$", ci.split("\njobs:\n")[1], re.M)
claims = re.findall(r"--require-qualified (\S+)", ci)
assert jobs == policy["mandatory_jobs"] and claims == policy["mandatory_selections"]
print("pull_request", base, head, tree)
print("jobs", len(jobs), "claims", len(claims), policy["watchdogs_seconds"])
filters = re.findall(r'if git diff --quiet "\$BASE" HEAD -- (.*?); then', ci.replace("\\\n", " "))
assert len(filters) == 2
for flag, spec in zip(("capture_requested", "query_requested"), filters):
    paths = shlex.split(spec)
    rc = subprocess.run(["git", "diff", "--quiet", base, tree, "--", *paths]).returncode
    assert rc in (0, 1)
    print(flag, len(paths), bool(rc), git("diff", "--name-only", base, tree, "--", *paths))
PY
```
