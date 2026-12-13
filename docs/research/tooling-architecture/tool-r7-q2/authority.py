"""Focused authority controls, using exclusively the synthetic kernel."""
import json
import signal
import sys
from unittest.mock import patch

sys.path.insert(0, "tests/differential")
from test_retirement import Kernel
import process_owner as owner
from retirement import replay

k = Kernel()
with patch.object(owner.signal, "getsignal", return_value=signal.SIG_IGN), patch.object(owner, "OwnedProcess") as launch:
    try:
        owner.ProcessOwner(["synthetic"])
    except ValueError as error:
        assert "SIGCHLD" in str(error)
        before = str(error)
    else:
        raise AssertionError("incorrect SIGCHLD accepted")
    launch.assert_not_called()
with k.owned() as child, patch.object(owner.signal, "getsignal", return_value=signal.SIG_IGN):
    failed = child.close("timeout")
    assert not k.actions and child.sealed and k.registry.unsettled
    assert replay(failed)["status"] == "unconfirmed" and not failed["direct_reaped"]
    assert child.close() is failed
print(json.dumps(dict(preflight=before, changed=failed, operations=k.actions), indent=2))
