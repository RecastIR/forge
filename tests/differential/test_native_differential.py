"""Native regression runs using the genuine PE, Wine publication, Forge and native build."""
import argparse
from collections import Counter
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import signal
import struct
import sys
import time
import unittest
from unittest.mock import patch

import differential as diff
from invocation import content, context, producer, scope
from retirement import command_digest
from negative_plan import validate_negative
import startup
from caller_tables import recovery_contract
from calculate_driver_cases import CASES as CALCULATE_INPUTS
from evidence import lift_contract, stage_inputs
from build_guard import reject_unowned

CASE = "arithmetic/add_i64"
WEIGHTED = "arithmetic/weighted_pair_i64"
OUTPUT = diff.OUTPUT.parent / "negative-tests"


class NativeDifferentialTests(unittest.TestCase):
    forge = diff.DEFAULT_FORGE
    configuration_logs = None

    @classmethod
    def setUpClass(cls):
        cls.enterClassContext(diff.native.invocation(OUTPUT.parent, borrow=True))
        cls.scratch_root = Path(cls.enterClassContext(diff.native.scratch(OUTPUT.parent)))
        projects = diff.native.HarnessProjects(cls.scratch_root / "projects", cls.configuration_logs)
        token = diff.native.negative_projects.set(projects)
        cls.addClassCleanup(diff.native.negative_projects.reset, token)

    def setUp(self):
        self.slow_subtests = []
        self.tmp = self.scratch_root
        plan = context.get().get("producer") or producer("negative", OUTPUT, self.forge)
        self.enterContext(scope(test=self._testMethodName, producer=plan, config="debug"))

    @contextmanager
    def subTest(self, *args, **params):
        if diff.native.unsettled():
            raise ValueError("unsettled negative test prevents continuation")
        started = time.monotonic()
        try:
            with super().subTest(*args, **params), scope(**{
                    k: params[k] for k in ("config", "fixture", "variant") if k in params}):
                yield
        finally:
            elapsed = time.monotonic() - started
            if elapsed >= 1:
                self.slow_subtests.append((params, elapsed))

    def check_startup_blocker(self, manifest, config, work, slot):
        report = startup.run_case(self.forge, manifest, config, work)
        evidence = None
        if os.getenv("GITHUB_ACTIONS") == "true":
            evidence = OUTPUT / "startup" / config / manifest.case["id"] / "result.json"
            with diff.native.admission(evidence):
                evidence.parent.mkdir(parents=True, exist_ok=True)
                evidence.write_bytes((work / "result.json").read_bytes())
        self.assertEqual(report.get("failure_stage"), "translation", report.get("diagnostic"))
        self.assertEqual(report["stages"], dict(reference="passed", recovery="failed", translation="failed",
                                                native_build="not_run", publication="not_run", artifact="not_run",
                                                execution="not_run", comparison="not_run"))
        self.assertFalse(os.path.lexists(work / "translated"))
        record = report["compiler_diagnostic"]
        vector_prefix = config == "release" and manifest.case["id"] == "startup/argv_edges"
        expected = "LIFT_UNSUPPORTED_PREFIX" if vector_prefix else "LIFT_UNSUPPORTED_CONTROL_FLOW"
        self.assertEqual((record["stage"], record["category"], record["code"]), ("lifting", "unsupported", expected))
        ctx = record["context"]
        self.assertIs(ctx["entry_recovered"], True)
        self.assertIs(ctx["recovery_complete"], False)
        self.assertEqual(ctx["entry_rva"], "0x14d0")
        self.assertIn({"dll": "msvcrt.dll", "name": "__set_app_type"}, ctx["imports"])
        crt = next(d for d in ctx["load_imports"] if d["dll"].lower() == "msvcrt.dll")
        setter = next(s for s in crt["symbols"] if s["name"] == "__set_app_type")
        self.assertEqual((setter["iat_slot_rva"], setter["catalogued_service"]), (slot, True))

        # Check the original setter thunk against its IAT slot independently of the
        # later blocker. All eight PEs place .text at RVA 0x1000, file offset 0x600.
        data = (diff.BINARIES / config / manifest.case["binary"]).read_bytes()
        self.assertEqual(data[0x644:0x649], bytes.fromhex("66 81 38 4d 5a"))
        self.assertEqual(data[0x672], 0xe8)
        thunk = 0x1077 + struct.unpack_from("<i", data, 0x673)[0]
        offset = thunk - 0x1000 + 0x600
        self.assertEqual(data[offset:offset + 2], b"\xff\x25")
        self.assertEqual(thunk + 6 + struct.unpack_from("<i", data, offset + 2)[0], int(slot, 16))
        self.assertNotIn({"caller_rva": "0x1010", "instruction_rva": "0x1072", "target_rva": hex(thunk)},
                         ctx["unresolved_calls"])

        name = manifest.case["id"].split("/")[1]
        if name == "puts" and config == "debug":
            self.assertIn({"dll": "msvcrt.dll", "name": "puts"}, ctx["imports"])
            puts = next(symbol for symbol in crt["symbols"] if symbol["name"] == "puts")
            self.assertEqual((puts["catalogued_service"], puts["iat_slot_rva"]), (True, "0x8280"))
            self.assertEqual(data[0xb47:0xb4c], bytes.fromhex("e8c4110000"))
            self.assertEqual(0x154c + struct.unpack_from("<i", data, 0xb48)[0], 0x2710)
            self.assertEqual(data[0x1d10:0x1d12], bytes.fromhex("ff25"))
            self.assertEqual(0x2716 + struct.unpack_from("<i", data, 0x1d12)[0], 0x8280)

        debug = {"argc": 0x1630, "argc_none": 0x1630, "argv": 0x16a0, "argv_edges": 0x1750,
                 "cleanup": 0x1720, "globals": 0x1650, "puts": 0x1630, "return": 0x1620}
        root = debug[name] if config == "debug" else (0x16a0 if name == "cleanup" else 0x1600)
        target = root - 0x70
        self.assertIn({"caller_rva": hex(root), "instruction_rva": hex(root + 0x1a),
                       "target_rva": hex(target)}, ctx["tail_transfers"])
        # Independently read .text's sentinel, relocated targets and terminator.
        headers = {"argc": (0x2780, 0x2780), "argc_none": (0x2780, 0x2780),
                   "argv": (0x2800, 0x27e0), "argv_edges": (0x28b0, 0x2870),
                   "cleanup": (0x2870, 0x2850), "globals": (0x27a0, 0x27a0),
                   "puts": (0x2790, 0x2780), "return": (0x2770, 0x2770)}
        header = headers[name][config == "release"]
        count = 2 if name == "cleanup" else 1
        words = struct.unpack_from(f"<{count + 2}Q", data, 0x600 + header - 0x1000)
        self.assertEqual((words[0], words[-1]), (2**64 - 1, 0))
        targets = sorted(w - 0x140000000 for w in words[1:-1])
        # Independently read the destructor helper's cursor cell, its DIR64 fixup and the
        # empty list it initially selects: a -1 header, then the NULL terminator.
        from lift_diagnostics import Layout
        layout = Layout(data)
        dtors = target - 0x40
        source = layout.file_offset(dtors + 4)
        self.assertEqual(data[source:source + 3], bytes.fromhex("488b05"))
        cell = dtors + 11 + struct.unpack_from("<i", data, source + 3)[0]
        self.assertIn(cell, layout.dir64_fields())
        first = struct.unpack_from("<Q", data, layout.file_offset(cell))[0] - 0x140000000
        self.assertEqual(struct.unpack_from("<2Q", data, layout.file_offset(first - 8)), (2**64 - 1, 0))
        site = layout.file_offset(dtors + 0x18)
        self.assertEqual(data[site - 13:site + 2], bytes.fromhex("488b00 4885c0 7422 0f1f440000 ffd0"))
        cursor = dict(caller_rva=hex(dtors), instruction_rva=hex(dtors + 0x18), cursor_cell_rva=hex(cell),
                      first_rva=hex(first), terminator_rva=hex(first), last_rva=hex(first + 8),
                      pointer_load_rva=hex(dtors + 0xb), initial_target_rvas=[])
        # Release argv_edges stops in main before recovery reaches the registered helper.
        self.assertEqual(ctx["bounded_calls"], ([] if vector_prefix else [cursor]) + [
            dict(caller_rva=hex(target), instruction_rva=hex(target + 0x30),
                 first_rva=hex(header + 8), last_rva=hex(header + 8 * (count + 1)),
                 initial_target_rvas=list(map(hex, targets))),
            dict(caller_rva=hex(target + 0xd0), instruction_rva=hex(target + 0x120),
                 pointer_load_rva=hex(target + 0x118), first_rva="0x9058", last_rva="0x9058",
                 initial_target_rvas=[])])
        self.check_relocator_guard(ctx, data, target + 0x460, name)
        self.assertEqual(ctx["execution_imports"], ctx["imports"])
        protect_slot = {"argc": "0x81b8", "argc_none": "0x81b8", "argv": "0x81c0",
                        "argv_edges": "0x81c0", "cleanup": "0x81e0", "globals": "0x81b8",
                        "puts": "0x81c0", "return": "0x81b8"}[name]
        self.assertNotIn({"dll": "kernel32.dll", "name": "VirtualProtect"}, ctx["imports"])
        kernel = next(d for d in ctx["load_imports"] if d["dll"].lower() == "kernel32.dll")
        protect = next(s for s in kernel["symbols"] if s["name"] == "VirtualProtect")
        self.assertEqual((protect["iat_slot_rva"], protect["catalogued_service"]), (protect_slot, True))
        # The omitted restoration call still has an ordinary load-time IAT binding.
        call = target + 0x65d
        self.assertEqual(data[call - 0xa00:call - 0xa00 + 2], bytes.fromhex("ff d6"))
        load = call - 0x2f
        self.assertEqual(data[load - 0xa00:load - 0xa00 + 3], bytes.fromhex("48 8b 35"))
        self.assertEqual(load + 7 + struct.unpack_from("<i", data, load - 0xa00 + 3)[0], int(protect_slot, 16))
        self.assertNotIn({"caller_rva": hex(target + 0x460), "instruction_rva": hex(call)}, ctx["unresolved_calls"])
        fwrite_slot = int(protect_slot, 16) + (0xb0 if name == "cleanup" else 0xa8)
        fwrite = next(s for s in crt["symbols"] if s["name"] == "fwrite")
        self.assertEqual((fwrite["catalogued_service"], fwrite["iat_slot_rva"]), (True, hex(fwrite_slot)))
        self.assertNotIn({"dll": "msvcrt.dll", "name": "fwrite"}, ctx["imports"])
        failure = target + 0x280
        extra_import = name in ("argv", "argv_edges", "puts")
        delta = 0xe8d if extra_import else 0xe85
        site = failure + 0x5e
        thunk = site + 5 + delta
        slot = fwrite_slot + (0x38 if extra_import else 0x30)
        self.assertNotIn({"dll": "msvcrt.dll", "name": "vfprintf"}, ctx["imports"])
        formatted = next(s for s in crt["symbols"] if s["name"] == "vfprintf")
        self.assertEqual((formatted["catalogued_service"], formatted["iat_slot_rva"]), (True, hex(slot)))
        self.assertEqual(data[site - 0xa00:site - 0xa00 + 5], b"\xe8" + struct.pack("<i", delta))
        self.assertEqual(data[thunk - 0xa00:thunk - 0xa00 + 6], b"\xff\x25" + struct.pack("<i", slot - thunk - 6))
        self.assertNotIn({"caller_rva": hex(failure), "instruction_rva": hex(site),
                          "target_rva": hex(thunk)}, ctx["unresolved_calls"])
        abort_site, abort_thunk, abort_slot = site + 5, site + 10 + 0xe28, fwrite_slot - 0x28
        self.assertNotIn({"dll": "msvcrt.dll", "name": "abort"}, ctx["imports"])
        abort = next(s for s in crt["symbols"] if s["name"] == "abort")
        self.assertEqual((abort["catalogued_service"], abort["iat_slot_rva"]), (True, hex(abort_slot)))
        self.assertEqual(data[abort_site - 0xa00:abort_site - 0xa00 + 5], bytes.fromhex("e8280e0000"))
        self.assertEqual(data[abort_thunk - 0xa00:abort_thunk - 0xa00 + 6],
                         b"\xff\x25" + struct.pack("<i", abort_slot - abort_thunk - 6))
        self.assertNotIn(hex(abort_site), [c["instruction_rva"] for c in ctx["unresolved_calls"]])

        query_site, query_slot = failure + 0x11b, int(protect_slot, 16) + 8
        query = next(s for s in kernel["symbols"] if s["name"] == "VirtualQuery")
        self.assertEqual((query["catalogued_service"], query["iat_slot_rva"]), (True, hex(query_slot)))
        self.assertNotIn({"dll": "kernel32.dll", "name": "VirtualQuery"}, ctx["imports"])
        self.assertEqual(data[query_site - 0xa00:query_site - 0xa00 + 6],
                         b"\xff\x15" + struct.pack("<i", query_slot - query_site - 6))
        self.assertNotIn(hex(query_site), [c["instruction_rva"] for c in ctx["unresolved_calls"]])

        # __mingw_setusermatherr saves its argument then jumps to a linker thunk. The
        # catalogued registration binds the tail and recovery continues past it.
        tail = query_site + 0x46c
        self.assertEqual(data[tail - 0xa00:tail - 0xa00 + 5], bytes.fromhex("e9dc080000"))
        thunk = tail + 5 + 0x8dc
        symbol = next(s for s in crt["symbols"] if s["name"] == "__setusermatherr")
        slot = int(symbol["iat_slot_rva"], 16)
        self.assertTrue(symbol["catalogued_service"])
        self.assertEqual(data[thunk - 0xa00:thunk - 0xa00 + 6], b"\xff\x25" + struct.pack("<i", slot - thunk - 6))
        self.assertIn({"caller_rva": hex(tail - 7), "iat_slot_rva": hex(slot), "import_dll": crt["dll"],
                       "import_symbol": symbol["name"], "instruction_rva": hex(tail), "target_rva": hex(thunk)},
                      ctx["tail_transfers"])
        self.assertIn({"dll": "msvcrt.dll", "name": "__setusermatherr"}, ctx["imports"])

        # The CRT call enters the initializer with EDX=2. The PE TLS directory
        # independently names this address, but loader dispatch is still gated.
        tls_init = tail + 0x319 - 0xa50
        self.assertEqual(data[0x840:0x84c], bytes.fromhex("4531c0 ba02000000 31c9 ffd0"))
        self.assertEqual([c for c in ctx["calls"] if c["target_rva"] == hex(tls_init)],
                         [dict(caller_rva="0x1180", instruction_rva="0x124a", target_rva=hex(tls_init))])
        self.assertIn(hex(0x140000000 + tls_init), ctx["tls"]["callback_vas"])
        self.assertEqual(data[tls_init - 0xa00 + 0x18:tls_init - 0xa00 + 0x22],
                         bytes.fromhex("83fa02 7413 83fa01 744e"))
        proof, = [p for p in ctx["branch_proofs"] if "incoming" in p]
        self.assertEqual((proof["compare_rva"], proof["instruction_rva"], proof["predicate"],
                          proof["selected_rva"], proof["omitted_rva"]),
                         tuple(map(hex, (tls_init + 0x18, tls_init + 0x1b))) +
                         ("equal", hex(tls_init + 0x30), hex(tls_init + 0x1d)))
        self.assertEqual(proof["incoming"], dict(register="RDX", width=32, value="0x2", guest_calls=[
            dict(caller_rva="0x1180", instruction_rva="0x124a", definitions=["0x1243"])]))
        self.assertFalse(any(c["caller_rva"] == hex(tls_init + 0xa50) for c in ctx["calls"]))
        self.assertNotIn(hex(tls_init + 0x70), [c["instruction_rva"] for c in ctx["calls"]])
        if vector_prefix:
            self.assertEqual((ctx["function_rva"], ctx["instruction_rva"], ctx["bytes"], ctx["opcode"]),
                             ("0x2750", "0x27cb", "66480f6ec7", "MOV64toPQIrr"))
        else:
            # The pseudo-relocator calls its stack probe, a leaf without an unwind record
            # whose first instruction pushes RCX.
            relocator = target + 0x460
            call = relocator + 0x59
            offset = layout.file_offset(call)
            self.assertEqual(data[offset], 0xe8)
            probe = call + 5 + struct.unpack_from("<i", data, offset + 1)[0]
            self.assertEqual(data[layout.file_offset(probe)], 0x51)
            self.assertEqual((ctx["function_rva"], ctx["instruction_rva"], ctx["opcode"], ctx["branch_target"]),
                             (hex(relocator), hex(call), "CALL64pcrel32", probe))
            self.assertIn(f"cannot recover leaf at {probe:#x}", record["message"])
            self.assertIn("inferred leaf modifies RSP", record["message"])
            self.assertIn(dict(caller_rva=hex(relocator), instruction_rva=hex(call), target_rva=hex(probe)),
                          ctx["unresolved_calls"])

        # Select the initializer independently in a copy. This retains coverage of the
        # original TLS key-destructor path and its binding order under unknown inputs.
        selected = bytearray(data)
        struct.pack_into("<I", selected, Layout(data).opt + 16, tls_init)
        pe = work / "selected-tls-init.exe"
        pe.write_bytes(selected)
        result = diff.native.capture([self.forge, "lift", pe, "--executable", "--output", work / "independent",
                                 "--diagnostics-format", "json"], role="startup-probe", inputs=dict(pe=content(pe)))
        self.assertEqual(result.returncode, 1)
        independent = json.loads(result.stderr)
        ctx = independent["context"]
        self.assertFalse(ctx.get("branch_proofs"))
        callback = tail + 0x319
        self.assertIn({"caller_rva": hex(tls_init), "instruction_rva": hex(tls_init + 0x70),
                       "target_rva": hex(callback)}, ctx["calls"])
        helper = callback - 0x170
        slots = {s["name"]: int(s["iat_slot_rva"], 16) for s in kernel["symbols"] if s["catalogued_service"]}
        for service, site, opcode in (("InitializeCriticalSection", callback + 0xe7, b"\xff\x15"),
                                      ("DeleteCriticalSection", callback + 0xb5, b"\xff\x15"),
                                      ("EnterCriticalSection", helper + 0x14, b"\xff\x15"),
                                      ("LeaveCriticalSection", helper + 0x69, b"\x48\xff\x25")):
            length = len(opcode) + 4
            expected = opcode + struct.pack("<i", slots[service] - site - length)
            self.assertEqual(data[site - 0xa00:site - 0xa00 + length], expected)
        for service in ("InitializeCriticalSection", "DeleteCriticalSection", "EnterCriticalSection"):
            self.assertIn({"dll": "kernel32.dll", "name": service}, ctx["execution_imports"])
        self.assertIn({"caller_rva": hex(callback), "instruction_rva": hex(callback + 0xd0),
                       "target_rva": hex(helper)}, ctx["calls"])

        # Bind the RBP import before the unproved destructor at CALL RAX.
        lookup, load = helper + 0x3a, helper + 0x26
        blocker = helper + 0x51
        tls = next(row for row in kernel["symbols"] if row["name"] == "TlsGetValue")
        tls_slot = 0x81d8 if name == "cleanup" else 0x81b8 if name in ("argv", "argv_edges", "puts") else 0x81b0
        self.assertEqual((tls["catalogued_service"], tls["iat_slot_rva"]), (True, hex(tls_slot)))
        self.assertEqual(data[load - 0xa00:load - 0xa00 + 3], bytes.fromhex("488b2d"))
        self.assertEqual(load + 7 + struct.unpack_from("<i", data, load - 0xa00 + 3)[0], tls_slot)
        self.assertEqual(data[lookup - 0xa00:lookup - 0xa00 + 2], bytes.fromhex("ffd5"))
        destructor_load = blocker - 7
        self.assertEqual(data[destructor_load - 0xa00:blocker - 0xa00 + 2],
                         bytes.fromhex("488b4308 4889f1 ffd0"))
        self.assertEqual((ctx["function_rva"], ctx["block_rva"], ctx["instruction_rva"], ctx["opcode"],
                          ctx["bytes"], ctx["file_offset"]),
                         (hex(helper), hex(destructor_load), hex(blocker), "CALL64r", "ffd0", blocker - 0xa00))
        self.assertTrue({"iat_slot_rva", "import_dll", "import_symbol"}.isdisjoint(ctx))
        self.assertIn({"caller_rva": hex(helper), "instruction_rva": hex(blocker)}, ctx["unresolved_calls"])
        self.assertNotIn(hex(lookup), [call["instruction_rva"] for call in ctx["unresolved_calls"]])
        self.assertIn({"dll": "kernel32.dll", "name": "TlsGetValue"}, ctx["execution_imports"])
        self.assertIn("unsupported register call: unproven forward loop", independent["message"])
        unbound = [s["name"] for d in ctx["load_imports"] for s in d["symbols"]
                   if not (s["catalogued_service"] or s["catalogued_data_export"])]
        self.assertCountEqual(unbound, ["__C_specific_handler", "fprintf", "signal"])

        observed = json.loads(diff.native.checked_output([recovery_contract(self.forge), "--discovery-bindings", pe], role="discovery", inputs=dict(pe=content(pe)),
                                                      timeout=30))
        self.assertEqual((observed["failure"], observed["instruction"]), (independent["code"], hex(blocker)))
        leave = helper + 0x69
        flows = [(lookup, 2, tls_slot, "TlsGetValue", True),
                 (lookup + 5, 2, slots["GetLastError"], "GetLastError", True),
                 (leave, 7, slots["LeaveCriticalSection"], "LeaveCriticalSection", False)]
        discovered = []
        for site, length, iat, symbol, published in flows:
            binding = dict(caller=hex(helper), instruction=hex(site), end=hex(site + length),
                           slot=hex(iat), dll=kernel["dll"], symbol=symbol, has_thunk=False)
            self.assertEqual([found for found in observed["bindings"] if found["instruction"] == hex(site)],
                             [binding])
            self.assertEqual(hex(site) in observed["published"], published)
            discovered.append(dict(binding, ordered_publication=published))

        discovered[0]["load"] = hex(load)
        report["independently_selected_tls_init"] = dict(entry_rva=hex(tls_init), discovered_imports=discovered)
        if evidence is not None:
            evidence.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        return report

    def check_relocator_guard(self, ctx, data, root, name):
        from lift_diagnostics import Layout
        layout = Layout(data)
        slot = 0x43c0 if name == "argv_edges" else 0x4380 if name in ("argv", "puts") else 0x4360
        bound = {0x4360: 0x48b0, 0x4380: 0x48d0, 0x43c0: 0x4910}[slot]
        definitions = []
        fixups = layout.dir64_fields()
        for site, field, opcode in ((root + 0x5e, slot, b"\x4c\x8b\x2d"),
                                    (root + 0x65, slot + 16, b"\x48\x8b\x1d")):
            offset = layout.file_offset(site)
            self.assertEqual(data[offset:offset + 3], opcode)
            self.assertEqual(site + 7 + struct.unpack_from("<i", data, offset + 3)[0], field)
            self.assertIn(field, fixups)
            self.assertEqual(struct.unpack_from("<Q", data, layout.file_offset(field))[0], 0x140000000 + bound)
            definitions.append(dict(instruction_rva=hex(site), dir64_slot_rva=hex(field), image_rva=hex(bound)))
        definitions += [dict(instruction_rva=hex(root + offset)) for offset in (0x85, 0x88)]
        compare = layout.file_offset(root + 0x85)
        self.assertEqual(data[compare:compare + 12], bytes.fromhex("4c89e8 4829d8 4883f807 7e90"))
        self.assertEqual([p for p in ctx["branch_proofs"] if p["predicate"] == "signed_le"], [dict(
            function_rva=hex(root), instruction_rva=hex(root + 0x8f), bytes="7e90",
            compare_rva=hex(root + 0x8b), width=64, predicate="signed_le", lhs="0x0", rhs="0x7",
            taken=True, target_rva=hex(root + 0x21), fallthrough_rva=hex(root + 0x91), definitions=definitions)])
        # The two preceding calls survive even if the later binding failure occurs
        # before their bodies are published. All eight calls in the excluded arm disappear.
        sites = ctx["calls"] + ctx["unresolved_calls"]
        self.assertEqual([int(c["instruction_rva"], 16) for c in sites if c["caller_rva"] == hex(root)],
                         [root + 0x42, root + 0x59])
        for helper in (root - 0x170, root - 0x1e0):
            self.assertFalse(any(c.get("target_rva") == hex(helper) or c["caller_rva"] == hex(helper)
                                 for c in sites))

    def test_other_conventional_startup_blockers(self):
        slots = {"argc_none": "0x81f0", "argv": "0x81f8", "argv_edges": "0x81f8", "cleanup": "0x8220",
                 "globals": "0x81f0", "puts": "0x81f8", "return": "0x81f0"}
        manifests = {m.case["id"]: m for m in diff.load_catalog()}
        for name, slot in slots.items():
            for config in ("debug", "release"):
                with self.subTest(name=name, config=config), diff.native.scratch(self.tmp) as tmp:
                    self.check_startup_blocker(manifests["startup/" + name], config, Path(tmp), slot)

    def test_conventional_startup_readiness(self):
        manifest = next(m for m in diff.load_catalog() if m.case["id"] == "startup/argc")
        # Independent llvm-readobj import/header and llvm-objdump .CRT/disassembly
        # observations for these two reproducible PEs. TLS callback order matters.
        inputs = {
            "debug": ("e2192c63caae30f8dfe5697c3bec3888abcb7831cd7fe33a0f07c09309b0bfb6",
                      ["0x140001690", "0x140001660"]),
            "release": ("d21038a0b109685d0946014d2a1982a7464bcec35565996f42db000449233aaa",
                        ["0x140001660", "0x140001630"]),
        }
        imports = {
            "kernel32.dll": "DeleteCriticalSection EnterCriticalSection GetLastError GetStartupInfoA "
                            "InitializeCriticalSection LeaveCriticalSection SetUnhandledExceptionFilter Sleep "
                            "TlsGetValue VirtualProtect VirtualQuery __C_specific_handler",
            "msvcrt.dll": "__getmainargs __initenv __iob_func __set_app_type __setusermatherr _acmdln "
                          "_amsg_exit _cexit _commode _fmode _initterm _onexit abort calloc exit fprintf "
                          "free fwrite malloc memcpy signal strlen strncmp vfprintf",
        }
        for config, (digest, callbacks) in inputs.items():
            with self.subTest(config=config), diff.native.scratch(self.tmp) as tmp:
                work = Path(tmp)
                report = self.check_startup_blocker(manifest, config, work, "0x81f0")
                self.assertEqual(report["binary_sha256"], digest)
                context = report["compiler_diagnostic"]["context"]
                self.assertIn({"caller_rva": "0x1180", "instruction_rva": "0x142a",
                               "first_rva": "0x9000", "last_rva": "0x9010",
                               "initial_target_rvas": ["0x1130"]}, context["initializer_tables"])
                unresolved = context["unresolved_calls"]
                self.assertIn({"caller_rva": "0x1180", "instruction_rva": "0x1494",
                               "first_rva": "0x9018", "last_rva": "0x9028",
                               "initial_target_rvas": ["0x1010"]}, context["initializer_tables"])
                for dll, symbol, site in (("kernel32.dll", "GetStartupInfoA", "0x1453"),
                                          ("kernel32.dll", "Sleep", "0x11e6"),
                                          ("kernel32.dll", "SetUnhandledExceptionFilter", "0x1258"),
                                          ("msvcrt.dll", "_amsg_exit", "0x140c"),
                                          ("msvcrt.dll", "_cexit", "0x1460"),
                                          ("msvcrt.dll", "exit", "0x14a8"),
                                          ("msvcrt.dll", "_initterm", "0x142a"),
                                          ("msvcrt.dll", "_initterm", "0x1494")):
                    self.assertIn({"dll": dll, "name": symbol}, context["imports"])
                    self.assertNotIn(site, [c["instruction_rva"] for c in unresolved])
                pe = diff.BINARIES / config / manifest.case["binary"]
                data = pe.read_bytes()
                call_bytes = "e891120000" if config == "debug" else "e861120000"
                self.assertEqual(data[0xa2a:0xa2f], bytes.fromhex(call_bytes))
                # llvm-objdump and llvm-readobj place the original R12 load and register CALL
                # in the pinned .text section at file offsets 0x7c8 and 0x7e6.
                self.assertEqual(data[0x7c8:0x7cf], bytes.fromhex("4c8b25d96f0000"))
                self.assertEqual(data[0x7e6:0x7e9], bytes.fromhex("41ffd4"))
                # RCX receives the relocated filter from .rdata, then RAX is saved after the IAT call.
                self.assertEqual(data[0x851:0x85e], bytes.fromhex("488b0d68320000 ff15426f0000"))
                self.assertEqual(data[0x86c:0x86f], bytes.fromhex("488902"))
                filter_va, = struct.unpack_from("<Q", data, 0x24c0)
                self.assertEqual(filter_va, 0x140001dd0 if config == "debug" else 0x140001da0)
                scope = context["entry_unwind_handler"]["c_specific_handler"]["scope"]
                self.assertEqual((scope["begin_rva"], scope["end_rva"], scope["filter_rva"]),
                                 ("0x14d4", "0x14e7", "0x1dd0" if config == "debug" else "0x1da0"))
                tls = context["tls"]
                self.assertEqual((tls["raw_data_start_va"], tls["raw_data_end_va"], tls["index_va"]),
                                 ("0x14000a000", "0x14000a008", "0x14000708c"))
                self.assertEqual(tls["callback_vas"], callbacks)
                self.assertIn("unsupported", tls["limitation"])
                # Select the second TLS callback with its own unknown inputs. Its
                # reason-3 and reason-0 edges still reach the key-destructor dispatcher.
                from lift_diagnostics import Layout
                detach = int(callbacks[1], 16) - 0x140000000
                probe = bytearray(data)
                struct.pack_into("<I", probe, Layout(data).opt + 16, detach)
                selected = work / "selected-tls-dtor.exe"
                selected.write_bytes(probe)
                result = diff.native.capture([self.forge, "lift", selected, "--executable", "--output", work / "detach",
                                         "--diagnostics-format", "json"], role="startup-probe", inputs=dict(pe=content(selected)))
                self.assertEqual(result.returncode, 1)
                detached = json.loads(result.stderr)["context"]
                self.assertFalse(detached.get("branch_proofs"))
                self.assertIn(dict(caller_rva=hex(detach), instruction_rva=hex(detach + 0x20),
                                   target_rva=hex(detach + 0xa80)), detached["calls"])
                self.assertEqual(detached["instruction_rva"], "0x1fc1" if config == "debug" else "0x1f91")
                directories = context["load_imports"]
                crt = next(d for d in directories if d["dll"].lower() == "msvcrt.dll")
                fatal = next(s for s in crt["symbols"] if s["name"] == "_amsg_exit")
                self.assertEqual(fatal["iat_slot_rva"], "0x8208")
                self.assertIs(fatal["catalogued_service"], True)
                initializer = next(s for s in crt["symbols"] if s["name"] == "_initterm")
                self.assertEqual(initializer["iat_slot_rva"], "0x8228")
                self.assertIs(initializer["catalogued_service"], True)
                self.assertCountEqual([d["dll"].lower() for d in directories], imports)
                for directory in directories:
                    self.assertIs(directory["delayed"], False)
                    self.assertCountEqual([s["name"] for s in directory["symbols"]],
                                          imports[directory["dll"].lower()].split())

    def test_both_conventional_initializer_tables(self):
        sys.path.insert(0, str(diff.SUITE.parent / "integration"))
        from pe_layout import Layout
        sys.path.pop(0)

        original = (diff.BINARIES / "debug/crt_argc.exe").read_bytes()
        # Isolate each original argument sequence, import call and table. The startup
        # comparison above uses the untouched PE and reaches the second table’s initializer.
        with diff.native.scratch(self.tmp) as tmp:
            pe, output = Path(tmp) / "probe.exe", Path(tmp) / "translated"
            for start, site, slot in ((0x141c, 0x142a, 0x9008), (0x1480, 0x1494, 0x9020)):
                for invalid in (False, True):
                    with self.subTest(site=hex(site), invalid=invalid):
                        data = bytearray(original)
                        layout = Layout(data)
                        entry = layout.file_offset(0x1180)
                        data[entry:entry+5] = b"\xe9" + struct.pack("<i", start - 0x1185)
                        data[layout.file_offset(site + 5)] = 0xc3
                        if invalid:
                            struct.pack_into("<Q", data, layout.file_offset(slot), 0x140009000)
                        pe.write_bytes(data)
                        result = diff.native.capture([self.forge, "lift", pe, "--executable", "--output", output,
                                                 "--diagnostics-format", "json"], role="startup-probe", inputs=dict(pe=content(pe)), timeout=30)
                        record = startup.compiler_diagnostic(result.stderr, result.returncode, pe, output)
                        ctx = record["context"]
                        if not invalid:
                            first, last, target = ((0x9000, 0x9010, 0x1130) if site == 0x142a
                                                   else (0x9018, 0x9028, 0x1010))
                            self.assertIn({"caller_rva": "0x1180", "instruction_rva": hex(site),
                                           "first_rva": hex(first), "last_rva": hex(last),
                                           "initial_target_rvas": [hex(target)]},
                                          ctx["initializer_tables"])
                        if invalid:
                            self.assertEqual((record["code"], ctx["instruction_rva"]),
                                             ("LIFT_INVALID_CALL_TARGET", hex(site)))
                        elif site == 0x142a:
                            self.assertIs(ctx["recovery_complete"], True)
                            self.assertIn({"dll": "msvcrt.dll", "name": "__getmainargs"}, ctx["imports"])
                        else:
                            # _initterm -> pre_c_init -> __mingw_setusermatherr -> imported tail
                            # completes recovery. Executable admission then stops at PE TLS.
                            self.assertEqual((record["code"], record["message"]),
                                             ("EXECUTABLE_UNSUPPORTED_STARTUP",
                                              "executable requires TLS initialization"))
                            self.assertIs(ctx["recovery_complete"], True)
                            self.assertIn({"dll": "msvcrt.dll", "name": "__set_app_type"}, ctx["imports"])
                            self.assertIn({"dll": "msvcrt.dll", "name": "__setusermatherr"}, ctx["imports"])
                            self.assertIn({"caller_rva": "0x1010", "instruction_rva": "0x10ff",
                                           "target_rva": "0x1dc0"}, ctx["calls"])
                            self.assertIn({"caller_rva": "0x1dc0", "iat_slot_rva": "0x81f8",
                                           "import_dll": "msvcrt.dll", "import_symbol": "__setusermatherr",
                                           "instruction_rva": "0x1dc7", "target_rva": "0x26a8"},
                                          ctx["tail_transfers"])

    def test_lstrlen_rebased_reference(self):
        fixture = "imports/lstrlen"
        contract = lift_contract(self.forge)
        manifest = next(m for m in diff.load_catalog(diff.SUITE) if m.case["id"] == fixture)
        with diff.native.scratch(self.tmp) as tmp:
            output = Path(tmp)
            for config in diff.CONFIGS:
                self.assertEqual(diff.run(config, fixture, output=output, forge=self.forge), 0)
                case = output / config / fixture
                module = diff.read_json(case / "inspect.json")["modules"][0]
                rva = next(e["rva"] for e in module["exports"] if "string_length" in e["names"])
                base = int(module["image_base_va"], 16) + 0x1000000
                ir = case / "rebased.ll"
                with scope(config=config, fixture=fixture):
                    ir.write_bytes(diff.native.checked_output([contract, "--emit-rebased-checked",
                                                            case / "lstrlen.exe", rva, hex(base)], role="rebase",
                                                            inputs=dict(pe=content(case / "lstrlen.exe")), timeout=30))
                # The ordinary run verified the Wine publication before these comparisons.
                expected = (case / "baseline/stdout.bin").read_bytes()
                for variant in diff.VARIANTS:
                    with scope(variant=variant, config=config, fixture=fixture):
                        work = case / "rebased" / variant
                        work.mkdir(parents=True)
                        exe, _ = diff.native.build(ir, "runtime_pairs", work, config, variant)
                        result = diff.native.capture([exe, *manifest.case["args"]], timeout=10, role="probe", inputs=dict(executable=content(exe)))
                        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, expected, b""))

    def test_calculate_driver(self):
        fixture = "frames/calculate"
        with diff.native.scratch(self.tmp) as tmp:
            output = Path(tmp)
            for config in diff.CONFIGS:
                self.assertEqual(diff.run(config, fixture, output=output, forge=self.forge), 0)
                for variant in diff.VARIANTS:
                    with scope(variant=variant, config=config, fixture=fixture):
                        exe = output / config / fixture / variant / "native/bin/differential_calculate_pairs"
                        for args, status, stdout in CALCULATE_INPUTS:
                            with self.subTest(config=config, variant=variant, args=args):
                                result = diff.native.capture([exe, *args], timeout=10, role="probe", inputs=dict(executable=content(exe)))
                                self.assertEqual((result.returncode, result.stdout, result.stderr), (status, stdout, b""))

    def test_runtime_entry(self):
        fixture = "imports/last_error"
        with diff.native.scratch(self.tmp) as tmp:
            output = Path(tmp)
            for config in diff.CONFIGS:
                self.assertEqual(diff.run(config, fixture, output=output, forge=self.forge), 0)
                for variant in diff.VARIANTS:
                    with scope(variant=variant, config=config, fixture=fixture):
                        exe = output / config / fixture / variant / "native/bin/differential_runtime_pairs"
                        for args, expected in ((["--probe", "isolation", "get"], 0),
                                               (["5", "0", "bad", "0"], 2)):
                            with self.subTest(config=config, variant=variant, args=args):
                                result = diff.native.capture([exe, *args], timeout=10, role="probe", inputs=dict(executable=content(exe)))
                                self.assertEqual((result.returncode, result.stdout, result.stderr), (expected, b"", b""))

    def test_mixed_import_and_guest_call_evidence(self):
        image = diff.BINARIES / "release/last_error.exe"
        with scope(config="release"), diff.native.scratch(self.tmp) as tmp:
            work = Path(tmp)
            caller = diff.analyze(self.forge, image, "last_error", work)
            module = diff.read_json(work / "inspect.json")["modules"][0]
            base = int(module["image_base_va"], 16)
            code = image.read_bytes()
            decode = diff.caller_decoder(image, base + caller.start, base + caller.end)
            address = base + caller.start
            guests, imports = [], []
            while address < base + caller.end:
                asm, following = decode(address)
                if asm.startswith("call "):
                    site = address - base
                    offset = caller.file_offset + site - caller.start
                    raw = code[offset:offset + following - address]
                    if raw[0] == 0xe8:
                        guests.append((site, following - base + int.from_bytes(raw[1:], "little", signed=True)))
                    else:
                        imports.append(site)
                address = following
            self.assertTrue(guests and imports)
            for site, target in guests:
                self.assertEqual(diff.verified_call_target(image, module, caller, site, self.forge,
                                                           require_continuation=True), target)
            with self.assertRaisesRegex(ValueError, "reachable direct CALL"):
                diff.verified_call_target(image, module, caller, imports[0], self.forge, require_continuation=True)

            # The same FF /2 bytes fall through only when the addressed slot can be proved.
            changed = bytearray(code)
            site = imports[0]
            struct.pack_into("<i", changed, caller.file_offset + site - caller.start + 2, 0)
            forged = work / "forged.exe"
            forged.write_bytes(changed)
            with self.assertRaisesRegex(ValueError, "unproven supported-service IAT call"):
                diff.verified_call_target(forged, module, caller, guests[0][0], self.forge, require_continuation=True)

    def test_bound_iat_and_external_call_frames(self):
        for config in diff.CONFIGS:
            with self.subTest(config=config):
                self.check_external_call_frames(config)

    def check_external_call_frames(self, config):
        sys.path.insert(0, str(diff.SUITE.parent / "integration"))
        from pe_layout import Layout
        sys.path.pop(0)
        source = diff.BINARIES / config / "last_error.exe"
        data = bytearray(source.read_bytes())
        layout = Layout(data)
        desc = layout.file_offset(layout.directory(1)[0])
        slots = {}
        while layout.u32(desc + 12):
            name = layout.file_offset(layout.u32(desc + 12))
            if data[name:name+13].lower() == b"kernel32.dll\0":
                lookup, iat = layout.u32(desc), layout.u32(desc + 16)
                struct.pack_into("<I", data, desc + 4, 0xffffffff)
                i = 0
                while (hint := layout.u32(layout.file_offset(lookup) + 8*i)):
                    start = layout.file_offset(hint) + 2
                    slots[data[start:data.index(0, start)].decode()] = iat + 8*i
                    struct.pack_into("<Q", data, layout.file_offset(iat) + 8*i, 0x7ffa00001000 + 32*i)
                    i += 1
                break
            desc += 20

        for api, frame in ((None, None), ("SetLastError", 40), ("GetLastError", 40),
                           ("GetLastError", 8), ("GetLastError", 32)):
            with self.subTest(api=api, frame=frame), diff.native.scratch(self.tmp) as tmp:
                work = Path(tmp).resolve()
                image = work / source.name
                image.write_bytes(data)
                entry = diff.analyze(self.forge, image, "last_error", work)
                if api:
                    # One service and a balanced frame. Without the specific boundary guard
                    # each negative can return normally, including after the void setter.
                    prefix = bytes.fromhex("4883ec") + bytes([frame]) + bytes.fromhex("ff15")
                    disp = struct.pack("<i", slots[api] - (entry.start + len(prefix) + 4))
                    result_reg = bytes.fromhex("b807000000") if api == "SetLastError" else b""
                    code = prefix + disp + result_reg + bytes.fromhex("4883c4") + bytes([frame, 0xc3])
                    self.assertLessEqual(len(code), entry.end - entry.start)
                    with image.open("r+b") as output:
                        output.seek(entry.file_offset)
                        output.write(code)

                ir = work / diff.CANONICAL_IR
                ir.parent.mkdir()
                diff.lift(self.forge, image, {"signature": "i64(i64,i64)", "harness": "runtime_pairs"}, entry, ir)
                for variant in diff.VARIANTS:
                    with scope(variant=variant, config=config, fixture="imports/last_error"):
                        directory = work / variant
                        directory.mkdir()
                        exe, _ = diff.native.build(ir, "runtime_pairs", directory, config, variant)
                        if api is None:
                            result = diff.native.capture([exe, "4294967295", "0", "0", "1"], timeout=10, role="probe", inputs=dict(executable=content(exe)))
                            self.assertEqual((result.returncode, result.stdout), (0, b"4294967295\n4294967295\n"))
                            continue

                        result = diff.native.capture([exe, "5", "0"], timeout=10, role="probe", inputs=dict(executable=content(exe)))
                        if frame != 40:
                            self.assertEqual(result.returncode, -signal.SIGTRAP)
                            continue

                        expected = b"7\n" if api == "SetLastError" else b"0\n"
                        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, expected, b""))
                        for mode in ("zero", "foreign", "retired", "null"):
                            with self.subTest(variant=variant, mode=mode):
                                operation = "set" if api == "SetLastError" else "get"
                                result = diff.native.capture([exe, "--probe", mode, operation], timeout=10, role="probe", inputs=dict(executable=content(exe)))
                                self.assertEqual((result.returncode, result.stdout), (-signal.SIGTRAP, b""))

    def test_continuation_faults(self):
        fixture = "functions/continuations"
        with diff.native.scratch(self.tmp) as tmp:
            output = Path(tmp).resolve()
            for config in diff.CONFIGS:
                # The ordinary reads must match Wine in these exact native binaries.
                self.assertEqual(diff.run(config, fixture, output=output, forge=self.forge), 0)
                for variant in diff.VARIANTS:
                    with scope(variant=variant, config=config, fixture=fixture):
                        work = output / config / fixture / variant
                        exe = work / "native/bin/differential_decimal_pairs"
                        for mode in ("3", "4"):
                            with self.subTest(config=config, variant=variant, mode=mode):
                                with self.assertRaises(diff.native.ExecutionFailure) as raised:
                                    diff.native.execute(exe, ["0", mode], output)
                                self.assertEqual(raised.exception.cleanup["status"], "confirmed")
                                self.assertEqual((raised.exception.outcome, raised.exception.status),
                                                 ("signaled", -signal.SIGTRAP))

    def test_undefined_af_at_shared_entry_and_return(self):
        for config in diff.CONFIGS:
            with self.subTest(config=config), diff.native.scratch(self.tmp) as tmp:
                work = Path(tmp)
                source = diff.BINARIES / config / "call_flags.exe"
                image = work / source.name
                original = source.read_bytes()
                image.write_bytes(original)
                root = diff.analyze(self.forge, image, "call_flags", work)
                leaf = diff.resolve_export(diff.read_json(work / "inspect.json"),
                                           diff.read_json(work / "analysis.json"), "shared_flags")
                self.assertEqual(original[leaf.file_offset], 0x90)

                # Only the TEST path returns through SETZ AL followed by MOVZX EAX,AL.
                body = original[root.file_offset:root.file_offset + root.end - root.start]
                consumer = bytes.fromhex("0f 94 c0 0f b6 c0")
                self.assertEqual(body.count(consumer), 1)
                continuation = body.index(consumer)
                self.assertGreaterEqual(continuation, 5)
                self.assertEqual(body[continuation - 5], 0xe8)

                ir = work / diff.CANONICAL_IR
                ir.parent.mkdir()
                for owner, position, block_rva, replacement in (
                        (leaf, 0, leaf.start, b"\x9f"),  # NOP -> LAHF at shared entry
                        (root, continuation, root.start + continuation - 5, b"\x9f\x90\x90")):
                    with self.subTest(instruction_rva=hex(owner.start + position)):
                        offset = owner.file_offset + position
                        data = bytearray(original)
                        data[offset:offset + len(replacement)] = replacement
                        image.write_bytes(data)
                        with self.assertRaisesRegex(diff.Unsupported, r"lifting/LIFT_UNDEFINED_FLAG: .*flags: AF\b"):
                            diff.lift(self.forge, image, {"signature": "i64(i64,i64)"}, root, ir)
                        context = diff.read_json(work / "lifting.log")["context"]
                        self.assertEqual(context.get("function_rva", context["entry_rva"]), hex(owner.start))
                        self.assertEqual((context["block_rva"], context["instruction_rva"]),
                                         (hex(block_rva), hex(owner.start + position)))
                        self.assertEqual((context["file_offset"], context["opcode"], context["bytes"]),
                                         (offset, "LAHF", "9f"))
                        self.assertFalse(ir.exists())

    def test_inferred_diagnostic_call_sites(self):
        with diff.native.scratch(self.tmp) as tmp:
            work = Path(tmp)
            image = work / "source.exe"
            original = (diff.BINARIES / "debug/call_leaves.exe").read_bytes()
            image.write_bytes(original)
            caller = diff.analyze(self.forge, image, "call_leaves", work)
            module = diff.read_json(work / "inspect.json")["modules"][0]
            analysis = diff.read_json(work / "analysis.json")
            first = caller.file_offset + 4
            self.assertEqual(original[first], 0xe8)
            leaf = caller.start + 9 + struct.unpack_from("<i", original, first + 1)[0]
            leaf_code = diff.resolve_leaf_window(module, analysis, image, leaf, caller.start, caller.start + 4)
            ir = work / diff.CANONICAL_IR
            ir.parent.mkdir()

            for prefix, site, suffix, reachable in (
                    (b"", 0, b"\xc3", True), (b"\xd5\x00", 0, b"\xc3", True),
                    (b"\x48\xb8", 2, b"\x00\x00\x00\xc3", False),
                    (b"\xeb\x05", 2, b"\xc3", False),
                    (b"\xeb\x01\xb8", 3, b"\xc3", True)):
                with self.subTest(prefix=prefix.hex()):
                    displacement = leaf - (caller.start + len(prefix) + 5)
                    body = prefix + b"\xe8" + struct.pack("<i", displacement) + suffix
                    data = bytearray(original)
                    data[caller.file_offset:caller.file_offset + len(body)] = body
                    data[leaf_code.file_offset:leaf_code.file_offset + 2] = b"\x0f\x0b"
                    image.write_bytes(data)
                    if reachable:
                        with self.assertRaisesRegex(diff.Unsupported, "LIFT_UNSUPPORTED_INSTRUCTION"):
                            diff.lift(self.forge, image, {"signature": "i64(i64,i64)"}, caller, ir)
                        with self.assertRaisesRegex(ValueError, "reachable direct CALL"):
                            diff.resolve_leaf_window(module, analysis, image, leaf + 1, caller.start, caller.start + site)
                    else:
                        with self.assertRaisesRegex(ValueError, "reachable direct CALL"):
                            diff.resolve_leaf_window(module, analysis, image, leaf, caller.start, caller.start + site)

    def test_mutable_state_in_a_fresh_process(self):
        fixture = "globals/counters"
        manifest = next(m for m in diff.load_catalog() if m.case["id"] == fixture)
        with diff.native.scratch(self.tmp) as tmp:
            output = Path(tmp)
            for config in diff.CONFIGS:
                self.assertEqual(diff.run(config, fixture, output=output, forge=self.forge), 0)
                binary = diff.BINARIES / config / manifest.case["binary"]
                observed, _ = diff.reference(diff.REFERENCES, manifest, config, diff.sha256(binary.read_bytes()))
                # Both endpoints use a zero update. Their different values witness the intervening calls.
                self.assertNotEqual(observed.stdout.splitlines()[0], observed.stdout.splitlines()[-1])
                for variant in diff.VARIANTS:
                    with scope(variant=variant, config=config, fixture=fixture):
                        with self.subTest(config=config, variant=variant):
                            exe = output / config / fixture / variant / "native/bin/differential_decimal_pairs"
                            repeated = diff.native.capture([exe, *manifest.case["args"]], timeout=10, role="probe", inputs=dict(executable=content(exe)))
                            self.assertEqual((repeated.returncode, repeated.stdout, repeated.stderr),
                                             (observed.exit_code, observed.stdout, observed.stderr))

    def negative(self, name, category, *, fixture=CASE, binaries=diff.BINARIES):
        output = OUTPUT / name
        self.assertEqual(diff.run("debug", fixture, binaries=binaries, output=output, forge=self.forge), 1)
        report = diff.read_json(output / "debug" / fixture / "result.json")
        for attempt in (report, *report.get("variants", {}).values()):
            if attempt.get("cleanup") is not None:
                self.assertEqual(attempt["cleanup"]["status"], "confirmed", attempt)
        self.assertEqual(report["failure_categories"], [category])
        return report

    def modified_ir(self, fixture, name, category, mutate, only=None):
        compile_native = diff.native.build

        def compile_copy(ir, harness, work, config, variant):
            if only and only != variant:
                return compile_native(ir, harness, work, config, variant)
            changed = work / (name + ".ll")
            changed.write_text(mutate(ir.read_text()))
            return compile_native(changed, harness, work, config, variant)

        with patch.object(diff.native, "build", compile_copy):
            return self.negative(name, category, fixture=fixture)

    def test_real_unsupported_instruction_diagnostic(self):
        manifest = next(m for m in diff.load_catalog() if m.case["id"] == CASE)
        with diff.native.scratch(self.tmp) as tmp:
            work = Path(tmp).resolve()
            image = work / manifest.case["binary"]
            data = bytearray((diff.BINARIES / "debug" / image.name).read_bytes())
            image.write_bytes(data)
            entry = diff.analyze(self.forge, image, "add_i64", work)
            length = entry.end - entry.start
            # PUSH [RCX], RET and padding preserve every PE table and the discovered extent.
            self.assertGreaterEqual(length, 3)
            data[entry.file_offset:entry.file_offset + length] = b"\xff\x31\xc3".ljust(length, b"\xcc")
            image.write_bytes(data)
            selected = diff.analyze(self.forge, image, "add_i64", work)
            ir = work / diff.CANONICAL_IR
            ir.parent.mkdir()
            with self.assertRaisesRegex(diff.Unsupported, "LIFT_UNSUPPORTED_INSTRUCTION"):
                diff.lift(self.forge, image, {"signature": "i64(i64,i64)"}, selected, ir)
            failure = diff.read_json(work / "lifting.log")
            self.assertEqual((failure["context"]["instruction_rva"], failure["context"]["file_offset"],
                              failure["context"]["bytes"]), (hex(selected.start), entry.file_offset, "ff31"))
            self.assertFalse(ir.exists())

    def test_image_spill_selects_only_the_table(self):
        for config in diff.CONFIGS:
            with self.subTest(config=config), diff.native.scratch(self.tmp) as tmp:
                work = Path(tmp)
                image = diff.BINARIES / config / "image_spill.exe"
                selected = diff.analyze(self.forge, image, "image_spill", work)
                ir = work / diff.CANONICAL_IR
                ir.parent.mkdir()
                diff.lift(self.forge, image, {"signature": "i64(i64,i64)"}, selected, ir)
                source = ir.read_text()
                backings = re.findall(r"^@image_[0-9a-f]+ = private constant \[(\d+) x i8\]", source, re.M)
                self.assertEqual(backings, ["8"])
                ranges = next(line for line in source.splitlines() if line.startswith("@image.ranges = "))
                self.assertIn("constant [1 x", ranges)

    def test_original_image_table(self):
        manifest = next(m for m in diff.load_catalog() if m.case["id"] == "image/lookup")
        with scope(config="release"), diff.native.scratch(self.tmp) as tmp:
            work = Path(tmp)
            image = work / "lookup.exe"
            data = bytearray((diff.BINARIES / "release" / image.name).read_bytes())
            observed, _ = diff.reference(diff.REFERENCES, manifest, "release", diff.sha256(data))
            image.write_bytes(data)
            selected = diff.analyze(self.forge, image, "lookup", work)
            # The linked Release export takes its array base with LEA RAX,[RIP+disp32].
            body = data[selected.file_offset:selected.file_offset + selected.end - selected.start]
            opcode = bytes.fromhex("488d05")
            self.assertEqual(body.count(opcode), 1)
            pos = body.index(opcode)
            table = selected.start + pos + 7 + struct.unpack_from("<i", body, pos + 3)[0]
            sections = diff.read_json(work / "inspect.json")["modules"][0]["sections"]
            section, = [s for s in sections if s["permissions"] == "r--"
                        and 0 <= table-int(s["rva"], 16) <= min(s["raw_size"], s["virtual_size"]) - 8]
            entry = section["file_offset"] + table - int(section["rva"], 16) + 4
            struct.pack_into("<I", data, entry, struct.unpack_from("<I", data, entry)[0] + 1)
            image.write_bytes(data)
            ir = work / diff.CANONICAL_IR
            ir.parent.mkdir()
            diff.lift(self.forge, image, {"signature": "i64(i64,i64)"}, selected, ir)
            image.unlink()
            args = manifest.case["args"]
            lines = [int(line) for line in observed.stdout.splitlines()]
            for i, (index, multiplier) in enumerate(zip(args[::2], args[1::2])):
                if int(index) & 7 == 1:
                    lines[i] += int(multiplier)
            expected = "".join(f"{value}\n" for value in lines).encode()
            self.assertNotEqual(expected, observed.stdout)
            for variant in diff.VARIANTS:
                with scope(variant=variant, config="release", fixture="image/lookup"):
                    directory = work / variant
                    directory.mkdir()
                    exe, _ = diff.native.build(ir, "decimal_pairs", directory, "release", variant)
                    result = diff.native.execute(exe, args, directory)
                    self.assertEqual((result.stdout, result.stderr, result.exit_code), (expected, b"", 0))

    def test_changed_return(self):
        def change_return(source):
            changed, count = re.subn(r"^  ret i64 (%\w+)$",
                                     r"  %nonzero = icmp ne i64 \1, 0\n  %delta = zext i1 %nonzero to i64\n"
                                     r"  %changed = add i64 \1, %delta\n  ret i64 %changed",
                                     source, flags=re.MULTILINE)
            self.assertEqual(count, 1, "expected one return in the native wrapper")
            return changed

        for fixture, pair_index, variant in ((CASE, 0, "baseline"), (WEIGHTED, 1, "o2")):
            with self.subTest(fixture=fixture):
                report = self.modified_ir(fixture, "changed-return", "stdout_mismatch", change_return, only=variant)
                other = "baseline" if variant == "o2" else "o2"
                self.assertEqual(report["variants"][other]["status"], "passed")
                self.assertEqual(report["status"], "behavioral_failure")
                self.assertEqual(report["stages"]["native_execution"], "passed")
                self.assertEqual(report["stages"]["comparison"], "failed")
                mismatch, = report["variants"][variant]["differences"]
                self.assertEqual(mismatch["field"], "stdout")
                manifest = next(m for m in diff.load_catalog() if m.case["id"] == fixture)
                self.assertEqual(mismatch["operands"], manifest.case["args"][2 * pair_index:2 * pair_index + 2])

    def test_signed_comparison_with_truncated_right_operand(self):
        def truncate_right(source):
            # Change the incoming RDX bits once. The weighted term already uses
            # only EDX, so the only behavior affected is the signed comparison.
            # SSA argument numbers are local to each function in the module.
            start = source.index(" @forge_lifted(")
            end = source.index("\n}", start)
            pattern = r"^(  store i64 )%1(, ptr %\w+, align \d+)$"
            changed, count = re.subn(pattern, r"  %low = trunc i64 %1 to i32\n"
                                     r"  %right = sext i32 %low to i64\n\1%right\2", source[start:end],
                                     flags=re.MULTILINE)
            self.assertEqual(count, 1, "expected the wrapper to initialize RDX once")
            return source[:start] + changed + source[end:]

        report = self.modified_ir(WEIGHTED, "truncated-right", "stdout_mismatch", truncate_right)
        self.assertEqual(report["stages"]["native_execution"], "passed")
        self.assertEqual(report["stages"]["comparison"], "failed")
        for evidence in report["variants"].values():
            mismatch, = evidence["differences"]
            self.assertEqual(mismatch["operands"], ["1", "4294967295"])

    def test_stack_index_scale(self):
        def use_byte_stride(source):
            changed, count = re.subn(r"(\bmul i64 %\w+, )4\b", r"\g<1>1", source)
            self.assertEqual(count, 1, "expected one four-byte index scale")
            return changed

        report = self.modified_ir("memory/indexed", "byte-stride", "stdout_mismatch", use_byte_stride)
        for variant in diff.VARIANTS:
            evidence = report["variants"][variant]
            self.assertEqual(evidence["stages"]["native_execution"], "passed")
            self.assertEqual(evidence["failure_categories"], ["stdout_mismatch"])

    def test_word_sign_extension(self):
        def zero_extend(source):
            changed, count = re.subn(r"\bsext i16 (%\w+) to i64\b", r"zext i16 \1 to i64", source)
            self.assertEqual(count, 1, "expected one signed word-to-quadword extension")
            return changed

        report = self.modified_ir("arithmetic/extensions", "unsigned-word", "stdout_mismatch", zero_extend)
        for variant in diff.VARIANTS:
            self.assertEqual(report["variants"][variant]["failure_categories"], ["stdout_mismatch"])

    def test_native_build_failures(self):
        def missing_wrapper(source):
            self.assertEqual(source.count("@forge_lifted("), 1)
            return source.replace("@forge_lifted(", "@missing_wrapper(")

        def invalid_ir(source):
            return source + "\ninvalid IR for the native build regression\n"

        for fixture, name, mutate, phase in (
                (CASE, "invalid-ir", invalid_ir, "object compilation"),
                (WEIGHTED, "invalid-ir", invalid_ir, "object compilation"),
                (WEIGHTED, "missing-wrapper", missing_wrapper, "linking")):
            with self.subTest(fixture=fixture, name=name):
                report = self.modified_ir(fixture, name, "native_compilation_failure", mutate)
                self.assertEqual(report["status"], "infrastructure_failure")
                for variant in diff.VARIANTS:
                    evidence = report["variants"][variant]
                    self.assertIn(f"native {phase} failed", evidence["diagnostic"])
                    self.assertEqual(evidence["stages"], dict(native_compilation="failed", native_execution="not_run",
                                                               comparison="not_run"))
                    directory = OUTPUT / name / "debug" / fixture / variant
                    self.assertFalse(list((directory / "native/bin").glob("differential_*")))
                    if phase == "linking":
                        self.assertGreater((directory / "native/tests/lifted.o").stat().st_size, 0)
                        if variant == "o2":
                            self.assertIn("@missing_wrapper(", (directory / diff.native.OPTIMIZED_IR).read_text())
                if name == "missing-wrapper":
                    self.assertIn("_forge_lifted", report["diagnostic"])
                self.assertEqual(report["stages"]["native_execution"], "not_run")
                self.assertEqual(report["stages"]["comparison"], "not_run")

    def test_instrumented_harness_link(self):
        # These subtests inspect standalone generator caches and link maps.
        token = diff.native.negative_projects.set(None)
        self.addCleanup(diff.native.negative_projects.reset, token)
        for generator in ("Unix Makefiles", "Xcode"):
            with self.subTest(generator=generator), diff.native.scratch(self.tmp) as tmp:
                output = Path(tmp).resolve()
                flags = "-fsanitize=undefined"
                link_map = output / "harness.map"
                # The Xcode generator takes link options separately from CXXFLAGS.
                ldflags = f'{flags} -Xlinker -map -Xlinker "{link_map}"' if generator == "Xcode" else ""
                with patch.dict(os.environ, CMAKE_GENERATOR=generator, CXXFLAGS=flags, LDFLAGS=ldflags,
                                CMAKE_TOOLCHAIN_FILE=str(output / "unavailable-conan-toolchain.cmake")):
                    self.assertEqual(diff.run("debug", WEIGHTED, output=output, forge=self.forge,
                                              standalone_cmake=True), 0)
                for variant in diff.VARIANTS:
                    cache = (output / "debug" / WEIGHTED / variant / "native/CMakeCache.txt").read_text()
                    self.assertIn("FORGE_BUILD_CLI:BOOL=OFF", cache)
                    self.assertNotIn("CLI11_DIR:", cache)
                if generator == "Xcode":
                    self.assertIn("_forge_lifted", link_map.read_text())

    def test_suite_build_isolates_native_link_failures(self):
        catalog = diff.load_catalog()
        selected = [m for m in catalog if m.case["id"] in (CASE, WEIGHTED)]
        definitions = diff.case_definitions(catalog, diff.SUITE / "cases.json")
        original = diff.lift

        def broken_wrapper(forge, image, case, entry, ir):
            original(forge, image, case, entry, ir)
            if case["fixture_id"] == CASE:
                source = ir.read_text()
                self.assertIn("@forge_lifted(", source)
                ir.write_text(source.replace("@forge_lifted(", "@missing_wrapper("))

        # Exercise the Xcode Debug worker graph and its generated link source.
        for generator, config in (("Unix Makefiles", "release"), ("Xcode", "debug")):
            with self.subTest(generator=generator), patch.dict(os.environ, CMAKE_GENERATOR=generator), \
                    diff.native.scratch(self.tmp) as tmp:
                output = Path(tmp).resolve()
                with patch.object(diff, "lift", broken_wrapper), patch.object(diff, "load_catalog", return_value=selected), \
                        patch.object(diff, "case_definitions", return_value=definitions):
                    self.assertEqual(diff.run(config, output=output, forge=self.forge), 1)
                folder = output / config
                suite = diff.read_json(folder / "suite.json")
                self.assertEqual((suite["passed"], suite["executed"]), (1, 1))
                failed = diff.read_json(folder / CASE / "result.json")
                passed = diff.read_json(folder / WEIGHTED / "result.json")
                self.assertEqual(set(failed["variants"]), set(diff.VARIANTS))
                for variant in diff.VARIANTS:
                    self.assertIn("native linking failed", failed["variants"][variant]["diagnostic"])
                    self.assertFalse(list((folder / CASE / variant / "native/bin").glob("differential_*")))
                    self.assertEqual(passed["variants"][variant]["status"], "passed")
                caches = list((folder / "cmake-workers").rglob("CMakeCache.txt"))
                self.assertEqual(len(caches), 1)
                self.assertIn(f"CMAKE_GENERATOR:INTERNAL={generator}", caches[0].read_text())

    def test_weighted_repeatability(self):
        with diff.native.scratch(self.tmp) as tmp:
            observations = []
            for run in ("first", "second"):
                output = Path(tmp).resolve() / run
                self.assertEqual(diff.run("debug", WEIGHTED, output=output, forge=self.forge), 0)
                work = output / "debug" / WEIGHTED
                report = diff.read_json(work / "result.json")
                self.assertEqual(report["status"], "passed")
                # Each invocation owns a fresh kernel group. Compare every
                # retirement fact after validating that invocation's group ID.
                for row in report["variants"].values():
                    self.assertTrue(diff.native.confirmed_cleanup(row["cleanup"], row["native_exit_code"]))
                    del row["cleanup"]["group"], row["cleanup"]["retirement"]
                observations.append((report["binary_sha256"], report["forge_sha256"], report["reference"],
                                     (work / "generated/lifted.ll").read_bytes(), report["variants"],
                                     [(work / v / file).read_bytes() for v in diff.VARIANTS
                                      for file in ("stdout.bin", "stderr.bin")]))
            self.assertEqual(observations[0], observations[1])

    def test_nonterminating_lifted_loop(self):
        # Force the taken backedge of the existing guest loop in the baseline IR.
        def close_loop(source):
            latch = re.compile(r"^rva_([0-9a-f]+):[^\n]*\n(?:  [^\n]*\n)*?"
                               r"  br i1 (%\w+), label %rva_([0-9a-f]+), label %rva_([0-9a-f]+)$",
                               re.MULTILINE)
            backedges = [match for match in latch.finditer(source)
                         if int(match[3], 16) <= int(match[1], 16) < int(match[4], 16)]
            self.assertEqual(len(backedges), 1)
            start, end = backedges[0].span(2)
            return source[:start] + "true" + source[end:]

        execute = diff.native.execute
        with patch.object(diff.native, "execute", lambda exe, args, work, **capture: execute(exe, args, work, timeout=1, **capture)):
            report = self.modified_ir("control_flow/counted_sum", "closed-loop", "native_execution_failure",
                                      close_loop, only="baseline")
        self.assertEqual(report["variants"]["baseline"]["execution_outcome"], "timeout")
        self.assertEqual(report["variants"]["o2"]["status"], "passed")

    def test_harness_failure(self):
        execute = diff.native.execute
        with patch.object(diff.native, "execute", lambda exe, args, work, **capture: execute(exe, ["invalid", "1"], work, **capture)):
            report = self.negative("invalid-operands", "native_execution_failure")
        self.assertIn("exited 2", report["diagnostic"])
        for evidence in report["variants"].values():
            self.assertEqual((evidence["execution_outcome"], evidence["native_process_status"]), ("harness_error", 2))
        self.assertEqual(report["stages"]["comparison"], "not_run")

    def test_stale_reference(self):
        manifest = next(m for m in diff.load_catalog() if m.case["id"] == CASE)
        binary = manifest.case["binary"]
        with diff.native.scratch(self.tmp) as tmp:
            root = Path(tmp).resolve()
            (root / "debug").mkdir()
            release = (diff.BINARIES / "release" / binary).read_bytes()
            (root / "debug" / binary).write_bytes(release)
            (root / "debug/SHA256SUMS").write_text(f"{diff.sha256(release)}  {binary}\n")
            report = self.negative("stale-pe", "reference_validation_failure", binaries=root)
        self.assertIn("binary_sha256 mismatch", report["diagnostic"])
        self.assertEqual(report["stages"]["analysis"], "not_run")


