package ctestadmission

import (
	"bytes"
	"encoding/json/jsontext"
	"errors"
	"fmt"
	"io"
	"strings"
	"unicode/utf8"
)

const (
	// MaxConfiguredBytes also bounds the original live CTest capture.
	MaxConfiguredBytes = 16 << 20
	maxConfiguredBytes = MaxConfiguredBytes
	maxRecordBytes     = 1 << 20
	maxJSONMembers     = 4096
	maxIntegerDigits   = 4300 // default CPython 3.12 json.loads integer conversion
)

var duplicateKey = errors.New("duplicate process inventory key")

// Walk tokens before materializing typed slices or maps. This also checks
// duplicate names and nesting in CTest metadata that the policy never uses.
func checkJSON(raw []byte, maxDepth int, subject string) error {
	d := jsontext.NewDecoder(bytes.NewBuffer(raw))
	for {
		token, err := d.ReadToken()
		if err != nil {
			if errors.Is(err, jsontext.ErrDuplicateName) {
				return duplicateKey
			}
			if err == io.EOF && d.InputOffset() > 0 {
				return nil
			}
			return invalidJSON(raw, d, err)
		}

		// Python converts every integer, including unconsumed metadata,
		// before applying any configuration policy. Float syntax takes a
		// different conversion path. Signs do not count as decimal digits.
		if token.Kind() == '0' {
			digits := strings.TrimPrefix(token.String(), "-")
			if len(digits) > maxIntegerDigits && !strings.ContainsAny(digits, ".eE") {
				return fmt.Errorf("Exceeds the limit (%d digits) for integer string conversion: value has %d digits; use sys.set_int_max_str_digits() to increase the limit", maxIntegerDigits, len(digits))
			}
		}

		depth := d.StackDepth()
		if depth > maxDepth {
			return fmt.Errorf("%w: %s depth exceeds %d", errLimit, subject, maxDepth)
		}
		// Starting a nested array or object also advances its parent.
		for i := depth; i >= max(depth-1, 0); i-- {
			kind, size := d.StackIndex(i)
			switch {
			case i == 0 && size > 1:
				return errors.New("extra JSON data")
			case kind == '[' && size > maxJSONMembers, kind == '{' && size > 2*maxJSONMembers:
				return fmt.Errorf("%w: %s collection exceeds %d members", errLimit, subject, maxJSONMembers)
			}
		}
	}
}

// The Python JSON decoder reports line and column in Unicode code points.
func invalidJSON(raw []byte, d *jsontext.Decoder, err error) error {
	offset := len(raw)
	var problem *jsontext.SyntacticError
	if errors.As(err, &problem) {
		offset = min(offset, int(problem.ByteOffset))
	}
	kind, n := d.StackIndex(d.StackDepth())
	prefix := raw[:offset]
	last := bytes.TrimRight(prefix, " \n\t\r")
	message := "Expecting value"
	switch {
	case kind == 0 && n > 0:
		message = "Extra data"
	case kind == '{' && n%2 == 1:
		if !bytes.HasSuffix(last, []byte(":")) {
			message = "Expecting ':' delimiter"
		}
	case n > 0 && !bytes.HasSuffix(last, []byte(",")):
		message = "Expecting ',' delimiter"
	case kind == '{':
		message = "Expecting property name enclosed in double quotes"
	}
	line := 1 + bytes.Count(prefix, []byte("\n"))
	column := 1 + utf8.RuneCount(prefix[bytes.LastIndexByte(prefix, '\n')+1:])
	return fmt.Errorf("%s: line %d column %d (char %d)", message, line, column, utf8.RuneCount(prefix))
}

func jsonType(v jsontext.Value) string {
	switch v.Kind() {
	case 'n':
		return "NoneType"
	case '"':
		return "str"
	case 'f', 't':
		return "bool"
	case '[':
		return "list"
	case '{':
		return "dict"
	}
	if bytes.ContainsAny(v, ".eE") {
		return "float"
	}
	return "int"
}

func indexError(v jsontext.Value) error {
	switch v.Kind() {
	case '"':
		return errors.New("string indices must be integers, not 'str'")
	case '[':
		return errors.New("list indices must be integers or slices, not str")
	}
	return fmt.Errorf("'%s' object is not subscriptable", jsonType(v))
}

// A JSON null must never turn into an empty argument. These strings go
// straight into the digest, including their original path spellings.
func decodeArguments(raw jsontext.Value, out *[]string) error {
	d := jsontext.NewDecoder(bytes.NewBuffer(raw))
	if _, err := d.ReadToken(); err != nil {
		return err
	}
	for d.PeekKind() != ']' {
		token, err := d.ReadToken()
		if err != nil {
			return err
		}
		if token.Kind() != '"' {
			return errors.New("expected string CTest command argument")
		}
		*out = append(*out, token.String())
	}
	return nil
}

// Python's decoder accepts bare NaN and infinities. On a syntax rejection,
// quote only whole non-finite tokens outside strings to let the same policy
// identify the failed numeric property. The result is never admissible.
func quoteNonfinite(data []byte) ([]byte, bool) {
	const delimiters = "[]{}:, \t\r\n"
	var quoted []byte
	start := 0
	for i := 0; i < len(data); {
		switch {
		case data[i] == '"':
			i++
			for i < len(data) {
				c := data[i]
				i++
				if c == '"' {
					break
				}
				if c == '\\' {
					i++
				}
			}
		case bytes.IndexByte([]byte(delimiters), data[i]) >= 0:
			i++
		default:
			end := i + 1
			for end < len(data) && data[end] != '"' && bytes.IndexByte([]byte(delimiters), data[end]) < 0 {
				end++
			}
			switch string(data[i:end]) {
			case "NaN", "Infinity", "-Infinity":
				if len(quoted)+len(data)-start+2 > maxConfiguredBytes {
					return nil, false
				}
				quoted = append(quoted, data[start:i]...)
				quoted = append(quoted, '"')
				quoted = append(quoted, data[i:end]...)
				quoted = append(quoted, '"')
				start = end
			}
			i = end
		}
	}
	if quoted == nil {
		return nil, false
	}
	return append(quoted, data[start:]...), true
}
