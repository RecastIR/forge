package main

import (
	"bytes"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"strconv"
	"strings"
)

// Native rows retain native values. Acceptance below validates relationships,
// not equality of Windows and POSIX observations or arbitrary descriptor/port IDs.
type nativeRow struct {
	Schema   int                        `json:"schema"`
	Scenario string                     `json:"scenario"`
	Platform string                     `json:"platform"`
	Values   map[string]json.RawMessage `json:"values"`
}

type nativeFacts struct {
	values   map[string]json.RawMessage
	used     map[string]bool
	issues   []string
	platform string
}

func (f *nativeFacts) check(condition bool, explanation string) {
	if !condition {
		f.issues = append(f.issues, explanation)
	}
}

func (f *nativeFacts) field(name string, target any) {
	f.used[name] = true
	raw, ok := f.values[name]
	if !ok {
		f.issues = append(f.issues, "missing field "+name)
		return
	}
	if err := decodeExact(raw, target); err != nil {
		f.issues = append(f.issues, name+": "+err.Error())
	}
}

func (f *nativeFacts) integer(name string) int64 {
	var value int64
	f.field(name, &value)
	return value
}

func (f *nativeFacts) text(name string) string {
	var value string
	f.field(name, &value)
	return value
}

func (f *nativeFacts) boolean(name string) bool {
	var value bool
	f.field(name, &value)
	return value
}

func (f *nativeFacts) integers(name string) []int64 {
	var value []int64
	f.field(name, &value)
	return value
}

func (f *nativeFacts) exact(name string, wanted int64) {
	f.check(f.integer(name) == wanted, name+" has an incompatible result")
}

func (f *nativeFacts) call(name string) (int64, int64) {
	value := f.integer(name + "_return")
	err := f.integer(name + "_error")
	f.check(err >= 0, name+" has a negative error identity")
	return value, err
}

func (f *nativeFacts) callIs(name string, wanted int64) {
	value, _ := f.call(name)
	f.check(value == wanted, name+" return contradicts the API observation")
}

func (f *nativeFacts) errorIs(name string, wanted int64) {
	value, err := f.call(name)
	f.check(value == -1 && err == wanted, name+" does not report the expected native failure")
}

func (f *nativeFacts) identity(name string) string {
	value := f.text(name)
	number, err := strconv.ParseUint(value, 10, 64)
	f.check(err == nil && number != ^uint64(0) && strconv.FormatUint(number, 10) == value,
		name+" is not a valid canonical native identity")
	switch f.platform {
	case "windows-x64":
		// SOCKET is unsigned pointer-sized; do not apply the POSIX descriptor cap.
	case "darwin-arm64", "linux-portability":
		f.check(number <= 0x7fffffff, name+" exceeds the native signed 32-bit descriptor range")
	default:
		f.check(false, name+" lacks an admitted native identity profile")
	}
	return value
}

func (f *nativeFacts) port(name string) int64 {
	value := f.integer(name)
	f.check(value > 0 && value <= 65535, name+" is not an assigned IPv4 port")
	return value
}

func (f *nativeFacts) finish() error {
	for key := range f.values {
		if !f.used[key] {
			f.issues = append(f.issues, "unregistered field "+key)
		}
	}
	if len(f.issues) != 0 {
		return fmt.Errorf("%s", strings.Join(f.issues, "; "))
	}
	return nil
}

type nativeErrors struct {
	wouldBlock, inProgress, refused, notConnected, addressInUse int64
}

func errorsFor(platform string) nativeErrors {
	switch platform {
	case "windows-x64":
		return nativeErrors{10035, 10035, 10061, 10057, 10048}
	case "darwin-arm64":
		return nativeErrors{35, 36, 61, 57, 48}
	default:
		return nativeErrors{11, 115, 111, 107, 98}
	}
}

type nativeReady struct {
	count                  int64
	read, write, exception bool
}

func (f *nativeFacts) ready(name string, milliseconds int64, windows bool) nativeReady {
	count, _ := f.call(name)
	result := nativeReady{count, f.boolean(name + "_read"), f.boolean(name + "_write"), f.boolean(name + "_exception")}
	seconds := f.integer(name + "_timeout_seconds")
	microseconds := f.integer(name + "_timeout_microseconds")
	f.check(count >= 0 && count <= 2, name+" select count exceeds the one-socket set inventory")
	f.check(seconds >= 0 && microseconds >= 0 && microseconds < 1000000,
		name+" has an invalid timeout representation")
	f.check(seconds*1000000+microseconds <= milliseconds*1000, name+" expanded its timeout")
	if windows {
		f.check(seconds*1000000+microseconds == milliseconds*1000, name+" mutated Winsock timeval")
	}
	f.check((count > 0) == (result.read || result.write || result.exception),
		name+" count contradicts its output readiness sets")
	memberships := int64(0)
	for _, present := range []bool{result.read, result.write, result.exception} {
		if present {
			memberships++
		}
	}
	f.check(count <= memberships, name+" select count exceeds observed ready-set membership")
	return result
}

