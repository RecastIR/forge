package ctestsession

import (
	"bytes"
	"fmt"
	"runtime"
	"syscall"
)

func native() error {
	var host syscall.Utsname
	if err := syscall.Uname(&host); err != nil {
		return err
	}
	var name []byte
	for _, b := range host.Machine {
		name = append(name, byte(b))
	}
	machine := string(bytes.TrimRight(name, "\x00"))
	if (runtime.GOARCH == "amd64" && machine == "x86_64") || (runtime.GOARCH == "arm64" && machine == "aarch64") {
		return nil
	}
	return fmt.Errorf("unsupported native host %s", machine)
}
