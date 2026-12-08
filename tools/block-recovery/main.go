// Command block-recovery is an isolated REC.1 structure experiment. It never
// executes guest bytes, generates LLVM IR, or changes production admission.
package main

import (
	"flag"
	"fmt"
	"os"
	"path/filepath"
)

func main() {
	root := flag.String("root", "../..", "repository root")
	out := flag.String("out", "", "fresh capture directory")
	prepare := flag.String("prepare-build", "", "fresh bound-producer build directory")
	build := flag.String("build-manifest", "", "producer build.json from prepare-build")
	objdump := flag.String("objdump", "objdump", "GNU objdump Debian 2.44 executable")
	historical := flag.String("verify", "", "historically verify retained receipt and references")
	reproduction := flag.String("reproduce", "", "verify historical evidence and compare current source/applicability")
	development := flag.Bool("development", false, "allow uncommitted inputs for temporary development build; historical verification rejects these captures")
	flag.Parse()
	absolute, err := filepath.Abs(*root)
	if err != nil {
		fail(err)
	}
	actions := 0
	for _, value := range []string{*out, *prepare, *historical, *reproduction} {
		if value != "" {
			actions++
		}
	}
	if actions != 1 || flag.NArg() != 0 {
		fail(fmt.Errorf("select exactly one of -prepare-build, -out, -verify, -reproduce"))
	}
	resolve := func(path string) string {
		if filepath.IsAbs(path) {
			return path
		}
		return filepath.Join(absolute, path)
	}
	switch {
	case *prepare != "":
		err = prepareBuild(absolute, resolve(*prepare), *development)
	case *historical != "":
		err = verify(absolute, resolve(*historical), false)
	case *reproduction != "":
		err = verify(absolute, resolve(*reproduction), true)
	default:
		if *build == "" {
			fail(fmt.Errorf("capture requires -build-manifest"))
		}
		err = capture(absolute, resolve(*out), resolve(*build), *objdump)
	}
	if err != nil {
		fail(err)
	}
	fmt.Println("REC.1 requested research check passed; CPU and execution qualification remain not established.")
}

func fail(err error) { fmt.Fprintln(os.Stderr, "REC.1:", err); os.Exit(1) }
