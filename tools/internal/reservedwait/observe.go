//go:build darwin || linux

package reservedwait

import (
	"fmt"
	"syscall"
)

// Both platforms use SIGCHLD and the same CLD_* values. A freshly zeroed
// waitid buffer with no event is the only nonterminal success besides a
// known stop/continue notification. No such event ever authorizes a reap.
func waitIDOutcome(pid int, signo, code, gotPID, status int32) (*Termination, error) {
	if signo == 0 && code == 0 && gotPID == 0 && status == 0 {
		return nil, nil
	}
	if signo != int32(syscall.SIGCHLD) || int(gotPID) != pid {
		return nil, fmt.Errorf("waitid(%d) returned signal %d for pid %d", pid, signo, gotPID)
	}

	const (
		exited    = 1
		killed    = 2
		dumped    = 3
		trapped   = 4
		stopped   = 5
		continued = 6
	)
	switch code {
	case exited:
		if status >= 0 && status <= 255 {
			return &Termination{Code: int(status)}, nil
		}
	case killed, dumped:
		if status > 0 && status < 128 {
			return &Termination{Code: -1, Signal: int(status)}, nil
		}
	case trapped, stopped, continued:
		return nil, nil
	}
	return nil, fmt.Errorf("waitid(%d) invalid code %d, status %d", pid, code, status)
}
