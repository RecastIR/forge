"""Offline replay of the accepted producer and a single preserved Windows artifact."""
from datetime import datetime
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
SOURCE = "775e55f045275cccb29f6f31fabe07a6dc544c97"
TREE = "e5e9fb0a6be1d6944297ec61df99355d35418726"
LAUNCH = "c28e877e53770114f81e2dd5fdd49dfa15fbe90d"
BRANCH = "research/a2-crt1-windows-775e55f-stage1"
PROBE = "a58682b0be62d98cbdfde853130bdb340a88803b8934b550d7283e0472947f27"
LEDGER = "3f724191fba37138f36630489d9aac1e7bb6a6c87feb540174dfe32d999c3693"
ARCHIVE = "27af7b0dc7e8992ec58c7de155d787b6a5031d2c4df18f7724e425e1d5b96984"
DLL = "dde047f12a6b954773284e058631d9939ed1ef1d0f853d4343c320774129ab6e"
RUN = 49121648299


def check(condition, detail):
    if not condition:
        raise ValueError(detail)


def verified(path, expected):
    data = path.read_bytes()
    check(sha256(data).hexdigest() == expected, path.name)
    return data


def producer():
    ledger = verified(HERE.parent / "evidence/SHA256SUMS", LEDGER)
    hashes = {}
    for line in ledger.decode().splitlines():
        digest, name = line.split("  ")
        verified(ROOT / name, digest)
        hashes[Path(name).name] = digest
    return hashes


