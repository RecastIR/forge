"""Exclusive wait, retirement policy and hostile-receipt controls. No application."""
import copy
import ctypes
import gc
import gzip
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import trial_evidence as reader
import trial_owner as live
import trial_sampling as sampling


class Script:
    """A virtual clock and child. The destructive boundary is entirely inert."""
    def __init__(self, status=None):
        self.now = self.waits = self.samples = 0
        self.status = status
        self.group = [42]
        self.calls = []
        self.seals = []
        self.stops = live.Stops()
        self.owner = live.TrialOwner(self.stops, self, lambda: self.now, self.sleep)
        self.term = 0
        self.on_observe = lambda: self.status

    def sleep(self, delay):
        self.now += max(1, int(delay * 1e9))

    def start(self, pid, start):
        if self.status is None:
            self.now = 1_500_000_000_000

    def tick(self):
        raise AssertionError("unexpected tick")

    def observe(self, pid):
        self.samples += 1
        return self.on_observe()

    def members(self, pid):
        return self.group.copy()

    def send(self, pid, sig):
        self.calls.append((sig.name, self.waits, self.owner.sealed))
        self.status = self.term if sig == signal.SIGTERM else -9
        if self.status is not None:
            self.group = [42]

    def reap(self, pid):
        self.seals.append(self.owner.sealed)
        self.waits += 1
        return self.status

    def absent(self, pid):
        pass

    def run(self):
        with patch.object(live, "spawn", return_value=42):
            return self.owner.run([], {}, None, ".", self)


def events(row):
    return [e[1] for e in row["events"]]


