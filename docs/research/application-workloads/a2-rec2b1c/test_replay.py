"""Mutation controls on the published data. No CTest, compilation or guest runs."""
from copy import deepcopy
import json
import unittest
from xml.etree import ElementTree

import verify as v


class Diagnostics(unittest.TestCase):
    def setUp(self):
        self.slot = "dev-probe"
        self.rows = v.opened(v.RAW / (self.slot + ".jsonl"))
        self.guests = [row for row in self.rows if row.get("native")]

    def reject(self, reason):
        with self.assertRaisesRegex(ValueError, reason):
            v.focus(self.slot, self.rows, set())

    def test_missing_method(self):
        self.rows[0]["method"] = "Console.test_crt_puts"
        self.reject("subject")

    def test_incomplete(self):
        del self.rows[1:3]
        self.reject("completion")

    def test_duplicate(self):
        self.guests[1]["observation"] = self.guests[0]["observation"]
        self.reject("duplicate")

    def test_foreign_revision(self):
        self.rows[0]["subject"] = v.MAIN
        self.reject("subject")

    def test_foreign_adapter(self):
        self.rows[0]["adapter_sha256"] = "0"*64
        self.reject("probe source")

    def test_wrong_interpreter(self):
        self.rows[0]["interpreter"] = "/bin/python3"
        self.reject("configuration")

    def test_foreign_product(self):
        self.rows[0]["products"]["forge"] = "0"*64
        self.reject("product")

    def test_fixture(self):
        self.rows[2]["pe"] = "0"*64
        self.reject("ordered command")

    def test_executable(self):
        self.guests[1]["executable_sha256"] = self.guests[0]["executable_sha256"]
        self.reject("publication identity")

    def test_truncated_output(self):
        self.guests[1]["stdout_hex"] = self.guests[1]["stdout_hex"][:-2]
        self.reject("guest bytes")

    def test_unobserved_output(self):
        event = next(e for e in self.guests[0]["events"] if e[1] == "read" and e[3])
        event[3] -= 1
        self.reject("byte count")

    def test_exit(self):
        self.guests[0]["exit"] = 77
        self.reject("ordered command")

    def test_status(self):
        self.guests[0]["events"][-3][2] = -9
        self.reject("status")

    def test_missing_close(self):
        self.guests[0]["events"].pop()
        self.reject("landmarks")

    def test_reordered_events(self):
        self.guests[0]["events"][0][0] = self.guests[0]["end"]
        self.reject("timeline")

    def test_deadline(self):
        self.guests[0]["timeout"] = 11
        self.reject("timeout")

    def test_no_terminal(self):
        self.rows[-1]["complete"] = False
        self.reject("completion")


class FailedCohort(unittest.TestCase):
    def setUp(self):
        self.tests = json.loads(v.unpack("dev.inventory.json").replace("$", "/redacted/"))["tests"]
        self.xml = ElementTree.fromstring(v.unpack("dev.xml"))

    def test_incomplete_inventory(self):
        self.tests.pop()
        with self.assertRaisesRegex(ValueError, "inventory"):
            v.cohort(self.tests, self.xml)

    def test_configuration(self):
        next(t for t in self.tests if t["name"] == "native_console")["config"] = "Release"
        with self.assertRaisesRegex(ValueError, "configuration"):
            v.cohort(self.tests, self.xml)

    def test_missing_method(self):
        output = self.xml.find("testcase[@name='native_console']/system-out")
        output.text = output.text.split("\n", 1)[1]
        with self.assertRaisesRegex(ValueError, "method prefix"):
            v.cohort(self.tests, self.xml)

    def test_duplicate_sibling(self):
        self.xml.append(deepcopy(self.xml.find("testcase")))
        with self.assertRaisesRegex(ValueError, "subset"):
            v.cohort(self.tests, self.xml)

    def test_cannot_relabel_timeout(self):
        self.xml.find("testcase[@name='guest_image']").set("status", "run")
        with self.assertRaisesRegex(ValueError, "watchdog"):
            v.cohort(self.tests, self.xml)

    def test_diagnostic_cannot_qualify(self):
        cases = self.xml.findall("testcase")
        for names in (v.native_oracles.REQUIRED, v.native_oracles.RELEASE_REQUIRED):
            missing = v.native_oracles.missing_oracles(cases, names)
            self.assertEqual(set(missing), set(names)-{"fixtures"})


if __name__ == "__main__":
    unittest.main()
