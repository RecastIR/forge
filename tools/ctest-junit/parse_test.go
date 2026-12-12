package main

import (
	"bytes"
	"encoding/json"
	"errors"
	"io"
	"os"
	"path/filepath"
	"reflect"
	"strings"
	"testing"

	"github.com/RecastIR/forge/tools/internal/ctestreport"
)

func TestReportFacts(t *testing.T) {
	input := "\xef\xbb\xbf" + `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<!-- prolog -->
<testcase xmlns:s="urn:scope" name="exclude root">
  <s:suite>
    <testcase name="same" status="" s:key=" namespaced " ws="a` + "\t\r\n" + `b&#9;&#13;&#10;c">
      <s:failure/><wrapper><error/></wrapper><skipped/><skipped/>
      <system-out>é&amp;<![CDATA[<c>]]><!--comment--><?p ignored?>` + "\r\n\r" + `&#13;&#10;<b/>tail</system-out>
      <system-out>second stream</system-out><s:system-err>ignored</s:system-err>
      <system-err><child/>tail</system-err>
      <testcase name="same"><failure/><error/><system-out/></testcase>
    </testcase>
    <s:testcase><testcase name=""/></s:testcase>
  </s:suite>
  <suite xmlns="urn:defaults"><testcase/><testcase xmlns=""/></suite>
</testcase>
<?epilog done?>
`

	text := "é&<c>\n\n\r\n"
	empty := ""
	want := []testcase{
		{Attributes: map[string]string{"name": "same", "status": "", "{urn:scope}key": " namespaced ", "ws": "a  b\t\r\nc"}, Skipped: true, SystemOut: &text, SystemErr: &empty},
		{Attributes: map[string]string{"name": "same"}, Failure: true, Error: true, SystemOut: &empty},
		{Attributes: map[string]string{"name": ""}},
		{Attributes: map[string]string{}},
	}
	r, problem := ctestreport.Parse([]byte(input))
	if problem != nil {
		t.Fatal(problem)
	}
	got := projectV1(r)
	if !reflect.DeepEqual(got, want) {
		t.Fatalf("parsed facts = %#v, error = %#v, want %#v", got, problem, want)
	}
}

func TestMalformedAndUnsupportedXML(t *testing.T) {
	inputs := []struct{ label, input, code string }{
		{"empty", "", "malformed_xml"},
		{"incomplete", "<root><testcase/>", "malformed_xml"},
		{"trailing root", "<root/><root/>", "malformed_xml"},
		{"trailing encoded whitespace", "<root/>&#32;", "malformed_xml"},
		{"CDATA outside document", "<root/><![CDATA[ ]]>", "malformed_xml"},
		{"invalid directive", "<root/><!directive>", "malformed_xml"},
		{"invalid UTF-8", "<root>\xff</root>", "malformed_xml"},
		{"invalid comment character", "<root><!--\x01--></root>", "malformed_xml"},
		{"duplicate attribute", "<root name='a' name='b'/>", "malformed_xml"},
		{"adjacent attributes", "<root a='a'b='b'/>", "malformed_xml"},
		{"duplicate expanded attribute", "<r xmlns:a='urn:u' xmlns:b='urn:u' a:x='' b:x=''/>", "malformed_xml"},
		{"duplicate namespace declaration", "<r xmlns:a='urn:u' xmlns:a='urn:v'/>", "malformed_xml"},
		{"unbound prefix", "<r><p:testcase/></r>", "malformed_xml"},
		{"invalid local part", "<r xmlns:p='urn:x'><p:0node/></r>", "malformed_xml"},
		{"namespace undeclaration", "<r xmlns:a=''/>", "malformed_xml"},
		{"reserved URI", "<r xmlns:a='http://www.w3.org/XML/1998/namespace'/>", "malformed_xml"},
		{"shadowed namespace cannot escape", "<r><a xmlns:x='urn:x'/><x:testcase/></r>", "malformed_xml"},
		{"lookalike close", "<a:r xmlns:a='urn:x' xmlns:b='urn:x'></b:r>", "malformed_xml"},
		{"misplaced declaration", " <?xml version='1.0'?><r/>", "malformed_xml"},
		{"qualified processing instruction", "<r><?p:q?></r>", "malformed_xml"},
		{"unseparated processing instruction", "<r><?bad@ data?></r>", "malformed_xml"},
		{"empty declaration", "<?xml?><r/>", "malformed_xml"},
		{"invalid declaration", "<?xml encoding='UTF-8'?><r/>", "malformed_xml"},
		{"surrogate in text", "<r>&#xD800;</r>", "malformed_xml"},
		{"surrogate in attribute", "<r a='&#55296;'/>", "malformed_xml"},
		{"DTD", "<!DOCTYPE r [<!ENTITY x 'foo'>]><r>&x;</r>", "unsupported_dtd"},
		{"XML 1.1", "<?xml version='1.1'?><r/>", "unsupported_version"},
		{"Latin-1", "<?xml version='1.0' encoding='ISO-8859-1'?><r/>", "unsupported_encoding"},
		{"UTF-16 BOM", "\xff\xfe<\x00r\x00/\x00>\x00", "unsupported_encoding"},
	}
	for _, test := range inputs {
		t.Run(test.label, func(t *testing.T) {
			got, problem := ctestreport.Parse([]byte(test.input))
			if got != nil || problem == nil || problem.Code != test.code {
				t.Fatalf("got facts %#v, diagnosis %#v; want %s and no facts", got, problem, test.code)
			}
		})
	}
}

