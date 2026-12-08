package main

import (
	"encoding/json"
	"fmt"
	"reflect"
)

// The model is deliberately sequential. It checks admission and identity
// relationships; it makes no claim about native API behavior or synchronization.
type modelState struct {
	Accepted           bool   `json:"accepted_external_effect"`
	CurrentBinding     string `json:"current_binding"`
	CurrentOwner       string `json:"current_owner"`
	RegistrationActive bool   `json:"registration_active"`
	EventPending       bool   `json:"event_pending"`
	EventBinding       string `json:"event_binding"`
	EventOwner         string `json:"event_owner"`
	EventRegistration  string `json:"event_registration"`
	ReadyDeliveries    int    `json:"ready_deliveries"`
	ProcessOpen        bool   `json:"process_open"`
	Binding            bool   `json:"binding"`
	Acquisition        bool   `json:"acquisition"`
	Native             bool   `json:"native"`
	Connected          bool   `json:"connected"`
	ReadOpen           bool   `json:"read_open"`
	WriteOpen          bool   `json:"write_open"`
	Operation          bool   `json:"operation"`
	NativeTerminal     bool   `json:"native_terminal"`
	CancelRequested    bool   `json:"cancel_requested"`
	Registration       bool   `json:"registration"`
	Replacement        bool   `json:"replacement"`
	MemoryGeneration   int    `json:"memory_generation"`
	Committed          int    `json:"committed"`
	Published          int    `json:"published"`
	Notifications      int    `json:"notifications"`
	Cleanups           int    `json:"cleanups"`
}
type modelEvent struct {
	EventBinding      string     `json:"event_binding"`
	EventOwner        string     `json:"event_owner"`
	EventRegistration string     `json:"event_registration"`
	Sequence          int        `json:"sequence"`
	Action            string     `json:"action"`
	Process           string     `json:"process"`
	Binding           string     `json:"binding"`
	Owner             string     `json:"owner"`
	Operation         string     `json:"operation"`
	Registration      string     `json:"registration"`
	Admission         bool       `json:"admission"`
	Before            modelState `json:"before"`
	After             modelState `json:"after"`
}
type modelCase struct {
	ID     string       `json:"id"`
	Events []modelEvent `json:"events"`
}
type modelOutput struct {
	Schema int         `json:"schema"`
	Kind   string      `json:"kind"`
	Cases  []modelCase `json:"cases"`
}

var modelSchedules = []struct {
	ID      string
	Actions []string
}{
	{"NET-M01", []string{"accept", "reject-publication", "destroy"}},
	{"NET-M02", []string{"accept", "cutoff", "publish-binding", "destroy"}},
	{"NET-M03", []string{"accept", "publish-binding", "register", "queue-ready", "close", "replace", "stale-ready", "unregister", "destroy"}},
	{"NET-M04", []string{"accept", "publish-binding", "half-close-write", "close", "destroy"}},
	{"NET-M05", []string{"accept", "publish-binding", "close-nonconsuming", "admit-read", "complete-read", "publish-result", "settle-operation", "close", "destroy"}},
	{"NET-M06", []string{"accept", "publish-binding", "admit-read", "close", "cancel", "complete-read", "publish-result", "settle-operation", "destroy"}},
	{"NET-M07", []string{"accept", "publish-binding", "admit-read", "cutoff", "close", "cancel", "complete-read", "publish-result", "notify", "settle-operation", "destroy"}},
	{"NET-M08", []string{"accept", "publish-binding", "admit-read", "replace-memory", "complete-read", "publish-result", "settle-operation", "close", "destroy"}},
	{"NET-M09", []string{"accept", "publish-binding", "register", "admit-read", "complete-read", "publish-result", "notify", "settle-operation", "close", "unregister", "destroy"}},
	{"NET-M10", []string{"accept", "publish-binding", "admit-write", "half-close-write", "complete-write", "publish-result", "settle-operation", "close", "destroy"}},
	{"NET-M11", []string{"accept", "publish-binding", "close", "storage-only-admission", "destroy"}},
	{"NET-M12", []string{"accept", "publish-binding", "admit-read", "close", "replace", "complete-read", "publish-result", "settle-operation", "destroy"}},
	{"NET-M13", []string{"accept", "publish-binding", "register", "queue-ready", "valid-ready", "close", "unregister", "destroy"}},
}

