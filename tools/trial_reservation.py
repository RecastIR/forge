"""Trial-local application of the ordinary Forge configuration lock and R7 claims."""
from contextlib import ExitStack, contextmanager
import fcntl
import os
import secrets
import stat

from build_guard import MARKERS, reject_unowned


@contextmanager
def locked(*directories):
    with ExitStack() as stack:
        for directory in directories:
            reject_unowned(directory)
            fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            stack.callback(os.close, fd)
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if not os.path.samestat(os.fstat(fd), directory.lstat()):
                raise ValueError("replaced qualification directory")
            reject_unowned(directory)
        yield


def vacant(path):
    try:
        path.lstat()
    except FileNotFoundError:
        return
    raise ValueError(f"unsettled or managed path: {path}")


class Reservation:
    """No automatic unlink on unwind. A dead owner leaves both roots protected."""
    def __init__(self, build, evidence):
        self.token = secrets.token_hex(32).encode()
        self.claims = []
        for directory in (build, evidence):
            reject_unowned(directory)
            path = directory / ".ctest-unsettled"
            with path.open("xb") as stream:
                stream.write(self.token)
                stream.flush()
                os.fsync(stream.fileno())
                self.claims.append((path, directory.stat(), os.fstat(stream.fileno())))

    def verify(self):
        for path, directory, initial in self.claims:
            reject_unowned(path.parent.parent)
            actual = path.lstat()
            if (not os.path.samestat(directory, path.parent.lstat()) or not os.path.samestat(initial, actual)
                    or not stat.S_ISREG(actual.st_mode) or actual.st_nlink != 1 or path.read_bytes() != self.token):
                raise ValueError("changed trial reservation")
            for marker in MARKERS:
                if marker != path.name:
                    vacant(path.parent / marker)

    def release(self):
        self.verify()
        for path, _, _ in reversed(self.claims):
            path.unlink()
        self.claims.clear()
