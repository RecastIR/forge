"""Win32 mechanisms for lifecycle.JobOwner: job ownership and stall snapshots.

The snapshot answers one question about a process that missed its deadline: where
is each of its threads? It records thread state, wait reason, CPU time and the
instruction pointer as module+offset, plus return-address candidates found on the
stack. It records no memory contents. A minidump is written only when the caller
supplies a directory, and the caller never does so for private cases.

Each module is recorded with the identity of its mapped image (see
module_identity.py), read from the module's own headers, so that a location can
later be resolved only against the same build.
"""
import ctypes
from ctypes import wintypes
import os
import platform
import struct

from lifecycle import Membership
import module_identity


STILL_ACTIVE = 259
PROCESS_INFORMATION_CLASS = 5  # SystemProcessInformation
STATUS_INFO_LENGTH_MISMATCH = 0xC0000004
THREAD_ACCESS = 0x0002 | 0x0008 | 0x0040  # SUSPEND_RESUME | GET_CONTEXT | QUERY_INFORMATION
PROCESS_INSPECT = 0x0400 | 0x0010  # QUERY_INFORMATION | VM_READ
PROCESS_AWAIT = 0x00100000 | 0x1000  # SYNCHRONIZE | QUERY_LIMITED_INFORMATION
WAIT_OBJECT_0 = 0
WAIT_TIMEOUT = 0x102
ERROR_INVALID_PARAMETER = 87
ERROR_MORE_DATA = 234
JOB_LIST_CAPACITY = 64
CONTEXT_CONTROL = 0x00100001
CONTEXT_SIZE = 0x4D0
CONTEXT_FLAGS_OFFSET = 0x30
CONTEXT_RSP_OFFSET = 0x98
CONTEXT_RIP_OFFSET = 0xF8
STACK_SCAN_BYTES = 1024
STACK_CANDIDATES = 16
HOST_PROCESSES = 8

# SYSTEM_PROCESS_INFORMATION and SYSTEM_THREAD_INFORMATION on x64.
PROCESS_HEADER = 0x100
THREAD_RECORD = 0x50

THREAD_STATES = ("initialized", "ready", "running", "standby", "terminated", "waiting", "transition",
                 "deferred-ready", "gate-wait", "waiting-for-process-in-swap")
WAIT_REASONS = ("Executive", "FreePage", "PageIn", "PoolAllocation", "DelayExecution", "Suspended", "UserRequest",
                "WrExecutive", "WrFreePage", "WrPageIn", "WrPoolAllocation", "WrDelayExecution", "WrSuspended",
                "WrUserRequest", "WrSpare0", "WrQueue", "WrLpcReceive", "WrLpcReply", "WrVirtualMemory",
                "WrPageOut", "WrRendezvous", "WrKeyedEvent", "WrTerminated", "WrProcessInSwap",
                "WrCpuRateControl", "WrCalloutStack", "WrKernel", "WrResource", "WrPushLock", "WrMutex",
                "WrQuantumEnd", "WrDispatchInt", "WrPreempted", "WrYieldExecution", "WrFastMutex",
                "WrGuardedMutex", "WrRundown", "WrAlertByThreadId", "WrDeferredPreempt")


class JobBasicLimits(ctypes.Structure):
    _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                ("SchedulingClass", wintypes.DWORD)]


class JobExtendedLimits(ctypes.Structure):
    _fields_ = [("BasicLimitInformation", JobBasicLimits), ("IoInfo", ctypes.c_uint64 * 6),
                ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]


class ModuleInfo(ctypes.Structure):
    _fields_ = [("lpBaseOfDll", ctypes.c_void_p), ("SizeOfImage", wintypes.DWORD), ("EntryPoint", ctypes.c_void_p)]


