//go:build ignore

// Launch from a small parent. Linux wait4 can include pre-exec RSS.
package main

import (
	"fmt"
	"os"
	"os/exec"
	"strconv"
	"syscall"
)

func main() {
	code, err := strconv.Atoi(os.Args[1])
	if err != nil {
		panic(err)
	}
	command := exec.Command(os.Args[2], os.Args[3:]...)
	if err := command.Run(); command.ProcessState == nil || command.ProcessState.ExitCode() != code {
		panic(fmt.Sprintf("%v: expected %d", err, code))
	}
	fmt.Println(command.ProcessState.SysUsage().(*syscall.Rusage).Maxrss)
}
