"""POSIX process-group RSS estimates from scans, never sums of separate peaks."""
import math
import os
from pathlib import Path
import platform
import signal
import subprocess
import time


def cpu_seconds(value):
    days = 0
    if "-" in value:
        day, value = value.split("-", 1)
        days = int(day)
    result = 0.0
    for part in value.split(":"):
        result = result * 60 + float(part)
    return days * 86400 + result


def process_rows():
    if platform.system() == "Linux":
        rows = []
        ticks = os.sysconf("SC_CLK_TCK")
        page = os.sysconf("SC_PAGE_SIZE")
        for path in Path("/proc").glob("[0-9]*/stat"):
            try:
                value = path.read_text()
                close = value.rfind(")")
                fields = value[close + 2:].split()
                rows.append({"pid": int(path.parent.name), "ppid": int(fields[1]),
                             "pgid": int(fields[2]), "rss_bytes": int(fields[21]) * page,
                             "cpu_seconds": (int(fields[11]) + int(fields[12])) / ticks,
                             "command": value[value.find("(") + 1:close], "identity": fields[19],
                             "state": fields[0]})
            except (FileNotFoundError, ProcessLookupError, PermissionError):
                continue
        return rows
    if platform.system() != "Darwin":
        raise RuntimeError("resource sampling supports Linux and Darwin only")
    output = subprocess.run(["/bin/ps", "-axo", "pid=,ppid=,pgid=,rss=,time=,stat=,comm="],
                            capture_output=True, text=True, check=True, timeout=5).stdout
    rows = []
    for line in output.splitlines():
        fields = line.strip().split(None, 6)
        if len(fields) == 7:
            rows.append({"pid": int(fields[0]), "ppid": int(fields[1]), "pgid": int(fields[2]),
                         "rss_bytes": int(fields[3]) * 1024, "cpu_seconds": cpu_seconds(fields[4]),
                         "state": fields[5], "command": fields[6], "identity": fields[0]})
    return rows


def disk_bytes(directory):
    logical = allocated = 0
    seen = set()
    for path in Path(directory).rglob("*"):
        try:
            stat = path.lstat()
            identity = (stat.st_dev, stat.st_ino)
            if path.is_file() and not path.is_symlink() and identity not in seen:
                seen.add(identity)
                logical += stat.st_size
                allocated += stat.st_blocks * 512
        except FileNotFoundError:
            continue
    return {"logical_bytes": logical, "allocated_bytes": allocated}


