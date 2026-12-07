"""Windows- and Wine-free checks of the provider-pair reference harness.

The Wine paths run the complete harness, observe(..., capture=True) included, against
a scripted capture parent: each scripted run follows capture.c's protocol (a readiness
record and exit.bin, or a pre-entry loader report and exit 1).
"""
import copy
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from unittest import mock

import crt_streams
import provider_pair as harness

BASE = 0x140000000
PROVIDER = 0x730000
FACTS = {
    "preferred_base": "0x140000000",
    "application": {"entry_rva": "0x1000", "size_of_image": "0x5000"},
    "provider": {"size_of_image": "0x5000", "exports": {"provider_add": "0x1000", "provider_ref": "0x100c",
                                                        "provider_self": "0x1014", "provider_total": "0x3008"}},
    "controls": {"provider-decoy-pointer.dll": {"target_rva": "0x300c"},
                 "provider-decoy-self.dll": {"target_rva": "0x101c"}},
}
CHECKED_IN = json.loads((Path(__file__).resolve().parent / "provider-pair.json").read_text())


def line(app, total, ref, add, self):
    return (f"provider-pair/1 app={app:016x} total={total:016x} ref={ref:016x} add={add:016x} "
            f"self={self:016x}\n").encode()


def addresses(provider=PROVIDER, ref=0x3008, self=0x1000):
    return line(BASE + 0x1000, provider + 0x3008, provider + ref, provider + 0x1000, provider + self)


def storage(total=42, read=42):
    return f"provider-pair/1 sum={total:08x} read={read:08x}\n".encode()


STORAGE = storage()
STUB_REPORT = (b"Unhandled exception: unimplemented function ForgeProvider.dll.provider_ref called in 64-bit code "
               b"(0x000000007b012345).\nRegister dump:\n rip:000000007b012345\n")
STUB_NOTICE = b"wine: Call from 000000007B012345 to unimplemented function ForgeProvider.dll.provider_ref, aborting\n"
MISSING_DEPENDENCY = b"missing Windows runtime dependency (0xc0000135)\r\n"


def trace(provider=PROVIDER, app=BASE):
    return (f'0024:trace:loaddll:build_module Loaded L"Z:\\\\tmp\\\\provider-pair-x\\\\provider-app.exe" at '
            f'{app:016X}: native\n0024:trace:loaddll:build_module Loaded L"Z:\\\\tmp\\\\provider-pair-x\\\\'
            f'ForgeProvider.dll" at {provider:016X}: native\n').encode()


def exited(status, stdout=b"", stderr=b""):
    return ("exit", status, stdout, stderr)


def parent_failed(stderr, returncode=1, ready=False, stdout=b""):
    return ("failed", (returncode, ready), stdout, stderr)


# Wine observations shaped like the retained capture: (plain run, loader run) per case.
WINE = {
    "positive": (exited(42, addresses() + STORAGE), exited(42, addresses() + STORAGE, trace())),
    "decoy-pointer": (exited(10, addresses(ref=0x300c)), exited(10, addresses(ref=0x300c), trace())),
    "decoy-self": (exited(11, addresses(self=0x101c)), exited(11, addresses(self=0x101c), trace())),
    "missing-export": (exited(0x80000100, STUB_REPORT, STUB_NOTICE),
                       exited(0x80000100, STUB_REPORT, trace() + STUB_NOTICE)),
    "stripped-relocations": (parent_failed(MISSING_DEPENDENCY), parent_failed(trace() + MISSING_DEPENDENCY)),
    "arm64": (parent_failed(MISSING_DEPENDENCY), parent_failed(MISSING_DEPENDENCY)),
}

