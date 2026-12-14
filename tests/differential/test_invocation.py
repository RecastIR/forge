"""Recompute history digests after substitution. Exercise one reader boundary at a time."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

import differential as diff
from invocation import argv_digest, digest, producer
from negative_plan import validate_negative
from retirement import validate_case, validate_history
from retirement_fixture import negative_suite, ordinary


def rebind(entry):
    facts = entry["invocation"]
    acquisition = entry["cleanup"]["retirement"]["events"][0][2]
    acquisition[1], acquisition[3] = argv_digest(facts["argv"]), digest(facts)


def seal(record):
    record.update(commands_sha256=digest(record["commands"]))
    return record


class Binding(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.record, self.args = ordinary(self.root)
        self.rows = self.record["commands"]
        validate_case(self.record, **self.args)

    def rejected(self, reason):
        with self.assertRaisesRegex(ValueError, reason, msg="accepted " + reason):
            validate_case(seal(self.record), **self.args)

    def test_acquired(self):
        other, _ = ordinary(self.root)
        self.rows[0]["cleanup"] = other["commands"][0]["cleanup"]
        self.rejected("acquired invocation differs")

    def test_acquired_argv(self):
        self.rows[0]["cleanup"]["retirement"]["events"][0][2][1] = "0"*64
        self.rejected("acquired argv differs")

    def test_expected_argv(self):
        self.rows[2]["invocation"]["argv"][6] = "i32()"
        rebind(self.rows[2])
        self.rejected("expected argv for lift")

    def test_case(self):
        other, _ = ordinary(self.root, "unit/y", plan=self.args["plan"])
        self.rows[0] = other["commands"][0]
        self.rejected("case, configuration or variant")

    def test_variant(self):
        self.rows[-1]["cleanup"] = deepcopy(self.rows[5]["cleanup"])
        self.record["variants"]["o2"]["cleanup"] = self.rows[-1]["cleanup"]
        self.rejected("acquired invocation differs")
        self.rows[-1]["invocation"]["variant"] = "baseline"
        rebind(self.rows[-1])
        self.rejected("case, configuration or variant")

    def test_run(self):
        other, _ = ordinary(self.root)
        self.record.update(commands=other["commands"], variants=other["variants"])
        self.rejected("producer identity")

    def test_role(self):
        self.rows[0]["command"] = "analyze"
        self.rejected("command role or test")
        self.rows[0]["command"] = "inspect"
        self.rows[0]["cleanup"] = self.rows[1]["cleanup"]
        self.rejected("acquired invocation differs")

    def test_occurrence(self):
        self.rows[1]["invocation"]["ordinal"] = 0
        rebind(self.rows[1])
        self.rejected("unique command occurrence")

    def test_configuration(self):
        self.rows.pop(3)
        for i, row in enumerate(self.rows):
            row["invocation"]["ordinal"] = i
            rebind(row)
        self.rejected("required command configure")

    def test_graph(self):
        self.rows[4]["invocation"]["inputs"]["configuration"] = "f"*64
        rebind(self.rows[4])
        self.rejected("missing or foreign configuration authority")

    def test_shared(self):
        names = ["unit/x", "unit/y"]
        one, a = ordinary(self.root, names=names)
        two, b = ordinary(self.root, names[1], plan=a["plan"], names=names, previous=digest(one["commands"][3]))
        graphs = {}
        validate_case(one, graphs=graphs, **a)
        validate_case(two, graphs=graphs, **b)
        with self.assertRaisesRegex(ValueError, "required command configure"):
            validate_case(two, graphs={}, **b)
        with self.assertRaisesRegex(ValueError, "required command build"):
            validate_case(one, graphs=graphs, **a)

    def test_completeness(self):
        self.rows.append(deepcopy(self.rows[-1]))
        self.rows[-1]["invocation"]["ordinal"] += 1
        rebind(self.rows[-1])
        self.rejected("unexpected command")
        del self.rows[-2:]
        self.rejected("required command execute")

    def test_workspace(self):
        self.record, self.args = ordinary(self.root, harness="workspace")
        validate_case(self.record, **self.args)
        rows = self.record["commands"]
        control, substitute = [r for r in rows if r["command"] == "workspace-alignment"]
        control["cleanup"] = substitute["cleanup"]
        self.record["variants"]["baseline"]["workspace_controls"]["alignment"] = substitute["cleanup"]
        self.rejected("acquired invocation differs")

    def test_generation(self):
        self.rows[0]["cleanup"]["retirement"]["schema"] = "forge-differential-retirement-v2"
        self.rejected("generation")

    def test_diagnostic(self):
        facts = self.rows[0]["invocation"]
        self.rows[0]["cleanup"] = dict(status="not_applicable", launch="not_started", attempt=digest(facts))
        del self.rows[1:]
        validate_history(seal(self.record), self.args["plan"], diagnostic=True)
        self.rejected("non-launch disposition")
        self.rows[0]["cleanup"].pop("attempt")
        with self.assertRaisesRegex(ValueError, "non-launch disposition"):
            validate_history(seal(self.record), self.args["plan"], diagnostic=True)

    def test_negative(self):
        helpers = self.root / "tests"
        helpers.mkdir()
        forge = self.root / "forge"
        for path in (forge, helpers / "recovery_contract", helpers / "lift_contract"):
            path.write_text(path.name)
            path.chmod(0o700)
        folder = self.root / "negative"
        report = negative_suite(folder, forge, "fresh", "10")
        names = [entry["name"] for entry in report["tests"]]
        validate_negative(report, names, folder)
        first = report["tests"][0]
        row = first["commands"][0]
        row["invocation"]["test"] = names[1]
        rebind(row)
        seal(first)
        with self.assertRaisesRegex(ValueError, "command role or test"):
            validate_negative(report, names, folder)

    def test_campaign(self):
        from campaign_execution import batch_inputs, validate_batch_invocation
        from invocation import History, scope
        from retirement_fixture import emit
        plan = producer("campaign", self.root)
        config = "forge-linux-o2"
        exe = self.root / "case.O2"
        records = History(None)
        before = dict(sha256="c"*64, size=1)
        with scope(producer=plan, fixture="id", config=config, variant="o2"):
            cleanup = emit(records, "batch", [exe], inputs=batch_inputs(before, b"1 2\n", 0))
        batch = dict(cleanup=cleanup, invocation=records[0]["invocation"], executable=str(exe),
                     executable_before=before, stdin="1 2\n", first_index=0)
        validate_batch_invocation(batch, plan, "id", config, exe, True)
        for changes in (dict(first_index=1), dict(stdin="2 1\n")):
            with self.assertRaisesRegex(ValueError, "input binding"):
                validate_batch_invocation(dict(batch, **changes), plan, "id", config, exe, True)
        with self.assertRaisesRegex(ValueError, "case, configuration or variant"):
            validate_batch_invocation(batch, plan, "id", "forge-linux-baseline", exe, True)


if __name__ == "__main__":
    unittest.main()