func validateBooleanQuery(f *nativeFacts, name string, level, option, decoded int64) {
	prefix := name + "_query"
	f.callIs(prefix, 0)
	f.exact(prefix+"_level", level)
	f.exact(prefix+"_option", option)
	f.exact(prefix+"_requested_length", 4)
	length := f.integer(prefix + "_returned_length")
	f.check(length == 1 || length == 4, "unadmitted Windows Boolean option width")
	storage, err := hex.DecodeString(f.text(prefix + "_storage_hex"))
	f.check(err == nil && len(storage) == 4, "invalid Windows option raw storage")
	if err == nil && len(storage) == 4 {
		if length == 1 {
			f.check(int64(storage[0]) == decoded, "short option raw/decoded disagreement")
		} else if length == 4 {
			f.check(int64(int32(binary.LittleEndian.Uint32(storage))) == decoded, "DWORD option raw/decoded disagreement")
		}
	}
}

func validateABI(f *nativeFacts, platform string) {
	windows := platform == "windows-x64"
	f.exact("pointer_bytes", 8)
	f.exact("sockaddr_bytes", 16)
	f.exact("sockaddr_in_bytes", 16)
	f.exact("sockaddr_in_port_offset", 2)
	f.exact("sockaddr_in_address_offset", 4)
	f.exact("sockaddr_in6_bytes", 28)
	f.exact("address_length_bytes", 4)
	if platform == "darwin-arm64" {
		f.exact("sockaddr_in_family_offset", 1)
	} else {
		f.exact("sockaddr_in_family_offset", 0)
	}
	if windows {
		f.exact("socket_bytes", 8)
		f.exact("fd_set_bytes", 520)
		f.exact("fd_set_capacity", 64)
		f.exact("timeval_bytes", 8)
		f.exact("linger_bytes", 4)
		f.exact("fd_set_count_offset", 0)
		f.exact("fd_set_array_offset", 8)
		f.exact("wsabuf_bytes", 16)
		f.exact("wsabuf_pointer_offset", 8)
		f.exact("overlapped_bytes", 32)
		f.exact("overlapped_event_offset", 24)
	} else {
		f.exact("socket_bytes", 4)
		f.exact("fd_set_bytes", 128)
		f.exact("fd_set_capacity", 1024)
		f.exact("timeval_bytes", 16)
		f.exact("linger_bytes", 8)
	}
}

func validateInitialization(f *nativeFacts) {
	f.check(f.boolean("before_startup_invalid"), "socket was admitted before Winsock startup")
	f.exact("before_startup_error", 10093)
	f.exact("startup_first_return", 0)
	f.exact("startup_second_return", 0)
	f.exact("negotiated_version", 0x202)
	f.check(f.integer("highest_version") >= 0x202, "highest Winsock version excludes 2.2")
	f.identity("live_socket")
	f.callIs("cleanup_first", 0)
	f.exact("type_after_nonfinal_cleanup", 1)
	f.exact("parent_wsa_error_after_child", 10004)
	f.check(f.integer("child_wsa_error_before") >= 0, "invalid initial child error")
	f.exact("child_wsa_error_after", 10013)
	f.exact("wsa_after_win32_set", 5)
	f.exact("win32_after_wsa_set", 10035)
	f.callIs("cleanup_final", 0)
	f.errorIs("close_without_startup", 10093)
	f.exact("startup_restart_return", 0)
	f.errorIs("close_retired_socket", 10038)
	f.callIs("cleanup_restart", 0)
}

func validateEndpoints(f *nativeFacts, platform string) {
	listener := f.identity("listener")
	client := f.identity("client")
	accepted := f.identity("accepted")
	f.check(listener != client && listener != accepted && client != accepted,
		"live listener, client and accepted socket identities must be distinct")
	listenerPort := f.port("listener_port")
	clientPort := f.port("client_port")
	f.check(clientPort != listenerPort, "controlled loopback client and listener ports alias")
	f.check(f.port("accepted_local_port") == listenerPort, "accepted local endpoint lost listener port")
	f.check(f.port("accepted_peer_port") == clientPort, "accepted peer endpoint lost client port")
	f.exact("accepted_family", 2)
	f.exact("accepted_address", 0x7f000001)
	noDelay := f.integer("accepted_nodelay")
	enabledValue := int64(1)
	if platform == "darwin-arm64" {
		// The pinned XNU getter returns t_flags & TF_NODELAY (0x00004).
		// Keep its native representation rather than requiring a canonical bool.
		enabledValue = 4
	}
	f.check(noDelay == 0 || noDelay == enabledValue, "invalid accepted TCP_NODELAY observation")
	if platform == "windows-x64" {
		f.check(noDelay == 1, "Winsock accepted socket lost listener option")
		validateBooleanQuery(f, "accepted_nodelay", 6, 1, noDelay)
		f.errorIs("inherited_empty_receive", 10035)
	} else {
		// XNU accept_nocancel copies the listening file flags, unlike Linux accept.
		// This profile predicate is not a universal POSIX inheritance promise.
		f.check(f.boolean("accepted_nonblocking") == (platform == "darwin-arm64"),
			"accepted nonblocking state contradicts the selected native profile")
	}
}

