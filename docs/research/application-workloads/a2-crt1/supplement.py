"""Prepare only the two mixed-input selectors for review. Never modify or launch a producer."""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "stage1"))
import verify


def prepare():
    verify.producer()
    sys.path.insert(0, str(verify.ROOT / "tests/differential/reference/stricmp"))
    import corpus
    good = corpus.window(b"Ab\0")
    rows = (corpus.Case("null-left-guard-right", good, good, 255, 16),
            corpus.Case("guard-left-null-right", good, good, 16, 255))
    # Replace the optional handler group positions in a *future* expanded corpus.
    # A new producer, ledger, launch and decoder review are required for such a run.
    first = corpus.HANDLER
    inputs = [dict(name=row.name, group=i, selector=chr(65 + i), index=len(corpus.VALID) + i - 3,
                   first=row.first, second=row.second, left=row.left.hex(), right=row.right.hex(),
                   alias=row.alias, readonly=row.readonly) for i, row in enumerate(rows, first)]
    return dict(staged_only=True, original_probe=verify.PROBE,
                original_header=sha256(corpus.header().encode()).hexdigest(), inputs=inputs)


if __name__ == "__main__":
    print(json.dumps(prepare(), indent=2))
