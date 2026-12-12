package main

import (
	"bytes"
	"encoding/xml"
	"io"
)

// For ordinary unqualified reports avoid namespace work, avoid retaining
// non-testcase attribute maps and reserve projection work for facts. Restart
// the original extended walk on exceptional shape or any uncertainty.
func scanReport(data []byte, collect bool) ([]testcase, *xmlProblem) {
	raw, _, problem := xmlInput(data)
	if problem != nil {
		return nil, problem
	}
	d := xml.NewDecoder(bytes.NewReader(raw))
	p := newProjection()
	var names []string
	root := false
	fallback := func() ([]testcase, *xmlProblem) { return baselineScan(data, collect) }
	for {
		start := d.InputOffset()
		token, err := d.RawToken()
		if err == io.EOF && root && len(names) == 0 {
			return p.cases, nil
		}
		if err != nil {
			return fallback()
		}
		src := raw[start:d.InputOffset()]
		switch t := token.(type) {
		case xml.StartElement:
			if len(names) == 0 && root || t.Name.Space != "" || !nameStart(t.Name.Local) {
				return fallback()
			}
			root = true
			attrs, err := startAttributes(src, t.Attr)
			if err != nil || len(attrs) > 16 {
				return fallback()
			}
			var values map[string]string
			if collect && t.Name.Local == "testcase" {
				values = make(map[string]string, len(attrs))
			}
			for i, a := range attrs {
				if a.Name.Space != "" || a.Name.Local == "xmlns" || !nameStart(a.Name.Local) {
					return fallback()
				}
				for _, prev := range attrs[:i] {
					if prev.Name == a.Name {
						return fallback()
					}
				}
				if values != nil {
					values[a.Name.Local] = a.Value
				}
			}
			names = append(names, t.Name.Local)
			if collect {
				p.start(t.Name.Local, "", values)
			}
		case xml.EndElement:
			if len(names) == 0 || t.Name.Space != "" || names[len(names)-1] != t.Name.Local {
				return fallback()
			}
			names = names[:len(names)-1]
			if collect {
				p.end()
			}
		case xml.CharData:
			if len(names) == 0 && len(bytes.Trim(src, " \t\r\n")) != 0 || surrogateReference(src) {
				return fallback()
			}
			if collect {
				p.text(t)
			}
		case xml.ProcInst:
			if start != 0 || t.Target != "xml" || len(src) <= 5 || !xmlSpace(src[5]) {
				return fallback()
			}
		default:
			return fallback()
		}
	}
}
