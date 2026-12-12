// Measure the proposed isolated command build. No install or executable reuse.
package main

import (
	"bytes"
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"io/fs"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"time"
)

type result struct {
	Host, Pin, SHA256 string
	BinaryBytes       int64
	CacheBytes        []int64
	ColdNS, WarmNS    []int64
}

func check(err error) {
	if err != nil {
		panic(err)
	}
}

func trial(folder string, r *result) {
	cache := filepath.Join(folder, "cache")
	binary := filepath.Join(folder, "ctest-junit")
	env := []string{"PATH=" + os.Getenv("PATH"), "LC_ALL=C", "GOTOOLCHAIN=local", "GOWORK=off",
		"GOENV=off", "GOPROXY=off", "GOSUMDB=off", "GOFLAGS=", "CGO_ENABLED=0", "GOCACHE=" + cache}
	run := func(args ...string) []byte {
		cmd := exec.Command("go", args...)
		cmd.Dir, cmd.Env, cmd.Stderr = "tools", env, os.Stderr
		out, err := cmd.Output()
		check(err)
		return out
	}
	if string(bytes.TrimSpace(run("version"))) != "go version "+r.Pin+" "+r.Host {
		panic("wrong Go toolchain")
	}
	for _, dst := range []*[]int64{&r.ColdNS, &r.WarmNS} {
		start := time.Now()
		run("build", "-mod=readonly", "-trimpath", "-buildvcs=false", "-o", binary, "./ctest-junit")
		*dst = append(*dst, time.Since(start).Nanoseconds())
		data, err := os.ReadFile(binary)
		check(err)
		digest := fmt.Sprintf("%x", sha256.Sum256(data))
		if r.SHA256 != "" && r.SHA256 != digest {
			panic("different binary")
		}
		r.SHA256, r.BinaryBytes = digest, int64(len(data))
		check(os.Remove(binary))
	}
	var count int64
	check(filepath.WalkDir(cache, func(_ string, entry fs.DirEntry, err error) error {
		if err != nil || entry.IsDir() {
			return err
		}
		info, err := entry.Info()
		if err == nil {
			count += info.Size()
		}
		return err
	}))
	r.CacheBytes = append(r.CacheBytes, count)
}

func sample(root string, r *result) {
	folder, err := os.MkdirTemp(root, "cold-")
	check(err)
	defer func() { check(os.RemoveAll(folder)) }()
	trial(folder, r)
}

func main() {
	root, err := filepath.Abs("build")
	check(err)
	r := result{Host: runtime.GOOS + "/" + runtime.GOARCH, Pin: "go1.27.4"}
	for range 5 {
		sample(root, &r)
	}
	enc := json.NewEncoder(os.Stdout)
	enc.SetIndent("", "  ")
	check(enc.Encode(r))
}
