// ctest-session is the private job owner behind sealed-ctest.sh.
package main

import (
	"fmt"
	"os"

	"github.com/RecastIR/forge/tools/internal/ctestsession"
)

// Bound by the trusted bootstrap. An ordinary module build has no authority.
var revision string

func command(args []string) error {
	if len(args) >= 3 {
		job := ctestsession.Job{Root: args[1], OwnerSHA: args[2], Revision: revision}
		if args[0] == "establish" && len(args) == 3 {
			cap, err := job.Establish()
			if err != nil {
				return err
			}
			_, err = fmt.Println(cap.Session, cap.ReceiptSHA)
			return err
		}
		if len(args) >= 5 {
			cap := ctestsession.Capability{Session: args[3], ReceiptSHA: args[4]}
			if args[0] == "retire" && len(args) == 5 {
				return job.Retire(cap)
			}
			if args[0] == "run" && len(args) >= 6 && args[5] == "--" {
				return job.Run(cap, args[6:])
			}
		}
	}
	return fmt.Errorf("invalid CTest session invocation")
}
func main() {
	if err := command(os.Args[1:]); err != nil {
		fmt.Fprintln(os.Stderr, "ctest-session:", err)
		os.Exit(70)
	}
}