LARGE_APPLICATION = dict(FACTS, application=dict(FACTS["application"], size_of_image="0x20000"))
MISSING_STORAGE = addresses()
# One defective run each. Provider bases that must stay agreed with the loader's records are
# named by "placed". An identity relation is a statement about two of the four base
# derivations, so a defective identity necessarily also disagrees. The rest isolate one invariant.
RUN_DEFECTS = {
    "direct storage read 40": dict(case="positive", status=42, stdout=addresses() + storage(42, 40),
                                   expect="shared storage did not reach 42"),
    "incorrect sum": dict(case="positive", status=42, stdout=addresses() + storage(41, 42),
                          expect="shared storage did not reach 42"),
    "missing storage record": dict(case="positive", status=42, stdout=MISSING_STORAGE,
                                   expect="missing, duplicate, out-of-order or malformed fixture records"),
    "duplicate storage record": dict(case="positive", status=42, stdout=addresses() + STORAGE * 2,
                                     expect="missing, duplicate, out-of-order or malformed fixture records"),
    "wrong status with correct output": dict(case="positive", status=13, stdout=addresses() + STORAGE,
                                             expect="status 0xd is not 0x2a"),
    "pointer decoy storage": dict(case="decoy-pointer", status=10, stdout=addresses(ref=0x300c) + STORAGE,
                                  expect="the application continued past a failed identity check"),
    "function decoy storage": dict(case="decoy-self", status=11, stdout=addresses(self=0x101c) + STORAGE,
                                   expect="the application continued past a failed identity check"),
    "provider bases disagree": dict(
        case="positive", status=42, expect="provider_bases_agree",
        stdout=line(BASE + 0x1000, PROVIDER + 0x3008, PROVIDER + 0x3008, PROVIDER + 0x11000, PROVIDER + 0x11000)
        + STORAGE),
    "provider base misaligned": dict(case="positive", status=42, stdout=addresses(PROVIDER + 0x1000) + STORAGE,
                                     placed=PROVIDER + 0x1000, expect="provider_aligned_64k"),
    "image ranges overlap": dict(case="positive", status=42, stdout=addresses(BASE + 0x10000) + STORAGE,
                                 placed=BASE + 0x10000, facts=LARGE_APPLICATION, expect="images_disjoint"),
    "provider at its preferred base": dict(case="positive", status=42, stdout=addresses(BASE) + STORAGE,
                                           placed=BASE, expect="provider_rebased"),
    "application off its fixed base": dict(
        case="positive", status=42, app=BASE + 0x10000, expect="application_at_preferred_base",
        stdout=line(BASE + 0x11000, PROVIDER + 0x3008, PROVIDER + 0x3008, PROVIDER + 0x1000, PROVIDER + 0x1000)
        + STORAGE),
    "positive pointer identity": dict(case="positive", status=42, stdout=addresses(ref=0x300c) + STORAGE,
                                      expect="relocated_pointer_is_import_data"),
    "pointer decoy loses function identity": dict(case="decoy-pointer", status=10,
                                                  stdout=addresses(ref=0x300c, self=0x1008),
                                                  expect="provider_self_is_import_function"),
    "function decoy loses pointer identity": dict(case="decoy-self", status=11,
                                                  stdout=addresses(ref=0x3010, self=0x101c),
                                                  expect="relocated_pointer_is_import_data"),
    "decoy identity unexpectedly holds": dict(case="decoy-pointer", status=10, stdout=addresses(),
                                              expect="relocated_pointer_is_import_data"),
    "addresses disagree with the loader's provider": dict(
        case="positive", status=42, stdout=addresses() + STORAGE, placed=PROVIDER + 0x10000, loader_only=True,
        expect="the loader's bases differ from the addresses the same run reported"),
    "addresses disagree with the loader's application": dict(
        case="positive", status=42, stdout=addresses() + STORAGE, app=BASE + 0x10000, loader_only=True,
        expect="the loader's bases differ from the addresses the same run reported"),
}
COMPARED = ("direct storage read 40", "provider base misaligned", "image ranges overlap",
            "addresses disagree with the loader's provider")


