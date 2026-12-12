package main

import (
	"errors"
	"io"
	"strings"

	x "github.com/go-xml-experiment/xml/xmltext"
)

func scanReport(data []byte, collect bool) ([]testcase, *xmlProblem) {
	raw, problem := externalInput(data)
	if problem != nil {
		return nil, problem
	}

	d := x.NewDecoderBytes(raw, x.MaxDepth(len(raw)), x.MaxTokenSize(0), x.MaxAttributes(0))
	p := newProjection()
	for {
		t, err := d.ReadToken()
		if err == io.EOF {
			return p.cases, nil
		}
		if err != nil {
			return rejected(data, err)
		}
		switch t.Kind() {
		case x.Directive:
			return rejected(data, errors.New("unexpected directive"))
		case x.StartElement:
			n := t.Name()
			var attrs map[string]string
			if collect && n.Space == "" && n.Local == "testcase" {
				attrs = make(map[string]string)
			}
			for a := t.Attrs(); a.Next(); {
				key := a.Name()
				if key.Space == x.XMLNSNamespace {
					if strings.ContainsRune(string(a.Value()), '}') {
						return rejected(data, errors.New("invalid namespace binding"))
					}
					continue
				}
				if attrs != nil {
					name := key.Local
					if key.Space != "" {
						name = "{" + key.Space + "}" + name
					}
					attrs[name] = string(a.Value())
				}
			}
			if collect {
				p.start(n.Local, n.Space, attrs)
			}
		case x.EndElement:
			if collect {
				p.end()
			}
		case x.Text, x.CData:
			if collect {
				p.text(t.Text())
			}
		}
	}
}