func TestCommand(t *testing.T) {
	dir := t.TempDir()
	reportPath := filepath.Join(dir, "report.xml")
	if err := os.WriteFile(reportPath, []byte("<r><testcase/><testcase name='' status=''><system-out/></testcase></r>"), 0600); err != nil {
		t.Fatal(err)
	}
	var stdout, stderr bytes.Buffer
	if got := run([]string{reportPath}, &stdout, &stderr); got != 0 || stderr.Len() != 0 {
		t.Fatalf("report exit %d, stderr %s", got, &stderr)
	}
	want := `{"schema_version":1,"cases":[{"attributes":{},"failure":false,"skipped":false,"error":false,"system_out":null,"system_err":null},{"attributes":{"name":"","status":""},"failure":false,"skipped":false,"error":false,"system_out":"","system_err":null}]}` + "\n"
	if stdout.String() != want {
		t.Fatalf("wire representation: %s", &stdout)
	}

	malformed := filepath.Join(dir, "malformed.xml")
	if err := os.WriteFile(malformed, []byte("\xef\xbb\xbf<r><testcase/></r>bad"), 0600); err != nil {
		t.Fatal(err)
	}
	for _, test := range []struct {
		args []string
		exit int
		kind string
		code string
	}{
		{nil, 2, "invocation", "usage"},
		{[]string{"--bogus"}, 2, "invocation", "usage"},
		{[]string{filepath.Join(dir, "missing")}, 3, "input_access", "read_report"},
		{[]string{dir}, 3, "input_access", "read_report"},
		{[]string{malformed}, 4, "xml", "malformed_xml"},
	} {
		stdout.Reset()
		stderr.Reset()
		got := run(test.args, &stdout, &stderr)
		var diag diagnostic
		if err := json.Unmarshal(stderr.Bytes(), &diag); err != nil {
			t.Fatalf("invalid diagnostic %q: %v", &stderr, err)
		}
		if got != test.exit || diag.Kind != test.kind || diag.Code != test.code ||
			diag.SchemaVersion != schemaVersion || diag.Message == "" || stdout.Len() != 0 {
			t.Fatalf("%v: exit %d, stdout %q, diagnostic %#v", test.args, got, &stdout, diag)
		}
		if test.kind == "xml" && (diag.Path != malformed || diag.ByteOffset == nil || *diag.ByteOffset != 21) {
			t.Fatalf("malformed report diagnostic %#v at %v", diag, diag.ByteOffset)
		}
	}
	stderr.Reset()
	if got := run([]string{"--", reportPath}, failedWriter{}, &stderr); got != 5 ||
		!strings.Contains(stderr.String(), "write_output") {
		t.Fatalf("failed write exit %d, diagnostic %s", got, &stderr)
	}
}

type failedWriter struct{}

func (failedWriter) Write([]byte) (int, error) {
	return 0, io.ErrShortWrite
}

func FuzzScanReport(f *testing.F) {
	for _, seed := range []string{
		"<root/>", "<root><testcase name='A'><system-out><![CDATA[<&>]]></system-out></testcase></root>",
		"<testcase><testcase status='run'><testcase/></testcase></testcase>",
		"<root xmlns='urn:outside'><testcase xmlns='' note='a\r\nb&#13;'/></root>",
		"<a><testcase/>", "<a/><b/>", "<a><testcase a='b'c='d'/>",
	} {
		f.Add([]byte(seed))
	}

	f.Fuzz(func(t *testing.T, input []byte) {
		cases, fullProblem := ctestreport.Parse(input)
		walkProblem := ctestreport.Validate(input)
		if !reflect.DeepEqual(fullProblem, walkProblem) {
			t.Fatalf("validation differs with projection: %#v, %#v", fullProblem, walkProblem)
		}
		if fullProblem != nil {
			if cases != nil {
				t.Fatalf("partial result with XML failure")
			}
			return
		}
		value := report{schemaVersion, projectV1(cases)}
		raw, err := json.Marshal(value)
		if err != nil {
			t.Fatal(err)
		}
		var decoded report
		if err := json.Unmarshal(raw, &decoded); err != nil || !reflect.DeepEqual(decoded, value) {
			t.Fatalf("round-trip differs: %s: %v", raw, err)
		}
	})
}

func BenchmarkReport(b *testing.B) {
	path := os.Getenv("FORGE_JUNIT_BENCH_REPORT")
	if path == "" {
		b.Skip("set FORGE_JUNIT_BENCH_REPORT to a retained report")
	}
	raw, err := os.ReadFile(path)
	if err != nil {
		b.Fatal(err)
	}
	cases, problem := ctestreport.Parse(raw)
	if problem != nil {
		b.Fatal(problem.Message)
	}
	for _, task := range []struct {
		name string
		run  func() error
	}{
		{"Parse", func() error {
			if problem := ctestreport.Validate(raw); problem != nil {
				return errors.New(problem.Message)
			}
			return nil
		}},
		{"Project", func() error {
			if _, problem := ctestreport.Parse(raw); problem != nil {
				return errors.New(problem.Message)
			}
			return nil
		}},
		{"Serialize", func() error {
			return json.NewEncoder(io.Discard).Encode(report{schemaVersion, projectV1(cases)})
		}},
	} {
		b.Run(task.name, func(b *testing.B) {
			b.ReportAllocs()
			if task.name != "Serialize" {
				b.SetBytes(int64(len(raw)))
			}
			for b.Loop() {
				if err := task.run(); err != nil {
					b.Fatal(err)
				}
			}
		})
	}
}
