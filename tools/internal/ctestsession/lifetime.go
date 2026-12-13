package ctestsession

import (
	"bytes"
	"encoding/json/v2"
	"fmt"
	"os"
	"reflect"
	"runtime"
	"strings"
	"syscall"
	"time"
)

func decode(data []byte) (receipt, error) {
	var r receipt
	if err := json.Unmarshal(data, &r, json.RejectUnknownMembers(true)); err != nil {
		return r, err
	}
	// All fields required, including zero-valued fields. Canonical re-encoding
	// also rejects null in place of an array, map or scalar.
	encoded, err := json.Marshal(r, json.Deterministic(true))
	if err != nil || !bytes.Equal(data, encoded) {
		return r, fmt.Errorf("noncanonical or missing receipt field")
	}
	if r.Schema != sealedSchema || r.Host != target || r.Target != target || r.Version != pin || !reflect.DeepEqual(r.Flags, flags) ||
		r.ReviewSHA != reviewedSHA || r.Source.Sources[reviewedContract] != reviewedSHA ||
		r.BootstrapModuleSHA != sum([]byte(moduleText)) || r.Owner.LinkedModule != "" ||
		r.Worker.LinkedModule != xmlModule+"@"+xmlVersion || !validHex(r.Source.Sources[processInventory], 64) ||
		!reflect.DeepEqual(r.BootstrapFlags, bootstrapFlags(r.Job.Revision)) ||
		r.Owner.Package != launcher || r.Worker.Package != reader || r.Owner.SHA256 != r.Job.OwnerSHA ||
		r.Source.Revision != r.Job.Revision || r.Source.Sources[selection] != r.Selection ||
		!validHex(r.Selection, 64) || !validHex(r.Worker.SHA256, 64) || len(r.Compilation.Packages[reader]) == 0 || len(r.Bootstrap.Packages[launcher]) == 0 {
		return r, fmt.Errorf("invalid provenance")
	}
	return r, nil
}

func (j Job) acquire(cap Capability, mode int) (*os.File, receipt, error) {
	var r receipt
	if err := j.check(); err != nil {
		return nil, r, err
	}
	if !validHex(cap.Session, 32) || !validHex(cap.ReceiptSHA, 64) {
		return nil, r, fmt.Errorf("invalid capability")
	}
	dir := j.Root + "/" + cap.Session
	id, err := physical(dir, true)
	if err != nil {
		return nil, r, err
	}
	lock, err := os.OpenFile(dir+"/lock", os.O_RDWR|syscall.O_NOFOLLOW|syscall.O_NONBLOCK, 0)
	if err != nil {
		return nil, r, err
	}
	fail := func(err error) (*os.File, receipt, error) { lock.Close(); return nil, r, err }
	if err = syscall.Flock(int(lock.Fd()), mode); err != nil {
		return fail(err)
	}
	// A queued reader may now own a descriptor to a retired directory.
	again, err := physical(dir, true)
	if err != nil || id != again {
		return fail(fmt.Errorf("retired session"))
	}
	lockID, err := physical(dir+"/lock", false)
	if err != nil {
		return fail(err)
	}
	held, err := lock.Stat()
	if err != nil {
		return fail(err)
	}
	current, err := os.Stat(dir + "/lock")
	if err != nil || !os.SameFile(held, current) {
		return fail(fmt.Errorf("changed lock"))
	}
	entries, err := os.ReadDir(dir)
	if err != nil || len(entries) != 3 {
		return fail(fmt.Errorf("incomplete or foreign publication"))
	}
	if _, err = physical(dir+"/receipt", false); err != nil {
		return fail(err)
	}
	data, err := os.ReadFile(dir + "/receipt")
	if err != nil || sum(data) != cap.ReceiptSHA {
		return fail(fmt.Errorf("receipt identity"))
	}
	if r, err = decode(data); err != nil {
		return fail(err)
	}
	ownerID, err := physical(j.Root+"/owner", false)
	if err != nil || r.Job != j || r.Owner.File != ownerID || r.Session != cap.Session || id != r.Directory || r.Lock != lockID {
		return fail(fmt.Errorf("incorrect association"))
	}
	workerID, err := physical(dir+"/worker", false)
	if err != nil || workerID != r.Worker.File {
		return fail(fmt.Errorf("worker association"))
	}
	return lock, r, nil
}

