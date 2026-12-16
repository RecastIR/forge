"""Small bounded wire primitives. No paths from a submission reach a host tool."""
from contextlib import contextmanager
import errno
import json
import os
from pathlib import Path
import re
import stat

from origins import MIB, encode, sha


class Rejected(Exception):
    """The first invalid rule for this occurrence, independent of producer counts."""
    def __init__(self, rule, occurrence, expected=None, observed=None):
        super().__init__(rule, occurrence)
        self.record = dict(rule=rule, occurrence=occurrence, expected=compact(expected), observed=compact(observed))


def compact(value):
    if isinstance(value, bytes):
        return dict(bytes=len(value), sha256=sha(value))
    try:
        if len(encode(value)) <= 256:
            return value
        return dict(sha256=sha(encode(value)))
    except (TypeError, ValueError, RecursionError):
        return "invalid"


def require(ok, rule, rid, expected=None, observed=None):
    if not ok:
        raise Rejected(rule, rid, expected, observed)


def equal(expected, actual, rule, rid):
    # Python considers true == 1. The wire does not.
    if isinstance(expected, bytes):
        require(expected == actual, rule, rid, expected, actual)
    else:
        require(encode(expected) == encode(actual), rule, rid, expected, actual)


def fields(record, keys, rule, rid):
    require(type(record) is dict and record.keys() == set(keys), rule, rid, sorted(keys),
            sorted(record) if type(record) is dict else type(record).__name__)


def digest(value, rid):
    require(type(value) is str and re.fullmatch("[0-9a-f]{64}", value), "digest.syntax", rid)
    return value


def parse(raw, rid):
    def unique(pairs):
        out = {}
        for key, value in pairs:
            require(key not in out, "json.duplicate", rid)
            out[key] = value
        return out

    def finite(value):
        raise Rejected("json.number", rid)

    try:
        doc = json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=finite)
        require(encode(doc) == raw, "json.canonical", rid)
        return doc
    except (ValueError, RecursionError, OverflowError) as error:
        raise Rejected("json.invalid", rid) from error


def relative(path, rid):
    require(type(path) is str and 0 < len(path) <= 1024 and "\\" not in path and "\0" not in path and
            all(0 < len(p) <= 255 and p not in (".", "..") for p in path.split("/")) and
            len(path.split("/")) <= 32 and ":" not in path, "file.path", rid)
    return path


def signature(info):
    return (info.st_dev, info.st_ino, info.st_nlink, info.st_mtime_ns, info.st_ctime_ns, info.st_size)


@contextmanager
def directory(parent, name, rid):
    try:
        fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
    except OSError as error:
        raise Rejected("file.missing" if isinstance(error, FileNotFoundError) else "file.alias", rid) from error
    try:
        yield fd
    finally:
        os.close(fd)


@contextmanager
def descend(parent, parts, rid):
    if not parts:
        yield parent
        return
    with directory(parent, parts[0], rid) as child:
        with descend(child, parts[1:], rid) as target:
            yield target


@contextmanager
def bundle(path):
    """The operator supplies a private absolute root. Pin it once with no symlink components."""
    path = Path(path)
    require(path.is_absolute() and ".." not in path.parts and 1 < len(path.parts) <= 64, "file.path", "root")
    try:
        with descend(None, path.parts, "root") as fd:
            yield Root(fd)
    except OSError as error:
        if error.errno not in (errno.ENOENT, errno.EACCES, errno.ENOTDIR, errno.EISDIR,
                               errno.ELOOP, errno.ENAMETOOLONG):
            raise
        raise Rejected("file.unreadable", "root") from error


class Root:
    def __init__(self, fd):
        self.fd = fd
        self.seen = {}
        self.total = 0

    def read(self, path, rid, limit=4*MIB):
        parts = relative(path, rid).split("/")
        with descend(self.fd, parts[:-1], rid) as folder:
            try:
                info = os.stat(parts[-1], dir_fd=folder, follow_symlinks=False)
            except FileNotFoundError as error:
                raise Rejected("file.missing", rid, path) from error
            require(not stat.S_ISLNK(info.st_mode), "file.alias", rid)
            require(stat.S_ISREG(info.st_mode), "file.type", rid)
            require(info.st_nlink == 1, "file.alias", rid)
            require(info.st_size <= limit, "file.bound", rid)
            self.total += info.st_size
            require(self.total <= 96*MIB, "bundle.bound", rid)
            fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=folder)
            with os.fdopen(fd, "rb") as stream:
                require(signature(os.fstat(fd)) == signature(info), "file.changed", rid)
                raw = stream.read(info.st_size+1)
                require(len(raw) == info.st_size and signature(os.fstat(fd)) == signature(info), "file.changed", rid)
            self.seen[path] = signature(info)
            return raw

    def require_absent(self, path, rid):
        """Attribute even an unlisted file to its blocked owner before the final directory audit."""
        parts = relative(path, rid).split("/")
        try:
            with descend(self.fd, parts[:-1], rid) as folder:
                try:
                    os.stat(parts[-1], dir_fd=folder, follow_symlinks=False)
                except FileNotFoundError:
                    return
        except Rejected as error:
            if error.record["rule"] == "file.missing":
                return
            raise
        raise Rejected("file.blocked", rid, None, path)

    def finish(self):
        """Also reject case aliases, extra directories and changes during readback."""
        prefixes = {str(parent) for path in self.seen for parent in Path(path).parents}
        remaining = dict(self.seen)

        def visit(directory_fd, prefix):
            with os.scandir(directory_fd) as entries:
                names = []
                for item in entries:
                    require(len(names) <= 16000, "bundle.entries", "root")
                    names.append(item.name)
            for name in sorted(names):
                path = prefix + name
                if path in prefixes:
                    with directory(directory_fd, name, path) as fd:
                        visit(fd, path + "/")
                else:
                    require(path in remaining, "file.extra", path)
                    info = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
                    require(remaining.pop(path) == signature(info), "file.changed", path)

        visit(self.fd, "")
        require(not remaining, "file.missing", min(remaining, default="root"))
