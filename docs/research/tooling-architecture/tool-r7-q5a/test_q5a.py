"""Focused offline tests. The full 107-control campaign is separate."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from assessment import Assessment
import lift_checks
import lift_decoder
from limits import LimitExceeded
from mutations import Mutation
from origins import check, encode, imports, sha
from records import positives, write
from pilot_detail import frozen
from strict import Rejected
from synthetic import Submission


class Probe(Submission):
    """Reseal a focused test's producer assertions just like an ordinary submission."""
    def __init__(self, work, folder):
        super().__init__(work, folder)
        self.filter_row = lambda section, document: None
        self.filter_bytes = lambda name, data: data
        self.removed = set()

    def record(self, section, rid):
        value = deepcopy(super().record(section, rid))
        self.filter_row(section, value)
        if section == "manifest":
            value["files"] = [f for f in value["files"] if f["path"] not in self.removed]
        return value

    def serialize(self, name, data):
        return self.filter_bytes(name, data)

    def write(self, path):
        super().write(path)
        for name in self.removed:
            (path/name).unlink()


class Cases(unittest.TestCase):
    def path(self):
        return Path(tempfile.mkdtemp(dir=self.guard.root, prefix="focused-")) / "input"

    def intact(self, mixed=True):
        path = self.path()
        producer = Submission(self.work, self.folder, mixed=mixed)
        producer.write(path)
        result = self.reader.verify(path)
        self.assertTrue(result["accepted"], result["discrepancies"][:1])
        self.assertEqual(result["semantic"], "passed")
        self.assertEqual(result["qualification"], "denied")
        self.assertFalse(result["claim_clearance"])
        self.reader.release()
        return producer, result

    def reject(self, rule, rid, change):
        original, _ = self.intact()
        probe = Probe(self.work, self.folder)
        self.assertEqual(probe.context, original.context)
        change(probe)
        path = self.path()
        probe.write(path)
        result = self.reader.verify(path)
        self.assertFalse(result["accepted"])
        first = result["discrepancies"][0]
        self.assertEqual((first["rule"], first["occurrence"]), (rule, rid))
        self.assertFalse(result["claim_clearance"])
        self.assertEqual(result["capacity"], "unassessed")
        self.reader.release()

    def test_frozen(self):
        summary = self.work.index()
        self.assertEqual(summary["rows"], 729)
        self.assertEqual(summary["lanes"], 16)
        self.assertEqual(summary["files"], 279)
        witness = positives(self.work)
        self.assertEqual(witness["refusal"], "negative/controls#12")
        self.assertEqual(len(witness["shared"]["dev/fixtures#1"]), 3)
        self.assertEqual(len(witness["repeated"]), 2)

    def test_worker_orders(self):
        fifo, a = self.intact()
        serial, b = self.intact(mixed=False)
        self.assertNotEqual(fifo.ids, serial.ids)
        self.assertNotEqual(a["observations"], b["observations"])
        for key in ("expectation", "outcomes", "owners", "file_sizes", "semantic", "completeness"):
            self.assertEqual(a[key], b[key])

    def test_both_lock_orders(self):
        from obligations import Work
        from reader import exclusion, order
        import registration
        from synthetic import interleave

        graph = Work("parent", dict(roles=self.work.sources), self.work.argv_digest)
        for preset in ("dev", "sanitize", "release"):
            selected = registration.start(graph, self.folder, preset)
            registration.close(graph, preset, selected)
        primary = list(interleave(graph.rows))
        first, second = "dev/guest_process", "dev/guest_process_managed"
        swap = {first: second, second: first}
        reverse = [swap.get(lane, lane)+"#"+suffix for lane, suffix in (rid.split("#") for rid in primary)]
        for sequence, suites in ((primary, [first, second]), (reverse, [second, first])):
            order(graph, sequence)
            locks = exclusion(graph, sequence)
            self.assertEqual(locks["dev"]["guest_process"], [name.split("/")[1] for name in suites])
            self.assertEqual(locks["sanitize"]["guest_process"], ["guest_process", "guest_process_managed"])
            self.assertEqual(locks["release"]["guest_process"], ["guest_process"])

    def test_repeat(self):
        a, verdict = self.intact()
        b, repeated = self.intact()
        self.assertEqual(a.journal(), b.journal())
        self.assertEqual(encode(verdict), encode(repeated))

    def test_declared_without_file(self):
        # Q2a.1. Neither the original IR nor the claimed timeout can replace this input.
        rid = "negative/controls#5"
        path = self.work.rows[rid]["artifacts"][0]["path"]
        self.assertTrue(path.endswith("/baseline/closed-loop.ll"))
        self.reject("file.missing", rid, lambda probe: probe.removed.add(path))

    def test_nested_suite(self):
        row = next(r for r in self.work.rows.values() if r["identity"]["kind"] == "nested-suite")
        self.reject("file.missing", row["id"], lambda probe: probe.removed.add(row["artifacts"][0]["path"]))

    def test_physical_stream(self):
        name = "differential/release/arithmetic/add_i64/baseline/stdout.bin"
        self.reject("file.missing", "release/worker-1#6", lambda probe: probe.removed.add(name))

    def test_retained_file_even_without_descriptor(self):
        rid = "dev/native_executable#11"

        def change(probe):
            def update(section, row):
                if section == "manifest" and row["id"] == rid:
                    row["files"].clear()
            probe.filter_row = update

        self.reject("manifest.files", rid, change)

    def test_manifest_must_match_original_plan(self):
        rid = "dev/native_executable#16"

        def change(probe):
            def update(section, row):
                if section == "manifest" and row["id"] == rid:
                    row["plan"] = sha(b"substituted")
            probe.filter_row = update

        self.reject("manifest.plan", rid, change)

    def test_ordered_retirement(self):
        rid = "dev/native_executable#16"

        def change(probe):
            def update(section, row):
                if section == "execution" and row["id"] == rid:
                    events = row["terminals"][0]["retirement"]["events"]
                    events[0], events[1] = events[1], events[0]
            probe.filter_row = update

        self.reject("retirement.sequence", rid, change)

    def test_terminal_digest(self):
        rid = "dev/native_executable#16"

        def change(probe):
            def update(section, row):
                if section == "execution" and row["id"] == rid:
                    row["terminals"][0]["streams"]["stdout"]["sha256"] = "0"*64
            probe.filter_row = update

        self.reject("stream.digest", rid, change)

    def test_number_types(self):
        rid = "dev/native_executable#14"

        def change(probe):
            def update(section, row):
                if section == "execution" and row["id"] == rid:
                    row["terminals"][0]["primary"]["status"] = False
            probe.filter_row = update

        self.reject("terminal.status", rid, change)

    def test_nonfinite_json(self):
        def change(probe):
            probe.filter_bytes = lambda k, b: b.replace(b'"attempt":1', b'"attempt":NaN', 1) if k == "context" else b
        self.reject("json.number", "context", change)

    def test_partial_method_stream(self):
        def change(probe):
            path = "dev/junit.xml"
            probe.files[path] = probe.files[path].replace(b"test_saved_import_dispatch (Native) ... ok\n", b"", 1)
        self.reject("junit.observation", "dev/native_executable#1", change)

    def test_ctest_truncation(self):
        def change(probe):
            path = "dev/junit.xml"
            probe.files[path] = probe.files[path].replace(b"complete dev/fixtures", b"removed since it exceeds")
        self.reject("junit.truncated", "dev/ctest#0", change)

    def test_xml_declarations(self):
        def change(probe):
            path = "dev/junit.xml"
            probe.files[path] = b"<!DOCTYPE testsuite>\n" + probe.files[path]
        self.reject("junit.format", "dev/ctest#0", change)

    def test_watchdog_must_not_leave_green_xml(self):
        intact, _ = self.intact()
        case = dict(id="C08.watchdog-clean", occurrence="dev/native_console#0")
        changed = Mutation(self.work, self.folder, case)
        report = changed.reports[changed.ctest]
        changed.files[report] = intact.files[report]
        path = self.path()
        changed.write(path)
        result = self.reader.verify(path)
        self.assertFalse(result["accepted"])
        self.assertEqual(result["discrepancies"][0]["rule"], "junit.summary")
        self.assertEqual(result["completeness"], "incomplete")
        self.reader.release()

    def test_archive_local_name(self):
        self.intact()
        path = self.path()
        Submission(self.work, self.folder).write(path)
        archive = path / "receipts.zip"
        data = archive.read_bytes()
        self.assertEqual(data[30:42], b"context.json")
        archive.write_bytes(data[:30] + b"Context.json" + data[42:])
        result = self.reader.verify(path)
        self.assertFalse(result["accepted"])
        self.assertEqual(result["discrepancies"][0]["rule"], "archive.name")
        self.reader.release()

    def test_archive_bound_before_inflation(self):
        self.intact()
        path = self.path()
        Submission(self.work, self.folder).write(path)
        archive = path / "receipts.zip"
        data = archive.read_bytes()
        start = int.from_bytes(data[-6:-2], "little") + 24
        archive.write_bytes(data[:start]+(1048577).to_bytes(4, "little")+data[start+4:])
        result = self.reader.verify(path)
        self.assertFalse(result["accepted"])
        self.assertEqual(result["discrepancies"][0]["rule"], "archive.entry")
        self.reader.release()

    def test_conditional_helper(self):
        rid = positives(self.work)["refusal"]

        def change(probe):
            def update(section, row):
                if section == "execution" and row["id"] == rid:
                    row["actual"] = [{"argv": ["substituted"]}]
            probe.filter_row = update

        self.reject("execution.unplanned", rid, change)

    def test_decoder_responses_consumed_once(self):
        root = self.path()
        root.mkdir()
        base = lift_decoder.BASE
        data, listing, _, _ = lift_decoder.window("lea_register_target", 4096, 8192)
        first, last = base+4096, base+4096+len(data)
        launch = dict(id="sample", request=dict(argv=["/build/dev/forge", "lift", "/task/image"]))
        rows = []
        for name, args, out in [
                ("cmake", ["cmake", "--log-level=ERROR", "-P", "/source/cmake/llvm.cmake"], b"/llvm/bin\n"),
                ("listing", ["/llvm/bin/llvm-objdump", "-d", "--disassemble-zeroes", "--x86-asm-syntax=intel",
                             f"--start-address={first}", f"--stop-address={last}", "/task/image"], listing)]:
            (root / name).mkdir()
            (root / name / "stdout").write_bytes(out)
            rows.append(dict(id=name, request=dict(argv=args, deadline_s=30), expect=dict(status=0, stdout=out.hex()),
                             artifacts=[dict(path=name+"/stdout")]))

        folder = self.folder/"parent"
        with imports(folder):
            import caller_tables
            import lift_diagnostics
            previous = caller_tables.subprocess, lift_diagnostics.subprocess

            def consume(entries):
                transcript = lift_checks.Transcript(root, folder, root, launch, entries)
                with lift_checks.commands(transcript):
                    decode = lift_diagnostics.caller_decoder(root/"input", first, last)
                    self.assertEqual(decode(first+7), ("call rax", first+9))

            for changed, rule in ((rows[:-1], "lift.unplanned"), (rows+rows[-1:], "lift.unconsumed")):
                consume(rows)
                with self.assertRaises(Rejected) as caught:
                    consume(changed)
                self.assertEqual(caught.exception.record["rule"], rule)
                self.assertEqual(previous, (caller_tables.subprocess, lift_diagnostics.subprocess))

    def test_retirement_inputs(self):
        import retirement_samples
        self.assertEqual((Path(__file__).parent/"retirement-inputs.json").read_bytes(),
                         retirement_samples.generate(self.folder))

    def test_distinct_invocations(self):
        import process_checks
        import retirement_cases
        from origins import DIFF
        with imports(self.folder/"parent", DIFF+"reference"):
            _, modules = retirement_cases.module_cases(self.folder/"parent")
            _, _, bodies, contract = modules["direct", "baseline"]
            case = dict(result=[1, 0, 42, 0, 0, 0, 0], last_error=0, effects=[0]*8, window=None, pending=None)
            first, second = [retirement_cases.events_for(case, i, True, bodies, contract) for i in (1, 2)]
            sample = dict(inputs=[case, case], events=first+second, traced=True, contract=contract, bodies=bodies)
            self.assertEqual(process_checks.traces(sample, "direct"), 2)
            for event in second:
                event["invocation"] = first[0]["invocation"]
            with self.assertRaises(Rejected) as caught:
                process_checks.traces(sample, "direct")
            self.assertEqual(caught.exception.record["rule"], "retirement.invocation")

    def test_fixture_completion(self):
        def early(probe):
            ids = probe.ids.copy()
            target = "dev/native_console#0"
            ids.remove(target)
            ids.insert(ids.index("dev/fixtures#2"), target)
            self.assertLess(ids.index("dev/fixtures#1"), ids.index(target))
            probe.orders["execution"] = ids

        self.reject("order.dependency", "dev/native_console#0", early)

    def test_pilot_inputs(self):
        import json
        from origins import HERE, PILOT
        with imports(self.folder/"parent", PILOT):
            from test_independent_reference import specimen
            views = {kind: bytes(specimen(kind)).hex() for kind in ("exe", "dll")}
        self.assertEqual(views, json.loads((HERE/"pilot-inputs.json").read_bytes()))

    def test_pilot_owner_rechecks_windows_stream(self):
        from contextlib import chdir
        import json
        import sys

        from obligations import Work, fixture_bytes
        from origins import PILOT, PINS
        import pilot_cases
        import pilot_checks
        import pilot_targets

        graph = Work("parent", dict(roles=self.work.sources), self.work.argv_digest)
        binary = graph.file("dev/products/forge", fixture_bytes("forge", "parent", "dev"))
        graph.add(graph.lane("dev", "ctest"), "ctest", "dev", pilot_cases.OWNER, files=[binary])
        graph.add(graph.lane("workflow", "windows-integer-reference"), "job", "reference", pilot_cases.OWNER)
        with imports(self.folder/"parent", PILOT):
            import applicability
            import pilot
            prepared = pilot_cases.prepare(graph, self.folder, pilot, applicability)
            pilot_targets.target(graph, pilot, prepared, applicability, "ordinary")
            pilot_cases.windows(graph, pilot, prepared)
        snapshot = self.path()
        for name, data in graph.artifacts.items():
            path = snapshot/name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)

        # Exercise the original owner separately from the outer reader's exact byte check.
        prior = sys.argv, sys.stdout, Path.cwd()
        with pilot_checks.owners(self.folder, "parent") as (q, owner), chdir(snapshot):
            static_history = owner.History
            status, intact = pilot_checks.invoke(q, PINS["parent"], "ordinary")
            self.assertEqual((status, intact["evidence"]["incomplete"]), (0, False))
            receipt = Path("pilot/windows/receipt.json")
            document = json.loads(receipt.read_bytes())
            row = document["runs"][pilot_cases.WINDOWS]["cpuq_alias8"]
            command, = [r for r in document["commands"] if r["label"].endswith("/cpuq_alias8/execute")]
            self.assertEqual(command["stdout"], row["stdout"])
            self.assertTrue(row["stdout"].endswith("\n"))
            command["stdout"] = row["stdout"] = row["stdout"][:-1]
            receipt.write_bytes(encode(document)+b"\n")
            status, invalid = pilot_checks.invoke(q, PINS["parent"], "ordinary")
            self.assertEqual(status, 1)
            failure, = invalid["validation_failures"]
            self.assertTrue(failure.startswith("semantic/stream mismatch:"), failure)
        self.assertEqual(prior, (sys.argv, sys.stdout, Path.cwd()))
        self.assertIsNot(owner.History, static_history)

    def test_offline_policy(self):
        # Test the guard as a pure decision. No socket or subprocess is attempted.
        self.assertFalse(self.guard.allow_git)
        for event in ("socket.__new__", "os.system", "os.fork", "os.exec"):
            with self.assertRaises(LimitExceeded):
                self.guard.audit(event, ())
        with self.assertRaises(LimitExceeded):
            self.guard.audit("subprocess.Popen", ("git", [], None, {}))


def run(guard, binding, folder, catalogue):
    Cases.guard, Cases.folder = guard, folder
    Cases.work = frozen(folder, catalogue, "witness")
    Cases.reader = Assessment(Cases.work, folder, guard)
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(Cases)
    tests = [case._testMethodName for case in suite]
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    check(result.testsRun == len(tests) and not result.skipped, "focused coverage")
    write(guard.root / "focused.json", dict(binding, tests=tests, passed=result.wasSuccessful()))
    return 0 if result.wasSuccessful() else 1
