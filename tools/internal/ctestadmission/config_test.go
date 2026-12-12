package ctestadmission

import (
	"errors"
	"fmt"
	"strconv"
	"strings"
	"testing"
)

// The three interdependent Release registrations produced by
// process_evidence_fixtures.configured. The full-suite comparison is
// independent and also exercises the native lift command relationships.
const releaseRegistration = `{"tests":[
{"name":"fixtures","command":["python","-B","/tests/fixtures/generate.py","/build/fixtures/Release",
"--mc","/llvm/llvm-mc","--link","/llvm/lld-link","--dlltool","/llvm/llvm-dlltool","--clang","/llvm/clang",
"--readobj","/llvm/llvm-readobj"],"properties":[{"name":"FIXTURES_SETUP","value":["pe_images"]}]},
{"name":"guest_process","command":["python","-B","/tests/integration/test_process.py","--group=process",
"/build/forge","/build/fixtures/Release","/llvm/opt","/llvm/llc","/build/tests/lift_contract",
"/build/tests/CMakeFiles/process_harness.dir/support/process.cpp.o",
"/build/tests/CMakeFiles/abi_service_harness.dir/support/abi_services.cpp.o",
"/build/libforge_runtime.a","xcrun","--sdk","macosx","/usr/bin/c++","-arch","arm64"],
"properties":[{"name":"FIXTURES_REQUIRED","value":["pe_images"]},{"name":"DEPENDS","value":["fixtures"]},
{"name":"RESOURCE_LOCK","value":["guest_process"]},{"name":"SKIP_RETURN_CODE","value":77},
{"name":"TIMEOUT","value":95},{"name":"WORKING_DIRECTORY","value":"/build/tests"}]},
{"name":"native_executable","command":["executable","executable","executable","executable",
"/build/fixtures/Release","/build/forge","contract","/llvm/opt","/llvm/llc","readobj","invalid",
"/build/tests/CMakeFiles/process_harness.dir/support/process.cpp.o","startup","/build/libforge_runtime.a","macosx"]}
]}`

func checkRelease(s string) (map[string]string, error) {
	return configure([]byte(s), "release", "", []string{"fixtures", "guest_process", "native_executable"}, nil)
}

func TestConfiguredCommands(t *testing.T) {
	for _, edit := range [][2]string{
		{"95", "95.0"}, {"77", "7.7e1"}, {"95", "95"}, {"/build/fixtures/", "/build/./fixtures//"},
		{`"name":"guest_process"`, `"config":"Release","name":"guest_process"`},
		{`"value":95}`, `"value":95},{"name":"COST","value":1}`},
	} {
		cmd, err := checkRelease(strings.Replace(releaseRegistration, edit[0], edit[1], 1))
		if err != nil || cmd["guest_process"] != "2c20f7b1c9225c39db7f2865401410b66f5e9e4cfc1926761b50d7a69117ba4a" {
			t.Errorf("valid edit %q: %v %v", edit, cmd, err)
		}
	}
	for _, edit := range [][3]string{
		{`"name":"guest_process"`, `"config":null,"name":"guest_process"`, "invalid scheduling"},
		{`"value":95}`, `"value":95},{"name":"EXTRA","value":1}`, "invalid scheduling"},
		{`"value":95`, `"value":95,"\u0076alue":95`, "duplicate process inventory key"},
		{`"value":95}`, `"value":95},{"name":"TIMEOUT","value":95}`, "duplicate process inventory key"},
		{"95", `"95"`, "invalid scheduling"}, {"77", "true", "invalid scheduling"},
		{"95", "null", "invalid scheduling"}, {"95", "95.0001", "invalid scheduling"},
		{"95", "NaN", "invalid scheduling"}, {"95", "Infinity", "invalid scheduling"}, {"95", "-Infinity", "invalid scheduling"},
		{"RESOURCE_LOCK", "OTHER", "invalid scheduling"}, {"fixtures/Release", "fixtures/Debug", "wrong process fixture"},
		{"-arch", "-architecture", "wrong native CTest command"}, {"arm64", "x86_64", "wrong native CTest command"},
		{"/llvm/opt", "/llvm/../llvm/opt", "wrong native CTest command"}, {"--sdk", "--sdk2", "wrong native CTest command"},
		{"native_executable", "fixtures", "inventory differs"}, {"\"executable\"", "\"test_process.py\"", "group selection"},
	} {
		_, err := checkRelease(strings.Replace(releaseRegistration, edit[0], edit[1], 1))
		if err == nil || !strings.Contains(err.Error(), edit[2]) {
			t.Errorf("edit %q: %v", edit, err)
		}
	}
}

