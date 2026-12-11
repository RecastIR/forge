package main

import (
	"bytes"
	"encoding/xml"
	"fmt"
	"regexp"
	"strconv"
	"strings"
	"unicode/utf8"
)

var declaration = regexp.MustCompile(`^<\?xml[ \t\r\n]+version[ \t\r\n]*=[ \t\r\n]*("1\.[0-9]+"|'1\.[0-9]+')([ \t\r\n]+encoding[ \t\r\n]*=[ \t\r\n]*("[A-Za-z][A-Za-z0-9._-]*"|'[A-Za-z][A-Za-z0-9._-]*'))?([ \t\r\n]+standalone[ \t\r\n]*=[ \t\r\n]*("yes"|"no"|'yes'|'no'))?[ \t\r\n]*\?>$`)

func xmlInput(data []byte) ([]byte, int64, *xmlProblem) {
	const bom = "\xef\xbb\xbf"
	var offset int64
	if bytes.HasPrefix(data, []byte(bom)) {
		data = data[len(bom):]
		offset = int64(len(bom))
	}

	if bytes.HasPrefix(data, []byte("\xff\xfe")) || bytes.HasPrefix(data, []byte("\xfe\xff")) ||
		bytes.HasPrefix(data, []byte("\x00\x00\xfe\xff")) || bytes.HasPrefix(data, []byte("\x4c\x6f\xa7\x94")) ||
		(len(data) >= 2 && (data[0] == '<' && data[1] == 0 || data[0] == 0 && (data[1] == '<' || data[1] == 0))) {
		return nil, offset, &xmlProblem{"unsupported_encoding", "expected UTF-8 XML", offset}
	}
	if bytes.HasPrefix(data, []byte("<?xml")) && len(data) > 5 && xmlSpace(data[5]) {
		end := bytes.Index(data, []byte("?>"))
		if end < 0 {
			return nil, offset, &xmlProblem{"malformed_xml", "incomplete XML declaration", offset}
		}
		fields := declaration.FindSubmatch(data[:end+2])
		if fields == nil {
			return nil, offset, &xmlProblem{"malformed_xml", "invalid XML declaration", offset}
		}
		if string(fields[1][1:len(fields[1])-1]) != "1.0" {
			return nil, offset, &xmlProblem{"unsupported_version", "expected XML version 1.0", offset}
		}
		if encoding := fields[3]; len(encoding) != 0 && !strings.EqualFold(string(encoding[1:len(encoding)-1]), "utf-8") {
			return nil, offset, &xmlProblem{"unsupported_encoding", "expected UTF-8 XML", offset}
		}
	}
	if !utf8.Valid(data) {
		return nil, offset, &xmlProblem{"malformed_xml", "invalid UTF-8 sequence", offset}
	}
	return data, offset, nil
}

func xmlSpace(b byte) bool {
	return b == ' ' || b == '\t' || b == '\r' || b == '\n'
}

func validXMLCharacters(data []byte) bool {
	// xmlInput already validated the UTF-8 encoding.
	for _, r := range string(data) {
		if (r < 0x20 && r != '\t' && r != '\r' && r != '\n') || r == 0xfffe || r == 0xffff {
			return false
		}
	}
	return true
}

// encoding/xml converts surrogate references to U+FFFD, which is itself legal
// XML text. Inspect the original numeric reference before accepting the token.
func surrogateReference(raw []byte) bool {
	for {
		start := bytes.Index(raw, []byte("&#"))
		if start < 0 {
			return false
		}
		raw = raw[start+2:]
		end := bytes.IndexByte(raw, ';')
		if end < 0 {
			return false // Strict decoding diagnoses unterminated references.
		}
		digits, base := raw[:end], 10
		if len(digits) > 0 && digits[0] == 'x' {
			digits, base = digits[1:], 16
		}
		value, err := strconv.ParseUint(string(digits), base, 32)
		if err == nil && value >= 0xd800 && value <= 0xdfff {
			return true
		}
		raw = raw[end+1:]
	}
}

