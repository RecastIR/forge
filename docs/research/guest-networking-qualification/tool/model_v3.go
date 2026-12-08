package main

import (
	"encoding/json"
	"fmt"
	"reflect"
	"strings"
)

// This is a bounded sequential experiment. Its records are not production
// resource, memory, execution, or notification authorities.
type v3Resource struct {
	ID, Owner                                      string
	Acquiring, AcceptedEffect, ReadOpen, WriteOpen bool
	ReadProgress, WriteProgress, Published         int
	ReadyDeliveries, CompletionDeliveries          int
	Destroyed                                      bool
	Destructions                                   int
}
type v3Owner struct {
	ID, Resource string
	FD           int
	Live         bool
	Closes       int
}
type v3Binding struct {
	ID, Resource string
	Slot         int
	Live         bool
}
type v3Registration struct {
	ID, Resource, Binding string
	Generation            int
	Active, NativeHeld    bool
	Drains                int
}
type v3ReadyEvent struct {
	ID, Resource, Owner, Binding, Registration string
	Slot, FD                                   int
	Detached, Delivered                        bool
	Settlements                                int
}
type v3Operation struct {
	ID, Resource, Owner, Binding, Operand string
	Kind                                  string
	Slot, FD                              int
	Terminal, CancelRequested             bool
	PublicationDecided                    bool
	Bytes, Published, Settlements         int
}
type v3Notification struct {
	ID, Operation, Resource, Target string
	TargetLive, Delivered           bool
	Settlements                     int
}
type v3Memory struct {
	ID         string
	Address    int
	Generation int
	Live       bool
	Written    int
}
type v3State struct {
	Process       string
	ProcessOpen   bool
	Resources     []v3Resource
	Owners        []v3Owner
	Bindings      []v3Binding
	Registrations []v3Registration
	ReadyEvents   []v3ReadyEvent
	Operations    []v3Operation
	Notifications []v3Notification
	Memory        []v3Memory
}
type v3Step struct {
	Action, Resource, ID, Ref string
	Number                    int
}
type v3Transition struct {
	Sequence int
	Step     v3Step
	Admitted bool
	Before   v3State
	After    v3State
}
type v3Case struct {
	ID     string
	Events []v3Transition
}
type modelV3Output struct {
	Schema int      `json:"schema"`
	Kind   string   `json:"kind"`
	Cases  []v3Case `json:"cases"`
}

// A registration's full identity is (resource incarnation, local generation).
// Generation 1 on B is not the registration on A. Keeping these components
// separate makes removal of either producer identity guard observable.
func v3ID(caseID, kind, name string) string { return caseID + "/" + kind + "/" + name }
func v3Initial(caseID string) v3State {
	return v3State{Process: v3ID(caseID, "process", "1"), ProcessOpen: true,
		Memory: []v3Memory{
			{ID: v3ID(caseID, "memory", "A"), Address: 4096, Generation: 1, Live: true},
			{ID: v3ID(caseID, "memory", "B"), Address: 8192, Generation: 1, Live: true},
		}}
}
func v3Snapshot(s v3State) v3State {
	s.Resources = append([]v3Resource(nil), s.Resources...)
	s.Owners = append([]v3Owner(nil), s.Owners...)
	s.Bindings = append([]v3Binding(nil), s.Bindings...)
	s.Registrations = append([]v3Registration(nil), s.Registrations...)
	s.ReadyEvents = append([]v3ReadyEvent(nil), s.ReadyEvents...)
	s.Operations = append([]v3Operation(nil), s.Operations...)
	s.Notifications = append([]v3Notification(nil), s.Notifications...)
	s.Memory = append([]v3Memory(nil), s.Memory...)
	return s
}
func v3ResourceAt(s *v3State, id string) *v3Resource {
	for i := range s.Resources {
		if s.Resources[i].ID == id {
			return &s.Resources[i]
		}
	}
	return nil
}
func v3OwnerAt(s *v3State, id string) *v3Owner {
	for i := range s.Owners {
		if s.Owners[i].ID == id {
			return &s.Owners[i]
		}
	}
	return nil
}
func v3BindingAt(s *v3State, id string) *v3Binding {
	for i := range s.Bindings {
		if s.Bindings[i].ID == id {
			return &s.Bindings[i]
		}
	}
	return nil
}
func v3LiveBinding(s *v3State, resource string) *v3Binding {
	for i := range s.Bindings {
		if s.Bindings[i].Resource == resource && s.Bindings[i].Live {
			return &s.Bindings[i]
		}
	}
	return nil
}
func v3RegistrationAt(s *v3State, id string) *v3Registration {
	for i := range s.Registrations {
		if s.Registrations[i].ID == id {
			return &s.Registrations[i]
		}
	}
	return nil
}
func v3ActiveRegistration(s *v3State, resource string) *v3Registration {
	for i := range s.Registrations {
		if s.Registrations[i].Resource == resource && s.Registrations[i].Active {
			return &s.Registrations[i]
		}
	}
	return nil
}
func v3EventAt(s *v3State, id string) *v3ReadyEvent {
	for i := range s.ReadyEvents {
		if s.ReadyEvents[i].ID == id {
			return &s.ReadyEvents[i]
		}
	}
	return nil
}
func v3OperationAt(s *v3State, id string) *v3Operation {
	for i := range s.Operations {
		if s.Operations[i].ID == id {
			return &s.Operations[i]
		}
	}
	return nil
}
func v3NotificationAt(s *v3State, id string) *v3Notification {
	for i := range s.Notifications {
		if s.Notifications[i].ID == id {
			return &s.Notifications[i]
		}
	}
	return nil
}
func v3MemoryAt(s *v3State, id string) *v3Memory {
	for i := range s.Memory {
		if s.Memory[i].ID == id {
			return &s.Memory[i]
		}
	}
	return nil
}

