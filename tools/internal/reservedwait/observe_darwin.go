//go:build darwin

package reservedwait

import (
	"fmt"
	"math"
	"syscall"
	"time"
	"unsafe"
)

// Darwin's 64-bit siginfo_t (SDK sys/signal.h). The unused address, value,
// band and reserved fields still belong to the kernel's output buffer.
type darwinChildInfo struct {
	signo, errno, code, pid int32
	uid                     uint32
	status                  int32
	_                       [10]uint64
}

func observeExit(pid int) (*Termination, error) {
	if pid <= 1 || pid > math.MaxInt32 {
		return nil, fmt.Errorf("invalid child identity %d", pid)
	}
	// sys/wait.h: P_PID selects only the owned child. WEXITED alone
	// isn't proof of exit on Darwin (Go issue 19314). Require a terminal
	// SIGCHLD disposition as well, even for a child that exited at launch.
	const pPID = 1
	var info darwinChildInfo
	_, _, errno := syscall.Syscall6(syscall.SYS_WAITID, pPID, uintptr(pid),
		uintptr(unsafe.Pointer(&info)), syscall.WEXITED|syscall.WNOHANG|syscall.WNOWAIT, 0, 0)
	if errno != 0 {
		return nil, fmt.Errorf("waitid(%d): %w", pid, errno)
	}
	if info.errno != 0 {
		return nil, fmt.Errorf("waitid(%d) siginfo: %w", pid, syscall.Errno(info.errno))
	}
	return waitIDOutcome(pid, info.signo, info.code, info.pid, info.status)
}

func observeMembers(pid int, _ time.Time) ([]int, error) {
	if pid <= 1 || pid > math.MaxInt32 {
		return nil, fmt.Errorf("invalid group identity %d", pid)
	}
	// Same two-slot observation as proc_listpgrppids, without a cgo
	// dependency. XNU libsyscall/wrappers/libproc/libproc.c calls
	// __proc_info(PROC_INFO_CALL_LISTPIDS, PROC_PGRP_ONLY, pgid, 0, ...).
	// The syscall returns bytes, whereas the wrapper returns a PID count.
	const listPIDs, pgrpOnly = 1, 2
	var ids [2]int32
	n, _, errno := syscall.Syscall6(syscall.SYS_PROC_INFO, listPIDs, pgrpOnly, uintptr(pid), 0,
		uintptr(unsafe.Pointer(&ids[0])), unsafe.Sizeof(ids))
	if errno != 0 {
		return nil, fmt.Errorf("proc_info group %d: %w", pid, errno)
	}
	return darwinMembers(pid, ids, n)
}

func darwinMembers(pid int, ids [2]int32, n uintptr) ([]int, error) {
	// A full buffer establishes additional members, never a complete
	// enumeration. A singleton must be the reserved leader.
	switch {
	case n == unsafe.Sizeof(ids[0]) && int(ids[0]) == pid:
		return []int{pid}, nil
	case n == unsafe.Sizeof(ids) && ids[0] > 1 && ids[1] > 1 && ids[0] != ids[1]:
		return []int{int(ids[0]), int(ids[1])}, nil
	default:
		return nil, fmt.Errorf("invalid proc_info group %d observation: %d bytes, %v", pid, n, ids)
	}
}