class Fixture:
    """A fake producer directory: one distinct byte string per staged file."""

    def __init__(self, folder, facts=FACTS):
        self.folder = folder
        self.files = {harness.APPLICATION: b"application"}
        self.files.update({provider: f"provider {name}".encode() for name, (provider, _) in harness.CASES.items()})
        for name, data in self.files.items():
            (folder / name).write_bytes(data)
        facts = dict(facts, files={n: hashlib.sha256(d).hexdigest() for n, d in self.files.items()},
                     toolchain={}, sources={})
        (folder / harness.FACTS).write_text(json.dumps(facts))
        names = sorted([*self.files, harness.FACTS])
        manifest = "".join(f"{hashlib.sha256((folder / n).read_bytes()).hexdigest()}  {n}\n" for n in names)
        (folder / "SHA256SUMS").write_text(manifest)
        self.manifest = hashlib.sha256(manifest.encode()).hexdigest()
        self.case_of = {data: name for name, (provider, _) in harness.CASES.items()
                        for data in (self.files[provider],)}


def scripted_launch(fixture, script):
    """A launch() that answers each Wine run from the script, by staged provider and run kind."""
    def launch(pe, args, wine, capture_output=False, env=None):
        case = fixture.case_of[(Path(pe).parent / harness.LIBRARY).read_bytes()]
        loader = bool(env and env.get("WINEDEBUG") == "+loaddll")
        kind, value, stdout, stderr = script[case][loader]
        if kind == "exit":
            return subprocess.CompletedProcess([pe, *args], value, stdout, stderr)
        if kind == "timeout":
            raise subprocess.TimeoutExpired([pe], 30, output=stdout, stderr=stderr)
        returncode, ready = value
        raise crt_streams.CaptureParentFailure("Wine capture parent failed", returncode, ready, stdout, stderr)
    return launch


def observe_wine(script, capture=True, facts=FACTS):
    """Run the complete harness under the scripted capture parent. Returns (receipt, error)."""
    with tempfile.TemporaryDirectory() as temp:
        temp = Path(temp)
        (temp / "fixtures").mkdir()
        fixture = Fixture(temp / "fixtures", facts)
        with mock.patch.object(harness, "launch", scripted_launch(fixture, script)), \
                mock.patch.object(harness, "environment", lambda wine: dict(run="1")), \
                mock.patch.object(harness, "publish", lambda label, data: None), \
                mock.patch.dict(os.environ, PE_MANIFEST_SHA256=fixture.manifest):
            error = None
            try:
                harness.observe(fixture.folder, temp / "out", "wine", capture)
            except ValueError as raised:
                error = str(raised)
            return json.loads((temp / "out/provider-pair-wine.json").read_text()), error


def variant(case, plain=None, loader=None):
    script = copy.deepcopy(WINE)
    script[case] = (plain or script[case][0], loader or script[case][1])
    return script


class Output(unittest.TestCase):
    def test_behavioral_reading(self):
        complete = harness.parse_output(addresses() + STORAGE)
        self.assertEqual(complete["address"]["ref"], PROVIDER + 0x3008)
        self.assertEqual(complete["storage"], dict(sum=42, read=42))
        self.assertIsNone(harness.parse_output(addresses())["storage"])
        self.assertEqual(harness.parse_output(b""), dict(address=None, storage=None, malformed=False))
        for stdout in (STORAGE, addresses() + b"x", addresses().upper(), addresses()[:-1], addresses() + STORAGE * 2,
                       addresses() * 2, STORAGE + addresses(), b"diagnostic\n" + addresses(), addresses() + b"\n"):
            with self.subTest(stdout=stdout):
                self.assertTrue(harness.parse_output(stdout)["malformed"])

    def test_records_are_found_among_diagnostics(self):
        def kinds(stdout):
            return [kind for kind, *_ in harness.fixture_records(stdout)]
        self.assertEqual(kinds(addresses() + STUB_REPORT), ["address"])
        self.assertEqual(kinds(STUB_REPORT + addresses()), ["address"])
        self.assertEqual(kinds(STUB_REPORT + STORAGE), ["storage"])
        self.assertEqual(kinds(addresses()[:60]), ["malformed"])
        self.assertEqual(kinds(STUB_REPORT + addresses()[:9]), ["malformed"])
        self.assertEqual(kinds(b"provider-pair/1 app=zz\n" + STUB_REPORT), ["malformed"])
        # Ordinary mentions of the staging folder or the test are not records.
        self.assertEqual(kinds(b"Z:\\tmp\\provider-pair-abc\\provider-app.exe\ntest_provider_pair\n"), [])
        self.assertEqual(kinds(STUB_REPORT), [])

    def test_lossless_stream_retention(self):
        self.assertEqual(harness.stream(b"ab\r\n")["text"], "ab\r\n")
        binary = harness.stream(b"\xff\x00")
        self.assertEqual((binary["base64"], binary["bytes"]), ("/wA=", 2))
        large = harness.stream(b"x" * (harness.STREAM_LIMIT + 1))
        self.assertFalse(large["retained"])
        self.assertNotIn("text", large)


