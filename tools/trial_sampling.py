"""Single-threaded resource sampling and family observations for Darwin CTest trials."""
from collections import defaultdict, deque
import ctypes
import errno
import gzip
import hashlib
import json
import subprocess
import tempfile
import time

PS = ["/bin/ps", "-ww", "-axo", "pid=,ppid=,pgid=,rss="]
MEMORY = {"vm_stat": ["/usr/bin/vm_stat"], "swap_usage": ["/usr/sbin/sysctl", "-n", "vm.swapusage"]}
ERRORS = (OSError, ValueError, RuntimeError, subprocess.SubprocessError)


def process_table(text):
    processes = {}
    for line in text.splitlines():
        pid, parent, group, rss = map(int, line.split())
        if pid in processes or rss < 0:
            raise ValueError("ambiguous process table")
        processes[pid] = dict(pid=pid, parent=parent, group=group, rss_kib=rss)
    return processes


def identity(pid):
    # proc_bsdinfo, Darwin sys/proc_info.h. Never a signal authorization.
    info = (ctypes.c_uint32 * 34)()
    query = ctypes.CDLL("/usr/lib/libproc.dylib", use_errno=True).proc_pidinfo
    query.argtypes = (ctypes.c_int, ctypes.c_int, ctypes.c_uint64, ctypes.c_void_p, ctypes.c_int)
    ctypes.set_errno(0)
    size = query(pid, 3, 0, info, ctypes.sizeof(info))
    if size == 0 and ctypes.get_errno() == errno.ESRCH:
        return None
    if size != ctypes.sizeof(info) or info[3] != pid:
        raise OSError(ctypes.get_errno(), "unavailable process identity")
    return (info[25], *ctypes.cast(info, ctypes.POINTER(ctypes.c_uint64))[15:17])


def lookup(pid):
    try:
        value = identity(pid)
        if value is not None and (value[0] <= 0 or value[1] <= 0 or not 0 <= value[2] < 1_000_000):
            raise ValueError("invalid Darwin identity")
        return value
    except ERRORS as error:
        return f"{type(error).__name__}: {error}"


def closure(children, seeds):
    members = set(seeds)
    queue = deque(members)
    while queue:
        for pid in children.get(queue.popleft(), ()):
            if pid not in members:
                members.add(pid)
                queue.append(pid)
    return members


def process_family(root, table, outside, attempt):
    # First reserve every possible descendant, including siblings of a failed
    # lookup. A provisional entry can inhibit clearance but cannot seed RSS.
    group = {pid for pid, row in table.items() if row["group"] == root}
    children = defaultdict(list)
    for pid, row in table.items():
        children[row["parent"]].append(pid)
    candidates = closure(children, group | (outside.keys() & table.keys()))
    rows = attempt["rows"]
    for pid in sorted(candidates):
        row = table[pid]
        rows.append({key: row[key] for key in ("pid", "parent", "group", "rss_kib")})
        if pid not in group:
            outside.setdefault(pid, None)

    verified = {}
    seeds = set(group)
    failed = root not in group
    attempt["lookups"] = [[pid, "not_attempted"] for pid in sorted(outside)]
    for observation in attempt["lookups"]:
        pid = observation[0]
        observation[1] = value = lookup(pid)
        if value is None:
            del outside[pid]
            failed |= pid in table
        elif (isinstance(value, str) or pid not in table or table[pid]["group"] != value[0]
              or outside[pid] is not None and outside[pid] != value):
            failed = True
        else:
            verified[pid] = value
            if outside[pid] == value:
                seeds.add(pid)

    # A child of an unverified retained PID needs a real path from a seed.
    # An otherwise valid branch still establishes continuity on a failed tick.
    reached = closure(children, seeds)
    for pid in reached & verified.keys():
        outside[pid] = verified[pid]
    if failed or candidates != reached:
        raise ValueError("missing leader or ambiguous family identity")


class Probe:
    """Only the fixed system utility has a Popen. No pipes or child callbacks."""
    def __init__(self, command):
        self.end = time.monotonic() + 4
        self.output = tempfile.TemporaryFile()
        try:
            self.process = subprocess.Popen(command, stdout=self.output, stderr=subprocess.STDOUT)
        except BaseException:
            self.output.close()
            raise

    def poll(self):
        code = self.process.poll()
        if code is None:
            if time.monotonic() >= self.end:
                raise TimeoutError("resource probe exceeded four seconds")
            return None
        self.output.seek(0)
        text = self.output.read().decode(errors="replace").strip()
        if code != 0 or not text:
            raise ValueError(f"probe exit {code}, empty output={not text}")
        return text

    def close(self):
        try:
            if self.process.poll() is None:
                self.process.kill()
                self.process.wait(timeout=max(0, self.end - time.monotonic()))
        finally:
            self.output.close()


