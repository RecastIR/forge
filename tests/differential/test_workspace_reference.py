"""Synthetic producer/retirement controls for the existing Windows reference boundary."""
import copy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent / 'reference'))
import imul
import workspace_reference as owner
import test_imul_reference as reference_fixture


class WorkspaceReference(unittest.TestCase):
    def setUp(self):
        # Reuse the existing synthetic Job lifecycle fixture, replacing its case-owned inputs.
        fixture = reference_fixture.NativeImulReference()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.fixture = fixture
        self.receipt = copy.deepcopy(fixture.receipt)
        options = owner.OPTIONS
        manifest = imul.read(options['manifest_path'])
        self.receipt.update(schema=options['schema'], args=[],
                            manifest_sha256=imul.sha(options['manifest_path']),
                            sources={p: imul.sha(imul.ROOT / p) for p in options['sources']})
        for config, row in self.receipt['configurations'].items():
            folder = fixture.inputs / config
            (folder / options['binary']).write_bytes(('synthetic workspace ' + config).encode())
            row['inputs'] = imul.inputs(folder, binary=options['binary'])
            row['lifecycle']['command'] = ['C:/fixtures/' + options['binary']]
            for stream in ('stdout', 'stderr'):
                data = manifest['expected'][stream].encode()
                (fixture.output / f'{config}.{stream}').write_bytes(data)
                row['lifecycle']['streams'][stream].update(imul.lifecycle.digest(data))

    def validate(self, receipt=None):
        f = self.fixture
        (f.output / 'receipt.json').write_text(json.dumps(receipt or self.receipt))
        return owner.validate(f.output, f.inputs, f.revision, f.run_id, f.artifact)

    def test_producer_and_cleanup(self):
        self.assertEqual(set(self.validate()), {'debug', 'release'})
        for field in ('revision', 'run_id', 'fixture_artifact_id', 'manifest_sha256', 'sources'):
            changed = copy.deepcopy(self.receipt)
            changed[field] = 'wrong'
            with self.assertRaises(ValueError):
                self.validate(changed)
        changed = copy.deepcopy(self.receipt)
        changed['configurations']['debug']['lifecycle']['process_terminated'] = False
        with self.assertRaises(ValueError):
            self.validate(changed)

    def test_stream_and_join(self):
        import coverage_report
        f = self.fixture
        self.validate()
        needs = {'windows-integer-reference': {'result': 'success', 'outputs': {
            'workspace_reference_outcome': 'success', 'workspace_evidence_run_id': f.run_id,
            'workspace_reference_artifact_id': '789'}},
            'windows-fixtures': {'outputs': {'fixture_artifact_id': f.artifact}}}
        report = dict(run_id=f.run_id, revision=f.revision, gate='passed', errors=[],
                      qualification_outcomes=[], cases=[dict(fixture_id='workspace/checked', config=c,
                      binary_sha256=imul.sha(f.inputs / c / 'workspace_checked.exe')) for c in ('debug', 'release')])
        coverage_report.workspace_windows_reference(report, json.dumps(needs), f.output, f.inputs)
        self.assertEqual(report['gate'], 'passed')
        report['cases'][0]['binary_sha256'] = 'f' * 64
        coverage_report.workspace_windows_reference(report, json.dumps(needs), f.output, f.inputs)
        self.assertEqual(report['gate'], 'failed')
        data = (f.output / 'debug.stdout').read_bytes()[:-1]
        (f.output / 'debug.stdout').write_bytes(data)
        self.receipt['configurations']['debug']['lifecycle']['streams']['stdout'].update(imul.lifecycle.digest(data))
        with self.assertRaisesRegex(ValueError, 'defined observation mismatch'):
            self.validate()


if __name__ == '__main__':
    unittest.main()