func positiveSum(f *nativeFacts, name string, values []int64, limit, maximum int64) int64 {
	f.check(len(values) > 0 && int64(len(values)) <= limit, name+" inventory outside bound")
	var sum int64
	for _, value := range values {
		f.check(value > 0 && value <= maximum, name+" contains invalid transfer progress")
		if value > 0 && value <= maximum {
			sum += value
		}
	}
	return sum
}

func validateTransfer(f *nativeFacts) {
	f.callIs("send", 5)
	counts := f.integers("receive_counts")
	sum := positiveSum(f, "receive_counts", counts, 5, 5)
	f.check(sum == 5 && f.integer("receive_total") == sum, "TCP receive progress was lost or invented")
	if len(counts) > 0 {
		f.check(counts[0] <= 2, "first bounded receive exceeds its request")
	}
	f.check(f.text("payload_hex") == "6162636465", "TCP payload differs from submitted bytes")
	f.callIs("zero_send", 0)
	f.callIs("shutdown_write", 0)
	f.callIs("eof_receive", 0)
	f.callIs("zero_receive_at_eof", 0)
}

func validateConnect(f *nativeFacts, platform string, schema int) {
	errors := errorsFor(platform)
	windows := platform == "windows-x64"
	f.check(f.boolean("empty_accept_invalid"), "empty nonblocking accept invented a socket")
	f.exact("empty_accept_error", errors.wouldBlock)
	started, startError := f.call("connect")
	f.check(started == 0 || (started == -1 && startError == errors.inProgress),
		"successful connect initiation has an incompatible state")
	ready := f.ready("success_ready", 5000, windows)
	f.check(ready.count > 0 && ready.write && !ready.read && !ready.exception,
		"successful connect lacks the selected readiness observation")
	f.exact("success_so_error", 0)
	f.check(f.port("connected_peer_port") == f.port("listener_port"),
		"successful connection endpoint does not identify the retained listener")
	connectName, readyName, errorName, peerName := "refused_connect", "failure_ready", "failure_so_error", "failed_getpeername"
	if schema == 2 {
		connectName, readyName, errorName, peerName = "nonlistener_connect", "nonlistener_ready", "nonlistener_so_error", "nonlistener_getpeername"
		endpoint, probe := f.identity("nonlistener_endpoint"), f.identity("nonlistener_probe")
		f.check(endpoint != probe, "live nonlistener endpoint and probe identities alias")
		f.port("nonlistener_port")
		f.callIs("nonlistener_so_error_query", 0)
		f.exact("nonlistener_so_error_length", 4)
	}
	probeStart, probeStartError := f.call(connectName)
	probeReady := f.ready(readyName, 5000, windows)
	probeError := f.integer(errorName)
	f.errorIs(peerName, errors.notConnected)
	pending := platform == "darwin-arm64" && probeStart == -1 && probeStartError == errors.inProgress &&
		probeReady.count == 0 && !probeReady.read && !probeReady.write && !probeReady.exception && probeError == 0
	observation := "refused"
	if pending {
		// A timeout with no native error and no peer is still pending. It proves
		// neither successful establishment nor asynchronous refusal.
		observation = "pending"
	} else {
		f.check(probeStart == -1 && (probeStartError == errors.inProgress || probeStartError == errors.refused),
			"bound nonlistener connection was incorrectly admitted")
		f.check(probeReady.count > 0 && !probeReady.read, "failed connect lacks bounded error readiness")
		if windows {
			f.check(probeReady.exception && !probeReady.write,
				"Winsock failed connect did not return exception-only readiness")
		}
		f.check(probeError == errors.refused || (probeStartError == errors.refused && probeError == 0),
			"readiness was mistaken for successful connection or its terminal error was lost")
	}
	if schema == 2 {
		f.check(f.text("nonlistener_observation") == observation,
			"nonlistener observation contradicts native connection state")
	}
}

