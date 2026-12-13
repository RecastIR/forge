"""Admission and handoff controls with the real negative runner and synthetic builds."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import differential as diff
import native
import test_native_differential as negative
from build_guard import reject_publication, reject_unowned


class Quarantine(unittest.TestCase):
    def setUp(self):
        self.build = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root = self.build / "differential"
        self.output = self.root / "negative-tests"
        self.enterContext(patch.object(negative, "OUTPUT", self.output))
        self.enterContext(patch.object(diff, "BUILD", self.build))

    def test_selected_and_mandatory(self):
        observed = []

        class Selected(negative.NativeDifferentialTests):
            def test_topology(test):
                projects = native.negative_projects.get()
                with native.scratch(test.tmp) as tmp:
                    for path in (projects.root, Path(tmp)):
                        test.assertTrue(path.is_relative_to(self.root), "unprotected negative scratch")
                        test.assertFalse(path.is_relative_to(self.output))
                        with test.assertRaisesRegex(ValueError, "unsettled"):
                            reject_publication(path)
                        with native.invocation(path, borrow=True) as borrowed:
                            test.assertIs(borrowed, native.current_stop.get())
                            with test.assertRaisesRegex(ValueError, "unsettled"):
                                with native.invocation(path):
                                    test.fail("independent reuse")
                    observed.append(test.tmp)

        selection = unittest.TestSuite([Selected("test_topology")])
        result = unittest.TestResult()
        selection.run(result)
        self.assertEqual(result.failures + result.errors, [], "unprotected negative scratch")
        with patch.object(negative, "NativeDifferentialTests", Selected), \
                patch.object(negative, "mandatory_tests", return_value=["test_topology"]), \
                patch.object(negative, "stage_inputs", return_value={}):
            # No commands in the synthetic test. It cannot certify the suite.
            self.assertEqual(negative.run_mandatory(self.build / "forge"), 1)
        self.assertEqual(len(observed), 2)
        self.assertFalse(any(path.exists() for path in observed))
        reject_unowned(self.root)

    def test_lost_claim_before_launch(self):
        marker = self.root / ".ctest-unsettled"
        with native.invocation(self.root) as stop:
            marker.unlink()
            try:
                with self.assertRaisesRegex(ValueError, "missing differential", msg="reservation verification omitted"):
                    with native.admission():
                        pass
                self.assertTrue(stop.unsettled)
            finally:
                # The omission control must retain the failed claim even if admission is bypassed.
                stop.refuse()
        with self.assertRaisesRegex(ValueError, "unsettled"):
            reject_unowned(self.root)

    def test_retained_after_return(self):
        with native.invocation(self.root) as stop, native.scratch(self.root) as scratch:
            product = Path(scratch) / "pending"
            product.write_bytes(b"partial")
            stop.refuse()
        self.assertTrue((self.root / ".ctest-unsettled").exists(), "quarantine lost")
        self.assertEqual(product.read_bytes(), b"partial")
        for path in (self.root, Path(scratch), product):
            for guard in (reject_unowned, reject_publication):
                with self.assertRaisesRegex(ValueError, "unsettled"):
                    guard(path)
        with self.assertRaisesRegex(ValueError, "unsettled"):
            with native.invocation(Path(scratch)):
                self.fail("admitted unsettled scratch")
        with native.invocation(self.build):
            with self.assertRaisesRegex(ValueError, "unsettled"):
                native.reset_tree(self.root)
        self.assertTrue(product.exists())

    def test_intermediate_transfer_after_peer_refusal(self):
        with native.invocation(self.root) as stop:
            work = self.root / "dest"
            work.mkdir()
            ir = self.root / "a.ll"
            ir.write_bytes(b"IR")
            projects = native.HarnessProjects(self.root / "projects")
            def complete(project, source, harness, slot, *args, **kwargs):
                for path in ("native/tests/lifted.o", "native/bin/differential_workspace"):
                    (slot / path).parent.mkdir(parents=True, exist_ok=True)
                    (slot / path).write_bytes(b"pending")
                project.configured = True
                stop.refuse()
            with patch.object(native.SuiteBuild, "build", complete):
                with self.assertRaisesRegex(ValueError, "unsettled", msg="transferred after refusal"):
                    projects.build(ir, "workspace", work, "debug", "baseline")
            self.assertFalse((work / "native").exists(), "transferred after refusal")
            self.assertFalse(projects.projects)
            self.assertEqual(len(list(projects.root.rglob("lifted.o"))), 1)
            with self.assertRaisesRegex(ValueError, "unsettled"):
                projects.build(ir, "workspace", work, "debug", "baseline")

    def test_foreign_nested_claims_and_acquisition(self):
        for marker in (".ctest-unsettled", ".forge-ctest-managed", "guest-process.active"):
            folder = self.output / "held"
            folder.mkdir(parents=True, exist_ok=True)
            claim = folder / marker
            claim.write_bytes(b"other")
            with self.assertRaisesRegex(ValueError, "unsettled"):
                negative.run_mandatory(self.build / "forge")
            self.assertEqual(claim.read_bytes(), b"other")
            claim.unlink()
        with patch.object(native.os, "fsync", side_effect=OSError("interrupted claim")):
            with self.assertRaisesRegex(OSError, "interrupted claim"):
                with native.invocation(self.root):
                    self.fail("partial acquisition admitted")
        with self.assertRaisesRegex(ValueError, "unsettled"):
            reject_unowned(self.root)


if __name__ == "__main__":
    unittest.main()