func initialModelState() modelState {
	return modelState{ProcessOpen: true, MemoryGeneration: 1, CurrentBinding: "socket:17:incarnation:1", CurrentOwner: "native:23:incarnation:1"}
}
func produceModel() modelOutput {
	out := modelOutput{Schema: 2, Kind: "network-lifecycle-v2"}
	for _, schedule := range modelSchedules {
		s := initialModelState()
		c := modelCase{ID: schedule.ID}
		for _, action := range schedule.Actions {
			e := modelEvent{Sequence: len(c.Events) + 1, Action: action, Process: "process:1", Binding: "socket:17:incarnation:1", Owner: "native:23:incarnation:1", Operation: "operation:1", Registration: "registration:1", Before: s, EventBinding: s.EventBinding, EventOwner: s.EventOwner, EventRegistration: s.EventRegistration}
			switch action {
			case "accept":
				s.Native = true
				s.Accepted = true
				s.Connected = true
				s.ReadOpen = true
				s.WriteOpen = true
				s.Acquisition = true
				e.Admission = true
			case "reject-publication":
				s.Acquisition = false
			case "publish-binding":
				e.Admission = s.ProcessOpen && s.Acquisition
				s.Binding = e.Admission
				s.Acquisition = false
			case "cutoff":
				s.ProcessOpen = false
			case "register":
				e.Admission = s.ProcessOpen && s.Binding
				s.Registration = e.Admission
				s.RegistrationActive = e.Admission
			case "unregister":
				e.Admission = s.Registration
				s.Registration = false
				s.RegistrationActive = false
			case "close":
				e.Admission = s.Binding
				s.Binding = false
				s.RegistrationActive = false
			case "close-nonconsuming":
				// A modeled would-block close has no retirement effect.
			case "half-close-write":
				e.Admission = s.Binding && s.ProcessOpen
				s.WriteOpen = false
			case "admit-read", "admit-write":
				e.Admission = s.Binding && s.ProcessOpen && !s.Operation
				s.Operation = e.Admission
			case "cancel":
				e.Admission = s.Operation && !s.NativeTerminal
				s.CancelRequested = e.Admission
			case "complete-read", "complete-write":
				s.NativeTerminal = true
				s.Committed += 4
				e.Admission = true
			case "replace-memory":
				s.MemoryGeneration++
			case "publish-result":
				e.Admission = s.ProcessOpen && s.MemoryGeneration == 1 && s.NativeTerminal
				if e.Admission {
					s.Published = s.Committed
				}
			case "notify":
				e.Admission = s.ProcessOpen && s.RegistrationActive && s.NativeTerminal
				if e.Admission {
					s.Notifications++
				}
			case "settle-operation":
				e.Admission = s.NativeTerminal
				s.Operation = false
			case "replace":
				s.Replacement = true
				s.CurrentBinding = "socket:17:incarnation:2"
				s.CurrentOwner = "native:23:incarnation:2"
			case "queue-ready":
				e.Admission = s.ProcessOpen && s.Binding && s.RegistrationActive && !s.EventPending
				if e.Admission {
					s.EventPending = true
					s.EventBinding = s.CurrentBinding
					s.EventOwner = s.CurrentOwner
					s.EventRegistration = "registration:1"
				}
			case "stale-ready", "valid-ready":
				e.Admission = s.EventPending && s.ProcessOpen && s.Binding && s.RegistrationActive && s.EventBinding == s.CurrentBinding && s.EventOwner == s.CurrentOwner && s.EventRegistration == "registration:1"
				if e.Admission {
					s.ReadyDeliveries++
				}
				s.EventPending = false
			case "storage-only-admission":
				e.Admission = s.ProcessOpen && s.Binding && s.Native
			case "destroy":
				e.Admission = s.Native && !s.Binding && !s.Acquisition && !s.Operation && !s.Registration && !s.EventPending
				if e.Admission {
					s.Native = false
					s.Connected = false
					s.ReadOpen = false
					s.WriteOpen = false
					s.Cleanups++
				}
			default:
				panic(action)
			}
			e.After = s
			c.Events = append(c.Events, e)
		}
		out.Cases = append(out.Cases, c)
	}
	return out
}