def measure(argv, directory, *, timeout=60, interval=0.02, memory_limit=None, env=None):
    if not math.isfinite(interval) or interval <= 0 or not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("sampling interval and timeout must be finite and positive")
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    # Keep logs outside the measured compiler temporary subtree; the output and
    # its sibling publication temporaries must be placed in work/ by the caller.
    work = directory / "work"
    work.mkdir()
    temporary = work / "tmp"
    temporary.mkdir()
    stdout, stderr = directory / "stdout.txt", directory / "stderr.txt"
    samples, processes, errors = [], {}, []
    peak = peak_disk = peak_allocated = 0
    stop_reason = None
    started_epoch = time.time_ns()
    started = time.monotonic()
    sample_cost = 0.0
    completed = None
    completed_epoch = None
    usage = None
    with stdout.open("wb") as out, stderr.open("wb") as err:
        process = subprocess.Popen([str(arg) for arg in argv], stdout=out, stderr=err,
                                   env={**os.environ, **(env or {}), "TMPDIR": str(temporary)},
                                   start_new_session=True)
        try:
            while True:
                tick = time.monotonic()
                scan_start = time.time_ns()
                try:
                    rows = [row for row in process_rows() if row["pgid"] == process.pid]
                    rss = sum(row["rss_bytes"] for row in rows)
                    epoch = time.time_ns()
                    disk = disk_bytes(work)
                    samples.append({"unix_ns": epoch, "scan_start_unix_ns": scan_start,
                                    "scan_end_unix_ns": epoch, "rss_bytes": rss, "processes": len(rows),
                                    "disk_bytes": disk["logical_bytes"],
                                    "allocated_disk_bytes": disk["allocated_bytes"]})
                    peak = max(peak, rss)
                    peak_disk = max(peak_disk, disk["logical_bytes"])
                    peak_allocated = max(peak_allocated, disk["allocated_bytes"])
                    for row in rows:
                        key = f'{row["pid"]}:{row["identity"]}'
                        item = processes.setdefault(key, {**row, "sampled_peak_rss_bytes": 0,
                                                           "first_unix_ns": epoch})
                        item["sampled_peak_rss_bytes"] = max(item["sampled_peak_rss_bytes"], row["rss_bytes"])
                        item["cpu_seconds"] = max(item["cpu_seconds"], row["cpu_seconds"])
                        item["last_unix_ns"] = epoch
                except (OSError, subprocess.SubprocessError, ValueError) as error:
                    errors.append(str(error))
                sample_cost += time.monotonic() - tick
                pid, status, terminated = os.wait4(process.pid, os.WNOHANG)
                if pid:
                    completed = time.monotonic()
                    completed_epoch = time.time_ns()
                    process.returncode = os.waitstatus_to_exitcode(status)
                    usage = terminated
                    break
                elapsed = time.monotonic() - started
                if not stop_reason and (elapsed > timeout or (memory_limit and peak > memory_limit)):
                    stop_reason = "timeout" if elapsed > timeout else "sampled-memory-budget"
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                time.sleep(max(0, interval - (time.monotonic() - tick)))
        finally:
            if process.returncode is None:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                _, status, usage = os.wait4(process.pid, 0)
                process.returncode = os.waitstatus_to_exitcode(status)
            # Ordinary compiler tools wait for their descendants. A stray child
            # in this isolated group is a failure and is always cleaned up.
            try:
                remaining = [row for row in process_rows() if row["pgid"] == process.pid
                             and not row["state"].startswith(("Z", "X"))]
                if remaining:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        # The last member can exit after the non-atomic process scan.
                        pass
                    else:
                        errors.append("descendants survived the compiler root")
            except (OSError, subprocess.SubprocessError, ValueError) as error:
                errors.append(str(error))
    elapsed = completed - started
    cleanup_seconds = time.monotonic() - completed
    final_disk = disk_bytes(work)
    return {
        "argv": [str(arg) for arg in argv], "pid": process.pid,
        "started_unix_ns": started_epoch, "wall_seconds": elapsed,
        "completion_detected_unix_ns": completed_epoch, "cleanup_wall_seconds": cleanup_seconds,
        "returncode": process.returncode, "stop_reason": stop_reason,
        "sample_interval_seconds": interval, "samples": samples,
        "sampler_wall_seconds": sample_cost, "sampling_errors": errors,
        "sampled_process_group_peak_rss_bytes": peak,
        "sampled_work_directory_peak_logical_bytes": max(peak_disk, final_disk["logical_bytes"]),
        "sampled_work_directory_peak_allocated_bytes": max(peak_allocated, final_disk["allocated_bytes"]),
        "final_work_directory": final_disk, "processes": list(processes.values()),
        "wait4": {"user_seconds": usage.ru_utime, "system_seconds": usage.ru_stime,
                  "maxrss_raw": usage.ru_maxrss,
                  "maxrss_raw_unit": "bytes" if platform.system() == "Darwin" else "KiB",
                  "scope": "root wait4 accounting; descendants/platform semantics are not a simultaneous RSS sum"},
        "stdout": stdout.name, "stderr": stderr.name,
        "accounting": "per-scan sum of RSS for isolated process group; non-atomic scans can span sequential children, shared pages can be counted repeatedly, short-lived peaks can be missed; this is an estimate, not unique physical memory or an exact simultaneous peak",
    }
