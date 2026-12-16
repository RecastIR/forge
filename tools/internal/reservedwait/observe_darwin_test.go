//go:build darwin

package reservedwait

import (
	"os"
	"path/filepath"
	"slices"
	"strconv"
	"syscall"
	"testing"
	"time"
	"unsafe"
)

func TestObserveDarwinInvalidMembership(t *testing.T) {
	if got := unsafe.Sizeof(darwinChildInfo{}); got != 104 {
		t.Fatalf("Darwin siginfo_t size %d", got)
	}
	for _, n := range []uintptr{0, 1, 3, 5, 7, 9, 12} {
		if _, err := darwinMembers(12, [2]int32{12, 14}, n); err == nil {
			t.Errorf("accepted %d bytes", n)
		}
	}
	if _, err := darwinMembers(12, [2]int32{14, 0}, 4); err == nil {
		t.Error("accepted incomplete singleton")
	}
	for _, ids := range [][2]int32{{12, 12}, {0, 14}, {12, -1}} {
		if _, err := darwinMembers(12, ids, 8); err == nil {
			t.Errorf("accepted invalid members %v", ids)
		}
	}
}

// This independent binding uses the same system library as the reviewed
// Python owner. Its result must agree on the actual identities, not just a
// count. The process is outside the group it observes.
func checkLibproc(t *testing.T, dir string, want []int) {
	t.Helper()
	members, err := observeMembers(want[0], time.Now().Add(time.Second))
	slices.Sort(members)
	expected := slices.Clone(want)
	slices.Sort(expected)
	if err != nil || !slices.Equal(members, expected) {
		t.Fatalf("proc_info returned %v, %v, want %v", members, err, expected)
	}
	const probe = `
import ctypes as c, sys
expected = list(map(int, sys.argv[1:]))
query = c.CDLL("/usr/lib/libproc.dylib", use_errno=True).proc_listpgrppids
query.argtypes = (c.c_int, c.c_void_p, c.c_int)
query.restype = c.c_int
buf = (c.c_int * 2)()
n = query(expected[0], buf, c.sizeof(buf))
if n != len(expected) or sorted(buf[:n]) != sorted(expected):
    raise RuntimeError((n, list(buf), c.get_errno(), expected))
`
	args := []string{"/usr/bin/python3", "-ISB", "-c", probe}
	for _, pid := range want {
		args = append(args, strconv.Itoa(pid))
	}
	check := observationChild(t, dir, Termination{}, args...)
	awaitObservation(t, check, Termination{})
}

func TestObserveDarwinParity(t *testing.T) {
	dir := t.TempDir()
	// The leader cannot exit until kqueue is armed. Its child leaves
	// cooperatively on release and has a bounded fallback even on test failure.
	const script = `
import os, time
def wait(name):
    until = time.monotonic() + 5
    while not os.path.exists(name):
        if time.monotonic() >= until:
            os._exit(90)
        time.sleep(0.005)
wait("fork")
child = os.fork()
if child == 0:
    wait("release")
    os._exit(0)
with open("child", "w") as f:
    f.write(str(child))
os._exit(19)
`
	want := Termination{Code: 19}
	pid := observationChild(t, dir, want, "/usr/bin/python3", "-ISB", "-c", script)
	kq, err := syscall.Kqueue()
	if err != nil {
		t.Fatal(err)
	}
	syscall.CloseOnExec(kq)
	defer func() {
		if err := syscall.Close(kq); err != nil {
			t.Error(err)
		}
	}()
	var ev [1]syscall.Kevent_t
	syscall.SetKevent(&ev[0], pid, syscall.EVFILT_PROC, syscall.EV_ADD|syscall.EV_ONESHOT)
	ev[0].Fflags = syscall.NOTE_EXIT
	if _, err := syscall.Kevent(kq, ev[:], nil, nil); err != nil {
		t.Fatal(err)
	}
	if got, err := observeExit(pid); err != nil || got != nil {
		t.Fatalf("running child reported %+v, %v", got, err)
	}
	checkLibproc(t, dir, []int{pid})
	if err := os.WriteFile(filepath.Join(dir, "fork"), nil, 0o600); err != nil {
		t.Fatal(err)
	}
	release := func() {
		if err := os.WriteFile(filepath.Join(dir, "release"), nil, 0o600); err != nil {
			t.Error(err)
		}
	}
	t.Cleanup(release)
	timeout := syscall.NsecToTimespec(int64(3 * time.Second))
	n, err := syscall.Kevent(kq, nil, ev[:], &timeout)
	if err != nil || n != 1 || ev[0].Ident != uint64(pid) || ev[0].Flags&syscall.EV_ERROR != 0 || ev[0].Fflags&syscall.NOTE_EXIT == 0 {
		t.Fatalf("kqueue exit %d: %v, %v", n, ev, err)
	}
	awaitObservation(t, pid, want)
	raw, err := os.ReadFile(filepath.Join(dir, "child"))
	if err != nil {
		t.Fatal(err)
	}
	child, err := strconv.Atoi(string(raw))
	if err != nil || child <= 1 || child == pid {
		t.Fatalf("invalid child identity %q", raw)
	}
	checkLibproc(t, dir, []int{pid, child})
	release()
	for until := time.Now().Add(time.Second); time.Now().Before(until); {
		members, err := observeMembers(pid, time.Now().Add(time.Second))
		if err != nil {
			t.Fatal(err)
		}
		if slices.Equal(members, []int{pid}) {
			checkLibproc(t, dir, []int{pid})
			return
		}
		time.Sleep(time.Millisecond)
	}
	t.Fatal("controlled descendant did not settle")
}
