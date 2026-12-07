"""Windows- and Wine-free checks of the provider-pair reference harness."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import provider_pair as harness

BASE = 0x140000000
PROVIDER = 0x7ff6a0000000
FACTS = {
    "preferred_base": "0x140000000",
    "application": {"entry_rva": "0x1000", "size_of_image": "0x5000"},
    "provider": {"size_of_image": "0x5000", "exports": {"provider_add": "0x1000", "provider_ref": "0x100c",
                                                        "provider_self": "0x1014", "provider_total": "0x3008"}},
    "controls": {"provider-decoy-pointer.dll": {"target_rva": "0x300c"},
                 "provider-decoy-self.dll": {"target_rva": "0x101c"}},
}


def line(app, total, ref, add, self):
    return (f"provider-pair/1 app={app:016x} total={total:016x} ref={ref:016x} add={add:016x} "
            f"self={self:016x}\n").encode()


def addresses(provider=PROVIDER, ref=0x3008, self=0x1000):
    return line(BASE + 0x1000, provider + 0x3008, provider + ref, provider + 0x1000, provider + self)


STORAGE = b"provider-pair/1 sum=0000002a read=0000002a\n"


def row(name, stdout, status, loader_bases=(BASE, PROVIDER)):
    output = harness.parse_output(stdout)
    provider = harness.CASES[name][0]
    relations = harness.relations(output, FACTS, provider)
    modules = [dict(event="load", base=base, path=f"C:\\stage\\{file}")
               for base, file in zip(loader_bases, (harness.APPLICATION, harness.LIBRARY))]
    case = dict(kind=harness.CASES[name][1],
                plain=dict(status=hex(status), observation_written=output["address"] is not None,
                           storage=output["storage"], stderr=dict(bytes=0), malformed_output=output["malformed"],
                           wine_stub=None),
                relations=relations,
                loader=dict(status=hex(status), relations=relations,
                            agreement=harness.loader_agreement(dict(modules=modules),
                                                               output if output["address"] else None, FACTS)))
    return harness.contract(case)


class Output(unittest.TestCase):
    def test_complete_and_partial_outputs(self):
        complete = harness.parse_output(addresses() + STORAGE)
        self.assertEqual(complete["address"]["ref"], PROVIDER + 0x3008)
        self.assertEqual(complete["storage"], dict(sum=42, read=42))
        self.assertIsNone(harness.parse_output(addresses())["storage"])
        self.assertEqual(harness.parse_output(b""), dict(address=None, storage=None, malformed=False))

    def test_malformed_outputs(self):
        for stdout in (STORAGE, addresses() + b"x", addresses().upper(), addresses()[:-1], addresses() + STORAGE * 2):
            with self.subTest(stdout=stdout):
                self.assertTrue(harness.parse_output(stdout)["malformed"])


class Requirements(unittest.TestCase):
    def test_reference_outcomes_pass(self):
        self.assertEqual(harness.requirements("positive", row("positive", addresses() + STORAGE, 42)), [])
        self.assertEqual(harness.requirements("decoy-pointer", row("decoy-pointer", addresses(ref=0x300c), 10)), [])
        self.assertEqual(harness.requirements("decoy-self", row("decoy-self", addresses(self=0x101c), 11)), [])
        self.assertEqual(harness.requirements("arm64", row("arm64", b"", 0xc000007b, ())), [])

    def test_relations_use_independent_mechanisms(self):
        relations = harness.relations(harness.parse_output(addresses()), FACTS, harness.LIBRARY)
        self.assertEqual(set(relations["provider_bases"].values()), {hex(PROVIDER)})
        self.assertTrue(relations["provider_rebased"] and relations["images_disjoint"])
        # A pointer that was not relocated keeps its preferred-base value.
        stale = harness.relations(harness.parse_output(line(BASE + 0x1000, PROVIDER + 0x3008, BASE + 0x3008,
                                                            PROVIDER + 0x1000, PROVIDER + 0x1000)),
                                  FACTS, harness.LIBRARY)
        self.assertFalse(stale["provider_bases_agree"] or stale["relocated_pointer_is_import_data"])

    def test_defects_are_reported(self):
        defects = {
            "positive": [row("positive", addresses() + b"provider-pair/1 sum=0000002a read=00000028\n", 13),
                         row("positive", addresses(provider=BASE) + STORAGE, 42, (BASE, BASE)),
                         row("positive", addresses() + STORAGE, 42, (BASE, PROVIDER + 0x10000)),
                         row("positive", addresses(ref=0x300c) + STORAGE, 42)],
            "decoy-pointer": [row("decoy-pointer", addresses(ref=0x300c) + STORAGE, 10),
                              row("decoy-pointer", addresses(), 42)],
            "decoy-self": [row("decoy-self", addresses(self=0x1000), 11)],
            "missing-export": [row("missing-export", addresses() + STORAGE, 42)],
        }
        for name, rows in defects.items():
            for observed in rows:
                with self.subTest(case=name, observed=observed):
                    self.assertTrue(harness.requirements(name, observed))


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
