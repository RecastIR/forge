//go:build darwin || linux

package main

import (
	"context"
	"crypto/sha256"
	"debug/buildinfo"
	"encoding/hex"
	"os"
	"os/exec"
	"path/filepath"
	"reflect"
	"runtime"
	"testing"
	"time"
)

func TestProducerSourceDigestBindsNamesBytesAndCompleteInventory(t *testing.T) {
	first := map[string]string{"b.go": "hash-b", "a.go": "hash-a"}
	second := map[string]string{"a.go": "hash-a", "b.go": "hash-b"}
	if sourceDigest(first) != sourceDigest(second) {
		t.Fatal("source digest depends on map insertion order")
	}
	for name, altered := range map[string]map[string]string{
		"missing": {"a.go": "hash-a"},
		"renamed": {"c.go": "hash-a", "b.go": "hash-b"},
		"changed": {"a.go": "changed", "b.go": "hash-b"},
		"added":   {"a.go": "hash-a", "b.go": "hash-b", "c.go": "extra"},
	} {
		t.Run(name, func(t *testing.T) {
			if sourceDigest(first) == sourceDigest(altered) {
				t.Fatal("changed source identity was accepted")
			}
		})
	}
}

func TestTrustedProducerInventoryMatchesSnapshot(t *testing.T) {
	root, err := filepath.Abs("../..")
	if err != nil {
		t.Fatal(err)
	}
	c, err := newCapture(root, t.TempDir(), "macosx")
	if err != nil {
		t.Fatal(err)
	}
	trusted, err := trustedSources(root)
	if err != nil || !reflect.DeepEqual(trusted, c.report.Inputs) {
		t.Fatalf("complete snapshot differs from trusted source inventory: %v", err)
	}
	if _, exists := trusted["tools/compilation-units/provenance_test.go"]; !exists {
		t.Fatal("pinned test sources were omitted from producer inventory")
	}
}

func TestProducerArtifactRejectsChangedBytesLengthAndSymlinks(t *testing.T) {
	directory := t.TempDir()
	path := filepath.Join(directory, "runner")
	data := []byte("original runner bytes")
	if err := os.WriteFile(path, data, 0o600); err != nil {
		t.Fatal(err)
	}
	hash := sha256.Sum256(data)
	item := artifact{Path: "runner", SHA256: hex.EncodeToString(hash[:]), Size: int64(len(data))}
	if err := retainedProducerArtifact(directory, item); err != nil {
		t.Fatal(err)
	}
	wrongSize := item
	wrongSize.Size++
	if err := retainedProducerArtifact(directory, wrongSize); err == nil {
		t.Fatal("wrong producer artifact length accepted")
	}
	if err := os.WriteFile(path, []byte("modified runner bytes"), 0o600); err != nil {
		t.Fatal(err)
	}
	if err := retainedProducerArtifact(directory, item); err == nil {
		t.Fatal("changed runner bytes accepted")
	}
	if err := os.Symlink(path, filepath.Join(directory, "link")); err != nil {
		t.Fatal(err)
	}
	item.Path = "link"
	if err := retainedProducerArtifact(directory, item); err == nil {
		t.Fatal("symlink producer artifact accepted")
	}
	item.Path = "../outside"
	if err := retainedProducerArtifact(directory, item); err == nil {
		t.Fatal("escaping producer artifact path accepted")
	}
}

func TestProducerManifestRejectsAmbiguousJSON(t *testing.T) {
	for name, text := range map[string]string{
		"duplicate-source": `{"source_digest":"one","source_digest":"two"}`,
		"unknown-field":    `{"schema":"forge-build1-runner-build-v1","approve_any_binary":true}`,
		"trailing-object":  `{"schema":"forge-build1-runner-build-v1"}{"schema":"changed"}`,
	} {
		t.Run(name, func(t *testing.T) {
			var record buildRecord
			if err := decodeBuildRecord([]byte(text), &record); err == nil {
				t.Fatal("ambiguous producer record was accepted")
			}
		})
	}
}

func TestPinnedBuildRetainsObservableSourceIdentity(t *testing.T) {
	if runtime.Version() != goVersion {
		t.Fatalf("producer build test requires %s", goVersion)
	}
	directory := t.TempDir()
	source := "package main\nvar builtSourceDigest, builtRevision, builtTree, builtSchemas string\nfunc main() { println(builtSourceDigest, builtRevision, builtTree, builtSchemas) }\n"
	if err := os.WriteFile(filepath.Join(directory, "main.go"), []byte(source), 0o600); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(directory, "go.mod"), []byte("module producer-control\n\ngo 1.27\n\ntoolchain go1.27.4\n"), 0o600); err != nil {
		t.Fatal(err)
	}
	record := buildRecord{SourceDigest: "fixture-source-digest", Revision: "fixture-revision", Tree: "fixture-tree"}
	executable := filepath.Join(directory, "runner")
	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()
	child := exec.CommandContext(ctx, filepath.Join(runtime.GOROOT(), "bin", "go"), goBuildArguments(record, executable)...)
	child.Dir = directory
	child.Env = append(os.Environ(), "GOTOOLCHAIN=local", "GOWORK=off", "GOENV=off", "GOFLAGS=", "GOPROXY=off", "GOSUMDB=off", "CGO_ENABLED=0")
	if output, err := child.CombinedOutput(); err != nil {
		t.Fatalf("real pinned build failed: %v\n%s", err, output)
	}
	info, err := buildinfo.ReadFile(executable)
	if err != nil || info.GoVersion != goVersion || buildSettings(info)["-ldflags"] != buildFlags(record) {
		t.Fatalf("source identity is not observable in the actual compiled binary: %v", err)
	}
}
