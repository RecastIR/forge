//go:build linux

package reservedwait

import (
	"os"
	"strconv"
	"testing"
)

func TestObserveLinuxVisibility(t *testing.T) {
	self := strconv.Itoa(os.Getpid())
	const mount = "123 45 0:1 / /proc rw,nosuid - proc proc rw"
	if err := checkProcView(self, mount+"\n"); err != nil {
		t.Fatal(err)
	}
	if err := checkProcView("other", mount); err == nil {
		t.Fatal("accepted a foreign PID namespace")
	}
	for _, view := range []string{
		"", "malformed", mount + "\n" + mount, mount + ",hidepid=2",
		"123 45 0:1 / /proc rw,hidepid=invisible - proc proc rw",
		"123 45 0:1 / /proc rw - tmpfs tmpfs rw",
		"123 45 0:1 /subtree /proc rw - proc proc rw",
	} {
		if err := checkProcView(self, view); err == nil {
			t.Errorf("accepted incomplete procfs view %q", view)
		}
	}
}