// Accept the existing reader syntax, including -- before a report. Never let
// a flag select another checkout. Leave report names and worker errors intact.
func boundRoot(args []string, root string) bool {
	if len(args) > 0 && args[0] == "--replay-stage" {
		return len(args) == 7 && args[1] == "--scope" &&
			(args[2] == "dev" || args[2] == "sanitize" || args[2] == "release" || args[2] == "native") &&
			args[3] == "--run-id" && args[4] != "" && args[5] == "--evidence" && strings.HasPrefix(args[6], "/")
	}
	// Admission fixes the root and both canonical inventories in the worker.
	// Only the configured evidence and report paths vary by operation.
	if len(args) > 0 && args[0] == "--admit" {
		return len(args) == 9 && args[1] == "--preset" &&
			(args[2] == "dev" || args[2] == "sanitize" || args[2] == "release") &&
			args[3] == "--run-id" && args[4] != "" && args[5] == "--inventory" &&
			args[6] != "" && args[7] == "--" && args[8] != ""
	}
	if len(args) == 0 || (args[0] != "--policy" && args[0] != "--evidence") {
		return true
	}
	for i := 1; i < len(args); i++ {
		s := args[i]
		if s == "--" || !strings.HasPrefix(s, "-") {
			break
		}
		name, value, has := strings.Cut(strings.TrimLeft(s, "-"), "=")
		if name != "root" && name != "suite" {
			continue
		}
		if !has {
			i++
			if i == len(args) {
				break
			}
			value = args[i]
		}
		if name == "root" && value != "." && value != root {
			return false
		}
	}
	return true
}

// Run replaces this process. The open file description, not this Go process,
// holds the read lock for the full worker lifetime.
func (j Job) Run(cap Capability, args []string) error {
	start := time.Now()
	lock, r, err := j.acquire(cap, syscall.LOCK_SH)
	if err != nil {
		return err
	}
	defer lock.Close()
	start = phase("acquire", start)
	liveStage := len(args) > 0 && (args[0] == "--live-stage" || args[0] == "--fixture-stage")
	if liveStage {
		if (len(args) != 9 && !(len(args) == 10 && args[9] == "--registration-only")) || args[1] != "--scope" || (args[2] != "native" && args[2] != "dev" && args[2] != "sanitize" && args[2] != "release") ||
			args[3] != "--run-id" || args[4] == "" || args[5] != "--evidence" || !strings.HasPrefix(args[6], "/") ||
			args[7] != "--revision" || args[8] != j.Revision {
			return fmt.Errorf("incompatible live stage")
		}
	}
	live, err := j.scan()
	if err != nil || !reflect.DeepEqual(live, r.Source) || !boundRoot(args, r.Source.Root) {
		return fmt.Errorf("inapplicable checkout or source: %v", err)
	}
	start = phase("applicability", start)
	worker := j.Root + "/" + cap.Session + "/worker"
	hash, err := hashFile(worker)
	if err != nil || hash != r.Worker.SHA256 {
		return fmt.Errorf("worker identity")
	}
	phase("worker", start)
	if _, _, errno := syscall.Syscall(syscall.SYS_FCNTL, lock.Fd(), syscall.F_SETFD, 0); errno != 0 {
		return errno
	}
	env := os.Environ()
	if liveStage {
		if err = os.Setenv("FORGE_SEALED_SOURCE_SHA", r.Source.applicationSHA()); err != nil {
			return err
		}
		// The worker retains the session, external programs must not inherit it.
		if err = os.Setenv("FORGE_SEALED_LOCK_FD", fmt.Sprint(lock.Fd())); err != nil {
			return err
		}
		env = os.Environ()
	}
	err = syscall.Exec(worker, append([]string{worker}, args...), env)
	runtime.KeepAlive(lock)
	return err
}

// Retire still works after source drift. Never sweep an unowned directory.
func (j Job) Retire(cap Capability) error {
	lock, r, err := j.acquire(cap, syscall.LOCK_EX)
	if err != nil {
		return err
	}
	defer lock.Close()
	dir := j.Root + "/" + cap.Session
	if got, err := hashFile(dir + "/worker"); err != nil || got != r.Worker.SHA256 {
		return fmt.Errorf("foreign worker")
	}
	tomb, err := os.MkdirTemp(j.Root, ".retired-")
	if err != nil {
		return err
	}
	defer os.Remove(tomb)
	if err = os.Rename(dir, tomb+"/owned"); err != nil {
		return err
	}
	for _, name := range []string{"/worker", "/receipt", "/lock", ""} {
		if err = os.Remove(tomb + "/owned" + name); err != nil {
			return err
		}
	}
	return nil
}
