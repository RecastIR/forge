//go:build darwin || linux

package reservedwait

import (
	"errors"
	"os"
	"slices"
	"syscall"
	"testing"
	"time"
	"unsafe"
)

// The probe owns the child independently of processOwner. Its only consuming
// wait occurs after the caller finishes observing. Every script either exits
// immediately or has its own bounded rendezvous.
func observationChild(t *testing.T, dir string, want Termination, argv ...string) int {
	t.Helper()
	p, err := os.StartProcess(argv[0], argv, &os.ProcAttr{
		Dir: dir, Files: []*os.File{nil, os.Stdout, os.Stderr},
		Sys: &syscall.SysProcAttr{Setsid: true},
	})
	if err != nil {
		t.Fatal(err)
	}
	pid := p.Pid
	t.Cleanup(func() {
		defer func() {
			if err := p.Release(); err != nil {
				t.Error(err)
			}
		}()
		var status syscall.WaitStatus
		for until := time.Now().Add(6 * time.Second); time.Now().Before(until); {
			got, err := syscall.Wait4(pid, &status, syscall.WNOHANG, nil)
			if err != nil && err != syscall.EINTR {
				t.Errorf("independent final wait: %v", err)
				return
			}
			if got == pid {
				if want.Signal == 0 && status.Exited() && status.ExitStatus() == want.Code ||
					want.Signal != 0 && status.Signaled() && int(status.Signal()) == want.Signal {
					return
				}
				t.Errorf("final wait status %#x does not match %+v", status, want)
				return
			}
			time.Sleep(time.Millisecond)
		}
		t.Errorf("observation child %d still outstanding", pid)
	})
	return pid
}

func awaitObservation(t *testing.T, pid int, want Termination) {
	t.Helper()
	for until := time.Now().Add(3 * time.Second); time.Now().Before(until); {
		got, err := observeExit(pid)
		if errors.Is(err, syscall.EINTR) || (err == nil && got == nil) {
			time.Sleep(time.Millisecond)
			continue
		}
		if err != nil || got == nil || *got != want {
			t.Fatalf("observeExit(%d): got %+v, %v, want %+v", pid, got, err, want)
		}
		again, err := observeExit(pid)
		if err != nil || again == nil || *again != want {
			t.Fatalf("status was not reserved: %+v, %v", again, err)
		}
		return
	}
	t.Fatal("missing exit observation")
}

func TestObserveImmediate(t *testing.T) {
	for _, tc := range []struct {
		script string
		want   Termination
	}{
		{"exit 0", Termination{}},
		{"exit 237", Termination{Code: 237}},
		{"kill -KILL $$", Termination{Code: -1, Signal: int(syscall.SIGKILL)}},
	} {
		t.Run(tc.script, func(t *testing.T) {
			pid := observationChild(t, t.TempDir(), tc.want, "/bin/sh", "-c", tc.script)
			awaitObservation(t, pid, tc.want)
			members, err := observeMembers(pid, time.Now().Add(time.Second))
			if err != nil || !slices.Equal(members, []int{pid}) {
				t.Fatalf("reserved leader %d: got %v, %v", pid, members, err)
			}
		})
	}
}

func TestObserveAmbiguity(t *testing.T) {
	for _, pid := range []int{-1, 0, 1} {
		if _, err := observeExit(pid); err == nil {
			t.Errorf("accepted child %d", pid)
		}
		if _, err := observeMembers(pid, time.Now().Add(time.Second)); err == nil {
			t.Errorf("accepted group %d", pid)
		}
	}
	for _, event := range [][4]int32{
		{0, 1, 23, 0}, {int32(syscall.SIGCHLD), 1, 24, 0},
		{int32(syscall.SIGCHLD), 1, 23, 256}, {int32(syscall.SIGCHLD), 2, 23, 0},
		{int32(syscall.SIGCHLD), 0, 23, 0}, {int32(syscall.SIGCHLD), 7, 23, 0},
	} {
		if got, err := waitIDOutcome(23, event[0], event[1], event[2], event[3]); err == nil || got != nil {
			t.Errorf("accepted malformed waitid event %v", event)
		}
	}
	for _, code := range []int32{4, 5, 6} {
		got, err := waitIDOutcome(23, int32(syscall.SIGCHLD), code, 23, int32(syscall.SIGSTOP))
		if err != nil || got != nil {
			t.Errorf("nonterminal event %d: %v, %v", code, got, err)
		}
	}
	if pid := os.Getpid(); pid > 1 {
		if _, err := observeExit(pid); !errors.Is(err, syscall.ECHILD) {
			t.Errorf("non-child ownership: expected ECHILD, got %v", err)
		}
	}
}

// A stopped process may satisfy Darwin waitid even with WEXITED. First
// establish the actual stop independently, without consuming any status.
// Only the owner resumes its direct child, before the final wait.
func TestObserveStopped(t *testing.T) {
	want := Termination{Code: 43}
	pid := observationChild(t, t.TempDir(), want, "/bin/sh", "-c", "kill -STOP $$; exit 43")
	var err error
	var got *Termination
	var stopped, lost bool
	// Runs before observationChild's one final wait. If the child missed
	// the rendezvous, do not leave it stopped indefinitely.
	t.Cleanup(func() {
		if lost {
			return
		}
		exit, err := retryInterrupted(time.Now, time.Now().Add(time.Second), observeExit, pid)
		if err != nil {
			t.Error(err)
			return
		}
		if exit == nil {
			if err := syscall.Kill(pid, syscall.SIGKILL); err != nil {
				t.Error(err)
			}
			t.Error("stopped child required owned rollback")
		}
	})
	for until := time.Now().Add(time.Second); time.Now().Before(until); {
		// Both supported platforms put si_signo at the start of siginfo_t.
		var info [32]int32
		_, _, errno := syscall.Syscall6(syscall.SYS_WAITID, 1, uintptr(pid),
			uintptr(unsafe.Pointer(&info[0])), syscall.WSTOPPED|syscall.WNOHANG|syscall.WNOWAIT, 0, 0)
		if errno != 0 && errno != syscall.EINTR {
			err, lost = errno, errno == syscall.ECHILD
			break
		}
		if errno == 0 && info[0] == int32(syscall.SIGCHLD) {
			stopped = true
			got, err = observeExit(pid)
			lost = errors.Is(err, syscall.ECHILD)
			break
		}
		time.Sleep(time.Millisecond)
	}
	if !lost {
		if resume := syscall.Kill(pid, syscall.SIGCONT); resume != nil {
			t.Fatalf("resume owned child: %v", resume)
		}
	}
	if !stopped || err != nil || got != nil {
		t.Fatalf("stopped=%t: observer returned %+v, %v", stopped, got, err)
	}
	awaitObservation(t, pid, want)
}