func TestJSONLimitEdges(t *testing.T) {
	for _, delta := range []int{-1, 0, 1} {
		check := func(name string, err error) {
			t.Helper()
			if (delta <= 0 && err != nil) || (delta > 0 && !errors.Is(err, errLimit)) {
				t.Errorf("%s delta %d: %v", name, delta, err)
			}
		}
		_, err := checkRelease(releaseRegistration + strings.Repeat(" ", maxConfiguredBytes+delta-len(releaseRegistration)))
		check("inventory bytes", err)
		for _, depth := range []int{32, 64} {
			raw := strings.Repeat("[", depth+delta) + strings.Repeat("]", depth+delta)
			check(fmt.Sprintf("depth %d", depth), checkJSON([]byte(raw), depth, "test"))
		}
		n := maxJSONMembers + delta
		raw := "[" + strings.Repeat("{},", n-1) + "{}]"
		check("array", checkJSON([]byte(raw), 64, "test"))
		var obj strings.Builder
		obj.WriteByte('{')
		for i := range n {
			if i != 0 {
				obj.WriteByte(',')
			}
			obj.WriteString(strconv.Quote(strconv.Itoa(i)) + ":null")
		}
		obj.WriteByte('}')
		check("object", checkJSON([]byte(obj.String()), 64, "test"))
	}
}

func TestIgnoredMetadataIntegerConversion(t *testing.T) {
	const detail = "Exceeds the limit (4300 digits) for integer string conversion: value has 4301 digits; use sys.set_int_max_str_digits() to increase the limit"
	for _, sign := range []string{"", "-"} {
		for _, tc := range []struct {
			count        int
			suffix, want string
		}{
			{4299, "", ""}, {4300, "", ""}, {4301, "", detail}, {4301, "e-4300", ""}, {4301, ".0", ""},
		} {
			number := sign + strings.Repeat("1", tc.count) + tc.suffix
			_, err := checkRelease(`{"metadata":[` + number + `],` + releaseRegistration[1:])
			if (err == nil) != (tc.want == "") || err != nil && err.Error() != tc.want {
				t.Errorf("%s%d digits %s: %v", sign, tc.count, tc.suffix, err)
			}
		}
	}
}

func TestInvalidJSON(t *testing.T) {
	for _, input := range []string{"", "   ", `{"tests":`, `{"tests":[]}{}`, `{"tests": [{}`, `{"tests":[],"unused":{"a":1,"a":0}}`} {
		if err := checkJSON([]byte(input), 64, "test"); err == nil {
			t.Errorf("accepted %q", input)
		}
	}
}

func TestInventoryDiagnostics(t *testing.T) {
	for _, tc := range []struct{ raw, want string }{
		{`{}`, "'tests'"},
		{`{"tests":null}`, "'NoneType' object is not iterable"},
		{`{"tests":[{}]}`, "'name'"},
		{`{"tests":[1]}`, "'int' object is not subscriptable"},
		{`{"tests":["abc"]}`, "string indices must be integers, not 'str'"},
		{`{"tests":[`, "Expecting value: line 1 column 11 (char 10)"},
		{`{"tests": []}x`, "Extra data: line 1 column 14 (char 13)"},
		{strings.Replace(releaseRegistration, `"command":`, `"command":null,"ignored":`, 1), "'NoneType' object is not iterable"},
		{strings.Replace(releaseRegistration, `"properties":`, `"properties":null,"ignored":`, 1), "'NoneType' object is not iterable"},
	} {
		if _, err := checkRelease(tc.raw); err == nil || err.Error() != tc.want {
			t.Errorf("expected %q, got %v", tc.want, err)
		}
	}
	// Recovering a numeric field diagnostic must never accept invalid
	// constants, even if they occur only in unrelated metadata.
	invalid := strings.Replace(releaseRegistration, `"tests"`, `"ignored":NaN,"tests"`, 1)
	if _, err := checkRelease(invalid); err == nil {
		t.Error("accepted invalid JSON after diagnostic recovery")
	}
	quoted := strings.Replace(releaseRegistration, `"tests"`, `"ignored":"\" NaN Infinity","tests"`, 1)
	if _, err := checkRelease(quoted); err != nil {
		t.Fatal(err)
	}
}

func FuzzConfiguredInventory(f *testing.F) {
	f.Add(releaseRegistration)
	f.Add(`{"tests":[],"tests":null}`)
	f.Add(`{"tests":[{"name":"guest_process"}]}`)
	f.Fuzz(func(t *testing.T, data string) {
		cmd, err := checkRelease(data)
		if err == nil && (len(cmd) != 1 || len(cmd["guest_process"]) != 64) {
			t.Fatal("accepted incomplete process commands")
		}
	})
}