// Replay does not call the producer transition function. Every event must have
// its scheduled identity, admission decision and complete state delta. Equal
// aggregate counts cannot mask a reordered operation or replacement association.
func validateModel(raw []byte) (int, error) {
	var out modelOutput
	if err := decodeExact(raw, &out); err != nil {
		return 0, err
	}
	if out.Schema != 2 || out.Kind != "network-lifecycle-v2" || len(out.Cases) != len(modelSchedules) {
		return 0, fmt.Errorf("model inventory/schema")
	}
	for i, c := range out.Cases {
		schedule := modelSchedules[i]
		if c.ID != schedule.ID || len(c.Events) != len(schedule.Actions) {
			return 0, fmt.Errorf("%s schedule inventory", c.ID)
		}
		state := initialModelState()
		for j, e := range c.Events {
			label := fmt.Sprintf("%s event %d", c.ID, j+1)
			if e.Sequence != j+1 || e.Action != schedule.Actions[j] {
				return 0, fmt.Errorf("%s ordered action", label)
			}
			if e.Process != "process:1" || e.Binding != "socket:17:incarnation:1" || e.Owner != "native:23:incarnation:1" || e.Operation != "operation:1" || e.Registration != "registration:1" {
				return 0, fmt.Errorf("%s original identity", label)
			}
			if e.EventBinding != state.EventBinding || e.EventOwner != state.EventOwner || e.EventRegistration != state.EventRegistration {
				return 0, fmt.Errorf("%s queued event target identity", label)
			}
			if e.Before != state {
				return 0, fmt.Errorf("%s before state", label)
			}
			next := state
			admit := false
			switch e.Action {
			case "accept":
				if state.Native {
					return 0, fmt.Errorf("%s duplicate acquisition", label)
				}
				next.Native = true
				next.Accepted = true
				next.Acquisition = true
				next.Connected = true
				next.ReadOpen = true
				next.WriteOpen = true
				admit = true
			case "reject-publication":
				next.Acquisition = false
			case "publish-binding":
				admit = state.ProcessOpen && state.Acquisition
				next.Binding = admit
				next.Acquisition = false
			case "cutoff":
				next.ProcessOpen = false
			case "register":
				admit = state.ProcessOpen && state.Binding
				next.Registration = admit
				next.RegistrationActive = admit
			case "unregister":
				admit = state.Registration
				next.Registration = false
				next.RegistrationActive = false
			case "close":
				admit = state.Binding
				next.Binding = false
				next.RegistrationActive = false
			case "close-nonconsuming":
			case "half-close-write":
				admit = state.Binding && state.ProcessOpen
				next.WriteOpen = false
			case "admit-read", "admit-write":
				admit = state.Binding && state.ProcessOpen && !state.Operation
				next.Operation = admit
			case "cancel":
				admit = state.Operation && !state.NativeTerminal
				next.CancelRequested = admit
			case "complete-read", "complete-write":
				if !state.Operation || !state.Native || state.NativeTerminal {
					return 0, fmt.Errorf("%s terminal ownership", label)
				}
				next.Committed = state.Committed + 4
				next.NativeTerminal = true
				admit = true
			case "replace-memory":
				next.MemoryGeneration = state.MemoryGeneration + 1
			case "publish-result":
				admit = state.ProcessOpen && state.MemoryGeneration == 1 && state.NativeTerminal
				if admit {
					next.Published = state.Committed
				}
			case "notify":
				admit = state.ProcessOpen && state.RegistrationActive && state.NativeTerminal
				if admit {
					next.Notifications = state.Notifications + 1
				}
			case "settle-operation":
				admit = state.NativeTerminal
				next.Operation = false
			case "replace":
				if state.Binding {
					return 0, fmt.Errorf("%s replacing live binding", label)
				}
				next.Replacement = true
				next.CurrentBinding = "socket:17:incarnation:2"
				next.CurrentOwner = "native:23:incarnation:2"
			case "queue-ready":
				admit = state.ProcessOpen && state.Binding && state.RegistrationActive && !state.EventPending
				if admit {
					next.EventPending = true
					next.EventBinding = state.CurrentBinding
					next.EventOwner = state.CurrentOwner
					next.EventRegistration = "registration:1"
				}
			case "stale-ready", "valid-ready":
				// Replay resolves the retained event target against current admission
				// and current incarnations; numeric slots alone do not suffice.
				admit = state.EventPending && state.ProcessOpen && state.Binding && state.RegistrationActive && e.EventBinding == state.CurrentBinding && e.EventOwner == state.CurrentOwner && e.EventRegistration == "registration:1"
				if admit {
					next.ReadyDeliveries = state.ReadyDeliveries + 1
				}
				next.EventPending = false
			case "storage-only-admission":
				admit = state.ProcessOpen && state.Binding && state.Native
			case "destroy":
				admit = state.Native && !state.Binding && !state.Acquisition && !state.Operation && !state.Registration && !state.EventPending
				if admit {
					next.Native = false
					next.Connected = false
					next.ReadOpen = false
					next.WriteOpen = false
					next.Cleanups = state.Cleanups + 1
				}
			default:
				return 0, fmt.Errorf("%s unknown action", label)
			}
			if e.Admission != admit || e.After != next {
				return 0, fmt.Errorf("%s transition/admission", label)
			}
			state = next
		}
		if state.Native || state.Binding || state.Operation || state.Registration || state.RegistrationActive || state.EventPending || state.Acquisition || state.Cleanups != 1 || !state.Accepted {
			return 0, fmt.Errorf("%s final ownership", c.ID)
		}
		if (c.ID == "NET-M13" && state.ReadyDeliveries != 1) || (c.ID != "NET-M13" && state.ReadyDeliveries != 0) {
			return 0, fmt.Errorf("%s readiness outcome", c.ID)
		}
		if (c.ID == "NET-M03" || c.ID == "NET-M12") && !state.Replacement {
			return 0, fmt.Errorf("%s replacement identity", c.ID)
		}
	}
	return len(out.Cases), nil
}