func validateRetainedPortRefusal(f *nativeFacts) {
	listener := f.identity("closed_listener")
	anchor := f.identity("anchor")
	control := f.identity("control_peer")
	f.check(listener != anchor && listener != control && anchor != control,
		"initial listener and established connection identities alias")
	port := f.port("listener_port")
	f.check(f.port("anchor_local_port") == port, "retained anchor lost the listener local port")
	peerPort := f.port("control_local_port")
	f.check(peerPort != port && f.port("anchor_peer_port") == peerPort,
		"retained anchor no longer identifies its control peer")
	f.exact("anchor_family", 2)
	f.exact("anchor_address", 0x7f000001)
	f.callIs("close_listener", 0)
	bindProbe, probe := f.identity("bind_probe"), f.identity("probe")
	f.check(bindProbe != anchor && bindProbe != control && probe != anchor && probe != control && bindProbe != probe,
		"live retained-port probe identities alias")
	// A new descriptor may reuse the now-closed listener number. Only live
	// identities must differ; the anchor keeps the original connection distinct.
	f.errorIs("competing_bind", 48)
	started, startError := f.call("refused_connect")
	f.check(started == -1 && (startError == 36 || startError == 61),
		"retained-port connect did not initiate pending or refused state")
	ready := f.ready("failure_ready", 5000, false)
	f.check(ready.count == 1 && ready.write && !ready.read && !ready.exception,
		"retained-port refusal lacks Darwin write readiness")
	f.callIs("failure_so_error_query", 0)
	f.exact("failure_so_error_length", 4)
	connectError := f.integer("failure_so_error")
	f.check(connectError == 61 || (startError == 61 && connectError == 0),
		"retained-port refusal lost its terminal connection error")
	// XNU tests both closed directions before its merely-unconnected branch.
	// Deferred TCP close can expose either phase after the independently proven
	// refusal. SO_ERROR consumption does not reopen the closed directions.
	peerResult, peerError := f.call("failed_getpeername")
	f.check(peerResult == -1 && (peerError == 22 || peerError == 57),
		"retained-port peer query lacks an admitted post-refusal phase")
	f.callIs("control_send", 1)
	f.callIs("anchor_receive", 1)
	f.exact("anchor_byte", 'A')
}

func validateReadiness(f *nativeFacts, platform string) {
	windows := platform == "windows-x64"
	f.callIs("seed_send", 1)
	before := f.ready("before", 5000, windows)
	f.check(before.count > 0 && before.read && !before.write && !before.exception,
		"seeded stream lacks read readiness")
	f.callIs("consume", 1)
	f.exact("consumed_byte", 'R')
	f.errorIs("after_consume_receive", errorsFor(platform).wouldBlock)
	f.exact("unchanged_destination", '?')
	after := f.ready("after", 0, windows)
	f.check(after.count == 0 && !after.read && !after.write && !after.exception,
		"consumed readiness was incorrectly retained as a reservation")
}

func validateDatagrams(f *nativeFacts, platform string) {
	f.callIs("zero_send", 0)
	f.callIs("zero_receive", 0)
	sender := f.port("sender_port")
	f.check(f.port("zero_source_port") == sender, "zero datagram lost its sender identity")
	f.exact("zero_source_length", 16)
	f.callIs("long_send", 8)
	if platform == "windows-x64" {
		f.errorIs("truncated_receive", 10040)
	} else {
		f.callIs("truncated_receive", 3)
	}
	f.check(f.text("truncated_prefix_hex") == "414243", "UDP truncation lost its copied prefix")
	f.check(f.port("truncated_source_port") == sender, "truncation lost sender identity")
	f.exact("truncated_source_length", 16)
	f.errorIs("discarded_tail_receive", errorsFor(platform).wouldBlock)
	f.callIs("next_send", 2)
	f.callIs("peek_receive", 2)
	f.check(f.text("peek_hex") == "5051", "datagram peek changed message payload")
	f.callIs("next_receive", 2)
	f.check(f.text("next_hex") == "5051", "datagram boundary or peek retention violated")
}

func validateDuplication(f *nativeFacts, platform string) (string, string) {
	original := f.identity("original_identity")
	duplicate := f.identity("duplicate_identity")
	f.check(original != duplicate, "distinct live native references share one identity")
	if platform == "windows-x64" {
		f.callIs("duplicate_prepare", 0)
	} else {
		value, _ := f.call("duplicate")
		f.check(value >= 0 && strconv.FormatInt(value, 10) == duplicate,
			"dup return is not the retained descriptor identity")
	}
	f.callIs("close_original", 0)
	return original, duplicate
}

func validateShutdown(f *nativeFacts, platform string) {
	validateDuplication(f, platform)
	f.callIs("duplicate_send", 1)
	f.callIs("peer_receive", 1)
	f.exact("peer_byte", 'D')
	f.callIs("shutdown_write", 0)
	f.callIs("peer_eof", 0)
	f.callIs("reverse_send", 1)
	f.callIs("reverse_receive", 1)
	f.exact("reverse_byte", 'B')
	f.callIs("close_duplicate", 0)
}

func validateDescriptorReuse(f *nativeFacts, platform string) {
	original, duplicate := validateDuplication(f, platform)
	replacement := f.identity("replacement_identity")
	f.check(replacement == original && replacement != duplicate,
		"controlled descriptor reuse lost original-versus-replacement identity")
	f.errorIs("replacement_getpeername", errorsFor(platform).notConnected)
	f.callIs("retained_send", 1)
	f.callIs("peer_receive", 1)
	f.exact("peer_byte", 'I')
}

