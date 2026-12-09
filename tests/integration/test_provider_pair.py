"""Provider-pair fixture shape, oracle sensitivity and the current Forge boundary.

Modes:
  shape FIXTURES READOBJ         the llvm-readobj shape oracle accepts the generated
                                 fixture and rejects each deliberate defect
  forge FORGE FIXTURES           Forge inspects the composition and rejects its
                                 translation without publishing an executable
  capture FORGE FIXTURES OUTPUT  writes the forge-mode observations as JSON evidence
"""
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "fixtures"))
import provider_pair as pair
from pe_layout import Layout

MODE, *ARGS = sys.argv[1:]
if MODE == "shape":
    fixture_dir, READOBJ = ARGS
elif MODE == "forge":
    FORGE, fixture_dir = ARGS
elif MODE == "capture":
    FORGE, fixture_dir, OUTPUT = ARGS
FIXTURES = Path(fixture_dir)


def facts():
    return json.loads((FIXTURES / pair.FACTS).read_text())


def stage(directory, provider=pair.PROVIDER):
    """The application beside one provider file renamed to the library name it imports."""
    directory.mkdir()
    shutil.copyfile(FIXTURES / pair.APPLICATION, directory / pair.APPLICATION)
    shutil.copyfile(FIXTURES / provider, directory / pair.LIBRARY)
    return directory


def forge(*args):
    result = subprocess.run([FORGE, *map(str, args)], capture_output=True, timeout=60)
    return result.returncode, result.stdout, result.stderr.decode(errors="replace")


def inspection(directory):
    """The facts Forge's inspection reports for one staged composition."""
    status, stdout, stderr = forge("inspect", directory / pair.APPLICATION, "--format", "json", "--strict")
    report = json.loads(stdout)
    modules = []
    for module in report["modules"]:
        modules.append(dict(
            file=Path(module["path"]).name, machine=module.get("machine"), image_kind=module.get("image_kind"),
            image_base=module.get("image_base_va"), entry_point_rva=module.get("entry_point_rva"),
            imports=[dict(name=i["name"], load_type=i.get("load_type"), symbols=i["symbols"])
                     for i in module["imports"]],
            exports=[dict(names=e["names"], rva=e.get("rva"), forwarder=e.get("forwarder"))
                     for e in module["exports"]],
            relocations=[dict(type=e["type"], rva=e["rva"]) for b in module["relocations"] for e in b["entries"]],
            tls=module["tls"] is not None))
    dependencies = [dict(name=d["name"], kind=d.get("kind"), status=d["status"], required=d.get("required"))
                    for d in report["dependencies"]]
    return dict(exit=status, modules=modules, dependencies=dependencies,
                diagnostics=sorted(d["code"] for d in report["diagnostics"]),
                stderr_codes=sorted(d["code"] for d in report["diagnostics"] if d["code"] in stderr))


def rejection(directory, *args):
    """Run a lift that must fail. Returns the diagnostic and what happened to the output path."""
    output = directory / "translated"
    output.write_bytes(b"previous output")
    before = sorted(p.name for p in directory.iterdir())
    status, stdout, stderr = forge("lift", *args, "--output", output, "--diagnostics-format", "json")
    try:
        diagnostic = json.loads(stderr) if stderr.strip() else None
    except ValueError:
        diagnostic = dict(unparsed=stderr.replace(str(directory), "<stage>"))
    if diagnostic and "message" in diagnostic:
        diagnostic["message"] = diagnostic["message"].replace(str(directory), "<stage>")
        context = diagnostic.get("context", {})
        for key in ("input", "output"):
            if key in context:
                context[key] = Path(context[key]).name
    return dict(exit=status, stdout_bytes=len(stdout), diagnostic=diagnostic,
                previous_output_preserved=output.read_bytes() == b"previous output",
                directory_unchanged=sorted(p.name for p in directory.iterdir()) == before)


def recorded(observe, *args):
    """Capture keeps an unexpected failure as an observation. The test lets it propagate."""
    if MODE != "capture":
        return observe(*args)
    try:
        return observe(*args)
    except Exception as error:  # noqa: BLE001 - evidence of any failure is retained
        return dict(capture_error=repr(error))