// The strict tokenizer guarantees quoted values and valid references. Its
// tokenizer does not require spaces between attributes or implement XML's
// attribute-specific whitespace normalization.
func startAttributes(raw []byte, attrs []xml.Attr) ([]xml.Attr, error) {
	if len(attrs) == 0 {
		return attrs, nil
	}
	if surrogateReference(raw) {
		return nil, fmt.Errorf("surrogate character reference in attribute")
	}

	var normalized []byte
	copied := 0
	remaining := raw
	for range attrs {
		open := bytes.IndexAny(remaining, "\"'")
		close := open + 1 + bytes.IndexByte(remaining[open+1:], remaining[open])
		next := remaining[close+1]
		if !xmlSpace(next) && next != '/' && next != '>' {
			return nil, fmt.Errorf("attributes must be separated by XML whitespace")
		}

		value := remaining[open+1 : close]
		if bytes.IndexAny(value, "\t\r\n") >= 0 {
			valueStart := len(raw) - len(remaining) + open + 1
			normalized = append(normalized, raw[copied:valueStart]...)
			for i := 0; i < len(value); i++ {
				switch value[i] {
				case '\r':
					normalized = append(normalized, ' ')
					if i+1 < len(value) && value[i+1] == '\n' {
						i++
					}
				case '\t', '\n':
					normalized = append(normalized, ' ')
				default:
					normalized = append(normalized, value[i])
				}
			}
			copied = valueStart + len(value)
		}
		remaining = remaining[close+1:]
	}
	if normalized == nil {
		return attrs, nil
	}
	normalized = append(normalized, raw[copied:]...)
	token, err := xml.NewDecoder(bytes.NewReader(normalized)).RawToken()
	if err != nil {
		return nil, err
	}
	return token.(xml.StartElement).Attr, nil
}

const (
	xmlURI   = "http://www.w3.org/XML/1998/namespace"
	xmlnsURI = "http://www.w3.org/2000/xmlns/"
)

type namespaceChange struct {
	prefix string
	oldURI string
	bound  bool
}

func namespaceDeclaration(name xml.Name) (string, bool) {
	if name.Space == "xmlns" {
		return name.Local, true
	}
	return "", name.Space == "" && name.Local == "xmlns"
}

func resolveStart(namespaces map[string]string, current *element, attrs []xml.Attr) (xml.Name, map[string]string, error) {
	declared := make(map[string]bool)
	for _, attr := range attrs {
		prefix, isDeclaration := namespaceDeclaration(attr.Name)
		if !isDeclaration {
			continue
		}
		uri := attr.Value
		if declared[prefix] || prefix == "xmlns" || uri == xmlnsURI ||
			(prefix == "xml") != (uri == xmlURI) ||
			(prefix != "" && (uri == "" || !nameStart(prefix))) || strings.ContainsRune(uri, '}') {
			return xml.Name{}, nil, fmt.Errorf("invalid namespace declaration for prefix %q", prefix)
		}
		declared[prefix] = true
		oldURI, bound := namespaces[prefix]
		current.declarations = append(current.declarations, namespaceChange{prefix, oldURI, bound})
		namespaces[prefix] = uri
	}

	name, err := expandName(namespaces, current.name, true)
	if err != nil {
		return xml.Name{}, nil, err
	}
	var values map[string]string
	if len(attrs) != 0 {
		values = make(map[string]string, len(attrs))
	}
	for _, attr := range attrs {
		if _, isDeclaration := namespaceDeclaration(attr.Name); isDeclaration {
			continue
		}
		key, err := expandName(namespaces, attr.Name, false)
		if err != nil {
			return xml.Name{}, nil, err
		}
		spelling := key.Local
		if key.Space != "" {
			spelling = "{" + key.Space + "}" + spelling
		}
		if _, exists := values[spelling]; exists {
			return xml.Name{}, nil, fmt.Errorf("duplicate attribute %q", spelling)
		}
		values[spelling] = attr.Value
	}
	return name, values, nil
}

func expandName(namespaces map[string]string, name xml.Name, element bool) (xml.Name, error) {
	if strings.ContainsRune(name.Local, ':') || !nameStart(name.Local) || name.Space == "xmlns" {
		return xml.Name{}, fmt.Errorf("invalid qualified XML name %q", name)
	}
	if name.Space != "" {
		uri, found := namespaces[name.Space]
		if !found {
			return xml.Name{}, fmt.Errorf("unbound namespace prefix %q", name.Space)
		}
		name.Space = uri
	} else if element {
		name.Space = namespaces[""]
	}
	return name, nil
}

// The tokenizer validates the full XML name but also accepts a colon followed
// by a name character that cannot start a local name.
func nameStart(name string) bool {
	r, _ := utf8.DecodeRuneInString(name)
	return r == '_' || r >= 'A' && r <= 'Z' || r >= 'a' && r <= 'z' ||
		r >= 0xc0 && r <= 0xd6 || r >= 0xd8 && r <= 0xf6 || r >= 0xf8 && r <= 0x2ff ||
		r >= 0x370 && r <= 0x37d || r >= 0x37f && r <= 0x1fff ||
		r >= 0x200c && r <= 0x200d || r >= 0x2070 && r <= 0x218f ||
		r >= 0x2c00 && r <= 0x2fef || r >= 0x3001 && r <= 0xd7ff ||
		r >= 0xf900 && r <= 0xfdcf || r >= 0xfdf0 && r <= 0xfffd || r >= 0x10000 && r <= 0xeffff
}

func restoreNamespaces(namespaces map[string]string, changes []namespaceChange) {
	for _, change := range changes {
		if change.bound {
			namespaces[change.prefix] = change.oldURI
		} else {
			delete(namespaces, change.prefix)
		}
	}
}
