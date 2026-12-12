package ctestreport

import (
	"fmt"
	"reflect"
	"strings"
	"testing"
)

// The full 256 MiB acquisition and retained-payload cases run in separate
// processes in the resource campaign. Keep ordinary unit tests small.
func TestAdmissionBounds(t *testing.T) {
	for _, tc := range []struct {
		resource string
		limit    int
		build    func(int) string
	}{
		{"nested elements", 256, func(n int) string {
			return strings.Repeat("<a>", n) + strings.Repeat("</a>", n)
		}},
		{"attributes per tag", 1024, func(n int) string {
			var tag strings.Builder
			tag.WriteString("<r xmlns:p='urn:x'")
			for i := range n - 1 {
				fmt.Fprintf(&tag, " p:a%d=''", i)
			}
			return tag.String() + "/>"
		}},
		{"decoded attribute bytes", 1 << 20, func(n int) string {
			return "<r ignored='" + strings.Repeat("x", n-3) + "é&amp;'/>"
		}},
		{"markup token bytes", 16 << 20, func(n int) string {
			return "<r><!--" + strings.Repeat("x", n-7) + "--></r>"
		}},
		{"decoded stream bytes", 8 << 20, func(n int) string {
			return "<r><testcase><system-err>&amp;<!--x--><![CDATA[é]]>" + strings.Repeat("a", n-3) +
				"<child/>ignored</system-err></testcase></r>"
		}},
		{"testcase occurrences", 4096, func(n int) string {
			return "<testcase>" + strings.Repeat("<testcase/>", n) + "</testcase>"
		}},
		{"direct streams per testcase", 64, func(n int) string {
			return "<r><testcase><system-err/>" + strings.Repeat("<system-out/>", n-1) + "</testcase></r>"
		}},
		{"retained text and expanded attribute bytes", 192 << 20, func(n int) string {
			// A 4-byte local name, 2 braces, 1 byte of attribute value
			// and a shared namespace count once per attribute.
			var tag strings.Builder
			space := strings.Repeat("x", (192<<20)/256-8)
			fmt.Fprintf(&tag, "<r xmlns:p='%s'><testcase", space)
			for i := range 256 {
				fmt.Fprintf(&tag, " p:a%03d='y'", i)
			}
			return tag.String() + "><system-out>" + strings.Repeat("a", n-(192<<20)+256) +
				"</system-out></testcase></r>"
		}},
	} {
		t.Run(tc.resource, func(t *testing.T) {
			for delta := -1; delta <= 1; delta++ {
				data := []byte(tc.build(tc.limit + delta))
				r, p := ParseAdmission(data)
				if delta <= 0 {
					if p != nil || r == nil {
						t.Fatalf("delta %d: %#v", delta, p)
					}
				} else if r != nil || p == nil || p.Code != "resource_limit" ||
					!strings.Contains(p.Message, tc.resource) {
					t.Fatalf("expected limit, got %#v", p)
				}
			}
		})
	}
}

func TestAdmissionProblemAnchor(t *testing.T) {
	prefix := "\ufeff<r><testcase/><testcase><system-out>"
	input := prefix + strings.Repeat("x", 8<<20+1) + "</system-out></testcase></r>"
	r, p := ParseAdmission([]byte(input))
	if r != nil || p == nil || p.Code != "resource_limit" || p.Offset != int64(len(prefix)) {
		t.Fatal(p)
	}
	if previous, p := Parse([]byte(input)); p != nil || previous.Len() != 2 {
		t.Fatal("historical parser changed", p)
	}
	input = "\ufeff<?xml version='1.0'" + strings.Repeat(" ", 16<<20) + "?><r/>"
	r, p = ParseAdmission([]byte(input))
	if r != nil || p == nil || p.Code != "resource_limit" || p.Offset != 3 {
		t.Fatal(p)
	}
}

func TestAdmissionSplitOwnership(t *testing.T) {
	first := strings.Repeat("a", 1<<20)
	second := strings.Repeat("é", 1<<18)
	input := []byte("<r><testcase><system-out>" + first + "<![CDATA[" + second +
		"]]>&amp;<testcase><system-err>" + second + "</system-err></testcase>tail</system-out>" +
		"<system-err>" + first + "</system-err></testcase></r>")
	report, p := ParseAdmission(input)
	clear(input)
	if p != nil || report.Len() != 2 {
		t.Fatal(p)
	}
	out, _ := report.At(0).First(Stdout)
	outer, _ := report.At(0).First(Stderr)
	inner, _ := report.At(1).First(Stderr)
	if out != first+second+"&" || outer != first || inner != second {
		t.Fatal("scratch data escaped or crossed streams")
	}
}

func FuzzAdmission(f *testing.F) {
	for _, xml := range []string{"<r/>", "<r><testcase/>", "<r><testcase a='b'><system-out>é</system-out></testcase></r>"} {
		f.Add([]byte(xml))
	}
	f.Fuzz(func(t *testing.T, data []byte) {
		if len(data) > 128<<10 {
			return
		}
		got, p := ParseAdmission(data)
		if p != nil && p.Code == "resource_limit" {
			if got != nil {
				t.Fatal("partial report on resource failure")
			}
			return
		}
		want, previous := Parse(data)
		if !reflect.DeepEqual(got, want) || !reflect.DeepEqual(p, previous) {
			t.Fatalf("different observations or diagnostics: %#v, %#v", p, previous)
		}
	})
}
