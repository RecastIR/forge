import hashlib
import json
from pathlib import Path
import sys
import tempfile
from zipfile import ZipFile

repo = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(repo / 'tests/benchmarks/compilation'))
import summarize
import verify

reports = []
for archive_path in sorted((repo / 'docs/research/compilation-scalability').glob('native-*.zip')):
    with tempfile.TemporaryDirectory() as temporary:
        directory = Path(temporary)
        with ZipFile(archive_path) as archive:
            archive.extractall(directory)
        summary = summarize.summarize(directory)
        verification = verify.verify_capture(directory)
        for name in ('summarizer_sha256', 'validation_producer_sha256'):
            summary.pop(name, None)
        for name in ('history_verifier_sha256', 'validation_producer_sha256'):
            verification.pop(name, None)
        encoded_summary = json.dumps(summary, sort_keys=True, allow_nan=False).encode()
        encoded_verification = json.dumps(verification, sort_keys=True, allow_nan=False).encode()
        reports.append({'archive': archive_path.name,
                        'archive_sha256': hashlib.sha256(archive_path.read_bytes()).hexdigest(),
                        'summary_sha256_excluding_validator_identity': hashlib.sha256(encoded_summary).hexdigest(),
                        'verification_sha256_excluding_validator_identity': hashlib.sha256(encoded_verification).hexdigest(),
                        'status': verification['status'],
                        'expected_workloads': verification['measurement_outcomes']['experiment_inventory']['expected_workloads'],
                        'expected_cells': verification['measurement_outcomes']['experiment_inventory']['expected_cells'],
                        'calibration_cells': verification['measurement_outcomes']['calibration']['cells']})
print(json.dumps(reports, indent=2, sort_keys=True))
