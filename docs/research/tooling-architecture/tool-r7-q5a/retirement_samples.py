"""Regenerate the IR test inputs from the owner's controlled examples. Test-only."""
import json

import matrix
from origins import DIFF, INT, check, imports, sha
from process import Projection


def generate(folder):
    root = folder / "parent"
    with imports(root, DIFF+"reference"):
        import execution_retirement as retention
        import test_execution_observation as examples
        # Retain the application's address table already fixed by Q5a.
        # No call to a capture, scenario_trace, native observer or test method.
        names = retention.NATIVE_ROOTS
        check(tuple(examples.FIXTURE_ROLES) == names and examples.IMAGE_BASE == matrix.BASE, "fixture scenarios")
        examples.EXPORTS = {**examples.EXPORTS, **{key: int(Projection.address(key), 16) for key in names},
                            "effects": matrix.EFFECTS-matrix.BASE, "payload": matrix.PAYLOAD-matrix.BASE}
        source = INT+"test_execution_observation.py"
        data = dict(source="parent:"+source, sha256=sha((root/source).read_bytes()), exports=examples.EXPORTS,
                    base=examples.IMAGE_BASE, modules={
                        name: {variant: examples.fixture_module(name, optimized=variant == "o2")
                               for variant in ("baseline", "o2")} for name in names})
        return (json.dumps(data, sort_keys=True, indent=2)+"\n").encode()
