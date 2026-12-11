package main

import (
	"bytes"
	"encoding/xml"
	"fmt"
	"io"
	"strings"
)

type xmlProblem struct {
	code    string
	message string
	offset  int64
}

type stream struct {
	value *string
	text  strings.Builder
}

type element struct {
	name   xml.Name
	caseID int

	stream       *stream
	collectText  bool
	declarations []namespaceChange
}

// scanReport validates a whole document before returning any facts. Benchmarks
// can measure the same validation walk with testcase collection disabled.
func scanReport(data []byte, collect bool) ([]testcase, *xmlProblem) {
	data, bomSize, problem := xmlInput(data)
	if problem != nil {
		return nil, problem
	}
	decoder := xml.NewDecoder(bytes.NewReader(data))
	namespaces := map[string]string{"xml": xmlURI}
	var elements []element
	cases := make([]testcase, 0)
	rootSeen := false

	for {
		start := decoder.InputOffset()
		fail := func(code, message string) ([]testcase, *xmlProblem) {
			return nil, &xmlProblem{code, message, start + bomSize}
		}

		token, err := decoder.RawToken()
		if err == io.EOF {
			if !rootSeen || len(elements) != 0 {
				return fail("malformed_xml", "expected one complete document element")
			}
			return cases, nil
		}
		if err != nil {
			return fail("malformed_xml", err.Error())
		}
		raw := data[start:decoder.InputOffset()]

		switch token := token.(type) {
		case xml.StartElement:
			if len(elements) == 0 {
				if rootSeen {
					return fail("malformed_xml", "multiple document elements")
				}
				rootSeen = true
			}
			attrs, err := startAttributes(raw, token.Attr)
			if err != nil {
				return fail("malformed_xml", err.Error())
			}
			current := element{name: token.Name, caseID: -1}
			name, attributes, err := resolveStart(namespaces, &current, attrs)
			if err != nil {
				return fail("malformed_xml", err.Error())
			}
			if collect && len(elements) != 0 {
				parent := &elements[len(elements)-1]
				parent.collectText = false
				if name.Space == "" {
					if name.Local == "testcase" {
						current.caseID = len(cases)
						if attributes == nil {
							attributes = make(map[string]string)
						}
						cases = append(cases, testcase{Attributes: attributes})
					}
					if parent.caseID >= 0 {
						cases[parent.caseID].child(name.Local, &current)
					}
				}
			}
			elements = append(elements, current)

		case xml.EndElement:
			if len(elements) == 0 || elements[len(elements)-1].name != token.Name {
				return fail("malformed_xml", fmt.Sprintf("unexpected end element %q", token.Name.Local))
			}
			current := elements[len(elements)-1]
			if current.stream != nil {
				*current.stream.value = current.stream.text.String()
			}
			restoreNamespaces(namespaces, current.declarations)
			elements[len(elements)-1] = element{}
			elements = elements[:len(elements)-1]

		case xml.CharData:
			if len(elements) == 0 {
				if len(bytes.Trim(raw, " \t\r\n")) != 0 {
					return fail("malformed_xml", "unexpected content outside document element")
				}
				continue
			}
			if !bytes.HasPrefix(raw, []byte("<![CDATA[")) && surrogateReference(raw) {
				return fail("malformed_xml", "surrogate character reference")
			}
			current := &elements[len(elements)-1]
			if current.collectText {
				current.stream.text.Write(token)
			}

		case xml.Comment:
			if !validXMLCharacters(token) {
				return fail("malformed_xml", "invalid character in comment")
			}

		case xml.ProcInst:
			targetEnd := 2 + len(token.Target)
			if strings.ContainsRune(token.Target, ':') ||
				(!xmlSpace(raw[targetEnd]) && !bytes.Equal(raw[targetEnd:], []byte("?>"))) {
				return fail("malformed_xml", "invalid processing instruction target")
			}
			if strings.EqualFold(token.Target, "xml") && (start != 0 || token.Target != "xml" || len(raw) <= 5 || !xmlSpace(raw[5])) {
				return fail("malformed_xml", "XML declaration must appear at the beginning of the document")
			}
			if !validXMLCharacters(token.Inst) {
				return fail("malformed_xml", "invalid character in processing instruction")
			}

		case xml.Directive:
			if bytes.HasPrefix(token, []byte("DOCTYPE")) && len(token) > 7 && xmlSpace(token[7]) {
				return fail("unsupported_dtd", "document type declarations are outside the CTest XML scope")
			}
			return fail("malformed_xml", "unexpected XML directive")
		}
	}
}

func (item *testcase) child(name string, current *element) {
	var value **string
	switch name {
	case "failure":
		item.Failure = true
	case "skipped":
		item.Skipped = true
	case "error":
		item.Error = true
	case "system-out":
		value = &item.SystemOut
	case "system-err":
		value = &item.SystemErr
	}
	if value != nil && *value == nil {
		*value = new(string)
		current.stream = &stream{value: *value}
		current.collectText = true
	}
}