func v3Plans() []struct {
	ID    string
	Steps []v3Step
} {
	step := func(action, resource, id, ref string, number int) v3Step {
		return v3Step{action, resource, id, ref, number}
	}
	acquire := func(r string, fd int) v3Step { return step("acquire", r, "", "", fd) }
	publish := func(r string, slot int) v3Step { return step("publish-binding", r, "", "", slot) }
	do := func(action, r string) v3Step { return step(action, r, "", "", 0) }
	reg := func(r, id string, generation int) v3Step { return step("register", r, id, "", generation) }
	queue := func(r, id, registration string) v3Step { return step("queue-ready", r, id, registration, 0) }
	deliver := func(id string, slot int) v3Step { return step("deliver-ready", "", id, "", slot) }
	op := func(action string) v3Step { return step(action, "A", "OA", "A", 0) }
	note := func(action string) v3Step { return step(action, "A", "NA", "OA", 0) }
	regDo := func(action, id string) v3Step { return step(action, "", id, "", 0) }
	cleanup := []v3Step{do("retire-binding", "A"), do("close-native", "A"), do("destroy", "A")}
	complete := []v3Step{op("complete-read"), op("publish-result"), op("settle-operation")}
	concat := func(parts ...[]v3Step) []v3Step {
		var result []v3Step
		for _, part := range parts {
			result = append(result, part...)
		}
		return result
	}
	start := []v3Step{acquire("A", 23), publish("A", 17)}
	notification := concat(start, []v3Step{op("admit-read"), note("arm-completion"), op("complete-read"), op("publish-result")})
	return []struct {
		ID    string
		Steps []v3Step
	}{
		{"NET-M01", []v3Step{acquire("A", 23), do("reject-publication", "A"), do("close-native", "A"), do("destroy", "A")}},
		{"NET-M02", []v3Step{acquire("A", 23), do("cutoff", ""), publish("A", 17), do("close-native", "A"), do("destroy", "A")}},
		{"NET-M03", []v3Step{acquire("A", 23), publish("A", 17), reg("A", "RA", 1), queue("A", "EA", "RA"),
			do("retire-binding", "A"), regDo("disarm", "RA"), regDo("drain", "RA"),
			acquire("B", 24), publish("B", 17), reg("B", "RB", 1), deliver("EA", 17),
			queue("B", "EB", "RB"), deliver("EB", 17), do("retire-binding", "B"),
			regDo("disarm", "RB"), regDo("drain", "RB"), do("close-native", "A"), do("destroy", "A"),
			do("close-native", "B"), do("destroy", "B")}},
		{"NET-M04", concat(start, []v3Step{do("half-close-write", "A")}, cleanup)},
		{"NET-M05", concat(start, []v3Step{do("close-nonconsuming", "A"), op("admit-read")}, complete, cleanup)},
		{"NET-M06", concat(start, []v3Step{op("admit-read"), do("retire-binding", "A"), op("cancel")}, complete,
			[]v3Step{do("close-native", "A"), do("destroy", "A")})},
		{"NET-M07", concat(notification, []v3Step{do("cutoff", ""), note("deliver-completion"), op("settle-operation")}, cleanup)},
		{"NET-M08", concat(start, []v3Step{op("admit-read"), do("replace-memory", "A")}, complete, cleanup)},
		{"NET-M09", concat(notification, []v3Step{note("deliver-completion"), do("cutoff", ""), op("settle-operation")}, cleanup)},
		{"NET-M10", concat(start, []v3Step{op("admit-write"), do("half-close-write", "A"), op("complete-write"), op("publish-result"), op("settle-operation")}, cleanup)},
		{"NET-M11", concat(start, []v3Step{do("retire-binding", "A"), do("storage-admission", "A"), do("close-native", "A"), do("destroy", "A")})},
		{"NET-M12", concat(start, []v3Step{op("admit-read"), do("retire-binding", "A"), acquire("B", 24), publish("B", 17)}, complete,
			[]v3Step{do("close-native", "A"), do("destroy", "A"), do("retire-binding", "B"), do("close-native", "B"), do("destroy", "B")})},
		{"NET-M13", concat(start, []v3Step{reg("A", "RA", 1), queue("A", "EA", "RA"), deliver("EA", 17),
			do("retire-binding", "A"), regDo("disarm", "RA"), regDo("drain", "RA"), do("close-native", "A"), do("destroy", "A")})},
		{"NET-M14", []v3Step{acquire("A", 23), publish("A", 17), reg("A", "RA", 1), queue("A", "EA", "RA"),
			do("retire-binding", "A"), regDo("disarm", "RA"), regDo("drain", "RA"), do("close-native", "A"),
			acquire("B", 23), publish("B", 18), reg("B", "RB", 1), step("deliver-native-ready", "", "EA", "", 23),
			queue("B", "EB", "RB"), deliver("EB", 18), do("destroy", "A"), do("retire-binding", "B"),
			regDo("disarm", "RB"), regDo("drain", "RB"), do("close-native", "B"), do("destroy", "B")}},
		{"NET-M15", concat(start, []v3Step{reg("A", "RA", 1), queue("A", "EA", "RA"), regDo("disarm", "RA"), regDo("drain", "RA"),
			reg("A", "RA2", 2), deliver("EA", 17), queue("A", "EA2", "RA2"), deliver("EA2", 17), do("retire-binding", "A"),
			regDo("disarm", "RA2"), regDo("drain", "RA2"), do("close-native", "A"), do("destroy", "A")})},
	}
}

// Faults are used only by necessity controls. They execute transitions with one
// actual admission guard omitted; they never rewrite a finished trace.
type v3ProducerFault struct{ OmitSocket, OmitRegistration, OmitCompletionCutoff bool }

func produceModelV3() modelV3Output { return produceV3WithFault(v3ProducerFault{}) }
func produceV3WithFault(fault v3ProducerFault) modelV3Output {
	out := modelV3Output{Schema: 3, Kind: "network-lifecycle-v3"}
	for _, plan := range v3Plans() {
		state := v3Initial(plan.ID)
		c := v3Case{ID: plan.ID}
		for _, step := range plan.Steps {
			event := v3Transition{Sequence: len(c.Events) + 1, Step: step, Before: v3Snapshot(state)}
			event.Admitted = v3Execute(&state, plan.ID, step, fault)
			event.After = v3Snapshot(state)
			c.Events = append(c.Events, event)
		}
		out.Cases = append(out.Cases, c)
	}
	return out
}

