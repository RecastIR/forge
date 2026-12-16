//go:build linux

package reservedwait

import (
	"fmt"
	"io"
	"math"
	"os"
	"runtime"
	"strconv"
	"strings"
	"syscall"
	"time"
	"unsafe"
)

// Linux waitid writes a 128-byte siginfo_t. As in Go 1.27.4's
// internal/syscall/unix/siginfo_linux.go, the child union starts at
// offset 16 on 64-bit systems and 12 on 32-bit systems.
func observeExit(pid int) (*Termination, error) {
	if pid <= 1 || pid > math.MaxInt32 {
		return nil, fmt.Errorf("invalid child identity %d", pid)
	}
	const pPID = 1
	const child = 2 + strconv.IntSize/32
	var info [32]int32
	_, _, errno := syscall.Syscall6(syscall.SYS_WAITID, pPID, uintptr(pid),
		uintptr(unsafe.Pointer(&info[0])), syscall.WEXITED|syscall.WNOHANG|syscall.WNOWAIT, 0, 0)
	if errno != 0 {
		return nil, fmt.Errorf("waitid(%d): %w", pid, errno)
	}
	siErrno, code := info[1], info[2]
	if strings.HasPrefix(runtime.GOARCH, "mips") {
		siErrno, code = code, siErrno
	}
	if siErrno != 0 {
		return nil, fmt.Errorf("waitid(%d) siginfo: %w", pid, syscall.Errno(siErrno))
	}
	return waitIDOutcome(pid, info[0], code, info[child], info[child+2])
}

// A procfs from another PID namespace or one with hidden processes cannot
// establish a sole leader. The final kernel absence probe is still required
// even with a complete directory scan.
func checkProcView(self, mounts string) error {
	if self != strconv.Itoa(os.Getpid()) {
		return fmt.Errorf("procfs self %q differs from local pid", self)
	}
	found := false
	for line := range strings.SplitSeq(mounts, "\n") {
		fields := strings.Fields(line)
		if len(fields) == 0 {
			continue
		}
		if len(fields) < 10 || fields[len(fields)-4] != "-" {
			return fmt.Errorf("invalid mountinfo")
		}
		if fields[4] != "/proc" {
			continue
		}
		if found || fields[3] != "/" || fields[len(fields)-3] != "proc" {
			return fmt.Errorf("ambiguous /proc mount")
		}
		found = true
		for opt := range strings.SplitSeq(fields[5]+","+fields[len(fields)-1], ",") {
			if strings.HasPrefix(opt, "hidepid=") && opt != "hidepid=0" && opt != "hidepid=off" {
				return fmt.Errorf("incomplete /proc visibility: %s", opt)
			}
		}
	}
	if !found {
		return fmt.Errorf("missing /proc mount")
	}
	return nil
}

func observeMembers(pid int, until time.Time) ([]int, error) {
	if pid <= 1 || pid > math.MaxInt32 {
		return nil, fmt.Errorf("invalid group identity %d", pid)
	}
	self, err := os.Readlink("/proc/self")
	if err != nil {
		return nil, err
	}
	// Bound the supported procfs view independently of machine size.
	if cap := time.Now().Add(250 * time.Millisecond); cap.Before(until) {
		until = cap
	}
	if !time.Now().Before(until) {
		return nil, fmt.Errorf("procfs observation deadline expired")
	}
	f, err := os.Open("/proc/self/mountinfo")
	if err != nil {
		return nil, err
	}
	defer f.Close()
	const maxMountBytes = 1 << 20
	mounts, err := io.ReadAll(io.LimitReader(f, maxMountBytes+1))
	if len(mounts) > maxMountBytes {
		return nil, fmt.Errorf("procfs mount inventory exceeds observation limit")
	}
	if err != nil {
		return nil, err
	}
	if err := checkProcView(self, string(mounts)); err != nil {
		return nil, err
	}
	dir, err := os.Open("/proc")
	if err != nil {
		return nil, err
	}
	defer dir.Close()
	const maxEntries = 65536
	entries, err := dir.ReadDir(maxEntries + 1)
	if len(entries) > maxEntries {
		return nil, fmt.Errorf("procfs enumeration exceeds observation limit")
	}
	if err != nil {
		return nil, err
	}

	leader, extra := false, 0
	for _, entry := range entries {
		if !time.Now().Before(until) {
			return nil, fmt.Errorf("procfs observation timed out")
		}
		id, err := strconv.Atoi(entry.Name())
		if err != nil || id < 1 {
			continue
		}
		group, err := syscall.Getpgid(id)
		if err == syscall.ESRCH && id != pid {
			// An unrelated entry may have vanished during the scan.
			continue
		}
		if err != nil {
			return nil, fmt.Errorf("getpgid(%d): %w", id, err)
		}
		if group == pid {
			if id == pid {
				leader = true
			} else {
				extra = id
			}
		}
	}
	if !leader {
		return nil, fmt.Errorf("reserved group leader %d not observed", pid)
	}
	if extra != 0 {
		return []int{pid, extra}, nil
	}
	return []int{pid}, nil
}
