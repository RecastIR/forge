"""Deterministic retirement boundaries and owned, harmless worker exercises."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, ExitStack
from copy import deepcopy
import errno
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import differential as diff
import native
import process_owner as owner
import retirement
from retirement_fixture import receipt, portable_membership


def setUpModule():
    portable_membership()


class Kernel:
    """Only synthetic children. No wait, group lookup or signal reaches the OS."""
    def __init__(self):
        self.now = 0
        self.actions = []
        self.status = self.reap = 0
        self.members = (42,)
        self.absence = errno.ESRCH
        self.deny = False

    def sleep(self, seconds):
        self.now += max(1, round(seconds * 1e9))

    def monotonic_ns(self):
        return self.now

    def sample(self, pid):
        self.actions.append("sample")
        if isinstance(self.status, Exception):
            raise self.status
        return self.status

    def census(self, pid):
        self.actions.append("census")
        if isinstance(self.members, Exception):
            raise self.members
        return self.members

    def wait(self, pid, flags):
        self.actions.append(("wait", self.child.sealed))
        return pid, self.reap << 8 if self.reap >= 0 else -self.reap

    def signal(self, pid, sig):
        if sig:
            self.actions.append(("signal", self.child.sealed, self.child.returncode))
            if self.deny:
                raise PermissionError(errno.EPERM, "injected group denial")
            self.status = self.reap = -9 if self.status is None else self.status
        else:
            self.actions.append("probe")
            if self.absence:
                raise OSError(self.absence, "injected final observation")

    @contextmanager
    def owned(self):
        def launch(process, *args, **kwargs):
            process.pid, process.returncode = 42, None
            process.stdin = process.stdout = process.stderr = None

        with ExitStack() as stack:
            for obj, attr, replacement in (
                    (subprocess.Popen, "__init__", launch), (owner, "time", self),
                    (owner, "linux_members", self.census), (owner, "_darwin_group_members", self.census),
                    (os, "waitpid", self.wait), (os, "killpg", self.signal), (os, "kill", self.signal)):
                stack.enter_context(patch.object(obj, attr, replacement))
            self.registry = native.ActiveProcesses()
            self.child = owner.ProcessOwner(["synthetic"], registry=self.registry)
            self.child.observe = self.sample
            yield self.child


class Retirement(unittest.TestCase):
    def test_reserved_and_sealed(self):
        k = Kernel()
        k.status = None
        with k.owned() as child:
            for method in ("wait", "poll", "__enter__", "__exit__", "_internal_poll"):
                with self.assertRaises(RuntimeError, msg="implicit wait permitted"):
                    getattr(child._process, method)()
            child._process.__del__()
            result = child.close("timeout")
            before = k.actions.copy()
            child.terminate_group()
            self.assertIs(result, child.close())
            self.assertEqual(before, k.actions, "second retirement performed work")
        self.assertIn(("signal", False, None), k.actions, "signal outside reservation")
        self.assertEqual([("wait", True)], [v for v in k.actions if isinstance(v, tuple) and v[0] == "wait"],
                         "wait before sealing or duplicate consumption")
        self.assertEqual(result["status"], "confirmed")
        self.assertFalse(retirement.confirmed_cleanup(result, -9))

    def test_revalidate(self):
        k = Kernel()
        with k.owned() as child:
            values = iter((None, ChildProcessError("lost wait")))
            def observe(pid):
                k.status = next(values)
                return k.sample(pid)
            child.observe = observe
            try:
                result = child.close()
            finally:
                self.assertFalse(any(isinstance(v, tuple) for v in k.actions), "operation after authority loss")
        self.assertTrue(k.registry.unsettled)
        self.assertFalse(result["direct_reaped"])

    def test_denial_fallback_also_requires_authority(self):
        k = Kernel()
        k.status, k.deny = None, True
        with k.owned() as child:
            def observe(pid):
                if ("signal", False, None) in k.actions:
                    raise ChildProcessError("lost before fallback")
                return None
            child.observe = observe
            result = child.close()
        self.assertEqual(k.actions.count(("signal", False, None)), 1)
        self.assertFalse(result["direct_reaped"])
        self.assertTrue(k.registry.unsettled)

    def test_change_during_membership(self):
        k = Kernel()
        with k.owned() as child:
            k.members = (42, 43)
            def census(pid):
                k.actions.append("census")
                return (42, 43) if k.actions.count("census") == 1 else (42,)
            with patch.object(owner, "linux_members", census), patch.object(owner, "_darwin_group_members", census):
                child.wait()
        self.assertNotIn(("signal", False, None), k.actions)
        self.assertEqual(child.cleanup["status"], "confirmed")

    def test_membership_failure_and_nonsettlement(self):
        for members in ((), (43,), (42, 42), (42, 43), PermissionError("hidden")):
            with self.subTest(members=members):
                k = Kernel()
                k.members = members
                with k.owned() as child:
                    child.wait()
                    result = child.close()
                self.assertEqual(result["status"], "unconfirmed", "missing singleton admitted")
                self.assertTrue(result["group_empty"] and result["direct_reaped"])
                self.assertLessEqual(k.now, retirement.SECOND)
                self.assertTrue(k.registry.unsettled)

    def test_conflict(self):
        for later in (1, None):
            k = Kernel()
            with k.owned() as child:
                child.first = 0
                k.status = later
                result = child.close()
                self.assertIn("conflict", [event[1] for event in child.events], "changed sample ignored")
                self.assertEqual(result["status"], "unconfirmed")
                self.assertNotIn(("signal", False, None), k.actions)
        k = Kernel()
        k.reap = 3
        with k.owned() as child:
            self.assertEqual(child.wait(), 0)
            self.assertEqual(child.cleanup["returncode"], 3)
            self.assertFalse(retirement.confirmed_cleanup(child.cleanup, 3))

    def test_probes(self):
        for code in (errno.ESRCH, errno.EPERM, errno.EINTR, errno.EIO, 0):
            k = Kernel()
            k.absence = code
            with self.subTest(code=code), k.owned() as child:
                self.assertEqual(child.wait(), 0)
                self.assertEqual(retirement.confirmed_cleanup(child.cleanup, 0), code == errno.ESRCH,
                                 "absence outcome misclassified")
                probes = k.actions[k.actions.index(("wait", True)) + 1:]
                self.assertTrue(probes and set(probes) == {"probe"})
                if code:
                    self.assertEqual(len(probes), 1)
                else:
                    self.assertEqual(k.now, retirement.SECOND)

    def test_late_absence_and_single_deadline(self):
        k = Kernel()
        with k.owned() as child:
            child.terminate_group()
            k.sleep(.9)
            child.terminate_group()
            def late(pid, sig):
                k.sleep(.11)
                k.signal(pid, sig)
            with patch.object(os, "killpg", late):
                child.wait()
            self.assertTrue(child.cleanup["group_empty"])
            self.assertEqual(child.cleanup["status"], "unconfirmed", "restarted cleanup budget")

    def test_incomplete_and_contradictory_receipts(self):
        for index in range(8):
            row = receipt()
            del row["retirement"]["events"][index]
            self.assertFalse(retirement.confirmed_cleanup(row, 0), "event omission admitted")
        for key, value in (("returncode", False), ("group", 987), ("errors", ["failure"]),
                           ("direct_reaped", False), ("status", "unconfirmed")):
            self.assertFalse(retirement.confirmed_cleanup(dict(receipt(), **{key: value}), 0),
                             "contradictory summary admitted")
        legacy = receipt()
        del legacy["retirement"]
        self.assertFalse(retirement.confirmed_cleanup(legacy, 0))
        for index, replacement in ((4, "reap"), (6, "request"), (3, "absence")):
            row = receipt()
            row["retirement"]["events"][index][1] = replacement
            self.assertFalse(retirement.confirmed_cleanup(row, 0))

    def test_singleton_required(self):
        trace = receipt()["retirement"]
        trace["events"][2][2][1].append(124)
        with self.assertRaisesRegex(ValueError, "singleton", msg="accepted extra member"):
            retirement.summarize(trace)

    def test_final_absence_required(self):
        trace = receipt()["retirement"]
        del trace["events"][-2]
        self.assertEqual(retirement.summarize(trace)["status"], "unconfirmed", "missing absence admitted")

    def test_permanent_failure(self):
        trace = receipt()["retirement"]
        trace["events"].insert(2, [1, "failure", ["sample", "visibility unavailable", False]])
        self.assertEqual(retirement.summarize(trace)["status"], "unconfirmed", "earlier failure forgotten")

    def test_no_continuation(self):
        stop = native.ActiveProcesses()
        stop.refuse()
        with self.assertRaisesRegex(ValueError, "unsettled", msg="admitted after uncertainty"):
            stop.add(object())

    def test_unavailable_membership_never_launches(self):
        with patch.object(sys, "platform", "linux"), patch.object(owner, "linux_members", None), \
                patch.object(owner, "OwnedProcess") as launch:
            with self.assertRaisesRegex(ValueError, "visibility"):
                owner.ProcessOwner(["never"])
            launch.assert_not_called()

    def test_resource_and_wait_failure(self):
        k = Kernel()
        with k.owned() as child:
            def failed():
                raise OSError("pipe close failed")
            child._process.stdout = SimpleNamespace(close=failed)
            child.events[0][2][2].append("stdout")
            self.assertEqual(child.wait(), 0)
            self.assertTrue(k.registry.unsettled)
            self.assertFalse(retirement.confirmed_cleanup(child.cleanup, 0))
        k = Kernel()
        with k.owned() as child, patch.object(os, "waitpid", side_effect=ChildProcessError("gone")):
            child.wait()
            self.assertFalse(child.cleanup["direct_reaped"])
            self.assertNotIn("probe", k.actions)

    def test_registration(self):
        stop = native.ActiveProcesses()
        with patch.object(stop, "add", side_effect=OSError("cannot register")), patch.object(owner, "OwnedProcess") as launch:
            with self.assertRaisesRegex(OSError, "cannot register"):
                owner.ProcessOwner(["never"], registry=stop)
            launch.assert_not_called()
        self.assertTrue(stop.unsettled)

    def test_inconsistent_live_record_is_inert(self):
        k = Kernel()
        with k.owned() as child:
            with patch.object(owner, "summarize", side_effect=ValueError("inconsistent")), self.assertRaises(ValueError):
                child.wait()
            with self.assertRaisesRegex(ValueError, "sealed"):
                child.close()
        self.assertEqual(k.actions.count(("wait", True)), 1)
        self.assertTrue(k.registry.unsettled)


class WorkerBoundary(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def test_stop_during_construction(self):
        entered, resume = threading.Event(), threading.Event()
        launch = owner.OwnedProcess.__init__
        stop = native.ActiveProcesses()
        def pause(*args, **kwargs):
            launch(*args, **kwargs)
            entered.set()
            self.assertTrue(resume.wait(5))
        with patch.object(owner.OwnedProcess, "__init__", pause), ThreadPoolExecutor(1) as pool:
            future = pool.submit(owner.ProcessOwner, [sys.executable, "-c", "import time; time.sleep(8)"], registry=stop)
            try:
                self.assertTrue(entered.wait(5))
                stop.cancel()
            finally:
                resume.set()
            child = future.result(5)
            self.addCleanup(child.close)
            with self.assertRaises(KeyboardInterrupt):
                child.wait(3)
            self.assertEqual(child.cleanup["status"], "confirmed")
            self.assertFalse(stop.processes)

    def test_parallel_stop_and_restart(self):
        launched = []
        barrier = threading.Barrier(2)
        failed = set()
        real = os.killpg
        def probe(pid, sig):
            if not sig and pid in failed:
                raise PermissionError(errno.EPERM, "synthetic denial after wait")
            return real(pid, sig)
        def run_case(manifest, *unused):
            name = manifest.case["id"]
            launched.append(name)
            code = "pass" if name == "a" else "import time; time.sleep(9)"
            with native.supervised([sys.executable, "-c", code]) as child:
                if name == "a":
                    failed.add(child.pid)
                barrier.wait(4)
                child.wait(5)
            self.fail("uncertain command returned success")
        def attempt(*args):
            try:
                return run_case(*args)
            except owner.CleanupFailure as error:
                self.assertEqual(error.cleanup["returncode"], 0)
                return dict(status="infrastructure_failure", cleanup=error.cleanup)
        selected = [SimpleNamespace(case=dict(id=s)) for s in "abcd"]
        with native.invocation(self.root) as stop, patch.object(diff, "run_case", attempt), patch.object(os, "killpg", probe):
            diff.run_selection(selected, {}, "debug", None, None, None, self.root, 2, True, None)
            self.assertTrue(stop.unsettled)
            self.assertFalse(stop.processes)
        self.assertCountEqual(launched, ["a", "b"])
        self.assertTrue((self.root / "a/result.json").is_file())
        with self.assertRaisesRegex(ValueError, "unsettled"):
            with native.invocation(self.root / "next"):
                self.fail("admitted sibling")
        self.assertFalse((self.root / "next").exists())

    def test_stop_races_natural_status(self):
        with native.invocation(self.root) as stop:
            with native.supervised([sys.executable, "-c", "raise SystemExit(7)"]) as child:
                self.assertTrue(child._observe(4))
                with ThreadPoolExecutor(2) as pool:
                    requests = [pool.submit(stop.cancel), pool.submit(child.close)]
                    self.assertEqual(child.wait(4), 7)
                    for future in requests:
                        future.result(5)
                self.assertTrue(retirement.confirmed_cleanup(child.cleanup, 7))
        self.assertFalse((self.root / ".ctest-unsettled").exists())

    def test_unsettled_products_stay_in_place(self):
        ir = self.root / "input.ll"
        ir.write_text("test")
        projects = native.HarnessProjects(self.root / "projects")
        destination = self.root / "output"
        destination.mkdir()
        product = Path("native/tests/lifted.o")
        def interrupted(project, source, harness, work, *args, **kwargs):
            (work / product).parent.mkdir(parents=True)
            (work / product).write_bytes(b"partial")
            native.current_stop.get().refuse()
            raise ValueError("unconfirmed retirement")
        with native.invocation(self.root), patch.object(native.SuiteBuild, "build", interrupted):
            with self.assertRaisesRegex(ValueError, "unconfirmed retirement"):
                projects.build(ir, "workspace", destination, "debug", "baseline")
        self.assertFalse((destination / product).exists())
        self.assertEqual((self.root / "projects/1/harness/workspace/baseline" / product).read_bytes(), b"partial")
        self.assertFalse(projects.projects)

    def test_failure_wrapper_cannot_bypass_refusal(self):
        with native.invocation(self.root) as stop:
            failed = native.CleanupFailure(dict(status="unconfirmed", returncode=0, errors=["EPERM"]))
            native.failure_facts(failed)
            with self.assertRaisesRegex(ValueError, "unsettled"):
                stop.check()

    def test_replaced_reservation(self):
        marker = self.root / ".ctest-unsettled"
        with self.assertRaisesRegex(ValueError, "changed differential"):
            with native.invocation(self.root):
                marker.unlink()
                marker.write_bytes(b"other")
        self.assertEqual(marker.read_bytes(), b"other")

    def test_descriptors(self):
        def opened():
            return len(os.listdir("/dev/fd"))
        before = opened()
        for _ in range(8):
            with native.invocation(self.root):
                data = {}
                native.execute(sys.executable, ["-c", "pass"], self.root, retirement=data)
                self.assertTrue(retirement.confirmed_cleanup(data, 0))
                with self.assertRaises(FileNotFoundError) as failed:
                    native.capture([self.root / "absent"])
                self.assertEqual(failed.exception.cleanup["status"], "not_applicable")
        self.assertEqual(opened(), before)

    def test_publication_requires_history_and_generation(self):
        from invocation import History, producer, scope
        from retirement_fixture import emit
        plan = producer("startup", self.root, self.root / "forge")
        manifest = SimpleNamespace(case=dict(id="unit/x", binary="x.exe", args=[]))
        records = History(None)
        exe = self.root / "translated"
        with scope(producer=plan, fixture="unit/x", config="debug"):
            emit(records, "startup-translate", [plan["forge"], "lift", self.root / "tmp12345678/x.exe",
                 "--executable", "--output", exe, "--diagnostics-format", "json"], inputs=dict(pe="a"*64))
            for role, tool, option in (("arch", "lipo", "-archs"), ("header", "otool", "-hv"),
                                       ("links", "otool", "-L")):
                emit(records, "startup-" + role, ["/usr/bin/" + tool, option, exe], inputs=dict(executable="b"*64))
            cleanup = emit(records, "startup-execute", [exe], inputs=dict(executable="b"*64),
                           cwd=self.root / "tmp00000000")
        startup = dict(schema_version=3, producer=plan, fixture_id="unit/x", args=[], config="debug",
                       binary_sha256="a"*64, native_product_sha256="b"*64, status="passed", compiler_exit_code=0,
                       commands=records, commands_sha256=retirement.command_digest(records),
                       native_exit_code=0, cleanup=cleanup)
        args = plan, manifest, "debug", self.root
        retirement.validate_startup(startup, *args)
        switched = deepcopy(startup)
        switched["commands"][1]["cleanup"] = switched["commands"][2]["cleanup"]
        switched["commands_sha256"] = retirement.command_digest(switched["commands"])
        with self.assertRaisesRegex(ValueError, "acquired invocation differs"):
            retirement.validate_startup(switched, *args)
        for version in (1, 2):
            with self.assertRaises(ValueError):
                retirement.validate_startup(dict(startup, schema_version=version), *args)
        case = self.root / "unit/x"
        case.mkdir(parents=True)
        plan.update(stage="debug", selection="all", workers=1, run_id="fresh")
        suite = dict(schema_version=2, run_id="fresh", producer=plan, build_config="debug", selection="all",
                     status="passed", cases=[dict(fixture_id="unit/x", report="unit/x/result.json", status="uncovered")])
        diff.write_json(self.root / "suite.json", suite)
        row = dict(schema_version=4, run_id="fresh", status="uncovered", commands=[], fixture_id="unit/x",
                   producer=retirement.command_digest(plan), build_config="debug", commands_sha256=retirement.command_digest([]))
        diff.write_json(case / "result.json", row)
        with patch.object(diff, "load_catalog", return_value=[manifest]), patch.object(diff, "case_definitions", return_value={}):
            retirement.publication(self.root, "fresh", "debug")
            for altered in (dict(row, schema_version=3), dict(row, commands=records), dict(row, run_id="stale")):
                diff.write_json(case / "result.json", altered)
                with self.assertRaises(ValueError):
                    retirement.publication(self.root, "fresh", "debug")

    def test_generation_and_history(self):
        from retirement_fixture import ordinary
        record, args = ordinary(self.root)
        retirement.validate_case(record, **args)
        for key, value in (("schema_version", 3), ("commands", record["commands"][1:]), ("commands", [])):
            with self.assertRaises(ValueError):
                retirement.validate_case(dict(record, **{key: value}), **args)
        bad = deepcopy(record)
        bad["commands"][1]["cleanup"]["retirement"]["events"][0][2][-1] = False
        bad["commands_sha256"] = retirement.command_digest(bad["commands"])
        with self.assertRaisesRegex(ValueError, "registration"):
            retirement.validate_case(bad, **args)

    def test_no_comparison(self):
        with native.invocation(self.root) as stop, patch.object(native, "build", return_value=(Path(__file__), Path(__file__))), \
                patch.object(native, "execute", return_value=diff.native.Observation(0, b"", b"")), \
                patch.object(diff, "native_differences") as compare:
            from collections import Counter
            row = diff.run_variant(None, "pairs", [], None, self.root, dict(build_config="debug"), "o2", Counter())
            self.assertEqual(row["status"], "infrastructure_failure")
            self.assertTrue(stop.unsettled)
            compare.assert_not_called()


if __name__ == "__main__":
    unittest.main()
