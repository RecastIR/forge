package ctestadmission

import (
	"fmt"
	"strings"
	"testing"
)

const sampleInventory = `{"lift_general":{"z":{"operations":{"x":1},"subtests":["b","a"]},"a":{"operations":{},"subtests":[]}},
"lift_cyclic_state":{"s":{"operations":{},"subtests":[]}},"lift_writable_code":{"w":{"operations":{},"subtests":[]}}}`

func TestInventoryOrderAndValidity(t *testing.T) {
	selection := Selection{Groups: []string{"lift_general", "lift_cyclic_state", "lift_writable_code"}}
	groups, err := selection.decodeInventory([]byte(sampleInventory))
	if err != nil {
		t.Fatal(err)
	}
	cases := groups["lift_general"]
	if len(cases) != 2 || cases[0].name != "z" || cases[1].name != "a" {
		t.Fatal(cases)
	}
	valid := `lift record ["selected","lift_general",["z","a"]]
lift record ["passed","z",["b","a"],{"x":1}]
lift record ["passed","a",[],{}]
lift record ["complete","lift_general",{}]`
	for _, sep := range []string{"\n", "\r", "\r\n", "\v", "\f", "\x1c", "\x1d", "\x1e", "\u0085", "\u2028", "\u2029"} {
		if err := validateLift("lift_general", cases, strings.ReplaceAll(valid, "\n", sep)); err != nil {
			t.Errorf("separator %q: %v", sep, err)
		}
	}
	for _, edit := range [][2]string{
		{`"z","a"`, `"a","z"`}, {`"b","a"`, `"a","b"`}, {`"x":1`, `"x":true`},
		{`"passed","a",[]`, `"passed","a",null`}, {`"x":1`, `"x":1,"\u0078":1`},
		{`"x":1`, `"x":1,"y":0`}, {`"a",[],{}`, `"a",[],null`},
		{`"complete"`, `"wrong"`}, {`"x":1`, `"x":1.0`}, {`"x":1`, `"x":null`},
		{"lift record ", " lift record "}, {"\n", "\t"}, {`"x":1`, `"x":-1`},
	} {
		if err := validateLift("lift_general", cases, strings.Replace(valid, edit[0], edit[1], 1)); err == nil {
			t.Errorf("accepted record edit %q", edit)
		}
	}
	for _, edit := range [][2]string{
		{`"x":1`, `"x":1,"x":1`}, {`"s"`, `"z"`}, {`"z":`, `"z":{},"z":`},
		{`"operations":{}`, `"operations":null`}, {`"subtests":[]`, `"subtests":null`},
		{`"operations":{}`, `"operations":{},"extra":1`}, {`"lift_general"`, `"other"`},
		{`"x":1`, `"x":false`}, {`"lift_general":`, `"lift_general":{},"lift_general":`},
		{`"s":{"operations":{},"subtests":[]}`, ""},
	} {
		if _, err := selection.decodeInventory([]byte(strings.Replace(sampleInventory, edit[0], edit[1], 1))); err == nil {
			t.Errorf("accepted inventory edit %q", edit)
		}
	}
	if _, err := selection.decodeInventory([]byte(sampleInventory + " {}")); err == nil {
		t.Fatal("accepted trailing value")
	}
}

const liftSample = `lift record ["selected","lift_writable_code",["w"]]
lift record ["passed","w",[],{"llvm-objdump":%s}]
lift record ["complete","lift_writable_code",{"forge inspect":%s}]`

func TestLiftCountBoundaries(t *testing.T) {
	cases := orderedCases{{name: "w", Operations: operations{"llvm-objdump": "12"}}}
	for _, n := range []string{"12", "13", "18446744073709551616", strings.Repeat("9", 4300)} {
		if err := validateLift("lift_writable_code", cases, fmt.Sprintf(liftSample, n, "1")); err != nil {
			t.Error(err)
		}
	}
	for _, n := range []string{"11", "0", "-1", "12.0", "12e0", "true", "null", `"12"`, strings.Repeat("9", 4301)} {
		if validateLift("lift_writable_code", cases, fmt.Sprintf(liftSample, n, "1")) == nil {
			t.Errorf("accepted disassembly %s", n)
		}
	}
	for _, n := range []string{"true", "1.0", "1e0", "1.00000000000000001", "0", "2", "null", `"1"`} {
		if validateLift("lift_writable_code", cases, fmt.Sprintf(liftSample, "12", n)) == nil {
			t.Errorf("accepted fixture %s", n)
		}
	}
}

func FuzzLift(f *testing.F) {
	f.Add("1")
	f.Add("true")
	f.Add("1e0")
	f.Add("1}]\nlog")
	f.Fuzz(func(t *testing.T, fixture string) {
		cases := orderedCases{{name: "w", Operations: operations{"llvm-objdump": "12"}}}
		output := fmt.Sprintf(liftSample, "12", fixture)
		if validateLift("lift_writable_code", cases, output) == nil {
			// A line break can start an unrelated producer log after a complete record.
			if strings.IndexFunc(fixture, liftLineBreak) < 0 && strings.Trim(fixture, " \t") != "1" {
				t.Fatalf("accepted invalid inspection %q", fixture)
			}
			if validateLift("lift_writable_code", cases, output+"\nlift record []") == nil {
				t.Fatal("accepted extra record")
			}
		}
	})
}