func v3Execute(s *v3State, caseID string, step v3Step, fault v3ProducerFault) bool {
	id := func(kind, name string) string { return v3ID(caseID, kind, name) }
	resourceID := id("resource", step.Resource)
	r := v3ResourceAt(s, resourceID)
	switch step.Action {
	case "acquire":
		for _, owner := range s.Owners {
			if owner.Live && owner.FD == step.Number {
				return false
			}
		}
		s.Resources = append(s.Resources, v3Resource{ID: resourceID, Owner: id("owner", step.Resource), Acquiring: true, AcceptedEffect: true, ReadOpen: true, WriteOpen: true})
		s.Owners = append(s.Owners, v3Owner{ID: id("owner", step.Resource), Resource: resourceID, FD: step.Number, Live: true})
		return true
	case "reject-publication":
		r.Acquiring = false
		return false
	case "publish-binding":
		admit := s.ProcessOpen && r.Acquiring
		for _, binding := range s.Bindings {
			admit = admit && !(binding.Live && binding.Slot == step.Number)
		}
		r.Acquiring = false
		if admit {
			s.Bindings = append(s.Bindings, v3Binding{ID: id("binding", step.Resource), Resource: resourceID, Slot: step.Number, Live: true})
		}
		return admit
	case "cutoff":
		s.ProcessOpen = false
		return true
	case "retire-binding":
		b := v3LiveBinding(s, resourceID)
		if b == nil {
			return false
		}
		b.Live = false
		return true
	case "close-nonconsuming":
		return false
	case "half-close-write":
		if !s.ProcessOpen || v3LiveBinding(s, resourceID) == nil {
			return false
		}
		r.WriteOpen = false
		return true
	case "register":
		b := v3LiveBinding(s, resourceID)
		if !s.ProcessOpen || b == nil || v3ActiveRegistration(s, resourceID) != nil {
			return false
		}
		s.Registrations = append(s.Registrations, v3Registration{ID: id("registration", step.ID), Resource: resourceID, Binding: b.ID, Generation: step.Number, Active: true, NativeHeld: true})
		return true
	case "disarm":
		registration := v3RegistrationAt(s, id("registration", step.ID))
		if !registration.Active {
			return false
		}
		registration.Active = false
		return true
	case "drain":
		registration := v3RegistrationAt(s, id("registration", step.ID))
		if registration.Active || !registration.NativeHeld {
			return false
		}
		registration.NativeHeld = false
		registration.Drains++
		for i := range s.ReadyEvents {
			if s.ReadyEvents[i].Registration == registration.ID && s.ReadyEvents[i].Settlements == 0 {
				s.ReadyEvents[i].Detached = true
			}
		}
		return true
	case "queue-ready":
		registration := v3RegistrationAt(s, id("registration", step.Ref))
		b := v3LiveBinding(s, resourceID)
		if !s.ProcessOpen || b == nil || !registration.Active {
			return false
		}
		owner := v3OwnerAt(s, r.Owner)
		s.ReadyEvents = append(s.ReadyEvents, v3ReadyEvent{ID: id("event", step.ID), Resource: resourceID, Owner: owner.ID,
			Binding: b.ID, Registration: registration.ID, Slot: b.Slot, FD: owner.FD})
		return true
	case "deliver-ready", "deliver-native-ready":
		queued := v3EventAt(s, id("event", step.ID))
		var current *v3Binding
		for i := range s.Bindings {
			b := &s.Bindings[i]
			match := b.Slot == step.Number
			if step.Action == "deliver-native-ready" {
				owner := v3OwnerAt(s, v3ResourceAt(s, b.Resource).Owner)
				match = owner.Live && owner.FD == step.Number
			}
			if b.Live && match {
				current = b
			}
		}
		admit := queued.Settlements == 0 && s.ProcessOpen && current != nil
		if admit {
			active := v3ActiveRegistration(s, current.Resource)
			admit = active != nil && active.NativeHeld
			if admit {
				if !fault.OmitSocket {
					admit = queued.Resource == current.Resource && queued.Binding == current.ID && queued.Owner == v3ResourceAt(s, current.Resource).Owner
				}
				if !fault.OmitRegistration {
					admit = admit && v3RegistrationAt(s, queued.Registration).Generation == active.Generation
				}
			}
		}
		if admit {
			v3ResourceAt(s, current.Resource).ReadyDeliveries++
		}
		queued.Delivered = admit
		queued.Settlements++
		return admit
	case "admit-read", "admit-write":
		b := v3LiveBinding(s, resourceID)
		if !s.ProcessOpen || b == nil {
			return false
		}
		owner := v3OwnerAt(s, r.Owner)
		kind := "read"
		if step.Action == "admit-write" {
			kind = "write"
		}
		s.Operations = append(s.Operations, v3Operation{ID: id("operation", step.ID), Resource: resourceID, Owner: owner.ID,
			Binding: b.ID, Slot: b.Slot, FD: owner.FD, Operand: id("memory", step.Ref), Kind: kind})
		return true
	case "cancel":
		op := v3OperationAt(s, id("operation", step.ID))
		if op.Terminal {
			return false
		}
		op.CancelRequested = true
		return true
	case "complete-read", "complete-write":
		op := v3OperationAt(s, id("operation", step.ID))
		if op.Terminal || op.Settlements != 0 {
			return false
		}
		op.Terminal = true
		op.Bytes = 4
		target := v3ResourceAt(s, op.Resource)
		if op.Kind == "read" {
			target.ReadProgress += 4
		} else {
			target.WriteProgress += 4
		}
		return true
	case "publish-result":
		op := v3OperationAt(s, id("operation", step.ID))
		memory := v3MemoryAt(s, op.Operand)
		admit := s.ProcessOpen && op.Terminal && !op.PublicationDecided && memory.Live
		op.PublicationDecided = true
		if admit {
			op.Published = op.Bytes
			memory.Written += op.Bytes
			v3ResourceAt(s, op.Resource).Published += op.Bytes
		}
		return admit
	case "replace-memory":
		memory := v3MemoryAt(s, id("memory", step.Resource))
		memory.Live = false
		s.Memory = append(s.Memory, v3Memory{ID: id("memory", step.Resource+"2"), Address: memory.Address, Generation: memory.Generation + 1, Live: true})
		return true
	case "arm-completion":
		op := v3OperationAt(s, id("operation", step.Ref))
		if !s.ProcessOpen || op.Terminal {
			return false
		}
		s.Notifications = append(s.Notifications, v3Notification{ID: id("notification", step.ID), Operation: op.ID, Resource: op.Resource, Target: id("thread", "1"), TargetLive: true})
		return true
	case "deliver-completion":
		n := v3NotificationAt(s, id("notification", step.ID))
		op := v3OperationAt(s, n.Operation)
		admit := n.Settlements == 0 && n.TargetLive && op.Terminal && op.PublicationDecided && op.Published == op.Bytes
		if !fault.OmitCompletionCutoff {
			admit = admit && s.ProcessOpen
		}
		n.Delivered = admit
		n.Settlements++
		if admit {
			v3ResourceAt(s, n.Resource).CompletionDeliveries++
		}
		return admit
	case "settle-operation":
		op := v3OperationAt(s, id("operation", step.ID))
		if !op.Terminal || !op.PublicationDecided || op.Settlements != 0 {
			return false
		}
		for _, n := range s.Notifications {
			if n.Operation == op.ID && n.Settlements == 0 {
				return false
			}
		}
		op.Settlements++
		return true
	case "storage-admission":
		return s.ProcessOpen && v3LiveBinding(s, resourceID) != nil && v3OwnerAt(s, r.Owner).Live
	case "close-native":
		owner := v3OwnerAt(s, r.Owner)
		if !owner.Live || r.Acquiring || v3LiveBinding(s, resourceID) != nil {
			return false
		}
		for _, op := range s.Operations {
			if op.Resource == resourceID && op.Settlements == 0 {
				return false
			}
		}
		for _, registration := range s.Registrations {
			if registration.Resource == resourceID && registration.NativeHeld {
				return false
			}
		}
		for _, queued := range s.ReadyEvents {
			if queued.Resource == resourceID && queued.Settlements == 0 && !queued.Detached {
				return false
			}
		}
		owner.Live = false
		owner.Closes++
		r.ReadOpen, r.WriteOpen = false, false
		return true
	case "destroy":
		owner := v3OwnerAt(s, r.Owner)
		if owner.Live || owner.Closes != 1 || r.Destroyed {
			return false
		}
		for _, queued := range s.ReadyEvents {
			if queued.Resource == resourceID && queued.Settlements == 0 {
				return false
			}
		}
		r.Destroyed = true
		r.Destructions++
		return true
	default:
		panic(step.Action)
	}
}