func validateOptions(f *nativeFacts, platform string) {
	windows := platform == "windows-x64"
	errors := errorsFor(platform)
	for _, name := range []string{"stream_implicit", "stream_tcp", "datagram_implicit", "datagram_udp"} {
		f.check(f.boolean(name+"_valid"), "admitted IPv4 type/protocol creation failed")
		f.check(f.integer(name+"_error") >= 0, "negative creation error")
		f.callIs(name+"_close", 0)
	}
	f.exact("stream_type", 1)
	f.exact("datagram_type", 2)
	f.exact("nodelay_default", 0)
	f.callIs("set_nodelay", 0)
	if platform == "darwin-arm64" {
		f.exact("nodelay_enabled", 4)
	} else {
		f.exact("nodelay_enabled", 1)
	}
	f.exact("reuse_default", 0)
	f.exact("keepalive_default", 0)
	f.exact("broadcast_default", 0)
	f.callIs("set_send_buffer", 0)
	f.check(f.integer("send_buffer_observed") >= 8192, "socket buffer request lost capacity")
	f.callIs("get_linger", 0)
	f.exact("linger_enabled", 0)
	f.check(f.integer("linger_value_raw") >= 0, "invalid disabled linger payload")
	f.callIs("set_receive_timeout", 0)
	f.callIs("get_receive_timeout", 0)
	if windows {
		f.exact("linger_length", 4)
		f.exact("receive_timeout_length", 4)
		f.exact("receive_timeout_milliseconds", 200)
	} else {
		f.exact("linger_length", 8)
		f.exact("receive_timeout_length", 16)
		seconds := f.integer("receive_timeout_seconds")
		microseconds := f.integer("receive_timeout_microseconds")
		f.check(seconds >= 0 && microseconds >= 0 && microseconds < 1000000 &&
			seconds*1000000+microseconds >= 200000 && seconds*1000000+microseconds <= 1000000,
			"host receive timeout lost the bounded requested duration")
	}
	f.callIs("bind_first", 0)
	f.errorIs("bind_conflict", errors.addressInUse)
	f.check(f.boolean("mismatched_protocol_invalid"), "stream/UDP combination incorrectly admitted")
	protocolError := f.integer("mismatched_protocol_error")
	if windows {
		f.check(protocolError == 10041 || protocolError == 10043, "unexpected protocol mismatch error")
	} else if platform == "darwin-arm64" {
		f.check(protocolError == 41 || protocolError == 43, "unexpected Darwin protocol mismatch error")
	} else {
		f.check(protocolError == 91 || protocolError == 93, "unexpected Linux protocol mismatch error")
	}
	f.callIs("set_shared_first", 0)
	f.callIs("set_shared_second", 0)
	shared, sharedError := f.call("shared_bind")
	f.check(shared == 0 || (shared == -1 && sharedError == errors.addressInUse),
		"SO_REUSEADDR characterization has an incompatible outcome")
	if windows {
		validateBooleanQuery(f, "nodelay_default", 6, 1, 0)
		validateBooleanQuery(f, "nodelay_enabled", 6, 1, 1)
		validateBooleanQuery(f, "keepalive_default", 65535, 8, 0)
		stream := f.identity("wsa_flags_zero_stream")
		datagram := f.identity("wsa_flags_zero_datagram")
		f.check(stream != datagram, "live flags-zero WSASocket identities alias")
		f.callIs("wsa_flags_zero_stream_close", 0)
		f.callIs("wsa_flags_zero_datagram_close", 0)
		f.callIs("set_exclusive", 0)
		f.callIs("set_reuse", 0)
		conflict, conflictError := f.call("exclusive_conflict")
		f.check(conflict == -1 && (conflictError == 10013 || conflictError == 10048),
			"exclusive Windows bind failed to exclude competing SO_REUSEADDR bind")
	}
}

func validateBackpressure(f *nativeFacts, platform string) {
	f.exact("send_request_bytes", 65536)
	f.check(f.integer("send_buffer") > 0 && f.integer("receive_buffer") > 0,
		"backpressure buffer capacities must remain positive")
	counts := f.integers("send_returns")
	errors := f.integers("send_errors")
	f.check(len(counts) >= 2 && len(counts) <= 256 && len(counts) == len(errors),
		"backpressure send inventory is incomplete")
	var total int64
	partial := false
	for index, count := range counts {
		if index == len(counts)-1 {
			f.check(count == -1, "last backpressure send did not report a blocking boundary")
			if index < len(errors) {
				f.check(errors[index] == errorsFor(platform).wouldBlock, "wrong backpressure error")
			}
		} else {
			f.check(count > 0 && count <= 65536, "lost or invented individual send progress")
			if count > 0 && count <= 65536 {
				total += count
				partial = partial || count < 65536
			}
			if index < len(errors) {
				f.check(errors[index] >= 0, "negative raw native send error")
			}
		}
	}
	f.check(total > 0 && f.integer("send_total") == total, "send total contradicts native progress")
	f.check(f.boolean("partial_observed") == partial, "partial transfer characterization was changed")
	receives := f.integers("receive_counts")
	readTotal := positiveSum(f, "drain receive_counts", receives, 65536, 65536)
	f.check(readTotal == total && f.integer("receive_total") == readTotal,
		"drained peer observations lost or invented committed bytes")
	f.check(f.boolean("payload_matches"), "drained peer payload corrupted")
}

