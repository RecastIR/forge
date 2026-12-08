package main

import (
	"bytes"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"strings"
)

// encoding/json otherwise silently accepts the last duplicate member. Identities,
// command fields, prerequisite states and nested observation fields must have
// one unambiguous representation before the schema decoder consumes them.
func rejectDuplicateJSONKeys(raw []byte) error {
	decoder := json.NewDecoder(bytes.NewReader(raw))
	var value func(int) error
	value = func(depth int) error {
		if depth > 128 {
			return fmt.Errorf("JSON nesting exceeds the bounded evidence schema")
		}
		token, err := decoder.Token()
		if err != nil {
			return err
		}
		delim, nested := token.(json.Delim)
		if !nested {
			return nil
		}
		switch delim {
		case '{':
			seen := map[string]bool{}
			for decoder.More() {
				token, err := decoder.Token()
				if err != nil {
					return err
				}
				key, ok := token.(string)
				if !ok || seen[key] {
					return fmt.Errorf("duplicate or invalid JSON member %q", key)
				}
				seen[key] = true
				if err := value(depth + 1); err != nil {
					return err
				}
			}
		case '[':
			for decoder.More() {
				if err := value(depth + 1); err != nil {
					return err
				}
			}
		default:
			return fmt.Errorf("unexpected JSON delimiter")
		}
		_, err = decoder.Token()
		return err
	}
	if err := value(0); err != nil {
		return err
	}
	if _, err := decoder.Token(); err != io.EOF {
		return fmt.Errorf("trailing JSON data")
	}
	return nil
}

func validateRetainedIdentity(value Identity) error {
	// Empty stdout/stderr files are genuine retained artifacts, unlike tools.
	if value.Size < 0 || len(value.SHA256) != 64 || strings.ToLower(value.SHA256) != value.SHA256 {
		return fmt.Errorf("expected nonnegative size and canonical lowercase SHA-256")
	}
	if raw, err := hex.DecodeString(value.SHA256); err != nil || len(raw) != 32 {
		return fmt.Errorf("identity digest is not SHA-256 hexadecimal")
	}
	return nil
}
