package ctestsession

import (
	"errors"
	"fmt"
	"runtime"
	"syscall"
)

func native() error {
	translated, err := syscall.SysctlUint32("sysctl.proc_translated")
	if (err != nil && !errors.Is(err, syscall.ENOENT)) || translated != 0 {
		return fmt.Errorf("translated or unknown Darwin execution")
	}
	if runtime.GOARCH == "amd64" {
		arm, err := syscall.SysctlUint32("hw.optional.arm64")
		if arm != 0 || (err != nil && !errors.Is(err, syscall.ENOENT)) {
			return fmt.Errorf("non-native Darwin amd64")
		}
	} else if runtime.GOARCH != "arm64" {
		return fmt.Errorf("unsupported Darwin architecture")
	}
	return nil
}
