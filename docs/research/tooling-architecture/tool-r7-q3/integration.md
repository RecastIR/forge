# Integration and evidence ledger

[Overview](README.md) · [Review gates](decisions.md) · [Offline replay](#offline-replay)

**Historical ledger.** The branch observations below describe Q3 and Q3a
at their pins. The [accepted decisions](decisions.md) govern current
status. See [integration readiness](readiness.md) for the later comparison,
shared pages and publication procedure.

## Branch identities

The December 13, 2026 preflight read the remote branches and PR heads,
then compared Git commits, trees and ancestry. The initial local tracking
ref for the tooling base still pointed to Q1a's consolidation. The published
merge below is the base. The ordinary development checkout was left alone.

| Role | Commit | Tree |
| --- | --- | --- |
| `codex/tool-r2-r3-base` | `5419b91e1f55d9ddf07887530ccdb79bff8d933e` | `de679255adce3be304d37a1d87499282757c84c9` |
| [#131](https://github.com/RecastIR/forge/pull/131) Q2a.1 publication | `34a43514a4b8d774e028652659b0795d902029e2` | `de679255adce3be304d37a1d87499282757c84c9` |
| Q2a.1 correction producer | `8605686101f33480c2cfcef4ef530fef8f260eca` | `dfd213e390e936b3c839c834cfd1f7b0a7cb5ce5` |
| Common ancestor of tooling and main | `d162439b4e30b2feffe8c388c75e24e6527afcff` | `30bd29db73745b677bd8ea1f750523e29dee3935` |
| Separate main | `827e96d753a96bbbc25a75735c802431c7b38947` | `1a8e011a2ca33e5c1f74166d0cd1848b9e563124` |
| [#132](https://github.com/RecastIR/forge/pull/132) investigation | `398bf64ac5d9f8dd2902647c8c1329d9bebeaa15` | `be16b62e648c4bc9f4f44d5f39d9097a9c76abda` |
| [#129](https://github.com/RecastIR/forge/pull/129) frozen parent | `7f29434e5780cad7e36ef69deb12dcde00f3ceba` | `ac930a5602dbf746ff027a82fde52b8256f9fc37` |
| [#133](https://github.com/RecastIR/forge/pull/133) accepted development record | `828095c8554852159a90d307a2edf708375686f3` | `097899a40662114a755ef1e11c981cd70abf687f` |

The tooling parents in order are `d2b5e9850d423aacb5df9c34719a29a76c9d3e6c`
and the Q2a.1 publication. Tree equality preserves bytes, without transferring
producer identity. The first-parent consolidations are [#125](https://github.com/RecastIR/forge/pull/125)
R7/F1 at `555ef3d`, [#128](https://github.com/RecastIR/forge/pull/128)
BUILD.1-V.2 at `86b87ea`, [#130](https://github.com/RecastIR/forge/pull/130)
Q1/Q1a at `d2b5e98` and #131 at `5419b91`. The later maintainer
dispositions take precedence over historical requests for review.
[Standalone #127](https://github.com/RecastIR/forge/pull/127) remains a
draft at `18756d4` despite V.2 retaining its ancestry. [#112](https://github.com/RecastIR/forge/pull/112)
remains suspended at `3e7fca9`.

Tooling and main have 98 and eight unique commits respectively. #132 and
#129 descend independently from main. #133 is stacked directly on #129.
Its development acceptance applies to `8da7ecec4be7d65317f6ddd6ac00d7afc1a59e20`,
tree `20211eb605406242093a4d1a24f4611df2decd7a`. The head adds the
acceptance record. The [#132 chronology](https://github.com/RecastIR/forge/blob/398bf64ac5d9f8dd2902647c8c1329d9bebeaa15/docs/research/application-workloads/a2-rec2b1c/integration.md)
keeps its two diagnostic producers, F1 products, comparison and prior
test merge distinct. Its historical application hold was followed by
bounded #133 development acceptance only. Both application drafts are
now frozen. No application branch is a Q3 parent.

Q3 and the separate host-clearance investigation occupied the two visible
Forge task slots at preflight. Both could review evidence independently.
Task visibility cannot grant capacity. Q3 has no native allocation
and no authority over the other investigation's decision.

The publication recheck found the [Q3.0 host-clearance sibling](https://github.com/RecastIR/forge/blob/509039bf41e3672747e4d80b63eb2f7263a0b1c7/docs/research/tooling-architecture/tool-r7-q3-0/README.md)
at `509039bf41e3672747e4d80b63eb2f7263a0b1c7` on the same tooling parent.
Its [second hold](settlement.md#separate-host-clearance-finding) and
[roadmap assignments](migration.md) were inputs to that review. The
[clearance decision](decisions.md#operational-clearance) followed it.

## Q3a correction

This section describes [the correction at d631527](https://github.com/RecastIR/forge/commit/d631527753f1c3b1f5802366b5d93568787e38d0).

The [reviewed Q3 head](https://github.com/RecastIR/forge/commit/88767f4f1b98e3ef2923a67fb9671c24db515886)
`88767f4f1b98e3ef2923a67fb9671c24db515886`, tree
`db2593d61c76bb221d81c1212c2041e0fcd146cd`, remains the direct parent
of this correction. Its original 12-path comparison and publication
evidence remain at that pin. Q3a updates eight Q3 documents and adds
[history integrity](history-integrity.md). The tooling index is unchanged
from Q3. The comparison at that pin had 13 Markdown paths. [Draft #135](https://github.com/RecastIR/forge/pull/135)
recorded the original commit, tree, test merge and workflow observations.
That revision included neither [#134](https://github.com/RecastIR/forge/pull/134)
nor an application branch.

The [recommendations were subsequently accepted](decisions.md#q3a-review-findings).
An independent read-only Codex reviewer examined acquisition and release
at the write, sync, publication, readback and acknowledgment cuts. That
review identified two clarifications, now covered by C29 and C30. A
successor may see a commit without proof of the directory barrier, and
loss of an isolated prepare can leave the original pair unchanged.
The independent recheck supported architectural closure.

A separate bounded paper model enumerated 2,496 combinations. For each
direction (acquire or release) and each publication (P, H or C), consider
26 observations across 13 cuts. Before creation use the prior pair.
From creation through close (empty, partial, written, syncing, synced,
closing, closed), consider the prior pair with and without debris. At
publication, visible name and directory sync in progress, also consider
the new name. After durability and after record check use the new name.
Cross each observation with four Boolean inputs for proven barriers,
verified replay, external veto and settlement. Only proven, clean,
unopposed inputs can pass. A competing request requires either an
untouched available pair before acquisition or a complete release with
settlement. The model found no other eligible combination. This checks
the table's implications, without measuring platform behavior or running
a Q4a fixture.

## Contract and dependency impact

Rebuild the archived Q2a membership with the [Q2a.1 deltas](../tool-r7-q2a1/evidence/sources.json).
The hashes match all 1,942 reviewed files. Preserve the 1,823 guarded
files, 264 directories, 1,821 application files, 1,039 ordinary inputs,
854 pilot inputs, 54 worker compilation inputs per target and 339 common
prospective paths at the original scope. The [sealed selector](../../../../tools/internal/ctestsession/source.go)
excludes this new research directory and the tooling overview. Q3's
Markdown-only diff has no intersection with those archived sets or
direct catalogue inputs. This static comparison does not renew
discovery, bootstrap or executable qualification.

| Comparison | Changed paths | In reviewed 1,942 | Compatibility / query selector matches |
| --- | ---: | ---: | --- |
| Common ancestor to main | 71 | 12 | service signature / runtime header and service signature |
| Main to #129 | 100 | 9 | recovery.cpp and recovery.h / same two |
| #129 to #133 | 17 | 4 | none / none |
| Main to #132 | 69 | 0 | none / none |
| Tooling to reviewed Q3 | 12 | 0 | none / none |
| Reviewed Q3 to Q3a | 9 | 0 | none / none |
| Tooling to Q3a | 13 | 0 | none / none |

The main delta includes CRT and reference work absent from this tooling
base. #129 changes twelve non-documentation paths, including three absent
from the reviewed set. #133 changes the jump-table reader,
assembly fixture, Python integration suite and recovery unit test.
A new guarded file may have zero intersection with old membership and still invalidate applicability.
Recompute difference, imports, generated inputs, selected tooling, archive
globs, bootstrap, CLI and workflow consumers on the final tree. Do not
infer conflict-free integration from path counts.

Of the [459 retained observation contracts](../../../../tests/differential/qualification-associations.json),
459 list tests/CMakeLists.txt, 237 the native action, 182 each the native
oracle, test shell and host evidence, and 58 the process inventory.
Counts overlap. None directly lists test_executable.py. Inspect its
[reference reliability consumer](../../../../tests/differential/reference/reliability_expectations.py)
and wider discovery anyway. The [R7 selection of 57 required native names](../tool-r7/validation.md)
is distinct from the 89-entry application registration. Never treat
the smaller count as an acceptable complete run. Retain both the shared
Release filter and independent graph checks.

- Preserve all nine coverage and four qualification-evidence failures,
  including [case, expression and result](../tool-r7-q2a1/evidence/regression.json).
  The [separate A1.2 preflight mismatch](../tool-r7-q2a1/evidence/preflight.json)
  expects incomplete Release capture but encounters the changed native
  action binding first. Attribution remains static. No workload rerun,
  expectation relaxation or assertion correction here.
- The [29 stale contracts and all 36 dependent form links](../tool-r7-q2a1/evidence/prospective.json)
  retain their exact identities with zero activated successors. Preserve
  previous and proposed digests, reasons, reviewer decisions, independent
  references and original environments for any later transition. Recompute
  the affected set. Do not assume 29 is its future limit.
- Keep [BUILD1-NATIVE-1 through 7 and BUILD1-INTEGRATION-1 and 2](../../compilation-units/README.md)
  open. Cross-object calls, recursion, musttail, shared writable ownership,
  external context, rejection and O0/O2 require native evidence. Translated
  integration and full guest observations remain downstream work.
  Acceptance of the runner does not qualify those workloads.
- Preserve [Disposition D](../tool-r7-q2/README.md), all previous accepted
  bounds and [the failed 81/82 Release stage](https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/docs/research/application-workloads/a2-rec2b1/watchdog-investigation/README.md).
  Eighteen serial observations cannot qualify four-worker execution.
  F2 remains open.

## Publication and later integration

1. The [original publication procedure](https://github.com/RecastIR/forge/blob/d631527753f1c3b1f5802366b5d93568787e38d0/docs/research/tooling-architecture/tool-r7-q3/integration.md#publication-and-later-integration)
   applied to the standalone Q3a correction. Follow the [preview procedure](readiness.md)
   for the subsequent documentation update.
2. Reconcile tooling with the then-approved main separately, review
   contract effects, qualify actual producers, obtain protected review
   and explicitly authorize any authority change. The earlier path has
   its own infrastructure acceptance requirements. A later comparison
   with #129 requires a separately recorded integration and independent
   acceptance before operational use.
3. On authorized fresh #129 qualification, re-evaluate the 24 compatibility
   and 30 query pathspecs, lint and shared-scalar selection on the true
   diff and test merge. The [original parent proposal](https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/docs/research/application-workloads/a2-rec2b1/hosted.md)
   expects 16 successes including requested captures. The isolated
   [successor proposal](https://github.com/RecastIR/forge/blob/828095c8554852159a90d307a2edf708375686f3/docs/research/application-workloads/a2-rec2c/hosted.md)
   expects 14 successes and two policy skips. Never transfer the latter
   to the combined tree. Verify Forge and Forge Compat queues, actual
   resource eligibility, mandatory producers and [downloaded receipts](evidence.md).
4. After accepted parent qualification and separately authorized integration,
   re-evaluate #133 against that landed base. For A2.REC.2c-V preserve the
   [eight-way private static comparison](https://github.com/RecastIR/forge/blob/828095c8554852159a90d307a2edf708375686f3/docs/research/application-workloads/a2-rec2c/application.md)
   across two revisions, Debug/Release and two bases. Compare the 403-row
   table inventory and all thirteen provisional saved sites, settled
   attempts, publication and first failing diagnostic. Require fresh Dev
   and Sanitize fixtures, recovery_contract, guest_jump, guest_imports,
   style, lint and [all deferred controls](https://github.com/RecastIR/forge/blob/828095c8554852159a90d307a2edf708375686f3/docs/research/application-workloads/a2-rec2c/validation.md).
   Preserve the 256-state and 256-edge boundaries. No guest application
   execution, private PE publication or automatic qualification credit.

## Offline replay

Use Bash or Zsh at the clean **detached correction commit**
`d631527753f1c3b1f5802366b5d93568787e38d0` with the named objects available.
The exact parent and path counts below apply only at that pin. The following
checks read tracked data only. The table arithmetic checks the declaration
against reviewed inputs. It cannot measure new guest execution or reproduce
private PE inspection. No interrupted directory is needed.

```sh
set -e
git diff --check 5419b91e1f55d9ddf07887530ccdb79bff8d933e HEAD
for d in docs/research/tooling-architecture/tool-r7-{q1,q1a,q2,q2a,q2a1} \
         docs/research/compilation-units/{retirement,retirement-f1,integration}
do
  (cd "$d" && shasum -a 256 -c SHA256SUMS)
done
```

<details>
<summary>Git-object replay, profile arithmetic and source intersections</summary>

```sh
python3 -B - <<'PY'
import ast, csv, gzip, json, re, shlex, subprocess
from collections import Counter
from hashlib import sha256
from pathlib import Path
from statistics import median
from xml.etree import ElementTree

if not __debug__:
    raise RuntimeError("Replay requires assertions")

B = "88767f4f1b98e3ef2923a67fb9671c24db515886"
U = "509039bf41e3672747e4d80b63eb2f7263a0b1c7"
T = "5419b91e1f55d9ddf07887530ccdb79bff8d933e"
R = "398bf64ac5d9f8dd2902647c8c1329d9bebeaa15"
P = "7f29434e5780cad7e36ef69deb12dcde00f3ceba"
S = "828095c8554852159a90d307a2edf708375686f3"
A = "docs/research/application-workloads/a2-rec2"
Q = "docs/research/tooling-architecture/tool-r7-q2a1/evidence/"

def blob(rev, path):
    return subprocess.check_output(["git", "show", rev + ":" + path])

def research(path):
    return blob(R, A + "b1c/" + path)

def digest(raw):
    return sha256(raw).hexdigest()

manifest = research("SHA256SUMS").decode().splitlines()
assert len(manifest) == 67
for line in manifest:
    expected, path = line.split(None, 1)
    assert digest(research(path)) == expected, path

sibling = "docs/research/tooling-architecture/tool-r7-q3-0/"
recovery = blob(U, sibling + "SHA256SUMS").decode().splitlines()
assert len(recovery) == 6
for line in recovery:
    expected, path = line.split(None, 1)
    assert digest(blob(U, sibling + path)) == expected, path

inv = json.loads(gzip.decompress(research("inventory.json.gz")))
driver = blob(P, "tests/integration/test_executable.py")
assert digest(driver) == inv["driver_sha256"]
lines = driver.splitlines(keepends=True)
methods = {c.name + "." + f.name: digest(b"".join(lines[f.lineno-1:f.end_lineno]))
           for c in ast.parse(driver).body if isinstance(c, ast.ClassDef)
           and c.name in ("Console", "Native", "EntryLifecycle")
           for f in c.body if isinstance(f, ast.FunctionDef) and f.name.startswith("test_")}
assert methods == {k: v["sha256"] for k, v in inv["source"].items()}
assert len(methods) == 101 and len(inv["main_source"]) == 100
for key in ("controls", "omissions"):
    raw = blob(P, A + "b1/follow-up/" + key + ".json")
    assert digest(raw) == inv[key]
    data = json.loads(raw)
    if key == "controls":
        assert [len(data[k]) for k in ("originals", "crt_successors", "additional")] == [31, 3, 18]
    else:
        assert len(data["results"]) == 13

prior, = json.loads(blob(P, A + "b1/follow-up/old-progress.json")).values()
assert prior["pending"] == {"558": [94451423, "guest"]}

for label in ("console", "corrected"):
    profile = inv["profiles"][label]
    raw = blob(P, A + "b1/follow-up/" + label + ".jsonl.gz")
    assert digest(raw) == profile["trace_sha256"]
    commands = [r for r in map(json.loads, gzip.decompress(raw).splitlines())
                if r["script"] == "test_executable.py" and r["kind"] == "command"]
    flattened = [c for m in profile["methods"].values() for c in m["commands"]]
    assert flattened == [[r["name"], r["exit"], r["subtest"], r.get("input_hash"),
                          r.get("base"), round(1e6*r["seconds"])] for r in commands]
    t = profile["seconds"]
    n, micros = profile["by_preceding_command_us"]["first"][:2]
    intervals = []
    for method in profile["methods"].values():
        start = None
        rows = method["commands"]
        for i, (cmd, rc, *_, us) in enumerate(rows):
            if rc == 0 and cmd in ("forge lift", "executable_contract", "xcrun"):
                start = i
            if cmd in ("guest program", "translated", "baseline.native", "baseline.o2.native") or cmd.startswith("dynamic-tls-"):
                if start is not None:
                    intervals.append((rows[start][-1], sum(c[-1] for c in rows[start+1:i]), us))
                start = None
    assert len(intervals) == n and sum(x[2] for x in intervals) == micros
    print("protected command seconds", [sum(c)/1e6 for c in zip(*intervals)],
          sum(map(sum, intervals))/1e6)
    print(label, len(commands), t, n, micros, round(1000*(180-t)/len(commands), 3))
    for q in (0, 5, 15):
        print(q, round(1000*(t+q-144)/n, 3),
              [round(t+q-r*micros/1e6, 3) for r in (0.2, 0.3)])

timings = list(csv.DictReader(research("timings.csv").decode().splitlines()))
assert len(timings) == 48
pairs = []
landmarks = {}
emitting = 0
for slot in ("sanitize-even", "sanitize-odd"):
    log = list(map(json.loads, research("evidence/" + slot + ".jsonl").splitlines()))
    assert log[0]["subject"] == P and log[-1]["complete"]
    rows = [r for r in log if r.get("native")]
    table = [r for r in timings if r["slot"] == slot]
    assert len(rows) == len(table) == 20
    for a, b in zip(rows, table):
        assert (a["publication"], a["ordinal"], a["end"]-a["start"]) == tuple(
            int(b[k]) for k in ("publication", "ordinal", "wall"))
        assert a["exit"] == a["expected_exit"]
        assert str(a["probe"]) == b["detailed"]
        if a["ordinal"] == 1 and a["probe"]:
            events = a["events"]
            handoff, = [t for t, kind, *_ in events if kind == "exec_pipe"]
            constructed, = [t for t, kind, *_ in events if kind == "constructed"]
            reads = [e for e in events if e[1] == "read"]
            assert a["start"] <= handoff <= constructed <= reads[0][0] <= a["end"]
            ns = (handoff-a["start"], constructed-a["start"], reads[0][0]-constructed)
            assert ns == tuple(int(b[k]) for k in ("handoff", "constructor", "to_read"))
            key = (slot, a["publication"])
            assert key not in landmarks
            landmarks[key] = ns
            data = [e[0] for e in reads if e[3] > 0]
            assert b["first_data"] == (str(data[0]-a["start"]) if data else "")
            emitting += bool(data)
    for x, y in zip(table[::2], table[1::2]):
        assert x["product"] == y["product"] and [x["ordinal"], y["ordinal"]] == ["1", "2"]
        pairs.append((int(x["wall"]), int(y["wall"])))
for values in ([x for x,y in pairs], [y for x,y in pairs], [x-y for x,y in pairs]):
    print([round(f(values)/1e6, 3) for f in (min, median, max)])

assert len(landmarks) == 10 and emitting == 2
ms = [round(median(column)/1e6, 3) for column in zip(*landmarks.values())]
assert ms == [2.637, 2.708, 421.314]
print("Sanitize first, ms: handoff, constructor, constructor to first read", ms)

xml = ElementTree.fromstring(gzip.decompress(research("evidence/dev.xml.gz")))
tests = xml.findall("testcase")
assert [c.get("name") for c in tests] == ["fixtures", "native_console", "guest_stack", "guest_image"]
assert all(c.find("failure").get("message") == "Timeout" and c.get("time") == "180.104"
           for c in tests[1:])
out = tests[1].findtext("system-out")
prefix = re.findall(r"(?m)^test_\w+ \(__main__\.(Console\.test_\w+)\) \.\.\. ", out)
assert len(prefix) == out.count("ok\n") == 25
assert prefix == list(inv["profiles"]["console"]["methods"])[:25]
log = gzip.decompress(research("evidence/dev.ctest.log.gz"))
assert log.index(b"Start 82: guest_image") < log.index(b"***Timeout")
end = json.loads(research("evidence/end.json"))
start = json.loads(research("evidence/start.json"))
assert end["ctest_exit"] == 8 and end["descendants"] == "unconfirmed"
assert end["monotonic_ns"] - start["start"] == 540421587625

tables = blob(S, A + "c/tables.csv")
assert digest(tables) == "611339108a231bb40a9a456b377afa386a7025df395130991314744923770678"
records = list(csv.DictReader(tables.decode().splitlines()))
assert len(records) == 403
assert all(int(r["table_rva"], 16)+int(r["signed_rel32"]) == int(r["target_rva"], 16)
           for r in records)
delta = Counter(r["jump_rva"] for r in records if r["image"] == "Release")
assert sorted(delta.values()) == [14, 42, 119]
assert 51+2+2+4+8+8+12 == 87 and 2*4*(4*2*13+2) == 848
reg = json.loads(blob(T, Q + "regression.json"))
assert [len(reg[k]["failures"]) for k in ("test_coverage", "test_qualification_evidence")] == [9, 4]
d = json.loads(blob(T, Q + "prospective.json"))
assert len(d["contracts"]) == 29 and not d["successors"]
assert sum(len(x["forms"]) for x in d["contracts"].values()) == d["form_links"] == 36
pre = json.loads(blob(T, Q + "preflight.json"))["revisions"][d["corrected"]]
assert digest(blob(T, pre["path"])) == pre["actual"] != pre["expected"]
assoc = json.loads(blob(T, "tests/differential/qualification-associations.json"))
sources = Counter(path for contract in assoc["observation_contracts"] for path in contract["sources"])
assert len(assoc["observation_contracts"]) == d["retained"] == 459
assert [sources[k] for k in ("tests/CMakeLists.txt", ".github/actions/native-test/action.yml",
        "tools/native_oracles.py", "tools/test-forge.sh", "tools/host_evidence.py",
        "tests/integration/process_inventory.py", "tests/integration/test_executable.py")
        ] == [459, 237, 182, 182, 182, 58, 0]
old = json.loads(gzip.decompress(blob(T,
    "docs/research/tooling-architecture/tool-r7-q2a/evidence/membership.json.gz")))
sets = json.loads(blob(T, Q + "sources.json"))["sets"]
for key, paths in old.items():
    for path, (a, b) in sets[key]["delta"].items():
        assert paths.get(path, "") == a
        if b:
            paths[path] = b
        else:
            del paths[path]
    assert len(paths) == sets[key]["combined_count"]
    assert digest(json.dumps(paths, sort_keys=True, separators=(",", ":")).encode()) == sets[key]["combined_sha256"], key
reviewed = old["reviewed"]
assert len(reviewed) == 1942
assert all(digest(Path(k).read_bytes()) == v for k, v in reviewed.items())
main = "827e96d753a96bbbc25a75735c802431c7b38947"
workflow = blob(T, ".github/workflows/ci.yml").decode().replace("\\\n", " ")
selectors = [shlex.split(x) for x in re.findall(
    r'if git diff --quiet "\$BASE" HEAD -- (.*?); then', workflow)]
assert list(map(len, selectors)) == [24, 30]
directory = "docs/research/tooling-architecture/tool-r7-q3/"
correction = {directory + name + ".md" for name in (
    "README", "admission", "settlement", "evidence", "history-integrity",
    "migration", "decisions", "launch-latency", "integration")}
assert subprocess.check_output(["git", "rev-parse", B+"^{tree}"]).decode().strip() == (
    "db2593d61c76bb221d81c1212c2041e0fcd146cd")
for ref, parent in (("HEAD", B), (B, T), (U, T)):
    assert subprocess.check_output(["git", "show", "-s", "--format=%P", ref]).decode().split() == [parent]
for base, head in [("d162439b4e30b2feffe8c388c75e24e6527afcff", main),
                   (main, P), (P, S), (main, R), (T, B), (B, "HEAD"), (T, "HEAD")]:
    delta = set(subprocess.check_output(["git", "diff", "--name-only", base, head]).decode().splitlines())
    assert blob(head, ".github/workflows/ci.yml") == blob(T, ".github/workflows/ci.yml")
    hits = [subprocess.check_output(["git", "diff", "--name-only", base, head, "--", *paths])
            .decode().splitlines() for paths in selectors]
    print(head[:9], len(delta), len(delta.intersection(reviewed)), hits)
    if head in (B, "HEAD"):
        assert len(delta) == {(T, B): 12, (B, "HEAD"): 9, (T, "HEAD"): 13}[base, head]
        assert all(name.endswith(".md") for name in delta) and not any(hits)
        if base == B:
            assert delta == correction
        assert not any(delta.intersection(paths) for paths in old.values())
        assert not delta.intersection(sources)
print("Retained records consistent within these checks")
PY
```

</details>

The eight local manifests contain 149 entries. The Python block checks
67 more from #132 and six from #134, command and method data against #129,
observed durations and failures, the #133 CSV and selected Q2a.1 records.
Review the printed selector matches and cost scenarios against the tables.
These checks do not run native processes under test, requalify observers,
validate a proposed scheduler or establish retirement.
