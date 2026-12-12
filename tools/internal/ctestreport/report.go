// Package ctestreport extracts the observations used by CTest report consumers.
// A report is immutable after Parse. It does not represent arbitrary XML.
package ctestreport

import (
	"iter"
	"strings"
)

type Report struct{ cases []Case }

func (r *Report) Len() int      { return len(r.cases) }
func (r *Report) At(i int) Case { return r.cases[i] }

func (r *Report) Cases() iter.Seq2[int, Case] {
	return func(yield func(int, Case) bool) {
		for i, c := range r.cases {
			if !yield(i, c) {
				return
			}
		}
	}
}

// Case is a value view of one occurrence. Offset is the opening '<' in the
// original file, including any BOM. Marker flags describe direct children.
type Case struct {
	Offset                  int64
	Failure, Skipped, Error bool
	attrs                   []attribute
	streams                 []Stream
}

// Store namespace and local name separately. A long namespace URI may
// qualify thousands of attributes without multiplying retained bytes.
type attribute struct {
	space, local, value string
}

// Attribute uses ElementTree's expanded spelling, including {uri}local.
func (c Case) Attribute(name string) (string, bool) {
	var space string
	if strings.HasPrefix(name, "{") {
		var ok bool
		space, name, ok = strings.Cut(name[1:], "}")
		if !ok || space == "" {
			return "", false
		}
	}
	for _, a := range c.attrs {
		if a.local == name && a.space == space {
			return a.value, true
		}
	}
	return "", false
}

func (c Case) Attributes() iter.Seq2[string, string] {
	return func(yield func(string, string) bool) {
		for _, a := range c.attrs {
			name := a.local
			if a.space != "" {
				name = "{" + a.space + "}" + a.local
			}
			if !yield(name, a.value) {
				return
			}
		}
	}
}

type Channel string

const (
	Stdout Channel = "system-out"
	Stderr Channel = "system-err"
)

type Stream struct {
	Channel Channel
	Text    string
	Offset  int64
}

// Streams visits all direct streams in document order, including empty ones.
func (c Case) Streams() iter.Seq[Stream] {
	return func(yield func(Stream) bool) {
		for _, s := range c.streams {
			if !yield(s) {
				return
			}
		}
	}
}

func (c Case) First(channel Channel) (string, bool) {
	for _, s := range c.streams {
		if s.Channel == channel {
			return s.Text, true
		}
	}
	return "", false
}