func validateRetained(f *nativeFacts) {
	f.exact("submit_return", -1)
	f.exact("submit_error", 997)
	f.exact("event_before", 258)
	f.check(f.boolean("cancel_return"), "targeted cancellation was not accepted")
	f.check(f.integer("cancel_error") >= 0, "negative CancelIoEx diagnostic")
	f.exact("terminal_wait", 0)
	f.check(!f.boolean("terminal_return"), "cancelled empty receive invented successful completion")
	f.exact("terminal_error", 995)
	for _, field := range []struct {
		name    string
		initial int64
	}{{"terminal_bytes", 0xa1b2c3d4}, {"terminal_flags", 0x55667788}} {
		f.exact(field.name+"_initial", field.initial)
		observed := f.integer(field.name + "_output")
		f.check(observed >= 0 && observed <= 0xffffffff, "invalid raw DWORD output")
		f.check(!f.boolean(field.name+"_valid"), "failed overlapped query invented valid output")
		f.check(f.boolean(field.name+"_unchanged") == (observed == field.initial), "raw failed-query output characterization disagrees")
	}
	f.exact("buffer_after_cancel", '?')
	f.callIs("post_cancel_send", 1)
	f.callIs("post_cancel_receive", 1)
	f.exact("post_cancel_byte", 'C')
}

func nativeInventory(profile string) (string, []string, error) {
	switch profile {
	case "windows-release":
		return "windows-x64", []string{"NET-ABI", "NET-W01", "NET-W02", "NET-W03", "NET-W04", "NET-W05", "NET-W06", "NET-W07", "NET-W08", "NET-W08b", "NET-W09"}, nil
	case "darwin-release", "darwin-asan", "linux-portability":
		platform := "darwin-arm64"
		if profile == "linux-portability" {
			platform = "linux-portability"
		}
		return platform, []string{"NET-ABI", "NET-H01", "NET-H03a", "NET-H02", "NET-H03", "NET-H04", "NET-H05", "NET-H06", "NET-H07", "NET-H08"}, nil
	default:
		return "", nil, fmt.Errorf("unregistered native profile %q", profile)
	}
}

func validateNative(raw []byte, profile string, complete bool) (int, error) {
	platform, inventory, err := nativeInventory(profile)
	if err != nil {
		return 0, err
	}
	if len(raw) == 0 {
		if complete {
			return 0, fmt.Errorf("native execution emitted no observations")
		}
		return 0, nil
	}
	if raw[len(raw)-1] != '\n' {
		return 0, fmt.Errorf("native stdout has an unsupported incomplete JSONL observation")
	}
	lines := bytes.Split(raw[:len(raw)-1], []byte{'\n'})
	var first nativeRow
	if err := decodeExact(lines[0], &first); err != nil {
		return 0, fmt.Errorf("native first row: %w", err)
	}
	schema := first.Schema
	if schema != 1 && schema != 2 {
		return 0, fmt.Errorf("unsupported native observation schema %d", schema)
	}
	if schema == 2 && platform == "darwin-arm64" {
		inventory = append(append(append([]string{}, inventory[:4]...), "NET-H02b"), inventory[4:]...)
	}
	if len(lines) > len(inventory) || (complete && len(lines) != len(inventory)) {
		return 0, fmt.Errorf("native scenario inventory: got %d, expected %d", len(lines), len(inventory))
	}
	for index, line := range lines {
		var row nativeRow
		if err := decodeExact(line, &row); err != nil {
			return index, fmt.Errorf("native row %d: %w", index, err)
		}
		if row.Schema != schema || row.Scenario != inventory[index] || row.Platform != platform {
			return index, fmt.Errorf("native row %d: scenario/schema/platform identity mismatch", index)
		}
		facts := nativeFacts{values: row.Values, used: map[string]bool{}, platform: platform}
		switch row.Scenario {
		case "NET-ABI":
			validateABI(&facts, platform)
		case "NET-W01":
			validateInitialization(&facts)
		case "NET-W02", "NET-H01":
			validateEndpoints(&facts, platform)
		case "NET-W03", "NET-H03a":
			validateTransfer(&facts)
		case "NET-W04", "NET-H02":
			validateConnect(&facts, platform, schema)
		case "NET-H02b":
			validateRetainedPortRefusal(&facts)
		case "NET-W05", "NET-H03":
			validateReadiness(&facts, platform)
		case "NET-W06", "NET-H04":
			validateDatagrams(&facts, platform)
		case "NET-W07", "NET-H05":
			validateShutdown(&facts, platform)
		case "NET-H06":
			validateDescriptorReuse(&facts, platform)
		case "NET-W08", "NET-H07":
			validateOptions(&facts, platform)
		case "NET-W08b", "NET-H08":
			validateBackpressure(&facts, platform)
		case "NET-W09":
			validateRetained(&facts)
		}
		if err := facts.finish(); err != nil {
			return index, fmt.Errorf("%s: %w", row.Scenario, err)
		}
	}
	return len(lines), nil
}

