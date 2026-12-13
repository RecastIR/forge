"""Resource-only, single-threaded sampling for Darwin CTest trials."""
import ctypes
import errno
import gzip
import json
import os
import subprocess
import tempfile
import time

PS = ["/bin/ps", "-ww", "-axo", "pid=,ppid=,pgid=,rss=,state=,lstart=,comm="]
MEMORY = {"vm_stat": ["/usr/bin/vm_stat"], "swap_usage": ["/usr/sbin/sysctl", "-n", "vm.swapusage"]}
ERRORS = (OSError, ValueError, RuntimeError, subprocess.SubprocessError)


def process_table(text):
    processes = {}
    for line in text.splitlines():
        pid, parent, group, rss, state, day, month, date, clock, year, command = line.split(maxsplit=10)
        pid = int(pid)
        if pid in processes or int(rss) < 0:
            raise ValueError("ambiguous process table")
        processes[pid] = dict(pid=pid, parent=int(parent), group=int(group), rss_kib=int(rss), state=state,
                              started=" ".join((day, month, date, clock, year)), command=command)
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


def process_family(root, table, outside):
    # No historical PID or second-resolution start stamp seeds this closure.
    if root not in table or table[root]["group"] != root:
        raise ValueError("missing reserved leader in sample")
    family = {p for p, row in table.items() if row["group"] == root}
    while True:
        additional = {p for p, row in table.items() if row["parent"] in family} - family
        if not additional:
            break
        family.update(additional)
    for pid in family:
        row = table[pid]
        if row["group"] == root:
            continue
        observed = identity(pid)
        if observed is None:
            raise ValueError("descendant exited during identity check")
        if observed[0] != row["group"] or outside.get(pid, observed) != observed:
            outside.setdefault(pid, observed)
            raise ValueError("ambiguous descendant identity")
        outside[pid] = observed
    for pid in list(outside):
        if pid in family:
            continue
        observed = identity(pid)
        if observed is None:
            del outside[pid]
        elif observed != outside[pid] or pid not in table or table[pid]["group"] != observed[0]:
            raise ValueError("ambiguous retained identity")
        else:
            family.add(pid)
    return [table[p] for p in sorted(family)]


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
            raise ValueError(f"probe exit {code}: {text[:256]}")
        return dict(exit=code, stdout=text, stderr="")

    def close(self):
        try:
            if self.process.poll() is None:
                self.process.kill()
                self.process.wait(timeout=max(0, self.end - time.monotonic()))
        finally:
            self.output.close()


class Sampler:
    def __init__(self, path):
        self.path = path
        self.trace = self.probe = None
        self.outside = {}
        self.errors = []
        self.pending = {}
        self.next_memory = self.next_sample = 0
        self.stopped = False
        self.data = dict(process_samples=0, peak_rss={"rss_kib": 0}, sample_errors=self.errors,
                         shutdown_ns=0, trace_closed=False, observers_closed=True, family_clear=True)

    def close_probe(self):
        probe, self.probe = self.probe, None
        if probe is not None:
            try:
                probe.close()
            except ERRORS as error:
                self.data["observers_closed"] = False
                self.errors.append(f"probe shutdown: {error}")

    def memory(self, field):
        snapshot = self.data[field] = {}
        for name, cmd in MEMORY.items():
            try:
                self.probe = Probe(cmd)
                while (result := self.probe.poll()) is None:
                    time.sleep(.01)
                snapshot[name] = result
            except ERRORS as error:
                self.errors.append(f"{name}: {error}")
            finally:
                self.close_probe()

    def start(self, pid, started):
        self.root, self.started = pid, started
        self.trace = gzip.open(self.path, "xt", encoding="utf-8")
        self.tick()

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
                self.kind = "process"
                self.probe = Probe(PS)
                self.next_sample = now + 250_000_000
                return
            result = self.probe.poll()
            if result is None:
                return
            self.close_probe()
            if self.kind == "process":
                processes = process_family(self.root, process_table(result["stdout"]), self.outside)
                self.pending = dict(ns=now - self.started, processes=processes,
                                    rss_kib=sum(p["rss_kib"] for p in processes))
                if now >= self.next_memory:
                    self.next_memory = now + 10_000_000_000
                    self.pending["memory"] = {}
                    self.kind = "vm_stat"
                    self.probe = Probe(MEMORY[self.kind])
                    return
            else:
                self.pending["memory"][self.kind] = result
                if self.kind == "vm_stat":
                    self.kind = "swap_usage"
                    self.probe = Probe(MEMORY[self.kind])
                    return
            self.trace.write(json.dumps(self.pending, separators=(",", ":")) + "\n")
            if self.pending["rss_kib"] > self.data["peak_rss"]["rss_kib"]:
                self.data["peak_rss"] = self.pending
            self.data["process_samples"] += 1
            self.pending = {}
        except ERRORS as error:
            self.errors.append(f"{self.kind}: {error}")
            self.close_probe()
            self.pending = {}

    def stop(self):
        if self.stopped:
            return
        self.stopped = True
        # Ignore any in-flight result. Only complete pre-terminal samples count.
        self.pending = {}
        start = time.monotonic_ns()
        self.close_probe()
        if self.trace is not None:
            try:
                self.trace.close()
                self.data["trace_closed"] = True
            except ERRORS as error:
                self.errors.append(f"trace closure: {error}")
        for pid in self.outside:
            try:
                if identity(pid) is None:
                    continue
                self.errors.append("detached or reused process identity still present")
            except ERRORS as error:
                self.errors.append(f"detached process observation: {error}")
            self.data["family_clear"] = False
        self.data["shutdown_ns"] = time.monotonic_ns() - start