class Retirement(unittest.TestCase):
    def test_q01_q02_preserve_natural(self):
        for status in (0, 7, -15):
            with self.subTest(status=status):
                s = Script(status)
                row = s.run()
                self.assertEqual(s.calls, [], "signal after natural retirement")
                self.assertEqual(s.waits, 1, "exclusive consuming wait count")
                self.assertEqual(s.seals, [True], "consuming wait before seal")
                self.assertTrue(s.owner.sealed, "missing permanent seal")
                self.assertTrue(row["retired"], "natural retirement failed")
                self.assertEqual(reader.replay(row).code, status)

    def test_q03_surviving_writer(self):
        s = Script(0)
        s.group.append(43)
        row = s.run()
        self.assertEqual(s.calls, [("SIGTERM", 0, False)], "reservation lost before TERM")
        self.assertTrue(reader.replay(row).forced)
        self.assertGreaterEqual(row["retirement_ns"], 5_000_000_000)

    def test_q04_q05_timeout(self):
        for graceful in (True, False):
            s = Script()
            if not graceful:
                s.term = None
            row = s.run()
            self.assertEqual(row["primary"], "timeout")
            self.assertIsNone(reader.replay(row).code)
            self.assertTrue(row["retired"])
            expected = [("SIGTERM", 0, False)]
            if not graceful:
                expected.append(("SIGKILL", 0, False))
            self.assertEqual(s.calls, expected, "signal while identity released")
            self.assertEqual(s.waits, 1, "exclusive consuming wait count")

    def test_escalation_boundary(self):
        s = Script()
        s.term = None

        # First census at the deadline still shows a running child.
        original = s.members

        def members(pid):
            if s.now >= 1_505_000_000_000:
                s.status = 0
            return original(pid)

        s.members = members
        s.on_observe = lambda: s.status
        row = s.run()
        self.assertEqual(s.calls, [("SIGTERM", 0, False)], "KILL after graceful drain")
        self.assertIn("before_kill", events(row), "missing escalation recheck")
        self.assertTrue(reader.replay(row).retired)

    def test_lost_immediately_before_signal(self):
        for stage in ("term", "kill"):
            s = Script()
            s.term = None

            def observe():
                if s.owner.events and s.owner.events[-1][1] == "members" and s.owner.events[-2][1] == "before_" + stage:
                    raise ChildProcessError("lost before signal")
                return None

            s.on_observe = observe
            row = s.run()
            self.assertNotIn(stage, events(row))
            self.assertFalse(reader.replay(row).retired)
            self.assertEqual(s.waits, 0)

    def test_q08_q09_acquisition_rollback(self):
        for stage in ("start", "tick"):
            s = Script()
            s.start = lambda *args: None
            with patch.object(s, stage, side_effect=RuntimeError("observer startup")):
                row = s.run()
            self.assertEqual(row["primary"], "exception")
            self.assertTrue(reader.replay(row).retired)
            self.assertEqual(s.waits, 1)
        s = Script()
        with patch.object(live, "spawn", side_effect=FileNotFoundError("exec")):
            row = s.owner.run([], {}, None, ".", s)
        self.assertEqual(row["primary"], "launch_failure")
        self.assertIsNone(reader.replay(row).pid)
        self.assertEqual(s.calls, [])

    def test_q10_q11_loss_and_permission(self):
        for error in (ChildProcessError("lost"), PermissionError("observe")):
            s = Script(0)
            with patch.object(s, "observe", side_effect=error):
                row = s.run()
            self.assertEqual(row["primary"], "observation_failure")
            self.assertEqual(s.calls, [], "destructive request after observation failure")
            self.assertFalse(reader.replay(row).retired)
            self.assertEqual(s.waits, int(not isinstance(error, ChildProcessError)))
        for op in ("members", "absent", "reap", "send"):
            s = Script(0)
            s.group.append(43)
            with patch.object(s, op, side_effect=PermissionError("refused")):
                row = s.run()
            self.assertFalse(row["retired"], "retirement failure not latched")
            self.assertFalse(reader.replay(row).retired)
            self.assertNotIn("kill", events(row))

    def test_q12_conflict(self):
        for value in (7, None, -9):
            s = Script(0)
            s.on_observe = iter((0, value)).__next__
            row = s.run()
            self.assertFalse(row["retired"], "contradictory status accepted")
            self.assertFalse(reader.replay(row).retired)
            self.assertEqual(s.calls, [])
            self.assertIn("terminal status", next(e[2][1] for e in row["events"] if e[1] == "failure"))
        s = Script(0)
        with patch.object(s, "reap", return_value=7):
            self.assertFalse(reader.replay(s.run()).retired)

    def test_q13_q14_budget_and_repeat(self):
        s = Script()
        s.term = None
        s.send = lambda *args: None
        row = s.run()
        self.assertEqual(row["retirement_ns"], 15_000_000_000)
        self.assertFalse(reader.replay(row).retired)
        state = s.samples, s.waits, len(row["events"])
        self.assertIs(s.owner.retire(), row)
        self.assertEqual(state, (s.samples, s.waits, len(row["events"])))
        self.assertFalse(s.owner.request("kill", signal.SIGKILL))

    def test_q16_ambiguous_family(self):
        table = {1: dict(group=1, parent=0), 42: dict(pid=42, group=42, parent=1, rss_kib=1),
                 43: dict(pid=43, group=43, parent=1, rss_kib=1, started="same-second")}
        with patch.object(sampling, "identity", return_value=(43, 123, 456)):
            with self.assertRaisesRegex(ValueError, "ambiguous family identity"):
                sampling.process_family(42, table, {43: (43, 123, 455)}, dict(rows=[]))
            attempt = dict(rows=[])
            sampling.process_family(42, table, {}, attempt)
            self.assertEqual(attempt["rows"], [table[42]])

    def test_q20_q21_receipt_reconstruction(self):
        row = Script(0).run()
        for op in events(row):
            bad = copy.deepcopy(row)
            bad["events"].pop(events(row).index(op))
            with self.subTest(missing=op), self.assertRaises(ValueError):
                reader.replay(bad)
        for op in ("term", "kill", "reap"):
            bad = copy.deepcopy(row)
            bad["events"].insert(-2, [0, op, 0 if op == "reap" else None])
            with self.assertRaisesRegex(ValueError, "expected absent"):
                reader.replay(bad)
        for index, value in ((0, True), (3, 7), (3, None), (4, [43]), (6, 9)):
            bad = copy.deepcopy(row)
            bad["events"][index][2] = value
            with self.assertRaises(ValueError):
                reader.replay(bad)
        s = Script(0)
        with patch.object(s, "absent", side_effect=PermissionError("refused")):
            failed = s.run()
        self.assertFalse(reader.replay(failed).retired)
        with self.assertRaisesRegex(ValueError, "unsupported retirement claim"):
            reader.replay(failed | {"retired": True})
        s = Script()
        s.term = None
        timeout = s.run()
        timeout["events"] = [e for e in timeout["events"] if e[1] != "before_kill"]
        with self.assertRaises(ValueError):
            reader.replay(timeout)

    def test_status_interpretation(self):
        for code in (os.CLD_TRAPPED, os.CLD_STOPPED, os.CLD_CONTINUED):
            api = object.__new__(live.Darwin)

            def query(mode, pid, buffer, flags):
                info = ctypes.cast(buffer, ctypes.POINTER(live.ChildInfo)).contents
                info.signo, info.pid, info.code = signal.SIGCHLD, pid, code
                return 0

            api.waitid = query
            self.assertIsNone(api.observe(42))