class Win32:
    def __init__(self):
        self.kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self.ntdll = ctypes.WinDLL("ntdll")
        k = self.kernel32
        k.CreateJobObjectW.restype = wintypes.HANDLE
        k.CreateJobObjectW.argtypes = (ctypes.c_void_p, wintypes.LPCWSTR)
        k.SetInformationJobObject.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD)
        k.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
        k.TerminateJobObject.argtypes = (wintypes.HANDLE, wintypes.UINT)
        k.QueryInformationJobObject.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
                                                ctypes.POINTER(wintypes.DWORD))
        k.CloseHandle.argtypes = (wintypes.HANDLE,)
        k.IsProcessInJob.argtypes = (wintypes.HANDLE, wintypes.HANDLE, ctypes.POINTER(wintypes.BOOL))
        k.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
        k.WaitForSingleObject.restype = wintypes.DWORD
        k.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
        k.OpenThread.restype = wintypes.HANDLE
        k.OpenProcess.restype = wintypes.HANDLE
        k.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        k.OpenThread.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        k.SuspendThread.argtypes = (wintypes.HANDLE,)
        k.ResumeThread.argtypes = (wintypes.HANDLE,)
        k.GetThreadContext.argtypes = (wintypes.HANDLE, ctypes.c_void_p)
        k.ReadProcessMemory.argtypes = (wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
                                        ctypes.POINTER(ctypes.c_size_t))
        k.K32EnumProcessModulesEx.argtypes = (wintypes.HANDLE, ctypes.POINTER(ctypes.c_void_p), wintypes.DWORD,
                                              ctypes.POINTER(wintypes.DWORD), wintypes.DWORD)
        k.K32GetModuleBaseNameW.argtypes = (wintypes.HANDLE, ctypes.c_void_p, wintypes.LPWSTR, wintypes.DWORD)
        k.K32GetModuleInformation.argtypes = (wintypes.HANDLE, ctypes.c_void_p, ctypes.POINTER(ModuleInfo),
                                              wintypes.DWORD)
        self.ntdll.NtResumeProcess.argtypes = (wintypes.HANDLE,)
        self.ntdll.NtResumeProcess.restype = ctypes.c_ulong
        self.ntdll.NtQuerySystemInformation.argtypes = (ctypes.c_int, ctypes.c_void_p, ctypes.c_ulong,
                                                        ctypes.POINTER(ctypes.c_ulong))
        self.ntdll.NtQuerySystemInformation.restype = ctypes.c_ulong

    def fail(self, operation):
        raise ctypes.WinError(ctypes.get_last_error(), f"{operation} failed")

    def create_job(self, limit_flags):
        job = self.kernel32.CreateJobObjectW(None, None)
        if not job:
            self.fail("CreateJobObjectW")
        limits = JobExtendedLimits()
        limits.BasicLimitInformation.LimitFlags = limit_flags
        if not self.kernel32.SetInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
            error = ctypes.get_last_error()
            self.kernel32.CloseHandle(job)
            raise ctypes.WinError(error, "SetInformationJobObject failed")
        return job

    def assign(self, job, process):
        if not self.kernel32.AssignProcessToJobObject(job, process):
            self.fail("AssignProcessToJobObject")

    def resume(self, process):
        status = self.ntdll.NtResumeProcess(process)
        if status:
            raise OSError(f"NtResumeProcess failed with NTSTATUS {status:#010x}")

    def terminate_job(self, job, status):
        if self.kernel32.TerminateJobObject(job, status):
            return None
        return ctypes.get_last_error()

    def job_processes(self, job):
        """List the job's processes; a failed or truncated query is an incomplete Membership."""
        buffer = (ctypes.c_size_t * (JOB_LIST_CAPACITY + 1))()
        if not self.kernel32.QueryInformationJobObject(job, 3, buffer, ctypes.sizeof(buffer), None):
            error = ctypes.get_last_error()
            reason = "more members than the list holds" if error == ERROR_MORE_DATA else "query failed"
            return Membership((), False, f"QueryInformationJobObject {reason} (Win32 {error})")
        return parse_process_list(bytes(buffer))

    def open_members(self, job):
        """Open a waitable handle to every process the job lists.

        The job stops listing a terminating process before that process's handle is
        signalled, so only these handles can confirm termination. Membership is
        checked through the handle, which excludes a reused process ID. Returns the
        handles, the listing they came from, and every member that could be neither
        opened nor shown to be gone: such a member's termination cannot be confirmed.
        """
        listed = self.job_processes(job)
        handles, errors = {}, []
        for pid in listed.pids:
            handle = self.kernel32.OpenProcess(PROCESS_AWAIT, False, pid)
            if not handle:
                error = ctypes.get_last_error()
                if error != ERROR_INVALID_PARAMETER:  # 87: no such process, so nothing remains to wait for.
                    errors.append(f"OpenProcess {pid} (Win32 {error})")
                continue
            member = wintypes.BOOL()
            if not self.kernel32.IsProcessInJob(handle, job, ctypes.byref(member)):
                errors.append(f"IsProcessInJob {pid} (Win32 {ctypes.get_last_error()})")
                self.kernel32.CloseHandle(handle)
            elif member.value:
                handles[pid] = handle
            else:
                self.kernel32.CloseHandle(handle)  # A reused process ID outside the job.
        return handles, listed, errors

    def await_handles(self, handles, seconds):
        """Return {pid: reason} for every handle not signalled within the bound."""
        import time
        deadline = time.monotonic() + seconds
        pending = {}
        for pid, handle in sorted(handles.items()):
            remaining = max(0, int((deadline - time.monotonic()) * 1000))
            result = self.kernel32.WaitForSingleObject(handle, remaining)
            if result == WAIT_TIMEOUT:
                pending[pid] = "not signalled"
            elif result != WAIT_OBJECT_0:
                pending[pid] = f"wait failed (result {result:#x}, Win32 {ctypes.get_last_error()})"
        return pending

    def close(self, handle):
        self.kernel32.CloseHandle(handle)

    def exit_code(self, process):
        code = wintypes.DWORD()
        if not self.kernel32.GetExitCodeProcess(process, ctypes.byref(code)):
            return {"error": ctypes.get_last_error()}
        return "still-active" if code.value == STILL_ACTIVE else code.value

    def system_processes(self):
        """Parse SystemProcessInformation into {pid: (name, cpu_100ns, threads)}."""
        size = ctypes.c_ulong(1 << 20)
        while True:
            buffer = ctypes.create_string_buffer(size.value)
            status = self.ntdll.NtQuerySystemInformation(PROCESS_INFORMATION_CLASS, buffer, size, ctypes.byref(size))
            if status == STATUS_INFO_LENGTH_MISMATCH:
                size = ctypes.c_ulong(size.value + (1 << 16))
                continue
            if status:
                raise OSError(f"NtQuerySystemInformation failed with NTSTATUS {status:#010x}")
            break
        raw = buffer.raw
        base = ctypes.addressof(buffer)
        processes, offset = {}, 0
        while True:
            following, thread_count = struct.unpack_from("<II", raw, offset)
            user, kernel = struct.unpack_from("<qq", raw, offset + 40)
            length, _, pointer = struct.unpack_from("<HHxxxxQ", raw, offset + 56)
            pid = struct.unpack_from("<Q", raw, offset + 80)[0]
            name = ""
            if pointer and length:
                name = raw[pointer - base:pointer - base + length].decode("utf-16-le", "replace")
            threads = []
            for index in range(thread_count):
                at = offset + PROCESS_HEADER + index * THREAD_RECORD
                t_kernel, t_user = struct.unpack_from("<qq", raw, at)
                start, = struct.unpack_from("<Q", raw, at + 32)
                tid, = struct.unpack_from("<Q", raw, at + 48)
                state, reason = struct.unpack_from("<II", raw, at + 68)
                threads.append({"tid": tid, "start": start, "cpu_100ns": t_kernel + t_user,
                                "state": THREAD_STATES[state] if state < len(THREAD_STATES) else state,
                                "wait_reason": WAIT_REASONS[reason] if reason < len(WAIT_REASONS) else reason})
            processes[pid] = (name, user + kernel, threads)
            if not following:
                return processes
            offset += following

    def modules(self, process):
        handles = (ctypes.c_void_p * 512)()
        needed = wintypes.DWORD()
        if not self.kernel32.K32EnumProcessModulesEx(process, handles, ctypes.sizeof(handles), ctypes.byref(needed), 3):
            return [], ctypes.get_last_error()
        result = []
        for handle in handles[:min(needed.value // ctypes.sizeof(ctypes.c_void_p), 512)]:
            info = ModuleInfo()
            name = ctypes.create_unicode_buffer(260)
            if (self.kernel32.K32GetModuleInformation(process, handle, ctypes.byref(info), ctypes.sizeof(info)) and
                    self.kernel32.K32GetModuleBaseNameW(process, handle, name, 260)):
                result.append((info.lpBaseOfDll, info.SizeOfImage, name.value))
        return result, None

    def read_memory(self, process, address, size):
        """Read exactly size bytes of another process, or raise OSError."""
        buffer = ctypes.create_string_buffer(size)
        read = ctypes.c_size_t()
        if not self.kernel32.ReadProcessMemory(process, address, buffer, size, ctypes.byref(read)) or \
                read.value != size:
            raise OSError(f"ReadProcessMemory {size} bytes at {address:#x} (Win32 {ctypes.get_last_error()})")
        return buffer.raw

    def module_identity(self, process, base, size, name):
        """Identify a mapped module from its own headers; an unreadable identity is recorded, not guessed."""
        def read(rva, length):
            if rva < 0 or rva + length > size:
                raise module_identity.Malformed(f"RVA {rva:#x}+{length:#x} outside the {size:#x}-byte image")
            return self.read_memory(process, base + rva, length)

        try:
            identity = module_identity.from_memory(name, read)
        except (OSError, module_identity.Malformed) as error:
            return {"name": name, "identity_error": f"{type(error).__name__}: {error}"}
        if identity["size_of_image"] != size:
            return {"name": name, "identity_error": f"header SizeOfImage {identity['size_of_image']:#x} "
                                                    f"differs from the mapped size {size:#x}"}
        return {"name": name, "identity": identity}

    @staticmethod
    def locate(address, modules):
        for base, size, name in modules:
            if base <= address < base + size:
                return f"{name}+{address - base:#x}"
        return None

    def thread_context(self, process, tid, modules):
        thread = self.kernel32.OpenThread(THREAD_ACCESS, False, tid)
        if not thread:
            return {"error": f"OpenThread {ctypes.get_last_error()}"}
        try:
            if self.kernel32.SuspendThread(thread) == 0xFFFFFFFF:
                return {"error": f"SuspendThread {ctypes.get_last_error()}"}
            try:
                storage = ctypes.create_string_buffer(CONTEXT_SIZE + 16)
                address = (ctypes.addressof(storage) + 15) & ~15
                ctypes.c_uint32.from_address(address + CONTEXT_FLAGS_OFFSET).value = CONTEXT_CONTROL
                if not self.kernel32.GetThreadContext(thread, address):
                    return {"error": f"GetThreadContext {ctypes.get_last_error()}"}
                rip = ctypes.c_uint64.from_address(address + CONTEXT_RIP_OFFSET).value
                rsp = ctypes.c_uint64.from_address(address + CONTEXT_RSP_OFFSET).value
                stack = ctypes.create_string_buffer(STACK_SCAN_BYTES)
                read = ctypes.c_size_t()
                candidates = []
                if self.kernel32.ReadProcessMemory(process, rsp, stack, STACK_SCAN_BYTES, ctypes.byref(read)):
                    for (value,) in struct.iter_unpack("<Q", stack.raw[:read.value - read.value % 8]):
                        location = self.locate(value, modules)
                        if location:
                            candidates.append(location)
                        if len(candidates) == STACK_CANDIDATES:
                            break
                return {"rip": self.locate(rip, modules) or "outside-modules", "return_candidates": candidates}
            finally:
                self.kernel32.ResumeThread(thread)
        finally:
            self.kernel32.CloseHandle(thread)

    def snapshot(self, process, pid, job, dump_directory=None):
        """Locate the threads of the guest and of every other process in its job."""
        snapshot = {"exit_code": self.exit_code(process),
                    "host": {"system": platform.system(), "release": platform.release(),
                             "version": platform.version(), "runner_image": os.environ.get("ImageVersion")}}
        members = [pid]
        if job is not None:
            listed = self.job_processes(job)
            snapshot["job_processes"] = sorted(listed.pids)
            if not listed.complete:
                snapshot["job_processes_error"] = listed.error
            members += [member for member in listed.pids if member != pid]
        try:
            first = self.system_processes()
        except OSError as error:
            snapshot["system_information_error"] = str(error)
            return snapshot
        snapshot["processes"] = {}
        for member in members:
            handle = process if member == pid else self.kernel32.OpenProcess(PROCESS_INSPECT, False, member)
            if not handle:
                snapshot["processes"][str(member)] = {"error": f"OpenProcess {ctypes.get_last_error()}"}
                continue
            try:
                snapshot["processes"][str(member)] = self.process_snapshot(handle, member, first)
                if dump_directory is not None:
                    snapshot["processes"][str(member)]["minidump"] = self.minidump(handle, member, dump_directory)
            finally:
                if handle != process:
                    self.kernel32.CloseHandle(handle)
        try:
            snapshot["host_cpu"] = self.host_activity(first)
        except OSError as error:
            snapshot["host_cpu"] = {"error": str(error)}
        return snapshot

    def process_snapshot(self, process, pid, system):
        entry = system.get(pid)
        if entry is None:
            return {"state": "absent from system process list", "exit_code": self.exit_code(process)}
        modules, module_error = self.modules(process)
        name, cpu, threads = entry
        for thread in threads:
            thread["start"] = self.locate(thread["start"], modules) or f"{thread['start']:#x}"
            thread.update(self.thread_context(process, thread["tid"], modules))
        result = {"image": name, "exit_code": self.exit_code(process), "cpu_100ns": cpu,
                  "modules": [self.module_identity(process, base, size, module) for base, size, module in modules],
                  "threads": threads}
        if module_error is not None:
            result["module_error"] = module_error
        return result

    def host_activity(self, first, seconds=1.0):
        """Report which host processes used the most CPU over a short interval."""
        import time
        time.sleep(seconds)
        second = self.system_processes()
        deltas = []
        for pid, (name, cpu, _) in second.items():
            if pid in first and first[pid][0] == name:
                deltas.append((cpu - first[pid][1], name or "idle", pid))
        deltas.sort(reverse=True)
        return {"interval_seconds": seconds, "busiest": [
            {"image": name, "pid": pid, "cpu_ms": round(delta / 10000, 1)}
            for delta, name, pid in deltas[:HOST_PROCESSES]]}

    def minidump(self, process, pid, directory):
        dbghelp = ctypes.WinDLL("dbghelp", use_last_error=True)
        dbghelp.MiniDumpWriteDump.argtypes = (wintypes.HANDLE, wintypes.DWORD, wintypes.HANDLE, ctypes.c_int,
                                              ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)
        import msvcrt
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"guest-{pid}.dmp"
        with path.open("wb") as file:
            handle = msvcrt.get_osfhandle(file.fileno())
            written = dbghelp.MiniDumpWriteDump(process, pid, handle, 0, None, None, None)
            error = None if written else ctypes.get_last_error()
        if error is not None:
            # A failed write leaves an empty or partial file that is not a dump.
            path.unlink()
            return {"error": error}
        return {"path": path.name, "size": path.stat().st_size}


def parse_process_list(raw):
    """Decode JOBOBJECT_BASIC_PROCESS_ID_LIST from its buffer.

    The list is incomplete when the job holds more processes than were listed.
    """
    if len(raw) < 8:
        return Membership((), False, "process list header truncated")
    assigned, listed = struct.unpack_from("<II", raw)
    width = struct.calcsize("<Q")
    available = (len(raw) - width) // width
    count = min(listed, available)
    pids = tuple(sorted(struct.unpack_from(f"<{count}Q", raw, width))) if count else ()
    if assigned > count:
        return Membership(pids, False, f"job lists {count} of {assigned} assigned processes")
    return Membership(pids, True)