class CaptureParentProtocol(unittest.TestCase):
    def test_only_the_parents_final_report_is_a_loader_outcome(self):
        self.assertEqual(harness.loader_report(1, False, MISSING_DEPENDENCY),
                         ("missing Windows runtime dependency", 0xc0000135))
        self.assertEqual(harness.loader_report(1, False, trace() + b"Windows loader startup failure (0xc0000139)\n"),
                         ("Windows loader startup failure", 0xc0000139))
        for returncode, ready, stderr in (
                (1, False, b"err:module:import_dll Library ForgeProvider.dll (0xc0000135)\r\n"),
                (1, False, MISSING_DEPENDENCY + b"wait for loader failed (Win32 6)\r\n"),
                (1, False, b"Wine capture parent failed: stderr b'(0xc0000135)'\n"),
                (1, True, MISSING_DEPENDENCY), (0, False, MISSING_DEPENDENCY), (3, False, MISSING_DEPENDENCY),
                (1, False, b"")):
            with self.subTest(returncode=returncode, ready=ready, stderr=stderr):
                self.assertIsNone(harness.loader_report(returncode, ready, stderr))

    def test_launch_keeps_its_established_failure_and_success_contract(self):
        """Every other reference suite catches launch()'s RuntimeError by type and message."""
        def capture_parent(ready, returncode, status=None):
            def run(arguments, cwd, timeout, **streams):
                if ready:
                    (Path(cwd) / "ready").write_bytes(b"")
                if status is not None:
                    (Path(cwd) / "exit.bin").write_bytes(struct.pack("<I", status))
                return subprocess.CompletedProcess(arguments, returncode, b"out", b"x" * 600 + MISSING_DEPENDENCY)
            return run

        pe = Path("/input/provider-app.exe")
        with mock.patch.object(crt_streams.subprocess, "run", capture_parent(False, 1)):
            with self.assertRaises(RuntimeError) as raised:
                crt_streams.launch(pe, [], "wine", capture_output=True)
        failure = raised.exception
        detail = (b"x" * 600 + MISSING_DEPENDENCY)[-512:]
        self.assertEqual(str(failure), f"Wine capture parent failed before reporting provider-app.exe []: "
                                       f"exit 1, stderr {detail!r}")
        self.assertEqual((failure.returncode, failure.ready, failure.stdout), (1, False, b"out"))
        self.assertTrue(failure.stderr.endswith(MISSING_DEPENDENCY) and len(failure.stderr) > 512)
        with mock.patch.object(crt_streams.subprocess, "run", capture_parent(True, 1)):
            with self.assertRaises(crt_streams.CaptureParentFailure) as raised:
                crt_streams.launch(pe, [], "wine", capture_output=True)
        self.assertTrue(raised.exception.ready)
        with mock.patch.object(crt_streams.subprocess, "run", capture_parent(True, 0, 0x80000100)):
            child = crt_streams.launch(pe, [], "wine", capture_output=True)
        self.assertEqual((child.returncode, child.stdout), (0x80000100, b"out"))


