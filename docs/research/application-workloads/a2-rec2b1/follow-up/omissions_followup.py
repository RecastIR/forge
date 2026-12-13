"""Run the eight reviewed substitutions and independent activation regressions."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import omissions as suite

suite.TEMP = suite.DEV.parent / "tmp" / "omissions"
suite.CHANGES.update({
    "activation": (suite.CFG, "propagateFrame(entry, &call);", "(void)call;"),
    "join": (suite.CFG, "else if (step.frameDepth && step.frameDepth != frameAfter(from))",
             "else if (!classifying && step.frameDepth && step.frameDepth != frameAfter(from))"),
    "resume": (suite.CFG, "mergeFrame(call, call.next);", "(void)call;"),
    "restore": (suite.CFG, "mergeFrame(s, target);", "if (s.flow != Flow::Conditional) mergeFrame(s, target);"),
    "loss": (suite.CFG, "propagateFrame(found->second, nullptr);", "(void)source;"),
})
suite.FAILURES.update({
    "activation": "activation failed to recover a compatible prefix",
    "join": "activation ignored a conflicting earlier predecessor",
    "resume": "late frame evidence did not revoke saved proof",
    "restore": "late frame evidence did not revoke saved proof",
    "loss": "late frame evidence did not revoke saved proof",
})
if __name__ == "__main__":
    suite.main()