// Controls modify native values, then serialize both raw and normalized views
// through the same caller-owned envelope. These direct controls isolate semantic
// predicates from receipt digests; they do not authenticate native execution.
func nativeControls(raw []byte, profile string) ([]controlResult, error) {
	if _, err := validateNative(raw, profile, true); err != nil {
		return nil, err
	}
	var first nativeRow
	if err := decodeExact(bytes.SplitN(raw, []byte{'\n'}, 2)[0], &first); err != nil {
		return nil, err
	}
	connectField, errorField, failureWriteField := "refused_connect_return", "failure_so_error", "failure_ready_write"
	if first.Schema == 2 {
		connectField, errorField, failureWriteField = "nonlistener_connect_return", "nonlistener_so_error", "nonlistener_ready_write"
	}
	windows := profile == "windows-release"
	choose := func(w, h string) string {
		if windows {
			return w
		}
		return h
	}
	type change struct {
		name, scenario, field string
		value                 any
	}
	changes := []change{
		{"NET-N01-live-socket-identity-alias", choose("NET-W02", "NET-H01"), "client", "INVALID"},
		{"NET-N02-readiness-as-reservation", choose("NET-W05", "NET-H03"), "after_consume_receive_return", int64(1)},
		{"NET-N03-lost-send-progress", choose("NET-W03", "NET-H03a"), "receive_total", int64(4)},
		{"NET-N04-invented-send-progress", choose("NET-W08b", "NET-H08"), "send_total", int64(0)},
		{"NET-N05-datagram-truncation", choose("NET-W06", "NET-H04"), "truncated_prefix_hex", "414244"},
		{"NET-N06-stream-eof-progress", choose("NET-W03", "NET-H03a"), "eof_receive_return", int64(1)},
		{"NET-N07-nonlistener-connect-as-success", choose("NET-W04", "NET-H02"), errorField, int64(0)},
		{"NET-N08-shutdown-without-eof", choose("NET-W07", "NET-H05"), "peer_eof_return", int64(-1)},
		{"NET-N09-zero-datagram-as-terminal-eof", choose("NET-W06", "NET-H04"), "next_receive_return", int64(0)},
		{"NET-N10-boolean-numeric-coercion", choose("NET-W05", "NET-H03"), "before_read", int64(1)},
		{"NET-N11-incompatible-abi", "NET-ABI", "pointer_bytes", int64(4)},
		{"NET-N12-counter-preserving-payload-corruption", choose("NET-W03", "NET-H03a"), "payload_hex", "6162636466"},
		{"NET-N16-readiness-count-substitution", choose("NET-W05", "NET-H03"), "before_return", int64(2)},
	}
	if windows {
		changes = append(changes, change{"NET-N13-premature-operation-success", "NET-W09", "terminal_return", true})
		changes = append(changes, change{"NET-N14-invalid-byte-count-as-observation", "NET-W09", "terminal_bytes_valid", true})
		changes = append(changes, change{"NET-N15-invalid-flags-as-observation", "NET-W09", "terminal_flags_valid", true})
		changes = append(changes, change{"NET-N17-invalid-Boolean-option-width", "NET-W02", "accepted_nodelay_query_returned_length", int64(2)})
		changes = append(changes, change{"NET-N18-Boolean-option-raw-decoded-mismatch", "NET-W02", "accepted_nodelay_query_storage_hex", "00000000"})
		changes = append(changes, change{"NET-N26-failed-Winsock-connect-write-readiness", "NET-W04", failureWriteField, true})
	} else {
		changes = append(changes, change{"NET-N13-reused-descriptor-reassociation", "NET-H06", "replacement_identity", "99999999"})
		changes = append(changes, change{"NET-N28-native-descriptor-width-substitution", "NET-H01", "client", "4294967297"})
	}
	if first.Schema == 2 {
		changes = append(changes, change{"NET-N19-nonlistener-state-substitution", choose("NET-W04", "NET-H02"), "nonlistener_observation", "connected"})
		if profile == "darwin-release" || profile == "darwin-asan" {
			changes = append(changes,
				change{"NET-N20-retained-port-lost-bind-reservation", "NET-H02b", "competing_bind_return", int64(0)},
				change{"NET-N21-retained-port-failure-as-success", "NET-H02b", "refused_connect_return", int64(0)},
				change{"NET-N22-retained-anchor-reassociation", "NET-H02b", "anchor", "INVALID"},
				change{"NET-N23-Darwin-enabled-option-cleared", "NET-H07", "nodelay_enabled", int64(0)},
				change{"NET-N24-retained-port-reassociation", "NET-H02b", "anchor_local_port", int64(0)},
				change{"NET-N27-unrelated-refusal-peer-error", "NET-H02b", "failed_getpeername_error", int64(9)})
		}
	}
	var results []controlResult
	for _, control := range changes {
		modified, err := changeNative(raw, control.scenario, func(values map[string]json.RawMessage) {
			value, _ := json.Marshal(control.value)
			values[control.field] = value
			if control.name == "NET-N01-live-socket-identity-alias" {
				values["client"] = values["listener"]
			}
			// An immediate refusal may legitimately clear SO_ERROR. Corrupt both
			// terminal observations to exercise failed-to-success misclassification.
			if control.name == "NET-N07-nonlistener-connect-as-success" {
				values[connectField] = json.RawMessage("0")
			}
			if control.name == "NET-N21-retained-port-failure-as-success" {
				values["failure_so_error"] = json.RawMessage("0")
			}
			if control.name == "NET-N22-retained-anchor-reassociation" {
				values["anchor"] = values["probe"]
			}
			if control.name == "NET-N24-retained-port-reassociation" {
				values["anchor_local_port"] = values["control_local_port"]
			}
			if control.name == "NET-N28-native-descriptor-width-substitution" {
				values["listener"] = json.RawMessage(`"4294967296"`)
				values["client"] = json.RawMessage(`"4294967297"`)
				values["accepted"] = json.RawMessage(`"4294967298"`)
			}
		})
		if err != nil {
			return nil, err
		}
		_, rejection := validateNative(modified, profile, true)
		if rejection == nil {
			return nil, fmt.Errorf("native corruption accepted: %s", control.name)
		}
		results = append(results, controlResult{Name: control.name, Result: "rejected", Reason: rejection.Error()})
	}
	positive, err := changeNative(raw, choose("NET-W02", "NET-H01"), func(values map[string]json.RawMessage) {
		values["listener_port"] = json.RawMessage("40000")
		values["accepted_local_port"] = json.RawMessage("40000")
		values["client_port"] = json.RawMessage("40001")
		values["accepted_peer_port"] = json.RawMessage("40001")
		values["listener"] = json.RawMessage(`"81"`)
		values["client"] = json.RawMessage(`"82"`)
		values["accepted"] = json.RawMessage(`"83"`)
	})
	if err != nil {
		return nil, err
	}
	if _, err := validateNative(positive, profile, true); err != nil {
		return nil, fmt.Errorf("valid port/identity variability rejected: %w", err)
	}
	results = append(results, controlResult{Name: "NET-P01-ephemeral-port-native-identity-variation", Result: "accepted", Reason: "relations preserved"})
	positive, err = changeNative(raw, choose("NET-W03", "NET-H03a"), func(values map[string]json.RawMessage) {
		values["receive_counts"] = json.RawMessage("[1,1,3]")
	})
	if err != nil {
		return nil, err
	}
	if _, err := validateNative(positive, profile, true); err != nil {
		return nil, fmt.Errorf("valid stream segmentation rejected: %w", err)
	}
	results = append(results, controlResult{Name: "NET-P02-valid-stream-segmentation", Result: "accepted", Reason: "progress and payload preserved"})
	if windows {
		positive, err = changeNative(raw, "NET-W02", func(values map[string]json.RawMessage) {
			values["listener"] = json.RawMessage(`"4294967296"`)
			values["client"] = json.RawMessage(`"4294967297"`)
			values["accepted"] = json.RawMessage(`"4294967298"`)
		})
		if err != nil {
			return nil, err
		}
		if _, err := validateNative(positive, profile, true); err != nil {
			return nil, fmt.Errorf("valid Windows SOCKET representation rejected: %w", err)
		}
		results = append(results, controlResult{Name: "NET-P04-Windows-SOCKET-width-variation", Result: "accepted", Reason: "unsigned 64-bit representation retained; synthetic identity variation is not native execution evidence"})
	}
	if first.Schema == 2 && (profile == "darwin-release" || profile == "darwin-asan") {
		positive, err = changeNative(raw, "NET-H02b", func(values map[string]json.RawMessage) {
			var observed int64
			_ = json.Unmarshal(values["failed_getpeername_error"], &observed)
			alternative := int64(57)
			if observed == 57 {
				alternative = 22
			}
			encoded, _ := json.Marshal(alternative)
			values["failed_getpeername_error"] = encoded
		})
		if err != nil {
			return nil, err
		}
		if _, err := validateNative(positive, profile, true); err != nil {
			return nil, fmt.Errorf("source-backed post-refusal phase variation rejected: %w", err)
		}
		results = append(results, controlResult{Name: "NET-P03-refusal-peer-query-phase-variation", Result: "accepted", Reason: "source-backed EINVAL/ENOTCONN phases preserve independent refusal proof; not native execution evidence"})
	}
	return results, nil
}

func changeNative(raw []byte, scenario string, change func(map[string]json.RawMessage)) ([]byte, error) {
	lines := bytes.Split(bytes.TrimSuffix(raw, []byte{'\n'}), []byte{'\n'})
	var output bytes.Buffer
	found := false
	for _, line := range lines {
		var row nativeRow
		if err := decodeExact(line, &row); err != nil {
			return nil, err
		}
		if row.Scenario == scenario {
			change(row.Values)
			found = true
		}
		encoded, err := json.Marshal(row)
		if err != nil {
			return nil, err
		}
		output.Write(encoded)
		output.WriteByte('\n')
	}
	if !found {
		return nil, fmt.Errorf("missing control scenario %s", scenario)
	}
	return output.Bytes(), nil
}