// This replay is independently coded. In particular readiness checks the full
// retained registration ID, rather than the producer's decomposed predicates.
// No producer transition or producer fault policy is called by validation.
func v3Replay(caseID string, prior v3State, action v3Step) (v3State, bool, error) {
	next := v3Snapshot(prior)
	key := func(kind, name string) string { return caseID + "/" + kind + "/" + name }
	resourceKey := key("resource", action.Resource)
	r := v3ResourceAt(&next, resourceKey)
	accepted := false
	require := func(ok bool, message string) error {
		if !ok {
			return fmt.Errorf("%s causal prerequisite: %s", action.Action, message)
		}
		return nil
	}
	switch action.Action {
	case "acquire":
		if r != nil {
			return next, false, fmt.Errorf("duplicate resource acquisition")
		}
		for _, owner := range prior.Owners {
			if owner.Live && owner.FD == action.Number {
				return next, false, fmt.Errorf("native descriptor reused before original close")
			}
		}
		next.Owners = append(next.Owners, v3Owner{key("owner", action.Resource), resourceKey, action.Number, true, 0})
		next.Resources = append(next.Resources, v3Resource{ID: resourceKey, Owner: key("owner", action.Resource),
			Acquiring: true, AcceptedEffect: true, ReadOpen: true, WriteOpen: true})
		accepted = true
	case "reject-publication":
		if err := require(r != nil && r.Acquiring, "unpublished acquisition"); err != nil {
			return next, false, err
		}
		r.Acquiring = false
	case "publish-binding":
		if err := require(r != nil && r.Acquiring, "acquisition retained until publication decision"); err != nil {
			return next, false, err
		}
		accepted = prior.ProcessOpen
		for _, binding := range prior.Bindings {
			if binding.Live && binding.Slot == action.Number {
				accepted = false
			}
		}
		r.Acquiring = false
		if accepted {
			next.Bindings = append(next.Bindings, v3Binding{key("binding", action.Resource), resourceKey, action.Number, true})
		}
	case "cutoff":
		next.ProcessOpen = false
		accepted = true
	case "retire-binding":
		binding := v3LiveBinding(&next, resourceKey)
		if err := require(binding != nil, "live binding"); err != nil {
			return next, false, err
		}
		binding.Live = false
		accepted = true
	case "close-nonconsuming":
		if err := require(v3LiveBinding(&next, resourceKey) != nil, "nonconsuming close preserves binding"); err != nil {
			return next, false, err
		}
	case "half-close-write":
		if err := require(prior.ProcessOpen && v3LiveBinding(&next, resourceKey) != nil && r.WriteOpen, "admitted write-side shutdown"); err != nil {
			return next, false, err
		}
		r.WriteOpen = false
		accepted = true
	case "register":
		binding := v3LiveBinding(&next, resourceKey)
		if err := require(prior.ProcessOpen && binding != nil && v3ActiveRegistration(&next, resourceKey) == nil, "new registration admission"); err != nil {
			return next, false, err
		}
		next.Registrations = append(next.Registrations, v3Registration{key("registration", action.ID), resourceKey, binding.ID, action.Number, true, true, 0})
		accepted = true
	case "disarm", "drain":
		registration := v3RegistrationAt(&next, key("registration", action.ID))
		if err := require(registration != nil && registration.NativeHeld, "original native registration obligation"); err != nil {
			return next, false, err
		}
		if action.Action == "disarm" {
			if err := require(registration.Active, "active registration"); err != nil {
				return next, false, err
			}
			registration.Active = false
		} else {
			if err := require(!registration.Active && registration.Drains == 0, "disarm before exact-once drain"); err != nil {
				return next, false, err
			}
			registration.NativeHeld = false
			registration.Drains = 1
			for i := range next.ReadyEvents {
				event := &next.ReadyEvents[i]
				if event.Registration == registration.ID && event.Settlements == 0 {
					event.Detached = true
				}
			}
		}
		accepted = true
	case "queue-ready":
		binding := v3LiveBinding(&next, resourceKey)
		registration := v3RegistrationAt(&next, key("registration", action.Ref))
		if err := require(prior.ProcessOpen && binding != nil && registration != nil && registration.Active && registration.Resource == resourceKey && registration.Binding == binding.ID, "queue original registered target"); err != nil {
			return next, false, err
		}
		owner := v3OwnerAt(&next, r.Owner)
		next.ReadyEvents = append(next.ReadyEvents, v3ReadyEvent{ID: key("event", action.ID), Resource: resourceKey, Owner: owner.ID,
			Binding: binding.ID, Registration: registration.ID, Slot: binding.Slot, FD: owner.FD})
		accepted = true
	case "deliver-ready", "deliver-native-ready":
		event := v3EventAt(&next, key("event", action.ID))
		if err := require(event != nil && event.Settlements == 0, "one pending logical event"); err != nil {
			return next, false, err
		}
		var destination *v3Binding
		for i := range next.Bindings {
			candidate := &next.Bindings[i]
			if !candidate.Live {
				continue
			}
			matches := candidate.Slot == action.Number
			if action.Action == "deliver-native-ready" {
				owner := v3OwnerAt(&next, v3ResourceAt(&next, candidate.Resource).Owner)
				matches = owner.Live && owner.FD == action.Number
			}
			if matches {
				destination = candidate
			}
		}
		if destination != nil && prior.ProcessOpen {
			registration := v3ActiveRegistration(&next, destination.Resource)
			accepted = registration != nil && registration.NativeHeld &&
				event.Binding == destination.ID && event.Resource == destination.Resource &&
				event.Owner == v3ResourceAt(&next, destination.Resource).Owner &&
				event.Registration == registration.ID
		}
		if accepted {
			v3ResourceAt(&next, destination.Resource).ReadyDeliveries++
		}
		event.Settlements = 1
		event.Delivered = accepted
	case "admit-read", "admit-write":
		binding := v3LiveBinding(&next, resourceKey)
		if err := require(prior.ProcessOpen && binding != nil && v3OwnerAt(&next, r.Owner).Live, "operation admitted through live binding"); err != nil {
			return next, false, err
		}
		kind := "read"
		if action.Action == "admit-write" {
			kind = "write"
		}
		next.Operations = append(next.Operations, v3Operation{ID: key("operation", action.ID), Resource: resourceKey, Owner: r.Owner,
			Binding: binding.ID, Operand: key("memory", action.Ref), Kind: kind, Slot: binding.Slot, FD: v3OwnerAt(&next, r.Owner).FD})
		accepted = true
	case "cancel":
		operation := v3OperationAt(&next, key("operation", action.ID))
		if err := require(operation != nil && !operation.Terminal && operation.Settlements == 0, "pending original operation"); err != nil {
			return next, false, err
		}
		operation.CancelRequested = true
		accepted = true
	case "complete-read", "complete-write":
		operation := v3OperationAt(&next, key("operation", action.ID))
		if err := require(operation != nil && !operation.Terminal && operation.Settlements == 0 && v3OwnerAt(&next, operation.Owner).Live, "retained original native completion owner"); err != nil {
			return next, false, err
		}
		wantKind := "read"
		if action.Action == "complete-write" {
			wantKind = "write"
		}
		if err := require(operation.Kind == wantKind && operation.Resource == resourceKey, "original operation/resource kind"); err != nil {
			return next, false, err
		}
		operation.Terminal = true
		operation.Bytes = 4
		original := v3ResourceAt(&next, operation.Resource)
		if operation.Kind == "read" {
			original.ReadProgress += operation.Bytes
		} else {
			original.WriteProgress += operation.Bytes
		}
		accepted = true
	case "publish-result":
		operation := v3OperationAt(&next, key("operation", action.ID))
		if err := require(operation != nil && operation.Terminal && !operation.PublicationDecided, "terminal native result, no replay"); err != nil {
			return next, false, err
		}
		operand := v3MemoryAt(&next, operation.Operand)
		accepted = prior.ProcessOpen && operand != nil && operand.Live
		operation.PublicationDecided = true
		if accepted {
			operation.Published = operation.Bytes
			operand.Written += operation.Bytes
			v3ResourceAt(&next, operation.Resource).Published += operation.Bytes
		}
	case "replace-memory":
		original := v3MemoryAt(&next, key("memory", action.Resource))
		if err := require(original != nil && original.Live, "original operand revocation"); err != nil {
			return next, false, err
		}
		original.Live = false
		next.Memory = append(next.Memory, v3Memory{key("memory", action.Resource+"2"), original.Address, original.Generation + 1, true, 0})
		accepted = true
	case "arm-completion":
		operation := v3OperationAt(&next, key("operation", action.Ref))
		if err := require(prior.ProcessOpen && operation != nil && !operation.Terminal, "admitted operation completion carrier"); err != nil {
			return next, false, err
		}
		next.Notifications = append(next.Notifications, v3Notification{ID: key("notification", action.ID), Operation: operation.ID,
			Resource: operation.Resource, Target: key("thread", "1"), TargetLive: true})
		accepted = true
	case "deliver-completion":
		notification := v3NotificationAt(&next, key("notification", action.ID))
		if err := require(notification != nil && notification.Settlements == 0 && notification.TargetLive, "otherwise eligible completion target"); err != nil {
			return next, false, err
		}
		operation := v3OperationAt(&next, notification.Operation)
		if err := require(operation != nil && operation.Terminal && operation.PublicationDecided && operation.Published == operation.Bytes && operation.Bytes == 4, "completed and published original result"); err != nil {
			return next, false, err
		}
		// Readiness registration has no role in this selected completion carrier.
		accepted = prior.ProcessOpen
		notification.Settlements = 1
		notification.Delivered = accepted
		if accepted {
			v3ResourceAt(&next, notification.Resource).CompletionDeliveries++
		}
	case "settle-operation":
		operation := v3OperationAt(&next, key("operation", action.ID))
		if err := require(operation != nil && operation.Terminal && operation.PublicationDecided && operation.Settlements == 0, "exact-once terminal operation settlement"); err != nil {
			return next, false, err
		}
		for _, notification := range next.Notifications {
			if notification.Operation == operation.ID && notification.Settlements != 1 {
				return next, false, fmt.Errorf("operation settled before notification disposition")
			}
		}
		operation.Settlements = 1
		accepted = true
	case "storage-admission":
		accepted = prior.ProcessOpen && v3LiveBinding(&next, resourceKey) != nil && v3OwnerAt(&next, r.Owner).Live
	case "close-native":
		owner := v3OwnerAt(&next, r.Owner)
		if err := require(owner.Live && owner.Closes == 0 && !r.Acquiring && v3LiveBinding(&next, resourceKey) == nil, "original native close eligibility"); err != nil {
			return next, false, err
		}
		for _, operation := range next.Operations {
			if operation.Owner == owner.ID && operation.Settlements != 1 {
				return next, false, fmt.Errorf("native close before original operation settlement")
			}
		}
		for _, registration := range next.Registrations {
			if registration.Resource == resourceKey && (registration.NativeHeld || registration.Drains != 1) {
				return next, false, fmt.Errorf("native close before registration drain")
			}
		}
		for _, event := range next.ReadyEvents {
			if event.Owner == owner.ID && event.Settlements == 0 && !event.Detached {
				return next, false, fmt.Errorf("native close with attached callback obligation")
			}
		}
		owner.Live = false
		owner.Closes = 1
		r.ReadOpen, r.WriteOpen = false, false
		accepted = true
	case "destroy":
		owner := v3OwnerAt(&next, r.Owner)
		if err := require(!owner.Live && owner.Closes == 1 && !r.Destroyed && r.Destructions == 0, "one settled native owner before resource destruction"); err != nil {
			return next, false, err
		}
		for _, event := range next.ReadyEvents {
			if event.Resource == resourceKey && event.Settlements != 1 {
				return next, false, fmt.Errorf("resource destroyed before detached logical event settlement")
			}
		}
		r.Destroyed = true
		r.Destructions = 1
		accepted = true
	default:
		return next, false, fmt.Errorf("unregistered v3 action")
	}
	return next, accepted, nil
}

