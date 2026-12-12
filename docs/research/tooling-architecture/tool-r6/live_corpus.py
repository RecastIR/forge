"""Independent real CMake, Make and CTest checks in job-private trees."""

from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import sys
import tempfile

from lab import OUT, TREE, create, digest, fixtures, read, revision, run

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tool-r5"))
import session as lifecycle


@contextmanager
def sealed(area, log):
    with lifecycle.job(TREE, area, log) as setup, lifecycle.session(TREE, setup, log, True) as prefix:
        path = prefix[2] / prefix[4]
        record = json.loads((path / "receipt").read_bytes())
        guard = dict(
            revision=log["revision"], worker=record["Worker"]["SHA256"], sources=record["Source"]["Sources"]
        )
        assert guard["worker"] == log["worker"]
        (OUT / "live-guard.json").write_text(json.dumps(guard, indent=1) + "\n")
        yield prefix


def names(path):
    return (path / "executed.txt").read_text().splitlines() if (path / "executed.txt").exists() else []


def output(job):
    return (job / "output").read_text().splitlines() if (job / "output").exists() else []


def passed(work, job, preset, standard):
    repo, root, _ = work
    build = root / preset
    row = read(job, preset)
    assert row["Status"] == row["Oracle"] == 0 and row["Inspection"] is None, row
    assert row["Revision"] == revision(TREE) and not row["Quarantined"]
    assert row["Directory"] == str(build) and row["Inode"] == build.stat().st_ino
    assert row["Owner"] > 1 and row["Device"] == build.stat().st_dev
    assert not (build / ".ctest-unsettled").exists()
    assert row["PreflightSHA"] == digest(build / "inventory.json")
    assert row["ReportSHA"] == digest(build / "required-tests.xml")
    assert row["ExecutableSHA"] == digest(Path(row["Executable"]))
    tests = json.loads((build / "inventory.json").read_bytes())["tests"]
    expected = 7 if preset == "release" else 89
    registered = [t["name"] for t in tests]
    executed = names(build)
    assert len(registered) == expected and sorted(executed) == sorted(registered)
    assert executed.index("fixtures") < executed.index("guest_process")
    assert (build / "fixtures" / row["Config"] / "setup").read_text() == row["RunID"]
    assert all(row[k]["Exit"] == 0 for k in ("Make", "Registration", "Execution"))
    assert row["Registration"]["Completed"] <= row["Execution"]["Started"]
    args = row["Execution"]["Argv"]
    base = (
        ["ctest", "--preset", preset]
        if standard
        else ["ctest", "--test-dir", str(build), "--output-on-failure", "--no-tests=error"]
    )
    base += ["-C", row["Config"]]
    selector = args[-2:] if preset == "release" else []
    assert row["Registration"]["Argv"] == base + selector + ["--show-only=json-v1"]
    if selector:
        assert selector[0] == "-R" and selector[1].endswith(")$")
        assert row["Make"]["Argv"][-1].endswith(')$$"')
    timeout = ["--timeout", "900"] if preset == "sanitize" and not standard else []
    assert (
        args
        == base
        + [
            "--test-output-size-passed",
            "1048576",
            "--test-output-size-failed",
            "1048576",
            "--output-junit",
            str(build / "required-tests.xml"),
        ]
        + selector
        + timeout
    )
    timing = job / "release.tsv" if preset == "release" else job / "events" / preset / "stages.tsv"
    lines = timing.read_text().splitlines()
    assert len(lines) == (4 if preset == "release" else 6)
    assert sum(" CTest\t" in line for line in lines) == 1
    assert (job / "summary").read_text().count("- guest_process ") == (2 if len(output(job)) == 4 else 1)
    return dict(executed=expected, records=lines, observation=row)