def mandatory_tests():
    return unittest.defaultTestLoader.getTestCaseNames(NativeDifferentialTests)


class MandatoryResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.records = []
        self.durations = {}

    def startTest(self, test):
        super().startTest(test)
        self.command_scope = diff.native.commands()
        self.commands = self.command_scope.__enter__()
        self.started = time.monotonic()
        self.records.append(dict(name=test.id().rsplit(".", 1)[-1], status="incomplete"))

    def stopTest(self, test):
        name = test.id().rsplit(".", 1)[-1]
        self.durations[name] = time.monotonic() - self.started
        for params, elapsed in getattr(test, "slow_subtests", ()):
            print(f"Negative {name} {params}: {elapsed:.2f}s", file=self.stream)
        self.command_scope.__exit__(None, None, None)
        self.records[-1].update(commands=self.commands, commands_sha256=command_digest(self.commands))
        if diff.native.unsettled():
            self.stop()
        super().stopTest(test)

    def addSuccess(self, test):
        super().addSuccess(test)
        self.records[-1]["status"] = "passed"

    def addFailure(self, test, error):
        super().addFailure(test, error)
        self.records[-1]["status"] = "failed"

    def addError(self, test, error):
        super().addError(test, error)
        if self.records:
            self.records[-1].update(status="error", **diff.native.failure_facts(error[1]))

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        if self.records:
            self.records[-1]["status"] = "skipped"

    def addSubTest(self, test, subtest, error):
        super().addSubTest(test, subtest, error)
        if error is not None:
            self.records[-1].update(status="failed", **diff.native.failure_facts(error[1]))