func v3StateRelations(s v3State) error {
	seen := map[string]bool{}
	identity := func(id string) bool {
		if id == "" || seen[id] {
			return false
		}
		seen[id] = true
		return true
	}
	fds, slots, registrations := map[int]bool{}, map[int]bool{}, map[string]bool{}
	for _, owner := range s.Owners {
		if !identity(owner.ID) || owner.FD < 0 || owner.Closes < 0 || owner.Closes > 1 || owner.Live != (owner.Closes == 0) {
			return fmt.Errorf("native owner identity or exact-once close")
		}
		r := v3ResourceAt(&s, owner.Resource)
		if r == nil || r.Owner != owner.ID {
			return fmt.Errorf("native owner/resource relationship")
		}
		if owner.Live {
			if fds[owner.FD] {
				return fmt.Errorf("native descriptor reused before original native release")
			}
			fds[owner.FD] = true
		}
	}
	for _, r := range s.Resources {
		if !identity(r.ID) || !r.AcceptedEffect || r.Destructions < 0 || r.Destructions > 1 || r.Destroyed != (r.Destructions == 1) {
			return fmt.Errorf("resource identity, committed accept effect or destruction")
		}
		owner := v3OwnerAt(&s, r.Owner)
		if owner == nil || owner.Resource != r.ID || (r.Destroyed && (owner.Live || r.Acquiring)) {
			return fmt.Errorf("resource native settlement")
		}
	}
	for _, b := range s.Bindings {
		if !identity(b.ID) || b.Slot < 0 || v3ResourceAt(&s, b.Resource) == nil {
			return fmt.Errorf("guest binding identity")
		}
		if b.Live {
			if slots[b.Slot] {
				return fmt.Errorf("guest slot reused before original binding retirement")
			}
			slots[b.Slot] = true
			r := v3ResourceAt(&s, b.Resource)
			if r.Destroyed || !v3OwnerAt(&s, r.Owner).Live {
				return fmt.Errorf("live binding lost native ownership")
			}
		}
	}
	for _, reg := range s.Registrations {
		b := v3BindingAt(&s, reg.Binding)
		r := v3ResourceAt(&s, reg.Resource)
		if !identity(reg.ID) || reg.Generation <= 0 || b == nil || r == nil || b.Resource != r.ID || reg.Drains < 0 || reg.Drains > 1 || reg.NativeHeld != (reg.Drains == 0) {
			return fmt.Errorf("registration incarnation/ownership")
		}
		if reg.NativeHeld && !v3OwnerAt(&s, r.Owner).Live {
			return fmt.Errorf("native registration borrower outlived native owner")
		}
		if reg.Active {
			if registrations[reg.Resource] || !reg.NativeHeld {
				return fmt.Errorf("active registration replacement without disarm")
			}
			registrations[reg.Resource] = true
		}
	}
	for _, memory := range s.Memory {
		if !identity(memory.ID) || memory.Address <= 0 || memory.Generation <= 0 || memory.Written < 0 {
			return fmt.Errorf("operand binding identity")
		}
	}
	for _, event := range s.ReadyEvents {
		r, owner := v3ResourceAt(&s, event.Resource), v3OwnerAt(&s, event.Owner)
		b, reg := v3BindingAt(&s, event.Binding), v3RegistrationAt(&s, event.Registration)
		if !identity(event.ID) || r == nil || owner == nil || b == nil || reg == nil ||
			r.Owner != owner.ID || b.Resource != r.ID || reg.Resource != r.ID || reg.Binding != b.ID || event.Slot != b.Slot || event.FD != owner.FD {
			return fmt.Errorf("queued event original target identity")
		}
		if event.Settlements < 0 || event.Settlements > 1 || (event.Delivered && event.Settlements != 1) {
			return fmt.Errorf("event exact-once disposition")
		}
		if event.Detached && (reg.NativeHeld || reg.Drains != 1) {
			return fmt.Errorf("logical event detached before native registration drain")
		}
		if event.Settlements == 0 && (r.Destroyed || (!event.Detached && (!owner.Live || !reg.NativeHeld))) {
			return fmt.Errorf("queued event ownership released prematurely")
		}
	}
	for _, operation := range s.Operations {
		r, owner := v3ResourceAt(&s, operation.Resource), v3OwnerAt(&s, operation.Owner)
		b := v3BindingAt(&s, operation.Binding)
		if !identity(operation.ID) || r == nil || owner == nil || b == nil || r.Owner != owner.ID || b.Resource != r.ID ||
			b.Slot != operation.Slot || owner.FD != operation.FD || v3MemoryAt(&s, operation.Operand) == nil {
			return fmt.Errorf("operation original resource/owner/binding/operand identity")
		}
		if operation.Settlements < 0 || operation.Settlements > 1 || (operation.Settlements == 1 && (!operation.Terminal || !operation.PublicationDecided)) ||
			(operation.Settlements == 0 && (!owner.Live || r.Destroyed)) {
			return fmt.Errorf("operation borrower or exact-once settlement")
		}
		if (operation.Terminal && operation.Bytes != 4) || (!operation.Terminal && operation.Bytes != 0) || (operation.Published != 0 && operation.Published != operation.Bytes) {
			return fmt.Errorf("operation committed progress")
		}
	}
	for _, n := range s.Notifications {
		op := v3OperationAt(&s, n.Operation)
		if !identity(n.ID) || op == nil || op.Resource != n.Resource || n.Target == "" || n.Settlements < 0 || n.Settlements > 1 ||
			(n.Delivered && n.Settlements != 1) || (n.Settlements == 0 && op.Settlements != 0) {
			return fmt.Errorf("completion notification identity or settlement")
		}
	}
	return nil
}

