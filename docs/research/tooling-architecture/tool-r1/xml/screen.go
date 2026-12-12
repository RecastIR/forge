// Lightweight syntax probes only. No report adapter or performance ranking.
package main

import (
	"bytes"
	"context"
	"encoding/json"
	"encoding/xml"
	"fmt"
	"io"
	"os"

	x "github.com/go-xml-experiment/xml/xmltext"
	"github.com/lestrrat-go/helium"
	"github.com/muktihari/xmltokenizer"
	"github.com/orisano/gosax"
)

func probe(id string, input []byte) (result string) {
	defer func() {
		if e := recover(); e != nil {
			result = fmt.Sprint("panic: ", e)
		}
	}()
	r := bytes.NewReader(input)
	var read func() error
	switch id {
	case "encoding/xml":
		d := xml.NewDecoder(r)
		read = func() error { _, e := d.RawToken(); return e }
	case "gosax":
		d := gosax.NewReader(r)
		read = func() error { _, e := gosax.TokenE(d.Event()); return e }
	case "xmltokenizer":
		d := xmltokenizer.New(r)
		read = func() error { _, e := d.Token(); return e }
	case "xmltext":
		d := x.NewDecoderBytes(input)
		read = func() error { _, e := d.ReadToken(); return e }
	case "helium":
		if _, e := helium.NewParser().BlockXXE(true).Parse(context.Background(), input); e != nil {
			return e.Error()
		}
		return "accepted"
	}
	for {
		e := read()
		if e == io.EOF {
			return "accepted"
		}
		if e != nil {
			return e.Error()
		}
	}
}

func main() {
	tests := []string{
		"<r/>", "<r></z>", "<r/><r/>", "<p:r/>",
		"<r x='1' x='2'/>", "<r xmlns:a='urn:x' xmlns:b='urn:x' a:x='' b:x=''/>",
		"<r a='1'b='2'/>", "<r>&#xD800;</r>", "<r>&bogus;</r>", "<r>]]></r>", "<r><?bad:x?></r>", "<r>\x01</r>",
	}
	result := map[string]map[string]string{}
	for _, id := range []string{"encoding/xml", "gosax", "xmltokenizer", "xmltext", "helium"} {
		result[id] = map[string]string{}
		for _, s := range tests {
			result[id][s] = probe(id, []byte(s))
		}
	}
	if err := json.NewEncoder(os.Stdout).Encode(result); err != nil {
		panic(err)
	}
}