class Capture(unittest.TestCase):
    """The complete harness under a scripted Wine capture parent."""

    def test_retained_wine_outcomes_pass_and_match_the_checked_in_contract(self):
        receipt, error = observe_wine(WINE, capture=False)
        self.assertIsNone(error)
        self.assertEqual(receipt["requirement_failures"], [])
        self.assertEqual(receipt["contract"], CHECKED_IN["wine"])
        missing = receipt["cases"]["missing-export"]
        self.assertEqual((missing["plain"]["outcome"], missing["plain"]["wine_stub"]),
                         ("exit", "forgeprovider.dll.provider_ref"))
        self.assertEqual(missing["plain"]["stdout"]["text"], STUB_REPORT.decode())
        arm64 = receipt["cases"]["arm64"]
        self.assertEqual((arm64["plain"]["outcome"], arm64["plain"]["status"], arm64["plain"]["capture_parent"]),
                         ("loader", "0xc0000135", dict(exit=1, ready=False)))
        self.assertEqual(arm64["plain"]["stderr"]["text"], MISSING_DEPENDENCY.decode())
        # A failed start now keeps the loaddll records that preceded it.
        self.assertEqual([m["file"] for m in receipt["cases"]["stripped-relocations"]["loader"]["modules"]],
                         [harness.APPLICATION, harness.LIBRARY])

    def test_structural_fixture_output_is_rejected_in_either_run(self):
        mutations = {
            "address then diagnostics": exited(0x80000100, addresses() + STUB_REPORT, STUB_NOTICE),
            "diagnostics then address": exited(0x80000100, STUB_REPORT + addresses(), STUB_NOTICE),
            "storage only": exited(0x80000100, STUB_REPORT + STORAGE, STUB_NOTICE),
            "duplicate records": exited(0x80000100, addresses() * 2, STUB_NOTICE),
            "truncated record": exited(0x80000100, STUB_REPORT + addresses()[:40], STUB_NOTICE),
            "malformed record": exited(0x80000100, b"provider-pair/1 app=?\n" + STUB_REPORT, STUB_NOTICE),
        }
        for label, run in mutations.items():
            for loader in (False, True):
                with self.subTest(mutation=label, loader=loader):
                    observed = (run[0], run[1], run[2], trace() + run[3]) if loader else run
                    script = variant("missing-export", **{"loader" if loader else "plain": observed})
                    receipt, error = observe_wine(script)
                    self.assertIn("missing-export: " + ("loader" if loader else "plain") + " run: the application "
                                  "wrote fixture output", error)
                    self.assertTrue(receipt["requirement_failures"])
                    contract = receipt["contract"]["missing-export"]
                    self.assertTrue((contract["loader"] if loader else contract)["fixture_output"])
        # A fixture record in a loader-rejected start's streams is fixture output too.
        receipt, error = observe_wine(variant("arm64", plain=parent_failed(MISSING_DEPENDENCY, stdout=addresses())))
        self.assertIn("arm64: plain run: the application wrote fixture output", error)

    def test_unconfirmed_or_application_statuses_are_not_rejections(self):
        mutations = {
            "no loader report": parent_failed(b"err:module:import_dll Library x (0xc0000135)\r\n"),
            "unrelated status text": parent_failed(b"Wine capture parent failed: stderr b'... (0xc000007b)'\r\n"
                                                   b"wait for loader failed (Win32 6)\r\n"),
            "parent failed after readiness": parent_failed(MISSING_DEPENDENCY, ready=True),
            "timeout": ("timeout", None, b"", MISSING_DEPENDENCY),
            "normal success": exited(0),
            **{f"application status {status}": exited(status) for status in harness.STATUSES},
        }
        for label, run in mutations.items():
            for loader in (False, True):
                with self.subTest(mutation=label, loader=loader):
                    receipt, error = observe_wine(variant("arm64", **{"loader" if loader else "plain": run}))
                    self.assertIsNotNone(error)
                    prefix = "arm64: " + ("loader" if loader else "plain") + " run: "
                    self.assertTrue(any(f.startswith(prefix) for f in receipt["requirement_failures"]),
                                    receipt["requirement_failures"])
                    # The diagnostic receipt is written, but it does not qualify.
                    self.assertEqual(receipt["backend"], "wine")

    def test_valid_plain_run_with_invalid_loader_run_fails_through_capture(self):
        for case, loader in (("arm64", exited(0)), ("stripped-relocations", parent_failed(b"")),
                             ("missing-export", exited(0x80000100, addresses() + STUB_REPORT)),
                             ("positive", exited(42, addresses() + STORAGE + b"diagnostic\n", trace()))):
            with self.subTest(case=case):
                receipt, error = observe_wine(variant(case, loader=loader), capture=True)
                self.assertRegex(error, f"{case}: loader run")
                self.assertEqual(receipt["contract"][case]["status"], CHECKED_IN["wine"][case]["status"])

    def test_every_required_run_meets_the_whole_behavioral_contract(self):
        """Each defect is one run's observation. The case's other run stays valid, so only a
        validation of that run on its own can reject it, in either run and either mode."""
        for label, defect in RUN_DEFECTS.items():
            for loader in (False, True):
                if defect.get("loader_only") and not loader:
                    continue
                with self.subTest(defect=label, loader=loader):
                    which = "loader" if loader else "plain"
                    placed = trace(defect.get("placed", PROVIDER), defect.get("app", BASE)) if loader else b""
                    run = exited(defect["status"], defect["stdout"], placed)
                    receipt, error = observe_wine(variant(defect["case"], **{which: run}), capture=True,
                                                  facts=defect.get("facts", FACTS))
                    failures = receipt["requirement_failures"]
                    self.assertIsNotNone(error)
                    self.assertTrue(failures)
                    self.assertTrue(all(f.startswith(f"{defect['case']}: {which} run: ") for f in failures), failures)
                    self.assertTrue(any(defect["expect"] in f for f in failures), failures)
        # Comparison mode applies the same requirements before it compares anything.
        for label in COMPARED:
            with self.subTest(defect=label, mode="comparison"):
                defect = RUN_DEFECTS[label]
                placed = trace(defect.get("placed", PROVIDER), defect.get("app", BASE))
                run = exited(defect["status"], defect["stdout"], placed)
                _, error = observe_wine(variant(defect["case"], loader=run), capture=False,
                                        facts=defect.get("facts", FACTS))
                self.assertIn(f"{defect['case']}: loader run: ", error)
                self.assertIn(defect["expect"], error)

    def test_plain_agreement_with_the_contract_does_not_conceal_the_loader_run(self):
        # The reproduced defect: exit 42 and sum 42 in both runs, but the loader run read 40.
        script = variant("positive", loader=exited(42, addresses() + storage(42, 40), trace()))
        for capture in (True, False):
            with self.subTest(capture=capture):
                receipt, error = observe_wine(script, capture=capture)
                self.assertIn("positive: loader run: shared storage did not reach 42", error)
                self.assertEqual(receipt["cases"]["positive"]["plain"]["storage"], dict(sum=42, read=42))
                self.assertEqual(receipt["cases"]["positive"]["loader"]["storage"], dict(sum=42, read=40))
                # The checked-in contract format is unchanged: it cannot see the loader's storage.
                self.assertEqual(receipt["contract"], CHECKED_IN["wine"])

    def test_live_comparison_still_detects_backend_drift(self):
        _, error = observe_wine(variant("arm64", plain=parent_failed(b"Windows loader startup failure (0xc000007b)\n"),
                                        loader=parent_failed(b"Windows loader startup failure (0xc000007b)\n")),
                                capture=False)
        self.assertEqual(error, "wine provider-pair observations differ for ['arm64']")