class FamilySampling(unittest.TestCase):
    """Script the existing cooperative sampler. No process or signal primitive runs."""
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "processes.jsonl.gz"
        self.now = 1
        self.table = "42 1 42 100"
        self.identity = self.enterContext(patch.object(sampling, "identity", return_value=(43, 123, 456)))
        self.enterContext(patch.object(sampling.time, "monotonic_ns", lambda: self.now))
        self.probe = self.enterContext(patch.object(sampling, "Probe")).return_value
        self.probe.process.returncode = 0
        self.probe.output.closed = True
        self.probe.poll.side_effect = lambda: self.table
        self.s = sampling.Sampler(self.path, {"schema": reader.SCHEMA, "binding": {}})
        self.s.memory("memory_before")
        self.s.start(42, 0)
        self.addCleanup(self.s.stop)

    def discover(self):
        self.table += "\n43 42 43 20"
        self.s.tick()

    def finish(self):
        start = self.now + 1
        self.now += 3
        self.s.stop()
        self.s.stop()
        self.probe.close.side_effect = None
        self.probe.process.returncode = 0
        self.probe.poll.side_effect = lambda: "ok"
        self.s.memory("memory_after")
        owner = dict(events=[[0, "acquire", 42], [start, "observe", 0], [start + 1, "release", None]],
                     primary="exit")
        replay = reader.Sampling(owner, 42)
        replay.snapshot(self.s.data, "memory_before")
        receipt = dict(attempts=self.s.attempts, binding={},
                       trace_sha256=hashlib.sha256(self.path.read_bytes()).hexdigest())
        self.assertIs(replay.trace(self.path, receipt), self.s.data["family_clear"])
        replay.snapshot(self.s.data, "memory_after")
        self.assertEqual(replay.errors, self.s.errors)
        self.assertEqual(replay.peak, self.s.data["peak_rss"])
        self.assertEqual(replay.count, self.s.data["process_samples"])
        self.assertIs(replay.closed, self.s.data["observers_closed"])
        with gzip.open(self.path, "rt") as trace:
            return [json.loads(line) for line in trace][1:]

    def test_c09_c10_failed_first_identity(self):
        self.identity.side_effect = [PermissionError("unavailable"), (43, 123, 456)]
        self.discover()
        self.assertIn(43, self.s.outside, "unresolved observation erased")
        attempt, final = self.finish()
        self.assertEqual(attempt["status"], "failed")
        self.assertEqual(final["final"], [[43, [43, 123, 456]]])
        self.assertFalse(self.s.data["family_clear"])

    def test_c11_memory_failure(self):
        self.discover()
        self.probe.poll.side_effect = TimeoutError("memory")
        self.s.tick()
        self.assertIn(43, self.s.outside, "memory failure lost obligation")
        self.identity.return_value = None
        attempt, final = self.finish()
        self.assertEqual(attempt["lookups"], [[43, [43, 123, 456]]], "failed sample lost discovery")
        self.assertEqual(final["final"], [[43, None]])
        self.assertTrue(self.s.data["family_clear"])
        self.assertFalse(self.s.data["resource_measurement_complete"])

    def first_sample(self):
        for _ in range(3):
            self.s.tick()
        self.now += 10_000_000_000
        self.s.tick()

    def test_c12_abandon_during_memory(self):
        self.first_sample()
        self.discover()
        self.s.tick()
        _, attempt, final = self.finish()
        self.assertEqual(attempt["status"], "execution_ended")
        self.assertIn("swap_usage", attempt["probes"])
        self.assertEqual(attempt["lookups"], [[43, [43, 123, 456]]], "abandonment lost discovery")
        self.assertEqual(final["final"], [[43, [43, 123, 456]]])
        self.assertEqual(self.s.data["process_samples"], 1)
        self.assertEqual(self.s.data["peak_rss"], dict(rss_kib=100, attempt=1))
        self.assertTrue(self.s.data["resource_measurement_complete"])
        self.assertFalse(self.s.data["family_clear"])

    def test_abandon_before_table(self):
        self.first_sample()
        _, attempt, final = self.finish()
        self.assertEqual(attempt["status"], "execution_ended")
        self.assertIsNone(attempt["ns"])
        self.assertFalse(attempt["rows"] or attempt["lookups"] or final["final"])
        self.assertTrue(self.s.data["resource_measurement_complete"])

    def test_abandon_without_samples(self):
        self.discover()
        self.identity.side_effect = PermissionError("unavailable")
        attempt, final = self.finish()
        self.assertIn("PermissionError", final["final"][0][1])
        self.assertFalse(self.s.data["family_clear"])
        self.assertFalse(self.s.data["resource_measurement_complete"])

    def test_failed_probe_then_abandon(self):
        self.first_sample()
        self.probe.poll.side_effect = TimeoutError("ps")
        self.s.tick()
        self.now += 250_000_000
        self.s.tick()
        _, failed, abandoned, _ = self.finish()
        self.assertEqual((failed["status"], abandoned["status"]), ("failed", "execution_ended"))
        self.assertFalse(self.s.data["resource_measurement_complete"])

    def test_abandon_shutdown_failure(self):
        self.first_sample()
        self.probe.close.side_effect = TimeoutError("still running")
        self.probe.process.returncode = None
        _, attempt, _ = self.finish()
        self.assertFalse(self.s.data["observers_closed"])
        self.assertEqual(attempt["status"], "failed")

    def test_c06_c07_retained_parent_and_independent_child(self):
        self.discover()
        self.s.tick()
        self.s.tick()
        self.now += 250_000_000
        self.table = self.table.replace("43 42", "43 1") + "\n44 43 44 5"
        self.identity.side_effect = [(43, 123, 456), (44, 123, 789), None, (44, 123, 789), None]
        self.s.tick()
        self.s.tick()
        self.assertIn(44, self.s.outside, "missed child of retained member")
        self.now += 10_000_000_000
        self.table = self.table.splitlines()[0] + "\n44 1 44 5"
        self.s.tick()
        self.s.tick()
        self.assertEqual(self.s.outside, {44: (44, 123, 789)})
        _, second, abandoned, final = self.finish()
        self.assertEqual(second["rss_kib"], 125)
        self.assertEqual(abandoned["lookups"][0], [43, None])
        self.assertEqual(final["final"], [[44, None]])
        self.assertTrue(self.s.data["family_clear"])

    def test_failed_table_with_outstanding_obligation(self):
        self.discover()
        self.s.tick()
        self.s.tick()
        self.now += 250_000_000
        self.s.tick()
        self.table = "invalid"
        self.s.tick()
        self.identity.return_value = None
        _, failed, final = self.finish()
        self.assertEqual(failed["status"], "failed")
        self.assertEqual(final["final"], [[43, None]])
        self.assertTrue(self.s.data["family_clear"])
        self.assertFalse(self.s.data["resource_measurement_complete"])

    def test_missing_table_row_then_ambiguity(self):
        self.discover()
        self.s.tick()
        self.s.tick()
        self.now += 250_000_000
        self.table = self.table.splitlines()[0]
        self.identity.return_value = (43, 123, 457)
        self.s.tick()
        self.s.tick()
        self.assertEqual(self.s.outside, {43: (43, 123, 456)})
        self.finish()
        self.assertFalse(self.s.data["family_clear"])

    def test_multiple_siblings_and_early_absence(self):
        self.table += "\n44 42 44 5"
        self.identity.side_effect = [PermissionError("first"), None, None]
        self.discover()
        self.assertEqual(self.s.outside, {43: None})
        attempt, final = self.finish()
        self.assertEqual(attempt["lookups"][1], [44, None])
        self.assertEqual(final["final"], [[43, None]])
        self.assertTrue(self.s.data["family_clear"])


