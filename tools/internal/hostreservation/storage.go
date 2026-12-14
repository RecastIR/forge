package hostreservation

import "slices"

// A store has its own crash image. A name can be visible without being
// present in that image. Staging remnants are never valid records.
type store struct {
	fault   string
	durable image
	visible image
}

func copyImage(m image) image {
	return image{slices.Clone(m.Anchor), slices.Clone(m.History), slices.Clone(m.Residue)}
}

func (s *store) reopen() { s.visible = copyImage(s.durable) }

type interruption struct {
	Cut, Fault, Outcome, Part string
}

var phases = []string{"before", "empty", "partial", "written", "syncing", "synced", "closing", "closed", "publishing", "visible", "directory", "durable", "checked"}

func (m *image) files(part string) *[]string {
	if part == "H" {
		return &m.History
	}
	return &m.Anchor
}

func (s *store) publish(part, raw string, index int, f interruption, log *[]string) bool {
	names := s.visible.files(part)
	if len(*names) != index || len(s.visible.Residue) != 0 {
		return false
	}
	for _, phase := range phases {
		*log = append(*log, part+"/"+phase)
		switch phase {
		case "empty":
			s.visible.Residue = []string{part, ""}
		case "partial":
			s.visible.Residue[1] = raw[:len(raw)/2]
		case "written":
			s.visible.Residue[1] = raw
		case "visible":
			*names = append(*names, s.visible.Residue[1])
			s.visible.Residue = nil
		case "durable":
			*s.durable.files(part) = slices.Clone(*names)
		case "checked":
			if (*s.durable.files(part))[index] != raw {
				return false
			}
		}
		if f.Part != part || f.Cut != phase {
			continue
		}
		if f.Fault != "" {
			expected := map[string]string{"create": "before", "write": "partial", "sync": "syncing", "close": "closing", "publish-old": "publishing", "publish-new": "publishing", "directory": "directory", "check": "checked"}
			if expected[f.Fault] != phase {
				panic("incorrect fault cut")
			}
			s.fault = part + "-" + f.Fault
		}
		if f.Outcome == "warm" {
			return false
		}
		// Crash outcomes for an incomplete atomic publication are independent
		// of what the writer could see before loss of volatile state.
		switch f.Outcome {
		case "debris":
			staged := s.visible.Residue
			if len(staged) == 0 {
				staged = []string{part, raw}
			}
			s.durable.Residue = slices.Clone(staged)
		case "new":
			if len(*names) == index {
				*names = append(*names, raw)
			}
			*s.durable.files(part) = slices.Clone(*names)
		}
		s.reopen()
		return false
	}
	return true
}

// Fault a completed publication so that the final readback must refuse it.
// A failed sync loses the commitment from the crash image while the writer
// still sees it. A foreign staging name appears only in the visible store.
func (s *store) corrupt(cut string) {
	switch cut {
	case "failed":
		s.durable.Anchor = slices.Clone(s.durable.Anchor[:len(s.durable.Anchor)-1])
	case "foreign":
		s.visible.Residue = []string{"C", "foreign"}
	default:
		panic("unplanned readback fault")
	}
}

// Re-establish durability now. Every successful directory barrier covers
// the complete existing names in that store, never a fabricated suffix.
func (s *store) barrier(failure string, log *[]string) string {
	for _, op := range []string{"P-file", "P-directory", "H-file", "H-directory", "C-file", "C-directory", "reopen"} {
		*log = append(*log, op)
		if failure == op {
			return "barrier-" + op
		}
		switch op {
		case "H-directory":
			s.durable.History = slices.Clone(s.visible.History)
		case "C-directory":
			s.durable.Anchor = slices.Clone(s.visible.Anchor)
		case "reopen":
			before := hash(s.visible)
			s.reopen()
			if hash(s.visible) != before {
				return "readback"
			}
		}
	}
	return ""
}
