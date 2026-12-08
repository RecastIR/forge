package main

import (
	"encoding/json"
	"os"
	"path/filepath"
	"reflect"
	"strings"
	"testing"
)

func sourceTestFiles() map[string][]byte {
	return map[string][]byte{
		"go.mod":     []byte(qualifiedGoModule),
		"qualify.go": []byte("package main\nfunc main() {}\n"),
	}
}

func TestGoSourceContractControls(t *testing.T) {
	root, err := repository()
	if err != nil {
		t.Fatal(err)
	}
	results, err := goSourceControls(root)
	if err != nil {
		t.Fatal(err)
	}
	want := map[string]string{
		"NET1a-N19-uncommitted-eligible-source":      "rejected",
		"NET1a-N20-committed-unrecorded-source":      "rejected",
		"NET1a-N21-changed-build-constraint":         "rejected",
		"NET1a-N21-changed-target-selection":         "rejected",
		"NET1a-N22-disconnected-driver-model":        "rejected",
		"NET1a-N23-unknown-strengthened-contract":    "rejected",
		"NET1a-N24-historical-scope-promotion":       "rejected",
		"NET1a-P-source-build-excluded":              "accepted",
		"NET1a-P-source-test-only":                   "accepted",
		"NET1a-P-historical-contract-representation": "accepted",
	}
	if len(results) != len(want) {
		t.Fatalf("source-control inventory: got %d, want %d", len(results), len(want))
	}
	for _, result := range results {
		if want[result.Name] != result.Result || result.Reason == "" {
			t.Fatalf("unexpected source control: %+v", result)
		}
		delete(want, result.Name)
	}
	if len(want) != 0 {
		t.Fatalf("missing source controls: %v", want)
	}
}

func TestGoSourceSelectionUsesQualifiedTags(t *testing.T) {
	files := sourceTestFiles()
	files["release.go"] = []byte("//go:build go1.26\n\npackage main\n")
	files["future.go"] = []byte("//go:build go1.27\n\npackage main\n")
	files["custom.go"] = []byte("//go:build net1a_unset_tag\n\npackage main\n")
	files["platform_windows.go"] = []byte("package main\n")
	files["ignored_test.go"] = []byte("package another_test\n")
	names, err := eligibleGoFiles(files, "linux", "amd64")
	if err != nil || !reflect.DeepEqual(names, []string{"qualify.go", "release.go"}) {
		t.Fatalf("qualified Go1.26 Linux selection: %v: %v", names, err)
	}
	names, err = eligibleGoFiles(files, "windows", "amd64")
	if err != nil || !reflect.DeepEqual(names, []string{"platform_windows.go", "qualify.go", "release.go"}) {
		t.Fatalf("qualified Windows selection: %v: %v", names, err)
	}
	for _, directive := range []string{"//go:build goexperiment.regabiargs", "// +build goexperiment.regabiargs", "//+build goexperiment.regabiargs"} {
		files["experiment.go"] = []byte(directive + "\n\npackage main\n")
		if _, err = eligibleGoFiles(files, "linux", "amd64"); err == nil || !strings.Contains(err.Error(), "experiment build constraint") {
			t.Fatalf("unreviewed experiment constraint %s accepted: %v", directive, err)
		}
	}
}

func TestGoSourcePolicyRejectsHiddenInputs(t *testing.T) {
	cases := []struct {
		name, file, content, reason string
	}{
		{"module-replacement", "go.mod", qualifiedGoModule + "replace example.invalid/module => ../other\n", "module/dependency contract"},
		{"module-requirement", "go.mod", qualifiedGoModule + "require example.invalid/module v1.0.0\n", "module/dependency contract"},
		{"cgo", "qualify.go", "package main\nimport \"C\"\n", "cgo or embedded"},
		{"nonstandard-import", "qualify.go", "package main\nimport _ \"example.invalid/module\"\n", "standard-library-only"},
		{"embedded-input", "qualify.go", "package main\nimport _ \"embed\"\n//go:embed payload.txt\nvar payload string\n", "source directive"},
		{"generator", "qualify.go", "package main\n//go:generate anything\n", "source directive"},
		{"linkname", "qualify.go", "package main\n//go:linkname hidden runtime.hidden\n", "source directive"},
		{"object-input", "hidden.syso", "not an object", "non-Go build input"},
		{"assembly-input", "hidden.s", "not assembly", "non-Go build input"},
		{"module-sum", "go.sum", "unused sum", "non-Go build input"},
	}
	for _, test := range cases {
		t.Run(test.name, func(t *testing.T) {
			files := sourceTestFiles()
			files[test.file] = []byte(test.content)
			_, err := eligibleGoFiles(files, "linux", "amd64")
			if err == nil || !strings.Contains(err.Error(), test.reason) {
				t.Fatalf("expected %q, got %v", test.reason, err)
			}
		})
	}
}