def suite(area, prefix, log, quick=False):
    def save(label, value):
        print(label, flush=True, file=sys.stderr)
        log[label] = value

    for standard in (False, True):
        place = area / ("standard" if standard else "explicit")
        work = create(place, fixtures.PRESETS, standard)
        repo, root, env = work
        for preset in fixtures.PRESETS:
            job = place / ("run-" + preset)
            build = root / preset
            report = build / "required-tests.xml"
            report.write_text("previous")
            override = {}
            if not standard and preset == "sanitize":
                override.update(FORGE_MACOS_TOOLCHAIN="matched", BUILD_DIR=str(build))
            if preset == "dev":
                override.update(CTEST_PARALLEL_LEVEL="3")
            code, row = run(prefix, work, job, preset, override)
            assert code == 0, (job, code, row, (job / "stderr").read_text()[-900:])
            assert row["Workers"] == (3 if preset == "dev" else 2)
            assert [p.read_text() for p in build.glob(".previous-*/required-tests.xml")] == ["previous"]
            assert output(job) == (
                ["release=success"]
                if preset == "release"
                else [("debug" if preset == "dev" else preset) + "=success", preset + "_oracles=success"]
            )
            save(place.name + "-" + preset, passed(work, job, preset, standard))
        if standard:
            for p in ("dev", "sanitize"):
                (root / p / "executed.txt").rename(place / (p + ".first"))
            job = place / "pair"
            code, row = run(prefix, work, job, "native")
            assert code == 0 and output(job) == [
                "debug=success",
                "dev_oracles=success",
                "sanitize=success",
                "sanitize_oracles=success",
            ]
            save("serial", [passed(work, job, p, True) for p in ("dev", "sanitize")])
            assert read(job, "dev")["RunID"] == read(job, "sanitize")["RunID"]
    if quick:
        return
    for label in (
        "missing_mandatory",
        "missing_extra",
        "unexpected",
        "duplicate",
        "wrong_command",
        "fixture",
        "watchdog",
        "fail",
        "reject",
        "release-fail",
        "release-reject",
    ):
        preset = "release" if label.startswith("release-") else "dev"
        work = create(area / label, [preset])
        repo, root, _ = work
        fixtures.variant(repo, label.removeprefix("release-"))
        job = area / label / "test"
        code, row = run(prefix, work, job, preset)
        build = root / preset
        assert code != 0 and row["Registration"]["Exit"] == 0, (label, code, row)
        assert row["PreflightSHA"] == digest(build / "inventory.json")
        if label.endswith("fail"):
            assert row["Execution"]["Exit"] == 8 and row["Make"]["Exit"] == code == 2
            assert row["ReportSHA"] == digest(build / "required-tests.xml")
            assert row["Oracle"] is None and row["Quarantined"]
            if preset == "release":
                assert row["Inspection"] is None and row["Admission"] == 0
            else:
                assert row["Inspection"] == 1 and row["Admission"] > 0
        elif label.endswith("reject"):
            assert row["Make"]["Exit"] == row["Execution"]["Exit"] == 0 and row["Oracle"] == code == 1
            assert row["ReportSHA"] == digest(build / "required-tests.xml")
        else:
            assert row["Make"]["Exit"] == 2 and not names(build) and not row["Execution"]["PID"]
            assert not (build / "required-tests.xml").exists() and not row["Admission"]
            assert any(
                term in row["Failure"] for term in ("inventory differs", "wrong native", "scheduling")
            ), row
        assert not any(x.endswith("_oracles=success") for x in output(job))
        save(
            label,
            dict(
                code=code,
                output=output(job),
                execution=row["Execution"]["Exit"],
                make=row["Make"]["Exit"],
                oracle=row["Oracle"],
                inspection=row["Inspection"],
                executed=len(names(build)),
                failure=row["Failure"],
                inventory=row["PreflightSHA"],
                report=row["ReportSHA"],
            ),
        )
    work = create(area / "refusals", ["dev"])
    repo, root, env = work
    build = root / "dev"
    alias = area / "alias"
    alias.symlink_to(root)
    for label, override in (
        ("repeat", {"CTEST_ARGS": "--repeat until-pass:2"}),
        ("rerun", {"CTEST_ARGS": "--rerun-failed"}),
        ("wrong-build", {"BUILD_DIR": str(root)}),
        ("alias", {"BUILD_ROOT": str(alias)}),
        ("configuration", {"CONFIG": "Release"}),
        ("workers", {"CTEST_PARALLEL_LEVEL": "01"}),
        ("marker", {}),
        ("publication", {}),
        ("run", {}),
        ("revision", {}),
        ("source", {}),
        ("preset", {}),
    ):
        job = area / ("deny-" + label)
        if label == "marker":
            (build / "guest-process.active").write_text("uncertain")

        def change(args, spec):
            if label == "run":
                args[4] = "changed"
            if label == "revision":
                args[8] = "0" * 40
            if label == "source":
                spec["SourceSHA"] = "0" * 64
            if label == "preset":
                args[2] = "xcode"
            if label == "publication":
                spec["Environment"]["GITHUB_STEP_SUMMARY"] = str(job)

        code, row = run(prefix, work, job, env=override, adjust=change)
        assert code and not names(build) and not row.get("Execution", {}).get("PID"), (label, row)
        if label == "marker":
            assert (build / "guest-process.active").read_text() == "uncertain"
            (build / "guest-process.active").rename(area / "prior-marker")
        if label == "revision":
            assert code == 70
        save("deny-" + label, dict(code=code, diagnostic=(job / "stderr").read_text().splitlines()[-1]))
    assert not (build / "required-tests.xml").exists()


def excluded(build):
    fd = os.open(build, os.O_RDONLY)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        return False
    finally:
        os.close(fd)


def write(label, log):
    data = json.dumps(log, indent=1, ensure_ascii=False).replace(str(OUT), "$OUT").replace(str(TREE), "$W")
    (OUT / (label + ".json")).write_text(data + "\n")


if __name__ == "__main__":
    ledger = {}
    area = Path(tempfile.mkdtemp(dir=OUT, prefix="live-"))
    print(area, file=sys.stderr)
    with sealed(area, ledger) as prefix:
        suite(area, prefix, ledger, "--quick" in sys.argv)
    ledger.pop("owner")
    write("live", ledger)