@unittest.skipUnless(sys.platform == "darwin" and os.uname().machine == "arm64", "native Darwin control")
class Native(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name).resolve()

    def launch(self, program, callback=None, ops=None):
        with live.Stops() as stops, (self.folder / "log").open("wb") as stream:
            owner = live.TrialOwner(stops, ops)
            sampler = sampling.Sampler(self.folder / f"trace-{time.monotonic_ns()}.gz", dict(schema=reader.SCHEMA, binding={}))
            sampler.memory("memory_before")
            tick = sampler.tick
            if callback:
                sampler.tick = lambda: (tick(), callback(owner, self.folder))
            try:
                row = owner.run([sys.executable, "-IB", "-c", program], os.environ, stream, self.folder, sampler)
            finally:
                sampler.stop()
            sampler.memory("memory_after")
            check = reader.replay(row)
            self.assertTrue(check.retired, row)
            self.assertEqual(events(row).count("reap"), 1)
            with self.assertRaises(ChildProcessError):
                os.waitpid(owner.pid, os.WNOHANG)
            self.assertIs(owner.retire(), row)
            return row, sampler

    def test_native_detached_child(self):
        row, sampler = self.launch("""
import os, time
from pathlib import Path
pid = os.fork()
if not pid:
    os.setsid()
    Path("detached").write_text(str(os.getpid()))
    time.sleep(.65)
    os._exit(0)
os.waitpid(pid, 0)
time.sleep(.35)
""")
        pid = int((self.folder / "detached").read_text())
        self.assertEqual(reader.replay(row).code, 0)
        with gzip.open(sampler.path, "rt") as trace:
            records = [json.loads(line) for line in trace]
        observations = [v for item in records for p, v in item.get("lookups", item.get("final", [])) if p == pid]
        self.assertGreaterEqual(len(observations), 2)
        self.assertEqual(observations[0][0], pid)
        self.assertEqual(observations[:-1], [observations[0]] * (len(observations) - 1))
        self.assertIsNone(observations[-1])
        self.assertTrue(sampler.data["family_clear"])

    def test_natural_and_resources(self):
        for code in (0, 7):
            row, sampler = self.launch(f"import time; time.sleep(.35); raise SystemExit({code})")
            self.assertEqual(reader.replay(row).code, code)
            self.assertTrue(sampler.data["trace_closed"])
            self.assertEqual(sampler.errors, [])
            self.assertGreater(sampler.data["process_samples"], 0)
        row, _ = self.launch("import os,signal; os.kill(os.getpid(),signal.SIGTERM)")
        self.assertEqual(reader.replay(row).code, -signal.SIGTERM)

    def test_q03_descriptor_writer(self):
        row, _ = self.launch("""
import os,time
if os.fork():
    os._exit(0)
time.sleep(.25)
print("late output", flush=True)
""")
        self.assertIn("late output", (self.folder / "log").read_text())
        self.assertGreater(events(row).count("drain"), 1)
        self.assertNotIn("term", events(row))

    def test_q04_q05_native_deadline(self):
        for graceful in (True, False):
            ready = self.folder / str(graceful)
            program = f"""
import signal,time
from pathlib import Path
signal.signal(signal.SIGTERM, {'lambda *_: exit(0)' if graceful else 'signal.SIG_IGN'})
Path({str(ready)!r}).touch()
time.sleep(12)
"""
            ops = live.Darwin()
            original = ops.send

            def checked(pid, sig):
                self.assertEqual((os.getsid(pid), os.getpgid(pid)), (pid, pid))
                self.assertIsNone(ops.observe(pid))
                original(pid, sig)

            def advance(owner, folder):
                if ready.exists() and owner.clock is time.monotonic_ns:
                    owner.clock = lambda: time.monotonic_ns() + 1_500_000_000_000

            ops.send = checked
            row, _ = self.launch(program, advance, ops)
            self.assertEqual(row["primary"], "timeout")
            self.assertEqual("kill" in events(row), not graceful)
            self.assertIsNone(reader.replay(row).code)
            self.assertEqual(next(v for _, op, v in row["events"] if op == "reap"), 0 if graceful else -9)

    def test_q06_q07_cooperative_stops(self):
        ops = live.Darwin()
        original = ops.send

        def cancel(owner, folder):
            if (folder / "ready").exists():
                os.kill(os.getpid(), signal.SIGINT)

        def send(pid, sig):
            os.kill(os.getpid(), signal.SIGTERM)
            self.assertIsNone(ops.observe(pid))
            original(pid, sig)

        ops.send = send
        row, _ = self.launch("import time; open('ready','w').close(); time.sleep(8)", cancel, ops)
        self.assertEqual(row["primary"], "cancelled")
        self.assertEqual(events(row).count("term"), 1)
        self.assertNotIn("kill", events(row))
        self.assertIsNone(reader.replay(row).code)

    def test_q08_after_launch(self):
        def interrupt(owner, folder):
            raise RuntimeError("after acquisition")
        row, _ = self.launch("import time; time.sleep(8)", interrupt)
        self.assertEqual(row["primary"], "exception")

    def test_q09_q14_descriptors(self):
        def counts():
            gc.collect()
            return len(os.listdir("/dev/fd")), len(subprocess._active)

        before = counts()
        for _ in range(12):
            self.launch("pass")
        self.assertEqual(before, counts())
        print("12 native repetitions, descriptors / deferred Popen", before, counts())

    def test_q15_failed_shutdown(self):
        sample = sampling.Sampler(self.folder / "unused", {})
        sample.record = {"error": None}
        with patch.object(sample, "probe") as probe:
            probe.close.side_effect = subprocess.TimeoutExpired("ps", 4)
            sample.stop()
            sample.stop()
            probe.close.assert_called_once()
        self.assertFalse(sample.data["observers_closed"], "delayed observer accepted")
        with self.assertRaisesRegex(RuntimeError, "after sampler stop"):
            sample.tick()


if __name__ == "__main__":
    unittest.main()