func TestGoExplicitBuildHasNoPackageOrAmbientFlags(t *testing.T) {
	inv := goSourceInventory{GOOS: "linux", GOARCH: "amd64", Files: map[string]string{goToolPath + "/z.go": "z", goToolPath + "/a.go": "a"}}
	record := explicitGoBuildCommand(inv, "/repo/tool", "/output/probe")
	want := []string{"go", "build", "-trimpath", "-buildvcs=false", "-mod=readonly", "-o", "/output/probe", "a.go", "z.go"}
	if !reflect.DeepEqual(record.Argv, want) || record.Cwd != "/repo/tool" || record.Name != "build" || record.TimeoutSeconds != 120 {
		t.Fatalf("explicit build differs: %+v", record)
	}
	for key, value := range map[string]string{"GOOS": "linux", "GOARCH": "amd64", "CGO_ENABLED": "0", "GOENV": "off", "GOTOOLCHAIN": "local", "GOWORK": "off", "GOFLAGS": "", "GOEXPERIMENT": "", "GOPROXY": "off", "GOSUMDB": "off", "GOCACHEPROG": ""} {
		if actual, present := record.Environment[key]; !present || actual != value {
			t.Errorf("Go environment %s = %q (present %t), want %q", key, actual, present, value)
		}
	}
}

func TestGoInputManifestRejectsAmbiguity(t *testing.T) {
	valid := goInputsManifest{Schema: 1, Contract: strengthenedGoContract, Files: []string{"a.go", "b.go"}}
	encode := func(value goInputsManifest) []byte {
		raw, err := json.MarshalIndent(value, "", "  ")
		if err != nil {
			t.Fatal(err)
		}
		return append(raw, '\n')
	}
	if _, err := parseGoInputs(encode(valid)); err != nil {
		t.Fatal(err)
	}
	for _, files := range [][]string{{"b.go", "a.go"}, {"a.go", "a.go"}, {"../a.go"}, {"a_test.go"}, {"_ignored.go"}, {"-ldflags=-buildid=controlled.go", "a.go"}} {
		bad := valid
		bad.Files = files
		if _, err := parseGoInputs(encode(bad)); err == nil {
			t.Fatalf("invalid input manifest accepted: %v", files)
		}
	}
	raw := strings.Replace(string(encode(valid)), "\"schema\": 1,", "\"schema\": 1,\n  \"schema\": 1,", 1)
	if _, err := parseGoInputs([]byte(raw)); err == nil {
		t.Fatal("duplicate manifest field accepted")
	}
}

func TestGoDriverPathsAreAbsoluteAndClean(t *testing.T) {
	for _, name := range []string{"driver", "../driver", "/tmp/../driver", "/tmp//driver", "/tmp/driver\x00", `\tmp\driver`} {
		if cleanGoAbsolutePath("linux", name) {
			t.Errorf("unqualified driver path accepted: %q", name)
		}
	}
	if !cleanGoAbsolutePath("linux", "/tmp/driver") || !cleanGoAbsolutePath("windows", `C:\capture\driver.exe`) || cleanGoAbsolutePath("windows", `C:driver.exe`) {
		t.Fatal("target-specific absolute driver path contract")
	}
}

func TestOriginalCommittedGoInventoriesRemainNarrowlyValid(t *testing.T) {
	root, err := repository()
	if err != nil {
		t.Fatal(err)
	}
	for _, revision := range []string{"f4cfc249ea77f25c4431c8571d36a0ea489fad23", "1bb869aef76ee64ef7f4260243d65ec5bba1a964", "4c8fdb42c71f4bb07a7f857620c34bd5ce498108", "51441f27fefc1b92aca82694b93d811118979075"} {
		for _, target := range [][2]string{{"linux", "amd64"}, {"windows", "amd64"}, {"darwin", "arm64"}} {
			if err := validateHistoricalGoInventory(root, revision, target[0], target[1]); err != nil {
				t.Fatalf("%s %v: %v", revision, target, err)
			}
		}
	}
}

func TestSourceManifestContainsEveryCurrentOrdinaryGoInput(t *testing.T) {
	root, err := repository()
	if err != nil {
		t.Fatal(err)
	}
	raw, err := os.ReadFile(filepath.Join(root, filepath.FromSlash(goInputsPath)))
	if err != nil {
		t.Fatal(err)
	}
	manifest, err := parseGoInputs(raw)
	if err != nil {
		t.Fatal(err)
	}
	files, err := workingGoFiles(root)
	if err != nil {
		t.Fatal(err)
	}
	for _, target := range [][2]string{{"linux", "amd64"}, {"windows", "amd64"}, {"darwin", "arm64"}} {
		eligible, err := eligibleGoFiles(files, target[0], target[1])
		if err != nil || !reflect.DeepEqual(eligible, manifest.Files) {
			t.Fatalf("current manifest for %v: %v: %v", target, eligible, err)
		}
	}
}