func validateModelV3(raw []byte) (int, error) {
	var out modelV3Output
	if err := decodeExact(raw, &out); err != nil {
		return 0, err
	}
	plans := v3Plans()
	if out.Schema != 3 || out.Kind != "network-lifecycle-v3" || len(out.Cases) != len(plans) {
		return 0, fmt.Errorf("model v3 schema/schedule inventory")
	}
	for i, c := range out.Cases {
		plan := plans[i]
		if c.ID != plan.ID || len(c.Events) != len(plan.Steps) {
			return 0, fmt.Errorf("%s schedule inventory", plan.ID)
		}
		state := v3State{Process: c.ID + "/process/1", ProcessOpen: true, Memory: []v3Memory{
			{ID: c.ID + "/memory/A", Address: 4096, Generation: 1, Live: true},
			{ID: c.ID + "/memory/B", Address: 8192, Generation: 1, Live: true},
		}}
		for j, event := range c.Events {
			label := fmt.Sprintf("%s transition %d %s", c.ID, j+1, plan.Steps[j].Action)
			if event.Sequence != j+1 || event.Step != plan.Steps[j] {
				return 0, fmt.Errorf("%s ordered action/target", label)
			}
			if !reflect.DeepEqual(event.Before, state) {
				return 0, fmt.Errorf("%s original before-state identity", label)
			}
			if err := v3StateRelations(event.After); err != nil {
				return 0, fmt.Errorf("%s: %w", label, err)
			}
			expected, admit, err := v3Replay(c.ID, state, event.Step)
			if err != nil {
				return 0, fmt.Errorf("%s: %w", label, err)
			}
			if event.Admitted != admit {
				return 0, fmt.Errorf("%s admission decision differs from independent causal replay", label)
			}
			if !reflect.DeepEqual(event.After, expected) {
				return 0, fmt.Errorf("%s identity-specific transition effects", label)
			}
			state = expected
		}
		for _, owner := range state.Owners {
			if owner.Live || owner.Closes != 1 {
				return 0, fmt.Errorf("%s final native owner obligation %s", c.ID, owner.ID)
			}
		}
		for _, r := range state.Resources {
			if !r.Destroyed || r.Acquiring || r.Destructions != 1 || !r.AcceptedEffect {
				return 0, fmt.Errorf("%s final resource obligation %s", c.ID, r.ID)
			}
		}
		for _, b := range state.Bindings {
			if b.Live {
				return 0, fmt.Errorf("%s final binding obligation", c.ID)
			}
		}
		for _, reg := range state.Registrations {
			if reg.Active || reg.NativeHeld || reg.Drains != 1 {
				return 0, fmt.Errorf("%s final registration obligation", c.ID)
			}
		}
		for _, event := range state.ReadyEvents {
			if event.Settlements != 1 {
				return 0, fmt.Errorf("%s final event obligation", c.ID)
			}
		}
		for _, op := range state.Operations {
			if op.Settlements != 1 {
				return 0, fmt.Errorf("%s final operation obligation", c.ID)
			}
		}
		for _, n := range state.Notifications {
			if n.Settlements != 1 {
				return 0, fmt.Errorf("%s final notification obligation", c.ID)
			}
		}
	}
	return len(out.Cases), nil
}

