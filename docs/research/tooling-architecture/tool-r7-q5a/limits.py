"""One isolated offline Python process. Only serial local Git reads are allowed."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import resource
import signal
import sys
import tempfile
import time

from origins import MIB, check


class LimitExceeded(BaseException):
    """Never misclassify a stopped run as an expected submission refusal."""


class Budget:
    def __init__(self, root):
        self.root = root
        self.start = time.monotonic()
        self.rss = self.disk = self.samples = 0
        self.scan_after = 0
        self.allow_git = True
        self.git_reads = 0

    def audit(self, event, args):
        if event.startswith("socket.") or event in ("os.system", "os.fork", "os.posix_spawn", "os.exec"):
            raise LimitExceeded("offline operation forbidden: " + event)
        if event == "subprocess.Popen":
            executable, argv, _, env = args
            if (not self.allow_git or executable != "git" or argv[1:3] != ["--no-lazy-fetch", "--no-replace-objects"]
                    or argv[3] not in ("show", "ls-tree", "cat-file", "merge-base", "diff", "status",
                                       "rev-parse", "version", "log") or env.get("GIT_ALLOW_PROTOCOL") != ""):
                raise LimitExceeded("nonlocal or unplanned subprocess")
            self.git_reads += 1

    def sample(self, *tick):
        elapsed = time.monotonic() - self.start
        # Darwin reports bytes. One child at a time, including source hydration.
        peak = sum(resource.getrusage(which).ru_maxrss for which in
                   (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN))
        self.rss = max(self.rss, peak)
        self.samples += 1
        if elapsed >= 1740 or self.rss >= 768*MIB:
            raise LimitExceeded("wall/RSS margin")
        if not tick or elapsed >= self.scan_after:
            self.scan_after = float("inf")
            total = 0
            for directory, dirs, files in os.walk(self.root, onerror=fail_walk):
                for name in dirs + files:
                    info = os.lstat(os.path.join(directory, name))
                    total += max(info.st_size, info.st_blocks * 512)
            self.disk = max(self.disk, total)
            if self.disk >= 448*MIB:
                raise LimitExceeded("scratch margin")
            self.scan_after = elapsed + 1

    def metrics(self):
        return dict(seconds=round(time.monotonic()-self.start, 4), samples=self.samples,
                    combined_peak_bound_bytes=self.rss, sampled_scratch_bytes=self.disk,
                    local_git_reads=self.git_reads, python=sys.version.split()[0])


def fail_walk(error):
    raise error


@contextmanager
def monitored(name):
    check(sys.version_info[:3] == (3, 12, 16) and sys.platform == "darwin" and __debug__
          and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode, "Python 3.12.16 -I -B -S")
    os.umask(0o077)
    root = Path(tempfile.mkdtemp(prefix="q5a-", dir="/private/tmp"))
    print(root, file=sys.stderr, flush=True)
    tempfile.tempdir = str(root)
    budget = Budget(root)
    sys.addaudithook(budget.audit)
    signal.signal(signal.SIGALRM, budget.sample)
    signal.setitimer(signal.ITIMER_REAL, 0.25, 0.25)
    complete = False
    try:
        budget.sample()
        yield budget
        budget.sample()
        complete = True
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        report = dict(name=name, complete=complete, **budget.metrics())
        (root / "resources.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
        print(json.dumps(report), file=sys.stderr)
