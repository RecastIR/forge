package ctestadmission

import (
	"bytes"
	"crypto/sha256"
	"encoding/json/v2"
	"fmt"
	"unicode/utf16"
)

// Python's json.dumps(sort_keys=True, separators=(",", ":")) emits ASCII,
// including escaped DEL and surrogate pairs. Our digests cover only command
// vectors and the method inventory (ASCII method names, sorted struct fields,
// integral counts). No floating point serialization or path rewriting.
func producerDigest(value any) (string, error) {
	raw, err := json.Marshal(value, json.Deterministic(true))
	if err != nil {
		return "", err
	}
	if bytes.IndexFunc(raw, func(r rune) bool { return r >= 0x7f }) >= 0 {
		const digits = "0123456789abcdef"
		ascii := make([]byte, 0, len(raw))
		escape := func(r rune) {
			ascii = append(ascii, '\\', 'u', digits[r>>12], digits[r>>8&15], digits[r>>4&15], digits[r&15])
		}
		for _, r := range string(raw) {
			switch {
			case r < 0x7f:
				ascii = append(ascii, byte(r))
			case r <= 0xffff:
				escape(r)
			default:
				hi, lo := utf16.EncodeRune(r)
				escape(hi)
				escape(lo)
			}
		}
		raw = ascii
	}
	return fmt.Sprintf("%x", sha256.Sum256(raw)), nil
}
