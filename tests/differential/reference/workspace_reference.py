"""Workspace fixture specialization of the existing native Windows reference owner."""
import argparse
from pathlib import Path
import imul

OPTIONS = dict(manifest_path=imul.SUITE / 'manifests/workspace_checked.json',
               binary='workspace_checked.exe', schema='forge.workspace-windows.v1',
               sources=(*imul.SOURCES, 'tests/differential/reference/workspace_reference.py',
                        'tests/differential/workspace.py'))


def validate(output, binaries, revision, run_id, fixture_artifact_id):
    return imul.validate(output, binaries, revision, run_id, fixture_artifact_id, **OPTIONS)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binaries', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    imul.capture(args.binaries.resolve(), args.output.resolve(), **OPTIONS)