def boundary(workspace):
    """Every Forge observation the reference task records. Each case is independent."""
    rva = facts()["provider"]["exports"]["provider_add"]
    result = dict(forge_sha256=pair.digest(Path(FORGE).read_bytes()), fixture_facts_sha256=pair.digest(
        (FIXTURES / pair.FACTS).read_bytes()), inspection={}, translation={})
    for name, provider in (("positive", pair.PROVIDER), *((c.removeprefix("provider-").removesuffix(".dll"), c)
                                                         for c in pair.CONTROLS)):
        result["inspection"][name] = recorded(inspection, stage(workspace / f"inspect-{name}", provider))
    composition = stage(workspace / "lift-application")
    result["translation"]["application_executable"] = recorded(
        rejection, composition, composition / pair.APPLICATION, "--executable")
    library = stage(workspace / "lift-provider")
    result["translation"]["provider_function"] = recorded(
        rejection, library, library / pair.LIBRARY, "--rva", rva)
    result["translation"]["provider_executable"] = recorded(
        rejection, library, library / pair.LIBRARY, "--executable")
    return result


def mutated(directory, name, change):
    data = bytearray((directory / name).read_bytes())
    change(data, Layout(data))
    (directory / name).write_bytes(data)


class Shape(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.dir = Path(temporary.name)
        for name in pair.FILES:
            shutil.copyfile(FIXTURES / name, self.dir / name)

    def test_generated_facts_are_the_oracle_view(self):
        recorded = facts()
        current = pair.verify(FIXTURES, READOBJ)
        self.assertEqual({k: v for k, v in recorded.items() if k != "toolchain"},
                         {k: v for k, v in json.loads(json.dumps(current)).items() if k != "toolchain"})
        self.assertEqual(int(recorded["provider"]["provider_total_ref_value"], 16),
                         pair.PREFERRED_BASE + int(recorded["provider"]["exports"]["provider_total"], 16))

    def rejects(self, expected, name, change):
        mutated(self.dir, name, change)
        with self.assertRaises(pair.ShapeError) as raised:
            pair.verify(self.dir, READOBJ)
        self.assertIn(expected, str(raised.exception))

    def test_rejects_each_defect(self):
        def pointer(data, layout):
            offset = layout.file_offset(int(facts()["provider"]["provider_total_ref_rva"], 16))
            struct.pack_into("<Q", data, offset, struct.unpack_from("<Q", data, offset)[0] + 8)

        def relocation_type(data, layout):
            at, = layout.dir64_fields().values()
            struct.pack_into("<H", data, at, (3 << 12) | (struct.unpack_from("<H", data, at)[0] & 0xfff))

        def provider_add_lea(data, layout):
            data[layout.file_offset(int(facts()["provider"]["exports"]["provider_add"], 16)) + 1] = 0x8d

        cases = [
            ("provider_total_ref holds", pair.PROVIDER, pointer),
            ("relocations", pair.PROVIDER, relocation_type),
            ("preferred base", pair.PROVIDER, lambda d, l: struct.pack_into("<Q", d, l.opt + 24, 0x180000000)),
            ("has an entry point", pair.PROVIDER, lambda d, l: struct.pack_into("<I", d, l.opt + 16, 0x1000)),
            ("dynamic base is enabled", pair.PROVIDER,
             lambda d, l: struct.pack_into("<H", d, l.opt + 70, struct.unpack_from("<H", d, l.opt + 70)[0] | 0x40)),
            ("expected 488b05 at RVA", pair.PROVIDER, provider_add_lea),
            ("relocations not stripped", pair.APPLICATION,
             lambda d, l: struct.pack_into("<H", d, l.pe + 22, struct.unpack_from("<H", d, l.pe + 22)[0] & ~1)),
        ]
        for expected, name, change in cases:
            with self.subTest(defect=expected):
                self.setUp()
                self.rejects(expected, name, change)

    def test_rejects_program_entry_as_reported_address(self):
        def original_entry(data, layout):
            program = layout.process_exit_entry()
            self.assertIsNotNone(program)
            self.assertNotEqual(program, layout.u32(layout.opt + 16))
            start = layout.file_offset(program)
            # Recreate the former fixture: report the original function entry while
            # the facts and reference observer correctly use the PE process entry.
            at = data.index(bytes.fromhex("4c8d2d"), start)
            struct.pack_into("<i", data, at + 3, -(at - start + 7))

        self.rejects("reported address is not the process entry", pair.APPLICATION, original_entry)

    def test_rejects_swapped_controls(self):
        for expected, target, source in (
                ("provider_total_ref holds", pair.PROVIDER, "provider-decoy-pointer.dll"),
                ("provider_self does not return", pair.PROVIDER, "provider-decoy-self.dll"),
                ("relocation", "provider-fixed.dll", pair.PROVIDER),
                ("decoy self", "provider-decoy-self.dll", pair.PROVIDER),
                ("decoy pointer", "provider-decoy-pointer.dll", pair.PROVIDER),
                ("exports", "provider-missing-export.dll", pair.PROVIDER),
                ("machine", "provider-arm64.dll", pair.PROVIDER)):
            with self.subTest(target=target, source=source):
                self.setUp()
                shutil.copyfile(FIXTURES / source, self.dir / target)
                with self.assertRaises(pair.ShapeError) as raised:
                    pair.verify(self.dir, READOBJ)
                self.assertIn(expected, str(raised.exception))


class Boundary(unittest.TestCase):
    """Current capability only. None of these results is RTP.4a support."""

    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.observed = boundary(Path(temporary.name).resolve())
        cls.facts = facts()

    def test_inspection_identifies_both_images(self):
        positive = self.observed["inspection"]["positive"]
        self.assertEqual(positive["exit"], 0)
        app, provider = positive["modules"]
        self.assertEqual((app["file"], app["image_kind"], app["machine"]), (pair.APPLICATION, "exe", "AMD64"))
        self.assertEqual((provider["file"], provider["image_kind"], provider["machine"]), (pair.LIBRARY, "dll", "AMD64"))
        self.assertEqual(int(app["image_base"], 16), int(provider["image_base"], 16))
        self.assertEqual([(i["name"], i["symbols"]) for i in app["imports"]],
                         [(pair.LIBRARY, [{"name": n} for n in pair.EXPORTS]),
                          (pair.PLATFORM[0], [{"name": n} for n in pair.PLATFORM[1]])])
        self.assertFalse(app["relocations"])
        exports = {e["names"][0]: e["rva"] for e in provider["exports"]}
        self.assertEqual(exports, self.facts["provider"]["exports"])
        self.assertFalse(any(e["forwarder"] for e in provider["exports"]))
        self.assertEqual([r["rva"] for r in provider["relocations"] if r["type"] == 10],
                         [self.facts["provider"]["provider_total_ref_rva"]])
        self.assertEqual([(d["name"], d["kind"], d["status"]) for d in positive["dependencies"]],
                         [(pair.LIBRARY, "application", "resolved"), (pair.PLATFORM[0], "windows_system", "external_api")])

    def test_inspection_of_structural_controls(self):
        controls = self.observed["inspection"]
        arm64 = controls["arm64"]
        self.assertEqual((arm64["exit"], arm64["diagnostics"]), (3, ["DLL_ARCH_MISMATCH"]))
        self.assertEqual(arm64["dependencies"][0]["status"], "incompatible")
        # Inspection reads exports and relocations. It binds neither.
        missing = controls["missing-export"]
        self.assertEqual((missing["exit"], missing["dependencies"][0]["status"]), (0, "resolved"))
        self.assertNotIn(["provider_ref"], [e["names"] for e in missing["modules"][1]["exports"]])
        fixed = controls["fixed"]
        self.assertEqual((fixed["exit"], fixed["modules"][1]["relocations"]), (0, []))

    def test_translation_is_rejected_without_publication(self):
        for name, attempt in self.observed["translation"].items():
            with self.subTest(attempt=name):
                self.assertEqual((attempt["exit"], attempt["stdout_bytes"]), (1, 0))
                self.assertTrue(attempt["previous_output_preserved"] and attempt["directory_unchanged"])
                self.assertEqual(attempt["diagnostic"]["schema_version"], 1)
        self.assertEqual(self.observed["translation"]["provider_function"]["diagnostic"]["code"], "ENTRY_DLL")
        # Each first rejection is whatever the current pipeline reaches first. It is recorded
        # rather than prescribed: the DLL as an executable fails at entry selection, and the
        # application must name the provider import.
        self.assertEqual(self.observed["translation"]["provider_executable"]["diagnostic"]["stage"], "entry")
        application = self.observed["translation"]["application_executable"]["diagnostic"]
        self.assertEqual(application["category"], "unsupported")
        self.assertEqual(application["context"].get("import_dll", "").lower(), pair.LIBRARY.lower(),
                         application)


if __name__ == "__main__":
    if MODE == "capture":
        with tempfile.TemporaryDirectory() as workspace:
            observed = boundary(Path(workspace).resolve())
        Path(OUTPUT).write_text(json.dumps(observed, indent=2, sort_keys=True) + "\n")
        print(json.dumps(observed, indent=2, sort_keys=True))
    else:
        unittest.main(argv=[__file__, {"shape": "Shape", "forge": "Boundary"}[MODE]], verbosity=2)
