"""Negative controls for argv_proof. Mutate only in-memory copies after pin checks."""

import unittest
from unittest.mock import patch

import argv_proof as proof
import getopt_footprint


class Controls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.ends, cls.imports = proof.inventory()
        cls.graph = proof.audit(cls.rows, cls.ends)

    def changed(self, pc, old, new):
        row = self.rows[pc]
        text = row["assembly"]
        self.assertEqual(text.count(old), 1)
        return {**self.rows, pc: {**row, "assembly": text.replace(old, new)}}

    def test_arguments_and_rewind(self):
        for pc, old, new in (
            (0xdaeb, "ebx", "edi"),  # c = b
            (0xddab, "ebx", "esi"),  # use the difference instead of the original index
            (0xde06, "add", "sub"),
            (0xdb05, "eax", "ebx"),  # legal gap, wrong rewind
        ):
            with self.subTest(pc=hex(pc)):
                checks = proof.Checks()
                proof.scan_checks(checks, self.changed(pc, old, new), self.graph)
                with self.assertRaisesRegex(ValueError, "'unsat', 'sat'"):
                    checks.run()

    def test_lost_origins(self):
        for pc, old, new in ((0xde37, "0x3c", "0x38"), (0xdae8, "rbp", "r13")):
            with self.subTest(pc=hex(pc)), self.assertRaisesRegex(ValueError, "untracked operand"):
                proof.scan_checks(proof.Checks(), self.changed(pc, old, new), self.graph)

    def test_coverage(self):
        with self.assertRaisesRegex(ValueError, "alternate scan entry"):
            graph = {**self.graph, 0xdb20: self.graph[0xdb20] + (0xddab,)}
            proof.scan_checks(proof.Checks(), self.rows, graph)
        with self.assertRaisesRegex(ValueError, "later store"):
            proof.main_loop(self.changed(0x42a8, "- 0x1c", "+ 0x20"), self.imports)
        with self.assertRaisesRegex(ValueError, "state writer"):
            row = {**self.rows[0xdf35], "mc_effects": "--"}
            proof.audit({**self.rows, 0xdf35: row}, self.ends)
        with self.assertRaisesRegex(ValueError, "0x131b"):
            proof.audit(self.changed(0x131b, "0x3", "0x2"), self.ends)
        with patch.object(getopt_footprint, "DIGEST", "0" * 64):
            with self.assertRaisesRegex(ValueError, "unexpected A2.1 receipts"):
                proof.inventory()

    def test_cluster_boundary(self):
        for old, new in (("(bvslt y p)", "(bvsle y p)"), ("(bvsle y p)", "(bvslt y p)")):
            with self.subTest(old=old):
                checks = proof.Checks()
                self.assertEqual(checks.script[0].count(old), 1)
                checks.script[0] = checks.script[0].replace(old, new)
                proof.scan_checks(checks, self.rows, self.graph)
                proof.reentry_checks(checks)
                with self.assertRaisesRegex(ValueError, "'unsat', 'sat'"):
                    checks.run()

    def test_solver_output(self):
        for answer in ("", "unknown", "timeout", "sat\nsat"):
            with self.subTest(answer=answer), patch.object(proof.subprocess, "run") as run:
                run.return_value = proof.subprocess.CompletedProcess([], 0, answer, "")
                checks = proof.Checks()
                checks.check("solver", "true")
                with self.assertRaises(ValueError):
                    checks.run()


if __name__ == "__main__":
    unittest.main()