class Sampler:
    def __init__(self, path, binding):
        self.path, self.binding = path, binding
        self.trace = self.probe = self.pending = None
        self.outside = {}
        self.errors = []
        self.next_memory = self.next_sample = self.attempts = 0
        self.stopped = False
        self.data = dict(process_samples=0, peak_rss={"rss_kib": 0}, sample_errors=self.errors,
                         shutdown_ns=0, trace_closed=False, observers_closed=True, family_clear=False)

    def launch(self, name, records):
        self.kind = name
        self.record = records[name] = dict(code=None, file_closed=None, shutdown_error=None, error=None, output=None)
        try:
            self.probe = Probe(PS if name == "process" else MEMORY[name])
        except ERRORS as error:
            self.record["error"] = f"start: {error}"
            raise

    def close_probe(self, error=None):
        probe, self.probe = self.probe, None
        if probe is None:
            return
        if error is not None:
            self.record["error"] = f"probe: {error}"
        try:
            probe.close()
        except ERRORS as failure:
            self.record["shutdown_error"] = f"shutdown: {failure}"
        self.record.update(code=probe.process.returncode, file_closed=probe.output.closed)
        if self.record["shutdown_error"] or probe.process.returncode is None or not probe.output.closed:
            self.data["observers_closed"] = False

    def memory(self, field):
        snapshot = self.data[field] = {}
        for name in MEMORY:
            try:
                self.launch(name, snapshot)
                while (result := self.probe.poll()) is None:
                    time.sleep(.01)
                self.record["output"] = result
            except ERRORS as error:
                self.close_probe(error)
            finally:
                self.close_probe()
            if error := self.record["error"] or self.record["shutdown_error"]:
                self.errors.append(f"{field}.{name}: {error}")
        if field == "memory_after":
            self.data["resource_measurement_complete"] = (
                self.data["trace_closed"] and self.data["observers_closed"] and not self.errors
                and self.data["peak_rss"]["rss_kib"] > 0)

    def write(self, row):
        self.trace.write(json.dumps(row, separators=(",", ":"), allow_nan=False) + "\n")

    def start(self, pid, started):
        self.root, self.started = pid, started
        header = dict(self.binding, pid=pid)
        self.trial = hashlib.sha256(json.dumps(header, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        self.trace = gzip.open(self.path, "xt", encoding="utf-8")
        self.write(header)
        self.tick()

    def finish(self, status, error=None):
        attempt = self.pending
        attempt.update(status=status, error=error, end_ns=time.monotonic_ns() - self.started)
        if error:
            self.errors.append(error)
        if status == "complete":
            rss = sum(row["rss_kib"] for row in attempt["rows"])
            attempt["rss_kib"] = rss
            if rss > self.data["peak_rss"]["rss_kib"]:
                self.data["peak_rss"] = dict(rss_kib=rss, attempt=self.attempts)
            self.data["process_samples"] += 1
        self.pending = None
        self.write(attempt)

    def tick(self):
        if self.stopped:
            raise RuntimeError("observation after sampler stop")
        if not self.data["observers_closed"]:
            return
        now = time.monotonic_ns()
        try:
            if self.probe is None:
                if now < self.next_sample:
                    return
                self.attempts += 1
                self.pending = dict(trial=self.trial, id=self.attempts, start_ns=now - self.started, ns=None,
                                    rows=[], lookups=[], probes={})
                self.next_sample = now + 250_000_000
                self.launch("process", self.pending["probes"])
                return
            result = self.probe.poll()
            if result is None:
                return
            self.close_probe()
            if self.kind == "process":
                try:
                    table = process_table(result)
                except ValueError as error:
                    self.record["error"] = f"process table: {error}"
                    raise
                self.pending["ns"] = now - self.started
                process_family(self.root, table, self.outside, self.pending)
                if self.data["observers_closed"] and now >= self.next_memory:
                    self.next_memory = now + 10_000_000_000
                    self.launch("vm_stat", self.pending["probes"])
                    return
            else:
                self.record["output"] = result
                if self.data["observers_closed"] and self.kind == "vm_stat":
                    self.launch("swap_usage", self.pending["probes"])
                    return
            if not self.data["observers_closed"]:
                raise RuntimeError("observer shutdown failed")
        except ERRORS as error:
            self.close_probe(error)
            self.finish("failed", f"{self.kind}: {error}")
            return
        self.finish("complete")

    def stop(self):
        if self.stopped:
            return
        self.stopped = True
        start = time.monotonic_ns()
        in_flight = self.probe is not None
        self.close_probe()
        if self.trace is not None:
            try:
                if self.pending is not None:
                    if in_flight and self.data["observers_closed"]:
                        self.finish("execution_ended")
                    else:
                        self.finish("failed", f"{self.kind}: interrupted or unclosed observer")
                final = []
                for pid in sorted(self.outside):
                    value = lookup(pid)
                    final.append([pid, value])
                    if value is None:
                        del self.outside[pid]
                self.write(dict(trial=self.trial, final=final, ns=time.monotonic_ns() - self.started))
                self.trace.close()
                self.data["trace_closed"] = True
                self.data["family_clear"] = not self.outside
            except ERRORS as error:
                self.errors.append(f"trace closure: {error}")
            finally:
                if not self.trace.closed:
                    self.trace.close()
        self.data["shutdown_ns"] = time.monotonic_ns() - start
