package ctestreport

import (
	"bytes"
	"regexp"
	"strings"
	"unicode/utf8"
)

var declaration = regexp.MustCompile(`^<\?xml[ \t\r\n]+version[ \t\r\n]*=[ \t\r\n]*("1\.[0-9]+"|'1\.[0-9]+')([ \t\r\n]+encoding[ \t\r\n]*=[ \t\r\n]*("[A-Za-z][A-Za-z0-9._-]*"|'[A-Za-z][A-Za-z0-9._-]*'))?([ \t\r\n]+standalone[ \t\r\n]*=[ \t\r\n]*("yes"|"no"|'yes'|'no'))?[ \t\r\n]*\?>$`)

func xmlInput(data []byte, bounded bool) ([]byte, int64, *Problem) {
	const bom = "\xef\xbb\xbf"
	var offset int64
	if bytes.HasPrefix(data, []byte(bom)) {
		data = data[len(bom):]
		offset = int64(len(bom))
	}

	if bytes.HasPrefix(data, []byte("\xff\xfe")) || bytes.HasPrefix(data, []byte("\xfe\xff")) ||
		bytes.HasPrefix(data, []byte("\x00\x00\xfe\xff")) || bytes.HasPrefix(data, []byte("\x4c\x6f\xa7\x94")) ||
		(len(data) >= 2 && (data[0] == '<' && data[1] == 0 || data[0] == 0 && (data[1] == '<' || data[1] == 0))) {
		return nil, offset, &Problem{"unsupported_encoding", "expected UTF-8 XML", offset}
	}
	if bytes.HasPrefix(data, []byte("<?xml")) && len(data) > 5 && xmlSpace(data[5]) {
		end := bytes.Index(data, []byte("?>"))
		if bounded && (end > maxMarkupBytes-2 || end < 0 && len(data) > maxMarkupBytes) {
			return nil, offset, limitProblem("markup token bytes", maxMarkupBytes, offset)
		}
		if end < 0 {
			return nil, offset, &Problem{"malformed_xml", "incomplete XML declaration", offset}
		}
		fields := declaration.FindSubmatch(data[:end+2])
		if fields == nil {
			return nil, offset, &Problem{"malformed_xml", "invalid XML declaration", offset}
		}
		if string(fields[1][1:len(fields[1])-1]) != "1.0" {
			return nil, offset, &Problem{"unsupported_version", "expected XML version 1.0", offset}
		}
		if encoding := fields[3]; len(encoding) != 0 && !strings.EqualFold(string(encoding[1:len(encoding)-1]), "utf-8") {
			return nil, offset, &Problem{"unsupported_encoding", "expected UTF-8 XML", offset}
		}
	}
	if !utf8.Valid(data) {
		return nil, offset, &Problem{"malformed_xml", "invalid UTF-8 sequence", offset}
	}
	return data, offset, nil
}

func xmlSpace(b byte) bool {
	return b == ' ' || b == '\t' || b == '\r' || b == '\n'
}
