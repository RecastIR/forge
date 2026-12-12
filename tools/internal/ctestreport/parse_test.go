package ctestreport

import (
	"fmt"
	"slices"
	"strings"
	"testing"
)

func TestOwnershipAndOrder(t *testing.T) {
	input := "\ufeff<r xmlns:p='urn:a'><testcase name='' note='owned' p:x='a&amp;b'><system-out>é<!--x--><?ok x?><![CDATA[x]]>&amp;<b/>tail</system-out><system-err/><system-out>later</system-out><p:system-out>ignore</p:system-out><testcase/></testcase></r>"
	raw := []byte(input)
	r, p := Parse(raw)
	clear(raw)
	if p != nil || r.Len() != 2 {
		t.Fatal(p)
	}
	c := r.At(0)
	if c.Offset != int64(strings.Index(input, "<testcase")) {
		t.Fatal(c.Offset)
	}
	if v, ok := c.Attribute("name"); !ok || v != "" {
		t.Fatal("empty name lost")
	}
	if _, ok := r.At(1).Attribute("name"); ok {
		t.Fatal("invented name")
	}
	if v, ok := c.Attribute("note"); !ok || v != "owned" {
		t.Fatal("borrowed attribute changed")
	}
	if v, ok := c.Attribute("{urn:a}x"); !ok || v != "a&b" {
		t.Fatal(v)
	}
	want := []Stream{
		{Stdout, "éx&", int64(strings.Index(input, "<system-out>"))},
		{Stderr, "", int64(strings.Index(input, "<system-err"))},
		{Stdout, "later", int64(strings.LastIndex(input, "<system-out>"))},
	}
	if got := slices.Collect(c.Streams()); !slices.Equal(got, want) {
		t.Fatal(got)
	}
	c.Failure = true
	if r.At(0).Failure {
		t.Fatal("mutable case alias")
	}
}

// Exercise upstream TestErrors, TestPositions, TestPredefinedEntityEdges
// and TestInputNotModified scenarios at Forge's token-start boundary.
func TestDiagnostics(t *testing.T) {
	for _, row := range []struct{ prefix, bad, code string }{
		{"", "<?xml encoding='ascii'?><r/>", "malformed_xml"},
		{"", "<?xml version='1.1' encoding='ascii'?>\xff", "unsupported_version"},
		{"", "<?xml version='1.0' encoding='ascii'?>\xff", "unsupported_encoding"},
		{"", "<r/>\xff", "malformed_xml"},
		{"", "\ufeff<r/>", "malformed_xml"},
		{"<!--é-->", "<!DOCTYPE r SYSTEM 'file:///absent'><r/>", "unsupported_dtd"},
		{"<r>", "<a x='a' x='b'/>", "malformed_xml"},
		{"<r>", "<a xmlns:p='}'/>", "malformed_xml"},
		{"<r>", "<a xmlns:p='u' xmlns:q='u' p:x='' q:x=''/>", "malformed_xml"},
		{"<r>", "<p:a/></r>", "malformed_xml"},
		{"<r>", "<?a:b?>", "malformed_xml"},
		{"<r>", "&amp", "malformed_xml"},
		{"<r>", "&#xdfff;</r>", "malformed_xml"},
		{"<r>", strings.Repeat("a", 1<<21) + "&bad;</r>", "malformed_xml"},
		{"<r><testcase/>", "</wrong>", "malformed_xml"},
		{"<r><testcase/>", "", "malformed_xml"},
		{"<r><testcase/></r>", "<", "malformed_xml"},
		{"<r><testcase/></r>", "<!--", "malformed_xml"},
		{"<r><testcase/></r>", "<again/>", "malformed_xml"},
	} {
		for _, bom := range []string{"", "\ufeff"} {
			if row.bad == "\ufeff<r/>" && bom == "" {
				continue
			}
			input := bom + row.prefix + row.bad
			data := []byte(input)
			r, p := Parse(data)
			if string(data) != input || r != nil || p == nil || p.Code != row.code || p.Offset != int64(len(bom+row.prefix)) {
				t.Errorf("%.60q got %#v, want %s at %d and no facts", input, p, row.code, len(bom+row.prefix))
			}
		}
	}
}

func TestLargeInputs(t *testing.T) {
	var attrs strings.Builder
	for i := range 1200 {
		fmt.Fprintf(&attrs, " a%d='v'", i)
	}
	text := strings.Repeat("x", 1<<20) + "\r\n&amp;&#13;"
	input := "<r>" + strings.Repeat("<a>", 10001) + "<testcase" + attrs.String() + "><system-out>" + text + "</system-out>" + strings.Repeat("<system-err/>", 2000) + "</testcase>" + strings.Repeat("</a>", 10001) + strings.Repeat("<testcase/>", 10000) + "</r>"
	r, p := Parse([]byte(input))
	if p != nil || r.Len() != 10001 {
		t.Fatal(p)
	}
	c := r.At(0)
	if v, _ := c.Attribute("a1199"); v != "v" || len(c.streams) != 2001 {
		t.Fatal(v, len(c.streams))
	}
	if v, _ := c.First(Stdout); v != strings.Repeat("x", 1<<20)+"\n&\r" {
		t.Fatal(len(v))
	}
	if r, p := Parse([]byte(input + "<")); r != nil || p == nil || p.Offset != int64(len(input)) {
		t.Fatal(p)
	}
}

func TestReviewedNameProfile(t *testing.T) {
	for _, tc := range []struct {
		name string
		ok   bool
	}{
		{"\u0132", false}, {"\u0140", false}, {"\u2070", false}, {"\U00010000", false},
		{"é", true}, {"한", true}, {"a\u0300", true},
	} {
		for _, form := range []string{"<%[1]s/>", "<r %[1]s='v'/>", "<?%[1]s?><r/>", "<r xmlns:%[1]s='urn:n'><%[1]s:x/></r>", "<r xmlns:n='urn:n' n:%[1]s=''/>"} {
			input := fmt.Sprintf(form, tc.name)
			r, p := Parse([]byte(input))
			if (p == nil) != tc.ok || (r != nil) != tc.ok {
				t.Errorf("%q: %v", input, p)
			}
		}
	}
}