func v3FindTransition(output *modelV3Output, caseID, action, resource, id string) *v3Transition {
	for i := range output.Cases {
		c := &output.Cases[i]
		if c.ID != caseID {
			continue
		}
		for j := range c.Events {
			e := &c.Events[j]
			if e.Step.Action == action && e.Step.Resource == resource && e.Step.ID == id {
				return e
			}
		}
	}
	panic("unknown model v3 control target")
}

func modelV3Controls() ([]controlResult, error) {
	var results []controlResult
	for _, control := range []struct {
		Name, Case, Action, ID string
		Fault                  v3ProducerFault
	}{
		{"NET-N01-socket-guard-omitted", "NET-M03", "deliver-ready", "EA", v3ProducerFault{OmitSocket: true}},
		{"NET-N02-registration-guard-omitted", "NET-M15", "deliver-ready", "EA", v3ProducerFault{OmitRegistration: true}},
		{"NET-N09-completion-cutoff-guard-omitted", "NET-M07", "deliver-completion", "NA", v3ProducerFault{OmitCompletionCutoff: true}},
	} {
		produced := produceV3WithFault(control.Fault)
		resource := ""
		if control.Action == "deliver-completion" {
			resource = "A"
		}
		event := v3FindTransition(&produced, control.Case, control.Action, resource, control.ID)
		if !event.Admitted {
			return nil, fmt.Errorf("%s did not exercise removed producer guard", control.Name)
		}
		raw, err := json.Marshal(produced)
		if err != nil {
			return nil, err
		}
		_, err = validateModelV3(raw)
		if err == nil || !strings.Contains(err.Error(), control.Case+" transition") || !strings.Contains(err.Error(), "admission decision") {
			return nil, fmt.Errorf("%s missed intended independent admission layer: %v", control.Name, err)
		}
		results = append(results, controlResult{control.Name, "rejected", err.Error()})
	}
	mutations := []struct {
		Name, Wanted string
		Change       func(*modelV3Output)
	}{
		{"NET-N03-event-retargeted-to-replacement", "admission decision", func(m *modelV3Output) {
			e := v3FindTransition(m, "NET-M03", "deliver-ready", "", "EA")
			queued := &e.After.ReadyEvents[0]
			queued.Resource = "NET-M03/resource/B"
			queued.Owner = "NET-M03/owner/B"
			queued.Binding = "NET-M03/binding/B"
			queued.Registration = "NET-M03/registration/RB"
			queued.FD = 24
			queued.Detached = false
			queued.Delivered = true
			e.Admitted = true
			e.After.Resources[1].ReadyDeliveries = 1
		}},
		{"NET-N04-old-registration-retargeted", "admission decision", func(m *modelV3Output) {
			e := v3FindTransition(m, "NET-M15", "deliver-ready", "", "EA")
			e.After.ReadyEvents[0].Registration = "NET-M15/registration/RA2"
			e.After.ReadyEvents[0].Detached = false
			e.After.ReadyEvents[0].Delivered = true
			e.After.Resources[0].ReadyDeliveries = 1
			e.Admitted = true
		}},
		{"NET-N05-valid-replacement-event-suppressed", "admission decision", func(m *modelV3Output) {
			e := v3FindTransition(m, "NET-M03", "deliver-ready", "", "EB")
			e.Admitted = false
			e.After.ReadyEvents[1].Delivered = false
			e.After.Resources[1].ReadyDeliveries = 0
		}},
		{"NET-N06-descriptor-reused-before-native-close", "native descriptor reused", func(m *modelV3Output) {
			e := v3FindTransition(m, "NET-M03", "acquire", "B", "")
			e.After.Owners[1].FD = e.After.Owners[0].FD
		}},
		{"NET-N07-original-completion-retargeted", "identity-specific transition", func(m *modelV3Output) {
			e := v3FindTransition(m, "NET-M12", "complete-read", "A", "OA")
			op := &e.After.Operations[0]
			op.Resource = "NET-M12/resource/B"
			op.Owner = "NET-M12/owner/B"
			op.Binding = "NET-M12/binding/B"
			op.Operand = "NET-M12/memory/B"
			op.FD = 24
			e.After.Resources[0].ReadProgress = 0
			e.After.Resources[1].ReadProgress = 4
		}},
		{"NET-N08-progress-moved-to-replacement", "identity-specific transition", func(m *modelV3Output) {
			e := v3FindTransition(m, "NET-M12", "complete-read", "A", "OA")
			e.After.Resources[0].ReadProgress = 0
			e.After.Resources[1].ReadProgress = 4
		}},
		{"NET-N10-valid-completion-suppressed", "admission decision", func(m *modelV3Output) {
			e := v3FindTransition(m, "NET-M09", "deliver-completion", "A", "NA")
			e.Admitted = false
			e.After.Notifications[0].Delivered = false
			e.After.Resources[0].CompletionDeliveries = 0
		}},
		{"NET-N11-original-owner-closed-with-operation", "operation borrower", func(m *modelV3Output) {
			e := v3FindTransition(m, "NET-M12", "retire-binding", "A", "")
			e.After.Owners[0].Live = false
			e.After.Owners[0].Closes = 1
		}},
		{"NET-N11-replacement-owner-destroyed-early", "live binding lost native", func(m *modelV3Output) {
			e := v3FindTransition(m, "NET-M12", "complete-read", "A", "OA")
			e.After.Owners[1].Live = false
			e.After.Owners[1].Closes = 1
		}},
		{"NET-N12-duplicate-native-settlement", "exact-once close", func(m *modelV3Output) {
			e := v3FindTransition(m, "NET-M12", "close-native", "B", "")
			e.After.Owners[1].Closes = 2
		}},
		{"NET-N12-omitted-native-settlement", "schedule inventory", func(m *modelV3Output) {
			m.Cases[11].Events = m.Cases[11].Events[:len(m.Cases[11].Events)-2]
		}},
		{"NET-N13-counter-preserving-trace-exchange", "original before-state identity", func(m *modelV3Output) {
			m.Cases[6].Events, m.Cases[8].Events = m.Cases[8].Events, m.Cases[6].Events
		}},
		{"NET-MEM-publication-to-replacement", "admission decision", func(m *modelV3Output) {
			e := v3FindTransition(m, "NET-M08", "publish-result", "A", "OA")
			e.Admitted = true
			e.After.Memory[2].Written = 4
			e.After.Operations[0].Published = 4
			e.After.Resources[0].Published = 4
		}},
		{"NET-EFFECT-lost-progress-after-publication-denial", "operation committed progress", func(m *modelV3Output) {
			e := v3FindTransition(m, "NET-M08", "publish-result", "A", "OA")
			e.After.Operations[0].Bytes = 0
			e.After.Resources[0].ReadProgress = 0
		}},
		{"NET-CANCEL-request-as-completion", "operation committed progress", func(m *modelV3Output) {
			e := v3FindTransition(m, "NET-M06", "cancel", "A", "OA")
			e.After.Operations[0].Terminal = true
		}},
		{"NET-CLOSE-nonconsuming-failure-consumes-binding", "identity-specific transition", func(m *modelV3Output) {
			e := v3FindTransition(m, "NET-M05", "close-nonconsuming", "A", "")
			e.After.Bindings[0].Live = false
		}},
	}
	for _, control := range mutations {
		model := produceModelV3()
		control.Change(&model)
		raw, err := json.Marshal(model)
		if err != nil {
			return nil, err
		}
		_, err = validateModelV3(raw)
		if err == nil || !strings.Contains(err.Error(), control.Wanted) {
			return nil, fmt.Errorf("%s missed intended causal layer %q: %v", control.Name, control.Wanted, err)
		}
		results = append(results, controlResult{control.Name, "rejected", err.Error()})
	}
	model := produceModelV3()
	raw, err := json.Marshal(model)
	if err != nil {
		return nil, err
	}
	if count, err := validateModelV3(raw); err != nil || count != 15 {
		return nil, fmt.Errorf("model v3 unchanged positive: count=%d error=%v", count, err)
	}
	for _, positive := range []struct{ Name, Case, Action, Resource, ID string }{
		{"NET-P01-live-replacement-readiness", "NET-M03", "deliver-ready", "", "EB"},
		{"NET-P02-new-registration-same-resource", "NET-M15", "deliver-ready", "", "EA2"},
		{"NET-P03-completion-before-cutoff", "NET-M09", "deliver-completion", "A", "NA"},
		{"NET-P04-original-operation-publication-after-slot-reuse", "NET-M12", "publish-result", "A", "OA"},
		{"NET-P05-new-native-descriptor-incarnation", "NET-M14", "deliver-ready", "", "EB"},
	} {
		if !v3FindTransition(&model, positive.Case, positive.Action, positive.Resource, positive.ID).Admitted {
			return nil, fmt.Errorf("%s positive admission missing", positive.Name)
		}
		results = append(results, controlResult{positive.Name, "accepted", "actual identity-specific transition and entire causal replay"})
	}
	return results, nil
}
