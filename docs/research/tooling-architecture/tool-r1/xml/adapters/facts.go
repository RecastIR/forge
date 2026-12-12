// Disposable #112 overlay. Every adapter publishes only after complete validation.
package main

import (
	"bytes"
	"strings"
)

// Store case positions, not pointers into growing slices. Each stream belongs
// to a distinct case occurrence, and stops taking text on its first child.
type projection struct {
	cases []testcase
	stack []frame
}
type frame struct {
	id      int
	stream  string
	text    *strings.Builder
	stopped bool
}

func newProjection() projection { return projection{cases: []testcase{}} }

func (p *projection) start(local, uri string, attrs map[string]string) {
	f := frame{id: -1}
	if n := len(p.stack); n != 0 {
		parent := &p.stack[n-1]
		parent.stopped = true
		if uri == "" && local == "testcase" {
			f.id = len(p.cases)
			p.cases = append(p.cases, testcase{Attributes: attrs})
		}
		if parent.id >= 0 && uri == "" {
			c := &p.cases[parent.id]
			switch local {
			case "failure":
				c.Failure = true
			case "error":
				c.Error = true
			case "skipped":
				c.Skipped = true
			case "system-out", "system-err":
				f.stream = local
				f.text = new(strings.Builder)
			}
		}
	}
	p.stack = append(p.stack, f)
}

func (p *projection) text(chunk []byte) {
	if n := len(p.stack); n != 0 {
		f := &p.stack[n-1]
		if f.text != nil && !f.stopped {
			f.text.Write(chunk)
		}
	}
}

func (p *projection) end() {
	n := len(p.stack) - 1
	f := p.stack[n]
	if f.text != nil {
		c := &p.cases[p.stack[n-1].id]
		s := f.text.String()
		if f.stream == "system-out" {
			c.Out = append(c.Out, s)
			if c.SystemOut == nil {
				c.SystemOut = &c.Out[0]
			}
		} else {
			c.Err = append(c.Err, s)
			if c.SystemErr == nil {
				c.SystemErr = &c.Err[0]
			}
		}
	}
	p.stack[n] = frame{}
	p.stack = p.stack[:n]
}

// Keep the existing scope and byte-based diagnostics. Delegate DTD-like
// input before calling either external parser, including lookalikes in CDATA.
func externalInput(data []byte) ([]byte, *xmlProblem) {
	raw, _, problem := xmlInput(data)
	if problem == nil && (bytes.Contains(raw, []byte("<!DOCTYPE")) || bytes.HasPrefix(raw, []byte("\xef\xbb\xbf"))) {
		_, problem = baselineScan(data, false)
	}
	return raw, problem
}

// A second, diagnostic-only walk on rejection preserves token offsets and
// error categories. It cannot change rejection to acceptance.
func rejected(data []byte, err error) ([]testcase, *xmlProblem) {
	_, problem := baselineScan(data, false)
	if problem == nil {
		problem = &xmlProblem{"malformed_xml", err.Error(), 0}
	}
	return nil, problem
}
