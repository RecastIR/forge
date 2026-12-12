package ctestreport

import (
	"bytes"
	"io"
	"strings"
	"unicode"
	"unicode/utf8"

	x "github.com/go-xml-experiment/xml/xmltext"
)

// Problem anchors the rejected token or document boundary, not the byte
// inside the token where the decoder first detected the error.
type Problem struct {
	Code, Message string
	Offset        int64
}

func (p *Problem) Error() string { return p.Message }

type frame struct {
	occurrence int
	stream     *directText
}

type directText struct {
	channel Channel
	start   int64
	text    strings.Builder
	stopped bool
}

// Parse borrows immutable input for this call only. No decoder views escape.
func Parse(data []byte) (*Report, *Problem) {
	return scan(data, true, nil)
}

// Validate checks the same input without materializing observations.
func Validate(data []byte) *Problem {
	_, p := scan(data, false, nil)
	return p
}

func scan(data []byte, collect bool, budget *admissionBudget) (*Report, *Problem) {
	raw, bom, p := xmlInput(data, budget != nil)
	if p != nil {
		return nil, p
	}
	if bytes.HasPrefix(raw, []byte("\xef\xbb\xbf")) {
		return nil, &Problem{"malformed_xml", "duplicate byte order mark", bom}
	}
	// Grammar bounds preserve the existing size contract. Even a minimal
	// opening tag needs three bytes and each attribute at least five.
	token, depth, attributes := max(1, len(raw)), 1+len(raw)/3, 1+len(raw)/5
	if budget != nil {
		token, depth, attributes = maxMarkupBytes, maxDepth, maxAttributes
	}
	// With at most 1 MiB in the entire document a complete text run
	// is already bounded. Splitting it would repeatedly grow the builder.
	d := x.NewDecoderBytes(raw,
		x.SplitText(len(raw) > 1<<20),
		x.MaxTokenSize(token),
		x.MaxDepth(depth),
		x.MaxAttributes(attributes),
	)
	defer d.Release()
	r := new(Report)
	var stack []frame
	var start int64
	var partial bool
	for {
		if !partial {
			start = d.InputOffset() + bom
		}
		if budget != nil && budget.ctx.Err() != nil {
			return nil, &Problem{"cancelled", budget.ctx.Err().Error(), start}
		}
		t, err := d.ReadToken()
		if err == io.EOF {
			return r, nil
		}
		if err != nil {
			if budget != nil {
				if p := decoderLimit(err, start); p != nil {
					return nil, p
				}
			}
			return nil, &Problem{"malformed_xml", err.Error(), start}
		}
		partial = t.Partial()
		switch t.Kind() {
		case x.Directive:
			body := t.Text()
			if bytes.HasPrefix(body, []byte("DOCTYPE")) && len(body) > 7 && xmlSpace(body[7]) {
				return nil, &Problem{"unsupported_dtd", "document type declarations are outside the CTest XML scope", start}
			}
			return nil, &Problem{"malformed_xml", "unexpected XML directive", start}
		case x.ProcInst:
			if !reviewedName(t.RawName()) {
				return nil, &Problem{"malformed_xml", "unsupported processing instruction name", start}
			}
		case x.StartElement:
			if !reviewedName(t.RawName()) {
				return nil, &Problem{"malformed_xml", "unsupported element name", start}
			}
			n := t.Name()
			f := frame{occurrence: -1}
			if collect && len(stack) > 0 {
				parent := &stack[len(stack)-1]
				if parent.stream != nil {
					parent.stream.stopped = true
				}
				if n.Space == "" {
					f, p = r.start(parent.occurrence, n.Local, start, budget != nil)
					if p != nil {
						return nil, p
					}
				}
			}
			for a := t.Attrs(); a.Next(); {
				if !reviewedName(a.RawName()) {
					return nil, &Problem{"malformed_xml", "unsupported attribute name", start}
				}
				key := a.Name()
				if budget != nil && len(a.Value()) > maxAttributeBytes {
					return nil, limitProblem("decoded attribute bytes", maxAttributeBytes, start)
				}
				if key.Space == x.XMLNSNamespace {
					if bytes.IndexByte(a.Value(), '}') >= 0 {
						return nil, &Problem{"malformed_xml", "invalid namespace binding", start}
					}
					continue
				}
				if f.occurrence >= 0 {
					if budget != nil {
						if p := budget.attribute(key, len(a.Value()), start); p != nil {
							return nil, p
						}
					}
					c := &r.cases[f.occurrence]
					if c.attrs == nil {
						c.attrs = make([]attribute, 0, a.Len())
					}
					c.attrs = append(c.attrs, attribute{key.Space, key.Local, string(a.Value())})
				}
			}
			if collect {
				stack = append(stack, f)
			}
		case x.Text, x.CData:
			if len(stack) > 0 {
				if s := stack[len(stack)-1].stream; s != nil && !s.stopped {
					if p := s.write(t, start, budget); p != nil {
						return nil, p
					}
				}
			}
		case x.EndElement:
			if collect {
				i := len(stack) - 1
				if s := stack[i].stream; s != nil {
					c := &r.cases[stack[i-1].occurrence]
					c.streams = append(c.streams, Stream{s.channel, s.text.String(), s.start})
				}
				stack[i] = frame{}
				stack = stack[:i]
			}
		}
	}
}

func (r *Report) start(parent int, local string, start int64, bounded bool) (frame, *Problem) {
	f := frame{occurrence: -1}
	if local == "testcase" {
		if bounded && len(r.cases) >= maxCases {
			return f, limitProblem("testcase occurrences", maxCases, start)
		}
		f.occurrence = len(r.cases)
		r.cases = append(r.cases, Case{Offset: start})
	}
	if parent < 0 {
		return f, nil
	}

	c := &r.cases[parent]
	switch local {
	case "failure":
		c.Failure = true
	case "skipped":
		c.Skipped = true
	case "error":
		c.Error = true
	case "system-out", "system-err":
		if bounded && len(c.streams) >= maxStreams {
			return f, limitProblem("direct streams per testcase", maxStreams, start)
		}
		f.stream = &directText{channel: Channel(local), start: start}
	}
	return f, nil
}

// Strict xmltext has already validated the QName. Its fifth-edition
// repertoire is broader than the original reader and pinned Expat.
// Check only non-ASCII characters against the historical lexical Name
// tables. A colon counts as part of the name for that earlier check.
func reviewedName(name x.Name) bool {
	for i, part := range [...]string{name.Space, name.Local} {
		for j, r := range part {
			if r < utf8.RuneSelf || unicode.Is(first, r) {
				continue
			}
			initial := j == 0 && (i == 0 || name.Space == "")
			if initial || !unicode.Is(second, r) {
				return false
			}
		}
	}
	return true
}
