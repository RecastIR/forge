package main

import (
	"bytes"
	"context"
	"errors"
	"strings"

	"github.com/lestrrat-go/helium"
	"github.com/lestrrat-go/helium/sax"
)

func scanReport(data []byte, collect bool) ([]testcase, *xmlProblem) {
	raw, problem := externalInput(data)
	if problem != nil {
		return nil, problem
	}

	// XML 1.0 §2.11 before SAX attribute normalization (CRLF is one line break).
	if bytes.IndexByte(raw, '\r') >= 0 {
		raw = bytes.ReplaceAll(raw, []byte("\r\n"), []byte("\n"))
		raw = bytes.ReplaceAll(raw, []byte("\r"), []byte("\n"))
	}
	p := newProjection()
	h := sax.New()
	// SAX attributes carry prefixes. Track bindings across shadowing.
	ns := map[string]string{"xml": xmlURI}
	var scope [][]namespaceChange
	h.SetOnStartElementNS(sax.StartElementNSFunc(func(_ context.Context, local, _, uri string, decls []sax.Namespace, in []sax.Attribute) error {
		var changes []namespaceChange
		for _, d := range decls {
			if strings.ContainsRune(d.URI(), '}') {
				return errors.New("invalid namespace binding")
			}
			old, ok := ns[d.Prefix()]
			changes = append(changes, namespaceChange{d.Prefix(), old, ok})
			ns[d.Prefix()] = d.URI()
		}
		scope = append(scope, changes)
		if collect {
			var attrs map[string]string
			if uri == "" && local == "testcase" {
				attrs = make(map[string]string, len(in))
				for _, a := range in {
					k := a.LocalName()
					if a.Prefix() != "" {
						k = "{" + ns[a.Prefix()] + "}" + k
					}
					attrs[k] = a.Value()
				}
			}
			p.start(local, uri, attrs)
		}
		return nil
	}))
	h.SetOnEndElementNS(sax.EndElementNSFunc(func(_ context.Context, _, _, _ string) error {
		n := len(scope) - 1
		restoreNamespaces(ns, scope[n])
		scope = scope[:n]
		if collect {
			p.end()
		}
		return nil
	}))
	text := func(_ context.Context, b []byte) error {
		if collect {
			p.text(b)
		}
		return nil
	}
	h.SetOnCharacters(sax.CharactersFunc(text))
	h.SetOnCDataBlock(sax.CDataBlockFunc(text))
	h.SetOnIgnorableWhitespace(sax.IgnorableWhitespaceFunc(text))
	h.SetOnInternalSubset(sax.InternalSubsetFunc(func(_ context.Context, _, _, _ string) error { return errors.New("DTD") }))
	parser := helium.NewParser().SAXHandler(h).BlockXXE(true).AllowNetwork(false).
		MaxDepth(-1).MaxNameLength(-1).MaxNodeContentSize(-1)
	if _, err := parser.Parse(context.Background(), raw); err != nil {
		return rejected(data, err)
	}
	return p.cases, nil
}