def campaign(launch, env, hashes, size):
    verified(HERE / "stage1.yml", "c60dffea5102f8a29aa0435ace0e8a6736943f890cef0ed17501b6c271e72c08")
    api = json.loads((HERE / "github.json").read_bytes())
    run = api["run"]
    job, = api["jobs"]
    artifact, = api["artifacts"]
    check(run["id"] == job["run_id"] == artifact["workflow_run"]["id"] == RUN and
          run["event"] == "push" and run["path"] == ".github/workflows/a2-crt1-stage1.yml" and
          run["repository"] == "RecastIR/forge" and run["head_branch"] == BRANCH and
          run["head_sha"] == job["head_sha"] == artifact["workflow_run"]["head_sha"] == LAUNCH and
          run["run_attempt"] == job["run_attempt"] == 1, "wrong run")
    check(job["id"] == 151104096022 and job["labels"] == ["windows-2022"] and
          job["name"] == "reference" and len(job["steps"]) == 8 and
          all(s["status"] == "completed" and s["conclusion"] == "success"
              for s in [run, job, *job["steps"]]), "incomplete job")
    elapsed = datetime.fromisoformat(job["completed_at"]) - datetime.fromisoformat(job["started_at"])
    check(0 < elapsed.total_seconds() <= 600, "job duration")
    check(artifact["id"] == 16679198058 and artifact["name"] == "a2-crt1-windows-775e55f" and
          artifact["digest"] == "sha256:" + ARCHIVE and artifact["size_in_bytes"] == size, "artifact")
    check(launch["source"] == SOURCE and launch["tree"] == TREE and launch["head"] == LAUNCH and
          launch["launch_tree"] == run["head_tree"] == "d95c5627c469cf4a4a1a24903dc364cd67cb9476" and
          launch["ledger"] == LEDGER and launch["probe"] == env["probe"] == PROBE, "producer")
    runner = launch["runner"]
    check(runner["GITHUB_SHA"] == LAUNCH and runner["GITHUB_RUN_ID"] == str(RUN) and
          runner["GITHUB_RUN_ATTEMPT"] == "1" and runner["GITHUB_REF"] == "refs/heads/" + BRANCH and
          runner["GITHUB_REPOSITORY"] == run["repository"] and runner["ImageOS"] == "win22" and
          (launch["build"], launch["product_type"], launch["cpu"]) == (20348, 3, "AMD64") and
          launch["python"] == env["python"] and env["python"].startswith("3.12.") and
          env["github"] == {k: runner[k] for k in
                            ("GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "ImageVersion")},
          "runner")
    sources = ("capture.py", "corpus.py", "lifecycle.py", "lifecycle_windows.py",
               "module_identity.py", "matherr.py", "crt_streams.py")
    check(env["sources"] == {name: hashes[name] for name in sources} and
          env["producer_sha256"] == hashes["producer.json"] and env["dll_sha256"] == DLL and
          env["module"]["name"] == "msvcrt.dll", "environment")
    return int(elapsed.total_seconds())


def replay(archive, env):
    # Import only after the original ledger and the local decoder have been checked.
    sys.path.insert(0, str(ROOT / "tests/differential/reference/stricmp"))
    import capture
    import corpus

    names = corpus.GROUPS[:corpus.HANDLER]
    expected = ["launch.json", "output/environment.json", "output/observations.json"]
    expected.extend(f"output/{name}/{file}" for name in names
                    for file in ("stdout.bin", "stderr.bin", "lifecycle.json"))
    check(sorted(archive.namelist()) == sorted(expected), "ZIP membership")
    groups, pids = [], set()
    for index, name in enumerate(names):
        prefix = f"output/{name}/"
        event = json.loads(archive.read(prefix + "lifecycle.json"))
        check(event["pid"] > 0 and event["pid"] not in pids and event["timeout_seconds"] == 20 and
              event["command"] == [r"D:\a\forge\forge\reviewed\input\probe.exe"] and
              not event["cleanup"]["required"] and
              [item["event"] for item in event["observations"]] ==
              ["created", "running", "exited", "eof", "eof"], name)
        pids.add(event["pid"])
        child = subprocess.CompletedProcess(event["command"], event["guest_status"],
                                            archive.read(prefix + "stdout.bin"),
                                            archive.read(prefix + "stderr.bin"))
        child.lifecycle = event
        group = capture.decode(child, index, r"C:\Windows\System32\msvcrt.dll", env["module"])
        dll = group["dll"]
        check(dll["version"] == [7, 0, 20348, 5756] and
              dll["export_rvas"] == dict(zip(capture.EXPORTS, [0x5ddb0, 0x8010, 0x2c8f0, 0])) and
              (not groups or dll == groups[0]["dll"]), "module identity")
        groups.append(group)

    decoded = dict(schema="forge.stricmp.capture.v1", environment=env, handler_available=False, groups=groups)
    check((json.dumps(decoded, indent=2) + "\n").encode() == archive.read("output/observations.json"),
          "raw replay differs from recorded campaign")
    return groups, corpus


def difference(case):
    # bytes.lower is ASCII only. Stay inside the actual argument windows.
    left, right = case.left[case.first:].lower(), case.right[case.second:].lower()
    for a, b in zip(left, right):
        if a != b or a == 0:
            return a - b
    raise ValueError("no decision inside " + case.name)


def assess(groups, corpus):
    startup, explicit, english = (g["rows"] for g in groups[:3])
    check(startup == explicit and groups[2]["active"] == "English_United States.1252", "locale")
    check(len(startup) == len(english) == len(corpus.VALID) == 2058, "matrix")
    results = [row["after"]["result"] for row in startup]
    check(results == [difference(case) for case in corpus.VALID], "C comparison rule")
    changed = sum(a["after"]["result"] != b["after"]["result"] for a, b in zip(startup, english))
    check(changed == 272, "locale discriminator")

    statuses = {}
    returns = 0
    for group in groups:
        name = group["group"]
        fault = name in ("inaccessible-left", "inaccessible-right", "unterminated-left", "unterminated-right")
        check(group["status"] == (0xc0000005 if fault else 42), name)
        for row in group["rows"]:
            if fault:
                check("after" not in row, name)
                statuses[name] = dict(status="0xc0000005")
                continue
            before, after = row["before"], row["after"]
            returns += 1
            check(all(before[k] == after[k] for k in ("last_error", "left", "right")) and
                  after["callbacks"] == 0, row["case"])
            null = name in ("null-left", "null-right", "null-both")
            check(after["errno"] == (22 if null else before["errno"]), row["case"])
            if len(group["rows"]) == 1:
                check(after["result"] == (2147483647 if null else 25), name)
                statuses[name] = dict(result=after["result"], errno=[before["errno"], after["errno"]])
    return dict(children=len(groups), attempts=sum(len(g["rows"]) for g in groups), returns=returns,
                module=groups[0]["dll"], c_rows_per_group=len(results), c_disagreements=0,
                c_range=[min(results), max(results)], c_nonunit=sum(abs(n) > 1 for n in results),
                c_distinct=len(set(results)), english_differences=changed, isolated=statuses)


def main():
    hashes = producer()
    raw = verified(HERE / "windows.zip", ARCHIVE)
    with ZipFile(BytesIO(raw)) as archive:
        launch = json.loads(archive.read("launch.json"))
        env = json.loads(archive.read("output/environment.json"))
        seconds = campaign(launch, env, hashes, len(raw))
        groups, corpus = replay(archive, env)
        report = dict(run=RUN, seconds=seconds, members=len(archive.namelist()), **assess(groups, corpus))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
