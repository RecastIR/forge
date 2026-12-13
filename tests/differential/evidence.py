"""Identify the native tools and the Windows input publication used by a stage."""
import json
import os
from pathlib import Path
import re
import sys

from caller_tables import recovery_contract
from manifests import unique_keys

sys.path.insert(0, str(Path(__file__).resolve().parent / "reference"))
from artifacts import file_sha256
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "cmake"))
from build_guard import reject_unowned

TOOL_NAMES = ("forge", "recovery_contract", "lift_contract")
SHA256 = re.compile(r"[0-9a-f]{64}")
ARTIFACT_ID = re.compile(r"[1-9][0-9]*")


def lift_contract(forge):
    binary_dir = Path(forge).resolve().parent
    helper = binary_dir / "tests/lift_contract"
    if helper.is_file():
        return helper
    return binary_dir.parent / "tests" / binary_dir.name / "lift_contract"


def native_tools(forge):
    paths = (forge, recovery_contract(forge), lift_contract(forge))
    digests = {}
    for name, path in zip(TOOL_NAMES, paths):
        reject_unowned(path)
        if not path.is_file() or not os.access(path, os.X_OK):
            raise ValueError(f"missing or non-executable {name}: {path}")
        digests[name] = file_sha256(path)
    return digests


def stage_inputs(forge):
    tools = native_tools(forge)
    artifact = os.environ.get("FORGE_DIFF_INPUT_ARTIFACT")
    if os.environ.get("GITHUB_ACTIONS") == "true":
        expected = json.loads(os.environ.get("FORGE_DIFF_TESTED_TOOLS", ""), object_pairs_hook=unique_keys)
        if tools != expected:
            raise ValueError("Forge or contract helper differs from the tested native build")
        if not artifact or not ARTIFACT_ID.fullmatch(artifact):
            raise ValueError("missing or invalid Windows input artifact ID")
    return dict(native_tools=tools, fixture_artifact_id=artifact)


if __name__ == "__main__":
    print(json.dumps(native_tools(Path(sys.argv[1])), separators=(",", ":")))
