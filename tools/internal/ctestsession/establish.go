package ctestsession

import (
	"crypto/rand"
	"encoding/json/v2"
	"fmt"
	"os"
	"os/exec"
	"reflect"
	"time"
)

// Job is retained by the trusted caller, separately from worker storage.
type Job struct{ Root, OwnerSHA, Revision string }
type Capability struct{ Session, ReceiptSHA string }

type receipt struct {
	Schema                                    int
	ReviewSHA, BootstrapModuleSHA             string
	Session, Host, Target, Version, Selection string
	Job                                       Job
	Directory, Lock                           identity
	Source                                    checkout
	Release                                   distribution
	Flags, BootstrapFlags                     []string
	Owner, Worker                             executable
	Bootstrap, Compilation                    closure
}

func bootstrapFlags(revision string) []string {
	return append(bootstrapBuild, "-ldflags", "-X main.revision="+revision)
}

var bootstrapBuild = []string{"-mod=readonly", "-trimpath", "-buildvcs=false", "-pgo=off"}
var flags = []string{"-mod=vendor", "-trimpath", "-buildvcs=false"}

const sealedSchema = 2

func (j Job) check() error {
	if err := native(); err != nil {
		return err
	}
	if _, err := physical(j.Root, true); err != nil {
		return err
	}
	st, err := os.Stat(j.Root)
	if err != nil || st.Mode().Perm() != 0700 || !validHex(j.Revision, 40) || !validHex(j.OwnerSHA, 64) {
		return fmt.Errorf("invalid job")
	}
	if _, err := physical(j.Root+"/owner", false); err != nil {
		return err
	}
	return nil
}

// Establish publishes once, after checking the actual compilation boundary.
// No capability is returned on failure. The caller must also require exit 0.
func (j Job) Establish() (Capability, error) {
	var zero Capability
	if err := j.check(); err != nil {
		return zero, err
	}
	r := receipt{
		Schema: sealedSchema, Job: j, Host: target, Target: target, Version: pin, Flags: flags,
		BootstrapFlags: bootstrapFlags(j.Revision), ReviewSHA: reviewedSHA, BootstrapModuleSHA: sum([]byte(moduleText)),
	}
	start := time.Now()
	var err error
	if r.Source, err = j.scan(); err != nil {
		return zero, err
	}
	if err = r.Source.authenticate(); err != nil {
		return zero, err
	}
	bootstrap, err := j.bootstrapSource(r.Source)
	if err != nil {
		return zero, err
	}
	policy, err := dependencyReview()
	if err != nil {
		return zero, err
	}
	if err = selections(); err != nil {
		return zero, err
	}
	r.Selection = r.Source.Sources[selection]
	if r.Owner, err = inspect(j.Root+"/owner", launcher, nil); err != nil {
		return zero, err
	}
	if r.Owner.SHA256 != j.OwnerSHA {
		return zero, fmt.Errorf("launcher identity")
	}
	if r.Release, err = release(); err != nil {
		return zero, err
	}
	start = phase("source", start)
	for _, dir := range []string{"go", "cache", "tmp"} {
		if _, err := physical(j.Root+"/"+dir, true); err != nil {
			return zero, err
		}
	}
	if err = installation(j.Root+"/go", r.Release); err != nil {
		return zero, err
	}
	c := compiler{j.Root}
	version, err := c.command(bootstrap, "version")
	if err != nil || string(version) != "go version "+pin+" "+target+"\n" {
		return zero, fmt.Errorf("compiler version")
	}
	start = phase("installation", start)
	if r.Bootstrap, err = c.discover(bootstrap, launcher, nil); err != nil {
		return zero, err
	}
	if r.Compilation, err = c.discover(r.Source, reader, policy); err != nil {
		return zero, err
	}
	start = phase("discovery", start)
	stage, err := os.MkdirTemp(j.Root, ".stage-")
	if err != nil {
		return zero, err
	}
	defer os.RemoveAll(stage)
	worker := stage + "/worker"
	args := append([]string{"build"}, flags...)
	if _, err = c.command(r.Source, append(args, "-o", worker, reader)...); err != nil {
		return zero, fmt.Errorf("compilation: %w", err)
	}
	start = phase("compile", start)
	if err = os.Chmod(worker, 0500); err != nil {
		return zero, err
	}
	if r.Worker, err = inspect(worker, reader, policy); err != nil {
		return zero, err
	}
	probe := exec.Command(worker, "--provisioning-selection-sha256")
	probe.Env = []string{"LC_ALL=C"}
	embedded, err := probe.Output()
	if err != nil || string(embedded) != r.Selection+"\n" {
		return zero, fmt.Errorf("selection probe")
	}
	if got, err := hashFile(worker); err != nil || got != r.Worker.SHA256 {
		return zero, fmt.Errorf("worker drift")
	}
	if got, err := c.discover(bootstrap, launcher, nil); err != nil || !reflect.DeepEqual(got, r.Bootstrap) {
		return zero, fmt.Errorf("bootstrap discovery drift: %v", err)
	}
	if got, err := c.discover(r.Source, reader, policy); err != nil || !reflect.DeepEqual(got, r.Compilation) {
		return zero, fmt.Errorf("worker discovery drift: %v", err)
	}
	if _, err := j.bootstrapSource(r.Source); err != nil {
		return zero, err
	}
	if got, err := j.scan(); err != nil || !reflect.DeepEqual(got, r.Source) {
		return zero, fmt.Errorf("source drift: %v", err)
	}
	start = phase("post_build", start)
	var nonce [16]byte
	rand.Read(nonce[:])
	r.Session = fmt.Sprintf("%x", nonce)
	if r.Directory, err = physical(stage, true); err != nil {
		return zero, err
	}
	if err = os.WriteFile(stage+"/lock", nil, 0600); err != nil {
		return zero, err
	}
	if r.Lock, err = physical(stage+"/lock", false); err != nil {
		return zero, err
	}
	data, err := json.Marshal(r, json.Deterministic(true))
	if err != nil {
		return zero, err
	}
	if err = os.WriteFile(stage+"/receipt", data, 0400); err != nil {
		return zero, err
	}
	if err = publish(stage, j.Root+"/"+r.Session); err != nil {
		return zero, err
	}
	phase("publication", start)
	return Capability{r.Session, sum(data)}, nil
}

// Only the job owner can write this namespace. Never reuse a session name.
func publish(stage, dest string) error {
	if _, err := os.Lstat(dest); !os.IsNotExist(err) {
		return fmt.Errorf("occupied publication destination")
	}
	return os.Rename(stage, dest)
}

func phase(name string, start time.Time) time.Time {
	now := time.Now()
	if os.Getenv("FORGE_SEALED_TIMINGS") == "1" {
		fmt.Fprintf(os.Stderr, "sealed %s %d\n", name, now.Sub(start).Nanoseconds())
	}
	return now
}