RETAINED = Path(__file__).resolve().parents[3] / "docs/research/multi-image-reference-qualification/requalification"
BEHAVIORAL = ("positive", "decoy-pointer", "decoy-self")
FLAGS = ("application_at_preferred_base", "provider_bases_agree", "provider_rebased", "provider_aligned_64k",
         "images_disjoint", "relocated_pointer_is_import_data", "provider_self_is_import_function")


def retained_cases(backend):
    """The raw cases of a retained receipt written by the corrected harness (schema 2)."""
    receipt = json.loads((RETAINED / f"{backend}.json").read_text())
    return receipt["cases"], receipt["contract"]


class Requirements(unittest.TestCase):
    """The fixture requirements applied to complete per-run records, before any projection."""

    def case(self, backend, name, **changes):
        case = copy.deepcopy(retained_cases(backend)[0][name])
        for path, value in changes.items():
            target = case
            *parents, key = path.split("__")
            for parent in parents:
                target = target[parent]
            target[key] = value
        return case

    def failures(self, backend, name, **changes):
        return harness.requirements(name, self.case(backend, name, **changes), backend == "wine")

    def test_retained_windows_and_wine_observations_meet_the_requirements(self):
        for backend in ("windows", "wine"):
            cases, contract = retained_cases(backend)
            for name, case in cases.items():
                with self.subTest(backend=backend, case=name):
                    self.assertEqual(harness.requirements(name, case, backend == "wine"), [])
                    # The live contract's format is unchanged: it still reproduces the retained one.
                    self.assertEqual(harness.contract(case), contract[name])
                    self.assertEqual(harness.contract(case), CHECKED_IN[backend][name])

    def test_structural_runs_are_validated_independently(self):
        for run in ("plain", "loader"):
            for status in (None, "0x0", *(hex(s) for s in harness.STATUSES)):
                with self.subTest(run=run, status=status):
                    self.assertTrue(self.failures("windows", "arm64", **{f"{run}__status": status}))
            self.assertTrue(self.failures("windows", "arm64", **{f"{run}__outcome": "incomplete"}))
            self.assertTrue(self.failures("windows", "arm64", **{f"{run}__fixture_records": ["address"]}))
            self.assertTrue(self.failures("windows", "arm64", **{f"{run}__fixture_records": ["malformed"]}))

    def test_each_behavioral_requirement_applies_to_both_runs(self):
        defects = {
            "positive": [dict(status="0xd"), dict(outcome="incomplete"), dict(storage=None),
                         dict(storage=dict(sum=42, read=40)), dict(storage=dict(sum=41, read=42)),
                         dict(fixture_records=["address"]), dict(fixture_records=["address", "storage", "storage"]),
                         dict(fixture_records=["storage", "address"]), dict(malformed_output=True),
                         dict(stderr__bytes=3)],
            "decoy-pointer": [dict(status="0x2a"), dict(storage=dict(sum=42, read=42)),
                              dict(fixture_records=["address", "storage"])],
            "decoy-self": [dict(status="0xa"), dict(fixture_records=[])],
        }
        for name, changes in defects.items():
            for run in ("plain", "loader"):
                for change in changes:
                    with self.subTest(case=name, run=run, change=change):
                        failures = self.failures("windows", name, **{f"{run}__{k}": v for k, v in change.items()})
                        self.assertTrue(failures)
                        self.assertTrue(all(f.startswith(f"{name}: {run} run: ") for f in failures), failures)

    def test_each_relation_applies_to_both_runs(self):
        for name in BEHAVIORAL:
            held = retained_cases("windows")[0][name]["relations"]
            for flag in FLAGS:
                for run, where in (("plain", "relations"), ("loader", "loader__relations")):
                    with self.subTest(case=name, flag=flag, run=run):
                        # Flip exactly one stored relation. Identity flags are required to match the case,
                        # including the identity a decoy must preserve.
                        flipped = dict(held, **{flag: not held[flag]})
                        failures = self.failures("windows", name, **{where: flipped})
                        self.assertEqual(len(failures), 1, failures)
                        self.assertTrue(failures[0].startswith(f"{name}: {run} run: ") and flag in failures[0])

    def test_loader_run_must_agree_with_its_own_module_records(self):
        for flag in ("application_matches_report", "provider_matches_report"):
            agreement = dict(retained_cases("wine")[0]["positive"]["loader"]["agreement"], **{flag: False})
            failures = self.failures("wine", "positive", loader__agreement=agreement)
            self.assertEqual(len(failures), 1)
            self.assertIn("positive: loader run: the loader's bases differ", failures[0])

    def test_standard_error_policy_is_backend_specific(self):
        trace_bytes = dict(bytes=902, sha256="0" * 64, text="trace")
        # Wine's loader run legitimately carries the +loaddll trace on standard error.
        self.assertEqual(self.failures("wine", "positive", loader__stderr=trace_bytes), [])
        for backend in ("wine", "windows"):
            self.assertTrue(self.failures(backend, "positive", plain__stderr=trace_bytes))
        self.assertTrue(self.failures("windows", "positive", loader__stderr=trace_bytes))

    def test_relations_use_independent_mechanisms(self):
        relations = harness.relations(harness.parse_output(addresses()), FACTS, harness.LIBRARY)
        self.assertEqual(set(relations["provider_bases"].values()), {hex(PROVIDER)})
        self.assertTrue(relations["provider_rebased"] and relations["images_disjoint"])
        # A pointer that was not relocated keeps its preferred-base value.
        stale = harness.relations(harness.parse_output(line(BASE + 0x1000, PROVIDER + 0x3008, BASE + 0x3008,
                                                            PROVIDER + 0x1000, PROVIDER + 0x1000)),
                                  FACTS, harness.LIBRARY)
        self.assertFalse(stale["provider_bases_agree"] or stale["relocated_pointer_is_import_data"])


