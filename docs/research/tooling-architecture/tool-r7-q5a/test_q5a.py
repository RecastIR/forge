"""Focused offline tests. The full control campaign is separate."""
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
from corrections import frozen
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
        self.assertEqual(summary["rows"], 730)
        self.assertEqual(summary["lanes"], 16)
        self.assertEqual(summary["files"], 279)
        witness = positives(self.work)
        self.assertEqual(witness["refusal"], "negative/controls#12")
        self.assertEqual(len(witness["shared"]["dev/fixtures#1"]), 3)
        self.assertEqual(len(witness["repeated"]), 2)

    def test_saved_working_directories(self):
        lane = "dev/native_executable"
        driver, *calls = self.work.commands[lane]
        directory = self.work.rows[driver]["request"]["inputs"]["properties"]["WORKING_DIRECTORY"]
        self.assertEqual(directory, "/build/dev/tests")
        workspace = "/job/dev/native_executable/work"
        assembly = 0
        for rid in calls:
            request = self.work.rows[rid]["request"]
            helper = Path(request["argv"][0]).name in {"llvm-mc", "llvm-dlltool", "lld-link"}
            assembly += helper
            self.assertEqual(request["cwd"], workspace if helper else directory, rid)
        self.assertEqual((len(calls)-assembly, assembly), (284, 32))

        for rid, wrong in ((lane+"#16", workspace), (lane+"#6", directory)):
            for section in ("plan", "execution"):
                def change(probe):
                    def update(name, row):
                        if name == section and row["id"] == rid:
                            request = row["request"] if name == "plan" else row["actual"][0]
                            request["cwd"] = wrong
                    probe.filter_row = update
                with self.subTest(section=section, rid=rid):
                    self.reject("request.cwd", rid, change)

    def test_override_scope(self):
        from corrections import driver_directory
        driver = dict(cwd="/registered", inputs=dict(properties={"WORKING_DIRECTORY": "/registered"}))
        for kind, args, line, expected in (
                ("process-call", ["git", "-C", "/source", "rev-parse", "HEAD"], None, "/registered"),
                ("process-call", ["git", "rev-parse", "HEAD"], None, "/source"),
                ("program", ["/work/deployed/binary"], 5004, "/work/deployed"),
                ("program", ["/work/deployed/binary"], 5005, "/registered"),
                ("assemble", ["/bin/llvm-mc"], None, "/registered")):
            row = dict(identity=dict(lane="dev/example", kind=kind), owner="other",
                       request=dict(argv=args, inputs=dict(line=line)))
            self.assertEqual(driver_directory(row, driver)[1], expected)

    def test_command_boundaries(self):
        import corrections
        from obligations import Work
        from reader import terminal
        import registration
        import synthetic

        graph = Work("parent", dict(roles=self.work.sources), self.work.argv_digest)
        for preset in registration.PRESETS:
            selected = registration.start(graph, self.folder, preset)
            registration.close(graph, preset, selected)
        closes = corrections.close_commands(graph)
        graph.finish()
        self.assertEqual(len(closes), 5)
        for ctest, rid in closes.items():
            command = graph.rows[rid]
            preset = command["identity"]["label"]
            direct = preset == "xcode-release"
            start = graph.rows[command["identity"]["parent"]]
            build = graph.rows[preset+"/registration#0"]
            self.assertEqual(build["artifacts"][0]["path"], preset+"/products/forge")
            self.assertEqual("argv" in build["request"], direct)
            self.assertNotIn("argv", start["request"])
            self.assertEqual(command["request"]["after"], [ctest])
            self.assertEqual(command["request"]["argv"][0], "ctest" if direct else "make")
            self.assertEqual(command["request"]["argv_sha256"], start["request"]["inputs"]["enclosing_argv_sha256"])
            for row in graph.rows.values():
                if row["id"] != rid and ctest in row["request"]["after"]:
                    self.assertIn(rid, row["request"]["after"])

            record = synthetic.result(command, "producer", {})["terminals"]
            terminal(command, record, {}, [], {"different/cli": 90})
            failed = {preset+"/cli": 90}
            with self.assertRaises(Rejected) as error:
                terminal(command, record, {}, [], failed)
            self.assertEqual(error.exception.record["rule"], "terminal.status")
            record[0]["primary"]["status"] = 8 if direct else 2
            with self.assertRaises(Rejected) as error:
                terminal(command, record, {}, [], failed)
            self.assertEqual(error.exception.record["rule"], "retirement.exit")
            record[0]["retirement"]["exit"] = 8 if direct else 2
            terminal(command, record, {}, [], failed)

    def test_watchdog_outer_receipts(self):
        driver = "dev/native_console#0"
        for key, rule in (("watchdog-clean", "terminal.watchdog"), ("green-make", "terminal.status"),
                          ("stale-make-retirement", "retirement.exit"), ("false-make-failure", "terminal.status")):
            with self.subTest(key=key):
                self.intact()
                coherent = key == "watchdog-clean"
                rid = driver if coherent else "dev/ctest#1"
                case = dict(id="C08."+key, occurrence=rid, other=driver)
                changed = Mutation(self.work, self.folder, case)
                path = self.path()
                changed.write(path)
                result = self.reader.verify(path)
                self.reader.release()
                self.assertFalse(result["accepted"] or result["claim_clearance"])
                self.assertEqual(result["qualification"], "denied")
                first = result["discrepancies"][0]
                self.assertEqual((first["rule"], first["occurrence"]), (rule, rid))
                self.assertEqual(result["completeness"], "complete" if coherent else "incomplete")
                self.assertEqual(result["semantic"], "failed" if coherent else "unassessed")
                self.assertEqual(result["settlement"], "simulated-confirmed" if coherent else "unknown")

    def test_watchdog_handoff(self):
        import records

        _, good = self.intact()
        case = dict(id="C08.watchdog-clean", occurrence="dev/native_console#0")
        changed = Mutation(self.work, self.folder, case)
        path = self.path()
        changed.write(path)
        output = path.parent/"export"
        output.mkdir()
        result = self.reader.verify(path, export=records.export(self.work, output))
        self.reader.release()
        self.assertEqual(result["observations"]["plan.jsonl"], good["observations"]["plan.jsonl"])
        self.assertEqual(result["owners"]["differential"], {})
        self.assertEqual(result["outcomes"]["not-started"], 72)
        self.assertEqual(result["outcomes"]["watchdog"], 1)
        self.assertEqual(sum(result["outcomes"].values()), 730)
        self.assertEqual(result["distinct_files"], 231)
        records.check_watchdog(self.work, output)

    def test_watchdog_keeps_windows_reference(self):
        self.intact()
        case = dict(id="C08.watchdog-clean", occurrence="dev/native_console#0")
        changed = Mutation(self.work, self.folder, case)
        rid = "release/windows#0"
        product = self.work.rows[rid]["artifacts"][0]["path"]
        changed.files[product] += b" "
        path = self.path()
        changed.write(path)
        value = self.reader.verify(path)
        self.reader.release()
        first = value["discrepancies"][0]
        self.assertEqual((first["rule"], first["occurrence"]), ("file.content", rid))

    def test_failure_requires_verified_inputs(self):
        for key, rid, rule in (("summary", "archive", "summary.counts"),
                               ("ctest", "dev/ctest#0", "effect.bytes"),
                               ("reason", "negative/controls#1", "effect.bytes"),
                               ("status", "release/worker-1#1", "terminal.status")):
            with self.subTest(key=key):
                self.intact()
                changed = Mutation(self.work, self.folder, dict(id="C08.watchdog-clean",
                                                               occurrence="dev/native_console#0"))
                if key == "summary":
                    changed.outcome = "passed"
                original = changed.record

                def edit(section, occurrence):
                    row = original(section, occurrence)
                    if section == "execution" and occurrence == rid:
                        terminal, = row["terminals"]
                        if key == "ctest":
                            terminal["effects"]["exit"] = 0
                        elif key == "reason":
                            terminal["effects"]["blocked_by"] = "release/differential-suite#0"
                        else:
                            terminal["primary"]["status"] = 0
                    return row

                changed.record = edit
                path = self.path()
                changed.write(path)
                result = self.reader.verify(path)
                self.reader.release()
                self.assertEqual(result["completeness"], "incomplete")
                first = result["discrepancies"][0]
                self.assertEqual((first["rule"], first["occurrence"]), (rule, rid))

    def test_release_failure_cannot_excuse_negatives(self):
        from stage_conditions import blocked_by

        comparison = "release/differential-suite#0"
        negative = "negative/inputs#0"
        self.assertIn(comparison, self.work.rows[negative]["request"]["after"])
        self.assertFalse(blocked_by(self.work, comparison))
        self.intact()
        probe = Probe(self.work, self.folder)

        def claim(section, row):
            if section != "execution":
                return
            term, = row["terminals"]
            if row["id"] == comparison:
                term["effects"] = dict(status="failed")
            if row["id"] == negative:
                term.update(acquisition=["planned", "not-started"], primary=dict(outcome="not-started", status=None),
                            effects=dict(blocked_by=comparison))

        probe.filter_row = claim
        path = self.path()
        probe.write(path)
        result = self.reader.verify(path)
        self.reader.release()
        self.assertEqual(result["completeness"], "incomplete")
        self.assertEqual([(d["occurrence"], d["rule"]) for d in result["discrepancies"]],
                         [(comparison, "effect.bytes"), (negative, "acquisition.state")])

    def test_full_native_boundaries(self):
        import stage_conditions

        for profile in ("parent", "jump"):
            graph = frozen(self.folder, self.catalogue, profile)
            dev = stage_conditions.blocked_by(graph, "dev/ctest#1")
            sanitize = stage_conditions.blocked_by(graph, "sanitize/ctest#1")
            self.assertEqual((len(dev), len(sanitize)), (1338, 788))
            self.assertTrue(dev.keys().isdisjoint(sanitize))
            self.assertEqual({rid for rid in dev if "/inputs#" in rid}, {"release/inputs#0", "negative/inputs#0"})
            self.assertEqual({rid for rid in sanitize if "/inputs#" in rid}, {"debug/inputs#0"})
            for group, count in ((dev, 1035), (sanitize, 586)):
                self.assertEqual(sum("argv" in graph.rows[rid]["request"] for rid in group), count)
                self.assertFalse(any("/windows#" in rid or rid.startswith(("workflow/", "pilot/", "release/ctest"))
                                     for rid in group))
            self.assertFalse(stage_conditions.blocked_by(graph, "release/ctest#1"))
            del graph

    def test_successor_table(self):
        import re
        import struct
        import successor

        def decode(raw):
            text = raw.split(b'c"')[1].removesuffix(b'"\n')
            data = re.sub(rb"\\([0-9A-F]{2})", lambda match: bytes([int(match[1], 16)]), text)
            return struct.unpack("<256i", data)

        graph = frozen(self.folder, self.catalogue, "jump")
        for preset in ("dev", "sanitize"):
            delta = graph.tallies[preset + "/guest_jump/delta"]
            self.assertEqual((delta["calls"], delta["returns"]), (87, 424))

        # Independent slot-by-slot oracle for the pinned .jtbyte fixture.
        offsets = {0: 96, 1: 106, 2: 107, 41: 96, 128: 96, 255: 96}
        for row in graph.rows.values():
            kind = row["identity"]["kind"]
            if not kind.startswith("byte-") or "argv" not in row["request"]:
                continue
            lane = row["identity"]["lane"]
            request = row["request"]
            self.assertEqual(request["cwd"], graph.rows[lane+"#0"]["request"]["cwd"])
            for arg in request["argv"]:
                if arg.endswith((".ll", ".exe", ".o")):
                    self.assertTrue(arg.startswith("/"), arg)
            if kind == "byte-opt":
                source, optimized = [graph.artifacts[a["path"]] for a in row["artifacts"]]
                self.assertEqual(optimized, b"O2 " + source)
                clean = decode(bytes.fromhex(graph.rows[request["inputs"]["lift"]]["expect"]["stdout"]))
                self.assertTrue(all(word < 0 for word in clean))
                self.assertEqual([successor.TABLE + word - successor.ROOT for word in clean],
                                 [offsets.get(i, 114) for i in range(256)])
                expected = (0, *clean[1:]) if request["inputs"]["slot_zero_overwritten"] else clean
                self.assertEqual(decode(source), expected)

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
    Cases.guard, Cases.folder, Cases.catalogue = guard, folder, catalogue
    Cases.work = frozen(folder, catalogue, "witness")
    Cases.reader = Assessment(Cases.work, folder, guard)
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(Cases)
    tests = [case._testMethodName for case in suite]
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    check(result.testsRun == len(tests) and not result.skipped, "focused coverage")
    write(guard.root / "focused.json", dict(binding, tests=tests, passed=result.wasSuccessful()))
    return 0 if result.wasSuccessful() else 1
