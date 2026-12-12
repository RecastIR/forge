package main

import (
	"context"
	"fmt"
	"io"
	"os"
	"os/signal"
	"syscall"
	"time"

	"github.com/RecastIR/forge/tools/internal/cteststage"
)

func replayStage(args []string, stdout, stderr io.Writer) int {
	invalid := func(err error) int {
		if _, writeErr := fmt.Fprintln(stderr, err); writeErr != nil {
			return 5
		}
		return 2
	}
	c, err := cteststage.Parse(args, os.Getenv)
	if err != nil {
		return invalid(err)
	}
	if err = c.CheckPaths(); err != nil {
		return invalid(err)
	}
	// Default signal disposition while waiting for the caller's completed
	// stages. There is no owned guest or detached reader to settle.
	op, err := c.Decode(os.Stdin)
	if err != nil {
		return invalid(err)
	}
	selection, err := policySelections()
	if err != nil {
		fmt.Fprintln(stderr, err)
		return 5
	}
	pipe := make(chan os.Signal, 1)
	signal.Notify(pipe, syscall.SIGPIPE)
	defer signal.Stop(pipe)
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	owner := cteststage.Owner{Selection: selection, Stdout: stdout, Stderr: stderr, Now: time.Now}
	_, status := owner.Run(ctx, op)
	return status
}
