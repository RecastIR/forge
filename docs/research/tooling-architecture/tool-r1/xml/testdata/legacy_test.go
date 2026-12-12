package main

import (
	"bytes"
	"encoding/xml"
	"io"
	"os"
	"strings"
	"testing"
)

// Isolate repeated work on real token boundaries. These replay costs overlap.
func BenchmarkReplay(b *testing.B) {
	data, e := os.ReadFile(os.Getenv("REPORT"))
	if e != nil {
		b.Fatal(e)
	}
	type tag struct {
		raw []byte
		t   xml.StartElement
	}
	var tags []tag
	var text [][]byte
	d := xml.NewDecoder(bytes.NewReader(data))
	for {
		start := d.InputOffset()
		t, e := d.RawToken()
		if e == io.EOF {
			break
		}
		if e != nil {
			b.Fatal(e)
		}
		raw := data[start:d.InputOffset()]
		switch t := t.(type) {
		case xml.StartElement:
			tags = append(tags, tag{raw, t.Copy()})
		case xml.CharData:
			text = append(text, raw)
		}
	}
	c, p := scanReport(data, true)
	if p != nil {
		b.Fatal(p)
	}
	b.Run("input", func(b *testing.B) {
		for b.Loop() {
			xmlInput(data)
		}
	})
	b.Run("attributes", func(b *testing.B) {
		for b.Loop() {
			for _, t := range tags {
				if _, e := startAttributes(t.raw, t.t.Attr); e != nil {
					b.Fatal(e)
				}
			}
		}
	})
	b.Run("namespaces", func(b *testing.B) {
		ns := map[string]string{"xml": xmlURI}
		for b.Loop() {
			for _, t := range tags {
				node := element{name: t.t.Name}
				if _, _, e := resolveStart(ns, &node, t.t.Attr); e != nil || len(node.declarations) != 0 {
					b.Fatal("expected unqualified report")
				}
			}
		}
	})
	b.Run("references", func(b *testing.B) {
		for b.Loop() {
			for _, t := range text {
				if surrogateReference(t) {
					b.Fatal("unexpected surrogate")
				}
			}
		}
	})
	b.Run("streamcopy", func(b *testing.B) {
		for b.Loop() {
			for _, t := range c {
				for _, s := range []*string{t.SystemOut, t.SystemErr} {
					if s != nil {
						var dst strings.Builder
						dst.WriteString(*s)
					}
				}
			}
		}
	})
}
