"""Exercise the pending review document as isolated test input, without installing it."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from propose import HERE, MAIN, PRIOR, ROOT, proposal, q
import test_coverage
import test_memory_dependencies
import test_qualification_evidence

review, document, baseline = proposal()
assert review == json.loads((HERE / "proposal.json").read_bytes())
with tempfile.TemporaryDirectory() as folder:
    data = Path(folder) / "candidate.json"
    ledger = Path(folder) / "ledger.json"
    data.write_text(json.dumps(document))
    ledger.write_text(json.dumps(baseline))
    for source in (MAIN, PRIOR):
        for flags in (["--structural-only"], []):
            command = [sys.executable, "-B", str(ROOT / "tests/differential/qualification.py"),
                       "--associations", str(data), "--baseline", str(ledger), "--format", "json",
                       "--base-ref", source, *flags]
            report = json.loads(subprocess.check_output(command, cwd=ROOT))
            assert len(report["contract_changes_requiring_review"]) == 58
            assert not report["validation_failures"]
            assert all(row["status"] == "unchanged" for row in report["observation_contracts"])
            print(source, report["mode"], "validated", flush=True)
    # Override only these synthetic tests' input locations, never the owners,
    # assertions, comparison logic, qualification outcomes or tracked files.
    read = q.read_json
    fixtures = {q.ASSOCIATIONS: data, q.BASELINE: ledger}
    with (patch.object(q, "read_json", lambda path: read(fixtures.get(path, path))),
          patch.object(test_memory_dependencies, "associations", lambda: deepcopy(document))):
        tests = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromTestCase(cls) for cls in (
            test_coverage.HostedQualificationAcceptanceTests,
            test_qualification_evidence.HostedOrdinaryAssociationTests,
            test_memory_dependencies.ReviewedManagedScope))
        result = unittest.TextTestRunner(verbosity=2).run(tests)
        sys.exit(not result.wasSuccessful())