class Windows(unittest.TestCase):
    def test_observer_failures_are_incomplete_observations(self):
        with mock.patch.object(harness, "windows_loader_run", side_effect=RuntimeError("WaitForDebugEvent failed: 6")):
            run = harness.loader_run(Path("staged"), None)
        self.assertEqual((run["outcome"], run["status"], run["modules"]), ("incomplete", None, []))
        timeout = subprocess.TimeoutExpired(["provider-app.exe"], 20, output=b"partial")
        with mock.patch.object(harness, "launch", side_effect=timeout):
            run = harness.plain_run(Path("staged"), None)
        self.assertEqual((run["outcome"], run["stdout"]), ("incomplete", b"partial"))


class Producer(unittest.TestCase):
    def test_binding_to_the_producer_manifest(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            (folder / "provider-app.exe").write_bytes(b"app")
            facts = json.dumps(dict(files={"provider-app.exe": hashlib.sha256(b"app").hexdigest()})).encode()
            (folder / harness.FACTS).write_bytes(facts)
            manifest = "".join(f"{hashlib.sha256((folder / n).read_bytes()).hexdigest()}  {n}\n"
                               for n in ("provider-app.exe", harness.FACTS)).encode()
            (folder / "SHA256SUMS").write_bytes(manifest)
            with mock.patch.dict(os.environ, PE_MANIFEST_SHA256=hashlib.sha256(manifest).hexdigest()):
                self.assertEqual(harness.producer(folder)[1]["facts_sha256"], hashlib.sha256(facts).hexdigest())
                (folder / "provider-app.exe").write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError, "differs"):
                    harness.producer(folder)

    def test_conflicting_loader_records_are_not_a_base(self):
        modules = [dict(base=1, path="x\\ForgeProvider.dll"), dict(base=2, path="y/forgeprovider.DLL")]
        self.assertEqual(harness.loader_bases(modules), {"forgeprovider.dll": None})


if __name__ == "__main__":
    unittest.main(verbosity=2)