def run_mandatory(forge):
    with diff.native.invocation(OUTPUT.parent, borrow=True):
        return record_tests(forge)


def record_tests(forge):
    for tool in (forge, recovery_contract(forge), lift_contract(forge)):
        if diff.contains_path(OUTPUT, tool):
            raise ValueError(f"negative evidence directory overlaps native tool: {tool}")
    with diff.native.admission(OUTPUT):
        if OUTPUT.exists():
            diff.native.reset_tree(OUTPUT)
        OUTPUT.mkdir()
    report = dict(schema_version=3, stage="negative_tests", status="failed", tests=[],
                  run_id=os.environ.get("FORGE_TEST_RUN_ID"))
    try:
        inputs = stage_inputs(forge)
        helpers = dict(recovery_contract=str(recovery_contract(forge)), lift_contract=str(lift_contract(forge)))
        report.update(inputs, producer=producer("negative", OUTPUT, forge, helpers=helpers, **inputs))
        started = time.process_time()
        names = mandatory_tests()
        suite = unittest.TestSuite(NativeDifferentialTests(name) for name in names)
        totals = Counter()
        token = diff.native.current_timings.set(totals)
        try:
            with scope(producer=report["producer"]):
                result = unittest.TextTestRunner(resultclass=MandatoryResult).run(suite)
        finally:
            diff.native.current_timings.reset(token)
        for phase in ("configuration", "native build"):
            print(f"Negative {phase}: {totals[phase]:.2f}s in {totals[phase + ' invocations']} invocations",
                  file=sys.stderr)
        print(f"Negative suite Python CPU: {time.process_time() - started:.2f}s", file=sys.stderr)
        report["tests"] = result.records
        for name, elapsed in sorted(result.durations.items(), key=lambda item: -item[1]):
            print(f"Negative {name}: {elapsed:.2f}s", file=sys.stderr)
        expected = [dict(name=name, status="passed") for name in names]
        if names and result.wasSuccessful() and not diff.native.unsettled() and [
                dict(name=r["name"], status=r["status"]) for r in result.records] == expected:
            validate_negative(dict(report, status="passed"), names, OUTPUT)
            report["status"] = "passed"
    except (OSError, ValueError) as error:
        report["diagnostic"] = str(error)
        print(error, file=sys.stderr)
    diff.write_json(OUTPUT / "suite.json", report)
    return int(report["status"] != "passed")


def main():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--forge", type=Path, default=diff.DEFAULT_FORGE)
    parser.add_argument("--record-suite", action="store_true")
    args, tests = parser.parse_known_args()
    if args.record_suite and tests:
        parser.error("--record-suite requires the entire negative suite")
    reject_unowned(args.forge)
    reject_unowned(OUTPUT)
    NativeDifferentialTests.forge = args.forge.resolve()
    with diff.native.invocation(OUTPUT.parent):
        if OUTPUT.is_symlink():
            raise ValueError(f"refusing symbolic link in output path: {OUTPUT}")
        if args.record_suite:
            NativeDifferentialTests.configuration_logs = OUTPUT / "cmake-workers"
            return run_mandatory(NativeDifferentialTests.forge)
        with diff.native.admission(OUTPUT / "suite.json"):
            (OUTPUT / "suite.json").unlink(missing_ok=True)
        unittest.main(argv=[sys.argv[0], *tests])


if __name__ == "__main__":
    sys.exit(main())
