"""Observe the existing disposable invocation test without changing its verdict."""
import json
import os
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path.cwd()/"tests/integration"))
import test_process_inventory as test

evidence = []


def inspect(frame,event,arg):
    if frame.f_code is not test.policy.validate_output.__code__ or frame.f_back.f_code is not test.policy.results.__code__:
        return None
    observation = frame.f_locals
    if event=="return" and observation.get("preset")=="sanitize" and observation.get("receipt"):
        configured = observation["command"]
        executable,original,argv = json.loads(next(line[11:] for line in observation["output"].splitlines()
                                                  if line.startswith("invocation ")))
        digest = observation["receipt"]["command"]
        evidence.append(dict(configured=configured[0],executable=executable,original=original[0],
                             same_file=os.path.samefile(configured[0],executable),
                             arguments_equal=original[1:]==configured[1:] and argv==configured[2:],
                             matches_configured=test.policy.digest(configured)==digest,
                             matches_executable=test.policy.digest([executable,*original[1:]])==digest))
    return inspect


sys.settrace(inspect)
try:
    result = unittest.TextTestRunner().run(test.CommandInvocation("test_ctest_producer_and_consumer"))
finally:
    sys.settrace(None)
assert evidence and all(r["same_file"] and r["arguments_equal"] and r["matches_executable"]
                        and r["matches_configured"]==result.wasSuccessful() for r in evidence)
print(json.dumps(dict(launcher=sys.executable,passed=result.wasSuccessful(),observations=evidence),indent=1))