type controlResult struct {
	Name   string `json:"name"`
	Result string `json:"result"`
	Reason string `json:"reason"`
}

func modelControls() ([]controlResult, error) {
	var results []controlResult
	mutations := []struct {
		Name  string
		Alter func(*modelOutput)
	}{
		{"reused-socket", func(m *modelOutput) { m.Cases[11].Events[6].Binding = "socket:17:incarnation:2" }},
		{"reused-descriptor", func(m *modelOutput) { m.Cases[2].Events[5].Owner = "native:23:incarnation:2" }},
		{"retired-registration", func(m *modelOutput) { m.Cases[2].Events[6].Admission = true }},
		{"cutoff-publication", func(m *modelOutput) { m.Cases[6].Events[7].Admission = true }},
		{"cutoff-notification", func(m *modelOutput) { m.Cases[6].Events[8].Admission = true }},
		{"replacement-memory", func(m *modelOutput) { m.Cases[7].Events[5].Admission = true }},
		{"lost-progress", func(m *modelOutput) { m.Cases[7].Events[4].After.Committed = 0 }},
		{"invented-progress", func(m *modelOutput) { m.Cases[9].Events[4].After.Committed = 8 }},
		{"shutdown-destroys-owner", func(m *modelOutput) { m.Cases[3].Events[2].After.Native = false }},
		{"consuming-close-failure", func(m *modelOutput) { m.Cases[4].Events[2].After.Binding = false }},
		{"premature-cleanup", func(m *modelOutput) { m.Cases[5].Events[3].After.Cleanups = 1 }},
		{"duplicate-cleanup", func(m *modelOutput) { m.Cases[0].Events[2].After.Cleanups = 2 }},
		{"counter-preserving-reorder", func(m *modelOutput) {
			m.Cases[5].Events[4], m.Cases[5].Events[5] = m.Cases[5].Events[5], m.Cases[5].Events[4]
		}},
		{"counter-preserving-action-label", func(m *modelOutput) { m.Cases[3].Events[2].Action = "close" }},
		{"storage-retention-admission", func(m *modelOutput) { m.Cases[10].Events[3].Admission = true }},
		{"cancel-is-terminal", func(m *modelOutput) { m.Cases[5].Events[4].After.NativeTerminal = true }},
		{"schedule-substitution", func(m *modelOutput) { m.Cases[1].Events = append([]modelEvent(nil), m.Cases[0].Events...) }},
		{"queued-event-owner-reassociation", func(m *modelOutput) { m.Cases[2].Events[6].EventOwner = "native:23:incarnation:2" }},
		{"queued-event-binding-reassociation", func(m *modelOutput) { m.Cases[2].Events[6].EventBinding = "socket:17:incarnation:2" }},
		{"reject-valid-ready", func(m *modelOutput) { m.Cases[12].Events[4].Admission = false }},
		{"destroy-reverses-accepted-effect", func(m *modelOutput) { m.Cases[0].Events[2].After.Accepted = false }},
	}
	for _, mutation := range mutations {
		model := produceModel()
		mutation.Alter(&model)
		raw, _ := json.Marshal(model)
		_, err := validateModel(raw)
		if err == nil {
			return nil, fmt.Errorf("negative control accepted: %s", mutation.Name)
		}
		results = append(results, controlResult{mutation.Name, "rejected", err.Error()})
	}
	raw, _ := json.Marshal(produceModel())
	n, err := validateModel(raw)
	if err != nil || n != len(modelSchedules) {
		return nil, fmt.Errorf("positive model control: %v", err)
	}
	var decoded modelOutput
	if err = json.Unmarshal(raw, &decoded); err != nil || !reflect.DeepEqual(decoded, produceModel()) {
		return nil, fmt.Errorf("model deterministic roundtrip")
	}
	results = append(results, controlResult{"unchanged-model", "accepted", "all thirteen actual trace inventories"})
	return results, nil
}
