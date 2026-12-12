package ctestreport

import (
	"context"
	"fmt"

	x "github.com/go-xml-experiment/xml/xmltext"
)

// MaxReportBytes is the inclusive acquisition limit for completed reports.
const MaxReportBytes = 256 << 20

const (
	maxDepth          = 256
	maxAttributes     = 1024
	maxAttributeBytes = 1 << 20
	maxMarkupBytes    = 16 << 20
	maxStreamBytes    = 8 << 20
	maxCases          = 4096
	maxStreams        = 64
	maxRetainedBytes  = 192 << 20
)

// ParseAdmission applies the completed-report limits to the same strict walk
// as Parse. The caller must also bound acquisition before allocating data.
func ParseAdmission(data []byte) (*Report, *Problem) {
	return ParseAdmissionContext(context.Background(), data)
}

// ParseAdmissionContext also stops an interrupted shadow operation between tokens.
func ParseAdmissionContext(ctx context.Context, data []byte) (*Report, *Problem) {
	if len(data) > MaxReportBytes {
		return nil, limitProblem("report bytes", MaxReportBytes, 0)
	}
	return scan(data, true, &admissionBudget{ctx: ctx, remaining: maxRetainedBytes})
}

func limitProblem(resource string, limit int, start int64) *Problem {
	return &Problem{"resource_limit", fmt.Sprintf("%s exceed limit of %d", resource, limit), start}
}

// The pinned decoder reports all three option limits as SyntaxError. Match
// only its exact limit messages and keep the original R2 token-start anchor.
func decoderLimit(err error, start int64) *Problem {
	if syntax, ok := err.(*x.SyntaxError); ok {
		switch syntax.Msg {
		case "exceeded max depth":
			return limitProblem("nested elements", maxDepth, start)
		case "too many attributes in element (MaxAttributes)":
			return limitProblem("attributes per tag", maxAttributes, start)
		case "token exceeds MaxTokenSize":
			return limitProblem("markup token bytes", maxMarkupBytes, start)
		}
	}
	return nil
}

type admissionBudget struct {
	ctx       context.Context
	remaining int
	partial   []byte
}

func (s *directText) write(t x.Token, start int64, budget *admissionBudget) *Problem {
	text := t.Text()
	if budget != nil {
		if len(text) > maxStreamBytes-s.text.Len()-len(budget.partial) {
			return limitProblem("decoded stream bytes", maxStreamBytes, start)
		}
		if p := budget.charge(len(text), start); p != nil {
			return p
		}
		// A split run is consecutive. Reuse a single scratch slice across
		// runs instead of regrowing each stream's retained builder for every
		// small piece. No decoder view survives the next ReadToken.
		if t.Partial() || len(budget.partial) != 0 {
			budget.partial = append(budget.partial, text...)
			if t.Partial() {
				return nil
			}
			text, budget.partial = budget.partial, budget.partial[:0]
		}
	}
	s.text.Write(text)
	return nil
}

// Debit each component separately before copying any of them. Namespace URIs
// are charged for each expanded spelling even when their storage is shared.
func (b *admissionBudget) charge(n int, start int64) *Problem {
	if n > b.remaining {
		return limitProblem("retained text and expanded attribute bytes", maxRetainedBytes, start)
	}
	b.remaining -= n
	return nil
}

func (b *admissionBudget) attribute(name x.Name, valueBytes int, start int64) *Problem {
	if name.Space != "" {
		if p := b.charge(len(name.Space)+2, start); p != nil { // {uri}
			return p
		}
	}
	if p := b.charge(len(name.Local), start); p != nil {
		return p
	}
	return b.charge(valueBytes, start)
}
