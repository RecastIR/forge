"""Reproduction-driver contracts: launches are judged against their pinned expectations."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reliability  # noqa: E402
import reliability_expectations as expectations  # noqa: E402

HERE = Path(__file__).resolve().parent


def stream_case(backend, case, status=None, records=None):
    """Bytes that crt_streams.stream_observation maps to the pinned row (optionally altered)."""
    expected = json.loads((HERE / f"crt-stream-{backend}.json").read_text())["cases"][case]
    rows = expected["records"] if records is None else records
    record_bytes = b"".join(struct.pack("<12Q", *row) for row in rows)
    status = expected["status"] if status is None else status
    if expected["output"] == "wine page fault":
        output, suffix = b"Unhandled exception: page fault on read access\n", b"wine: Unhandled page fault on read\n"
    else:
        output, suffix = bytes.fromhex(expected["output"]), b""
    # Odd cases write records to stdout and their output to stderr; even cases the reverse.
    streams = (record_bytes + (suffix if int(case) % 2 else b""), output) if int(case) % 2 \
        else (output, record_bytes + suffix)
    return status, *streams


def windows_expected():
    """A complete expected observation for every windows-isolated label."""
    return {
        ("crt-stream-reference.exe", "11"): None,  # Replaced per test where needed.
        ("crt-stream-reference.exe", "47"): stream_case("windows", "47"),
        ("crt-matherr-direct.exe", None): (42, b"", b""),
        ("executable-dynamic-tls.exe", None): (42, b"", b""),
        ("crt-amsg-exit-unused.exe", None): (42, b"", b""),
        ("crt-amsg-marker-control.exe", None): (42, b"M", b""),
    }


HARNESS = '''
import json
import subprocess
from pathlib import Path

RESULTS = json.loads(Path(__file__).with_name("results.json").read_text())


class ObserverFailure(RuntimeError):
    kind = "cleanup-unconfirmed"


class CaptureParentFailure(RuntimeError):
    record = {"attribution": "unresolved", "failure_record": {"state": "missing"}}


def launch(pe, args, wine, **streams):
    key = Path(pe).name + (" " + args[0] if args else "")
    queue = RESULTS[key]
    result = queue.pop(0) if len(queue) > 1 else queue[0]
    Path(__file__).with_name("results.json").write_text(json.dumps(RESULTS))
    if result == "timeout":
        raise subprocess.TimeoutExpired([pe], 20)
    if result == "observer":
        raise ObserverFailure("cleanup unconfirmed")
    if result == "capture":
        raise CaptureParentFailure("Wine capture parent failed before reporting")
    status, stdout, stderr = result[0], bytes.fromhex(result[1]), bytes.fromhex(result[2])
    if "stdout" in streams:
        streams["stdout"].write(stdout)
        streams["stderr"].write(stderr)
        stdout = stderr = None
    return subprocess.CompletedProcess([pe], status, stdout, stderr)
'''


def identity_stub(executables, name, declared, producer):
    return {"sha256": "0" * 64, "bound_to": "test"}


class Fixture(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        (self.root / "harness").mkdir()
        (self.root / "harness/crt_streams.py").write_text(textwrap.dedent(HARNESS))
        self.executables = self.root / "executables"
        self.executables.mkdir()
        (self.executables / "SHA256SUMS").write_text("")
        self.addCleanup(sys.modules.pop, "crt_streams", None)
        patcher = mock.patch.object(expectations, "bind_identity", identity_stub)
        patcher.start()
        self.addCleanup(patcher.stop)

    def results(self, overrides=None, backend="windows"):
        observed = {}
        if backend == "windows":
            for (name, case), value in windows_expected().items():
                key = name + (f" {case}" if case else "")
                observed[key] = [value or stream_case("windows", "47", records=json.loads(
                    (HERE / "crt-stream-windows.json").read_text())["cases"]["11"]["records"])]
        else:
            for case in ("24", "04", "19"):
                observed[f"crt-stream-reference.exe {case}"] = [stream_case("wine", case)]
        observed.update(overrides or {})
        encoded = {key: [value if isinstance(value, str) else [value[0], value[1].hex(), value[2].hex()]
                         for value in queue] for key, queue in observed.items()}
        (self.root / "harness/results.json").write_text(json.dumps(encoded))

    def run_arm(self, arm="windows-isolated", rounds="2", output="out", wine=None):
        environment = {"FORGE_WINE": wine} if wine else {}
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()), \
                mock.patch.dict(os.environ, environment, clear=False):
            if not wine:
                os.environ.pop("FORGE_WINE", None)
            status = reliability.main(["run", "--arm", arm, "--harness", str(self.root / "harness"),
                                       "--executables", str(self.executables), "--rounds", rounds,
                                       "--output", str(self.root / output)])
        path = self.root / output / "summary.json"
        return status, (json.loads(path.read_text()) if path.is_file() else None)


class Classification(Fixture):
    def without_stream_11(self, overrides=None):
        # Case 11's oracle output is a 4099-byte digest; it is exercised by its own test.
        self.results({"crt-stream-reference.exe 11": [stream_case("windows", "47")], **(overrides or {})})

    def test_every_expected_completion_passes_only_when_all_labels_match(self):
        self.without_stream_11()
        status, summary = self.run_arm()
        self.assertEqual(status, 1)  # Case 11 is wrong here: its records are case 47's.
        labels = summary["labels"]
        self.assertEqual(labels["stream-11-pipe"]["classifications"], {"unexpected-completion": 2})
        for label in ("stream-47-file", "stream-47-pipe", "matherr-direct", "dynamic-tls", "amsg-unused",
                      "amsg-marker-control"):
            self.assertEqual(labels[label]["classifications"], {"expected-completion": 2}, label)
        self.assertEqual(summary["schema"], "forge.reference-reliability-run.v2")
        self.assertIn("not a semantic qualification", summary["scope"])

    def test_repeated_identical_wrong_status_fails(self):
        # The previous driver accepted any status that stayed the same.
        self.without_stream_11({"executable-dynamic-tls.exe": [(3, b"", b"")]})
        status, summary = self.run_arm(rounds="3")
        label = summary["labels"]["dynamic-tls"]
        self.assertEqual((label["classifications"], label["statuses"]),
                         ({"unexpected-completion": 3}, {"0x00000003": 3}))
        self.assertEqual(status, 1)
        self.assertNotIn("dynamic-tls", summary["unstable_labels"])

    def test_mixed_statuses_fail_and_are_unstable(self):
        self.without_stream_11({"crt-matherr-direct.exe": [(42, b"", b""), (1, b"", b"")]})
        status, summary = self.run_arm()
        label = summary["labels"]["matherr-direct"]
        self.assertEqual(label["classifications"], {"expected-completion": 1, "unexpected-completion": 1})
        self.assertIn("matherr-direct", summary["unstable_labels"])
        self.assertEqual(status, 1)

    def test_windows_page_fault_in_case_47_is_unexpected(self):
        fault = (0xc0000005, b"", b"")
        self.without_stream_11({"crt-stream-reference.exe 47": [fault]})
        _, summary = self.run_arm(rounds="1")
        self.assertEqual(summary["labels"]["stream-47-pipe"]["classifications"], {"unexpected-completion": 1})
        record = json.loads((self.root / "out/launches.jsonl").read_text().splitlines()[2])
        self.assertEqual(record["reasons"], ["status 0xc0000005, expected 0x0000002a"])

    def test_missing_stream_records_are_an_incomplete_observation(self):
        truncated = stream_case("windows", "47")
        self.without_stream_11({"crt-stream-reference.exe 47": [(42, truncated[1][:96], truncated[2])]})
        _, summary = self.run_arm(rounds="1")
        self.assertEqual(summary["labels"]["stream-47-file"]["classifications"], {"incomplete-observation": 1})

    def test_failures_are_classified_by_kind(self):
        self.without_stream_11({"crt-stream-reference.exe 47": ["timeout"], "crt-matherr-direct.exe": ["observer"],
                                "executable-dynamic-tls.exe": ["capture"]})
        _, summary = self.run_arm(rounds="1")
        labels = summary["labels"]
        self.assertEqual(labels["stream-47-pipe"]["classifications"], {"timeout": 1})
        self.assertEqual(labels["matherr-direct"]["classifications"], {"observer-failure": 1})
        self.assertEqual(labels["dynamic-tls"]["classifications"], {"launch-failure": 1})
        records = {json.loads(line)["label"]: json.loads(line)
                   for line in (self.root / "out/launches.jsonl").read_text().splitlines()}
        self.assertEqual(records["matherr-direct"]["kind"], "cleanup-unconfirmed")
        self.assertEqual(records["dynamic-tls"]["attribution"], "unresolved")

    def test_accepted_wine_page_fault_variation(self):
        self.results(backend="wine")
        status, summary = self.run_arm("wine-isolated", wine="/usr/lib/wine/wine64")
        self.assertEqual((status, summary["failures"]), (0, 0))
        self.assertEqual(summary["labels"]["stream-24-pipe"]["statuses"], {"0xc0000005": 2})
        self.assertIn("page fault", summary["labels"]["stream-24-pipe"]["expected"]["variation"])

    def test_wine_page_fault_needs_wines_own_report(self):
        status, stdout, stderr = stream_case("wine", "24")
        self.results({"crt-stream-reference.exe 24": [(status, b"segfault\n", stderr)]}, backend="wine")
        code, summary = self.run_arm("wine-isolated", rounds="1", wine="/usr/lib/wine/wine64")
        self.assertEqual(code, 1)
        self.assertEqual(summary["labels"]["stream-24-pipe"]["classifications"], {"unexpected-completion": 1})


class Resolution(Fixture):
    def test_missing_expectation_launches_nothing(self):
        self.results()
        arm = [*reliability.ARMS["windows-isolated"], ("unowned", "hello.exe", [], "pipe")]
        with mock.patch.dict(reliability.ARMS, {"windows-isolated": arm}):
            status, summary = self.run_arm()
        self.assertEqual((status, summary), (2, None))
        error = json.loads((self.root / "out/expectation-error.json").read_text())
        self.assertIn("no expectation owner for hello.exe", error["error"])
        self.assertFalse((self.root / "out/launches.jsonl").exists())
        self.assertNotIn("crt_streams", sys.modules)

    def test_arm_must_match_the_launcher_backend(self):
        self.results()
        status, _ = self.run_arm("wine-isolated")
        self.assertEqual(status, 2)
        self.assertIn("measures wine", (self.root / "out/expectation-error.json").read_text())

    def test_repeated_label_is_ambiguous(self):
        entry = reliability.ARMS["windows-isolated"][0]
        with self.assertRaisesRegex(expectations.ExpectationError, "ambiguous"):
            expectations.resolve([entry, entry], "windows", self.executables)

    def test_wine_has_no_expectation_for_windows_only_fixtures(self):
        with self.assertRaisesRegex(expectations.ExpectationError, "no wine expectation"):
            expectations.resolve([("x", "crt-matherr-direct.exe", [], "pipe")], "wine", self.executables)

    def test_owners_keep_repository_paths_when_only_the_harness_is_mounted(self):
        # The Wine arm runs reliability.py from a read-only /suite mount of this directory alone.
        suite = self.root / "suite"
        shutil.copytree(HERE, suite, ignore=shutil.ignore_patterns("__pycache__"))
        (self.executables / "crt-stream-reference.exe").write_bytes(b"MZ")
        script = textwrap.dedent("""
            import json, sys
            from unittest import mock
            import reliability, reliability_expectations as expectations
            with mock.patch.object(expectations, "bind_identity", lambda *arguments: {"bound_to": "test"}):
                resolved = expectations.resolve(reliability.ARMS["wine-isolated"], "wine", __import__("pathlib").Path(sys.argv[1]))
            print(json.dumps(sorted({row.source["path"] for row in resolved.values()})))
        """)
        result = subprocess.run([sys.executable, "-B", "-c", script, str(self.executables)], cwd=suite,
                                capture_output=True, text=True, check=False,
                                env={**os.environ, "PYTHONPATH": str(suite)})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), ["tests/differential/reference/crt-stream-wine.json"])

    def test_every_arm_resolves_from_existing_owners(self):
        for name in ("probe-crt.exe", "probe-nocrt.exe", "probe-nocrt-return.exe", "probe-msvcrt.exe",
                     "probe-msvcrt-return.exe"):
            (self.executables / name).write_bytes(b"MZ")
        for arm, entries in reliability.ARMS.items():
            with self.subTest(arm=arm):
                resolved = expectations.resolve(entries, reliability.BACKENDS[arm], self.executables)
                self.assertEqual(list(resolved), [entry[0] for entry in entries])
        windows = expectations.resolve(reliability.ARMS["windows-isolated"], "windows", self.executables)
        self.assertEqual(windows["dynamic-tls"].source["key"],
                         "WindowsDynamicTLS -> WindowsExecutable.check_image default")
        self.assertEqual((windows["dynamic-tls"].status, windows["amsg-marker-control"].status), (42, 42))
        self.assertEqual(windows["stream-47-pipe"].source["path"], "tests/differential/reference/crt-stream-windows.json")
        load = expectations.resolve(reliability.ARMS["windows-load"], "windows", self.executables)
        self.assertEqual(load["probe-crt"].identity["bound_to"], "built in this job from load-probes/")
        # A returning probe is held to the same completion as its exiting pair: a stall stays a failure.
        self.assertEqual(load["probe-msvcrt-return"].describe()["status"], load["probe-msvcrt"].describe()["status"])
        wine = expectations.resolve(reliability.ARMS["wine-isolated"], "wine", self.executables)
        self.assertEqual(wine["stream-24-file"].status, 0xc0000005)

    def test_explicit_integration_observation_is_ambiguous(self):
        source = expectations.INTEGRATION.read_text()
        changed = source.replace('self.check_image(FIXTURES / f"crt-matherr-{name}.exe")',
                                 'self.check_image(FIXTURES / f"crt-matherr-{name}.exe", (3, b"", b""))')
        self.assertNotEqual(source, changed)
        path = self.root / "test_executable.py"
        path.write_text(changed)
        with mock.patch.object(expectations, "INTEGRATION", path), \
                self.assertRaisesRegex(expectations.ExpectationError, "default observation"):
            expectations.integration_default("WindowsMathErr")
        self.assertEqual(expectations.integration_default("WindowsDynamicTLS"), (42, b"", b""))

    def test_checkout_comparator_does_not_shadow_the_measured_harness(self):
        expectations.crt_stream("windows", "47")
        self.assertNotIn("crt_streams", sys.modules)
        self.assertNotIn("lifecycle", sys.modules.keys() - self.preexisting)

    def setUp(self):
        self.preexisting = set(sys.modules)
        super().setUp()


class Identity(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        (self.root / "a.exe").write_bytes(b"MZ-a")
        self.digest = hashlib.sha256(b"MZ-a").hexdigest()

    def write_manifest(self, text):
        (self.root / "SHA256SUMS").write_text(text)
        return expectations.manifest(self.root)

    def test_authoritative_digest_is_preferred_and_enforced(self):
        declared = {"sha256": self.digest, "owner": {"path": "owner.json"}}
        self.assertEqual(expectations.bind_identity(self.root, "a.exe", declared, None)["bound_to"],
                         {"path": "owner.json"})
        with self.assertRaisesRegex(expectations.ExpectationError, "differs from owner.json"):
            expectations.bind_identity(self.root, "a.exe", dict(declared, sha256="0" * 64), None)

    def test_manifest_binding(self):
        producer = self.write_manifest(f"{self.digest}  a.exe\n")
        self.assertEqual(expectations.bind_identity(self.root, "a.exe", None, producer)["sha256"], self.digest)
        producer = self.write_manifest(f"{'0' * 64}  a.exe\n")
        with self.assertRaisesRegex(expectations.ExpectationError, "not the producer manifest"):
            expectations.bind_identity(self.root, "a.exe", None, producer)
        with self.assertRaisesRegex(expectations.ExpectationError, "repeated"):
            self.write_manifest(f"{self.digest}  a.exe\n{self.digest}  a.exe\n")
        with self.assertRaisesRegex(expectations.ExpectationError, "no producer manifest"):
            expectations.bind_identity(self.root, "a.exe", None, None)

    def test_manifest_must_match_its_declared_digest(self):
        (self.root / "SHA256SUMS").write_text("")
        with mock.patch.dict(os.environ, {"PE_MANIFEST_SHA256": "0" * 64}), \
                self.assertRaisesRegex(expectations.ExpectationError, "PE_MANIFEST_SHA256"):
            expectations.manifest(self.root)

    def test_missing_manifest_fails_closed(self):
        with self.assertRaisesRegex(expectations.ExpectationError, "manifest is unavailable"):
            expectations.manifest(self.root)


class Normalization(unittest.TestCase):
    expectation = expectations.Expectation("x", "windows", "x.exe", (), "pipe", 42, {}, {}, "none",
                                           expectations.exact(42, b"", b""))

    def test_signals_and_out_of_range_values_are_never_masked(self):
        for returncode in (-9, 0x1_0000_002a, None):
            with self.subTest(returncode=returncode):
                classification, status, _ = expectations.classify(self.expectation, returncode, b"", b"")
                self.assertEqual((classification, status), ("unexpected-completion", None))

    def test_uncaptured_stream_is_incomplete(self):
        self.assertEqual(expectations.classify(self.expectation, 42, None, b"")[0], "incomplete-observation")

    def test_exact_match(self):
        self.assertEqual(expectations.classify(self.expectation, 42, b"", b"")[:2], ("expected-completion", 42))


class Combine(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.labels = [entry[0] for entry in reliability.ARMS["wine-isolated"]]

    def round(self, name, status, classifications=None, count=None, summary=True):
        directory = self.root / "rounds" / name
        directory.mkdir(parents=True)
        classifications = classifications or {}
        rows = [{"label": label, "classification": classifications.get(label, "expected-completion"),
                 "status": 42, "streams": "x", "seconds": 0.1} for label in self.labels][:count]
        (directory / "launches.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))
        if summary:
            (directory / "summary.json").write_text(json.dumps(
                {"labels": {label: {"expected": {"label": label}} for label in self.labels}}))
        if status is not None:
            (directory / "container-status").write_text(f"{status}\n")

    def combine(self):
        with contextlib.redirect_stdout(io.StringIO()):
            status = reliability.main(["combine", str(self.root / "rounds"), "--arm", "wine-isolated",
                                       "--output", str(self.root / "out")])
        return status, json.loads((self.root / "out/summary.json").read_text())

    def test_consistent_rounds_pass(self):
        self.round("1", 0)
        self.round("2", 0)
        status, summary = self.combine()
        self.assertEqual((status, summary["launches"], summary["container_failures"], summary["incomplete_rounds"]),
                         (0, 2 * len(self.labels), [], []))

    def test_guest_failure_does_not_explain_a_killed_container(self):
        # Status 137 is the container's, not the guest's, even when a launch also failed.
        self.round("1", 137, {"stream-24-pipe": "launch-failure"})
        self.round("2", 1, {"stream-24-pipe": "timeout"})
        status, summary = self.combine()
        self.assertEqual(status, 1)
        self.assertEqual(summary["container_failures"], [{"round": "1", "reason": "container status '137'"}])
        self.assertEqual(summary["classifications"], {"expected-completion": 5, "timeout": 1})

    def test_contradictory_container_status(self):
        self.round("1", 0, {"stream-24-pipe": "timeout"})
        self.round("2", 1)
        self.round("3", None)
        _, summary = self.combine()
        self.assertEqual([row["round"] for row in summary["container_failures"]], ["1", "2", "3"])

    def test_incomplete_rounds_are_not_observations(self):
        self.round("1", 1, count=3)
        self.round("2", 2, count=0, summary=False)
        (self.root / "rounds/3").mkdir()
        status, summary = self.combine()
        self.assertEqual(status, 1)
        self.assertEqual([row["round"] for row in summary["incomplete_rounds"]], ["1", "2", "3"])
        self.assertEqual(summary["launches"], 0)

    def test_records_without_a_classification_are_rejected(self):
        self.round("1", 0)
        log = self.root / "rounds/1/launches.jsonl"
        log.write_text(log.read_text().replace('"classification": "expected-completion"', '"outcome": "completed"'))
        _, summary = self.combine()
        self.assertEqual(summary["incomplete_rounds"],
                         [{"round": "1", "reason": "a launch record has no valid classification"}])

    def test_an_empty_measurement_is_not_a_pass(self):
        (self.root / "rounds").mkdir()
        self.assertEqual(self.combine()[0], 1)


class Driver(Fixture):
    def test_load_arm_pairs_each_returning_probe_with_an_exiting_one(self):
        labels = [entry[0] for entry in reliability.ARMS["windows-load"]]
        for probe in ("probe-nocrt", "probe-msvcrt"):
            self.assertIn(probe, labels)
            self.assertIn(probe + "-return", labels)
        # Every incident fixture runs under the same load as the probe controls.
        for label, *_ in reliability.WINDOWS_ISOLATED:
            self.assertIn(label, labels)

    def test_near_misses_count_slow_launches(self):
        records = [{"label": "a", "classification": "expected-completion", "status": 0, "streams": "x",
                    "seconds": seconds} for seconds in (0.1, 1.5, 6.0)]
        self.assertEqual(reliability.summarize(records, {})["labels"]["a"]["near_misses"], {"1.0": 2, "5.0": 1})

    def test_redirected_stderr_of_a_failed_launch_is_kept(self):
        def failing(pe, args, wine, **streams):
            streams["stderr"].write(b"wine: failed to start\n")
            raise RuntimeError("exit 1")

        record = reliability.measure(failing, self.root, ("x", "x.exe", [], "file"), None, None)
        self.assertEqual((record["classification"], record["stderr_tail"]),
                         ("infrastructure-failure", "wine: failed to start\n"))

    def test_launcher_os_errors_are_launch_failures(self):
        def broken(pe, args, wine, **streams):
            raise FileNotFoundError(2, "No such file", str(pe))

        record = reliability.measure(broken, self.root, ("x", "x.exe", [], "pipe"), None, None)
        self.assertEqual((record["classification"], record["attribution"]), ("launch-failure", "unresolved"))
        self.assertTrue(record["error"].startswith("FileNotFoundError: "))

    def test_harness_called_process_errors_are_infrastructure(self):
        def broken(pe, args, wine, **streams):
            raise subprocess.CalledProcessError(1, [pe])

        record = reliability.measure(broken, self.root, ("x", "x.exe", [], "pipe"), None, None)
        self.assertEqual(record["classification"], "infrastructure-failure")


if __name__ == "__main__":
    unittest.main()
