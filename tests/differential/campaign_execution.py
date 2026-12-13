"""Bounded batch transport and replay for CPU.3f's existing scalar harness.

Execution uses the differential subprocess owner. No engine/state pooling,
alternative native compiler, or qualification verdict is introduced here.
"""

from dataclasses import asdict
import os
from pathlib import Path
import selectors
import subprocess
import sys
import time

import campaign

sys.path.insert(0, str(campaign.ROOT / "tests/differential/reference"))
from memory_events import file_identity
from native import CleanupFailure, confirmed_cleanup, supervised, temporary_file, unsettled
from hashlib import sha256
from invocation import Attempt, producer, scope
from native import commands
from retirement import expected, replay, validate_attempt
from unicorn_reference import ReferenceCode, execute


def batch_inputs(before, data, first):
    return dict(executable=before, stdin=sha256(data).hexdigest(), first=first)


def execute_batch(executable, inputs, *, timeout=10, limit=65536, first=0):
    campaign.require(0 < len(inputs) <= campaign.MAX_BATCH, "invalid execution batch size")
    campaign.require(type(timeout) in (int, float) and 0 < timeout <= 60, "invalid batch timeout")
    campaign.require(type(limit) is int and 1024 <= limit <= 65536, "invalid batch output budget")
    # A bounded temporary input file avoids pipe backpressure and preserves the
    # exact ordered transport. The owner always kills/reaps its process group.
    data = "".join(f"{campaign.u64(a):x} {campaign.u64(b):x}\n" for a, b in inputs).encode()
    streams = {"stdout": bytearray(), "stderr": bytearray()}
    started = time.monotonic()
    status, exit_code, error = "not-started", None, None
    process = interruption = None
    error_type = None
    cleanup = {"status": "not_applicable"}
    before = after = None
    records = []
    attempt = None
    try:
        before = file_identity(Path(executable))
        with scope(operation="batch", inputs=batch_inputs(before, data, first)), commands() as records, temporary_file() as source:
            attempt = Attempt.plan([str(executable)], None, records)
            source.write(data)
            source.seek(0)
            with supervised([str(executable)], stdin=source, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as process:
                status = "running"
                deadline = time.monotonic() + timeout
                with selectors.DefaultSelector() as selected:
                    selected.register(process.stdout, selectors.EVENT_READ, "stdout")
                    selected.register(process.stderr, selectors.EVENT_READ, "stderr")
                    while selected.get_map():
                        remaining = deadline - time.monotonic()
                        if remaining <= 0:
                            status = "timeout"
                            break
                        if process.requested is not None:
                            raise KeyboardInterrupt("differential worker cancelled")
                        for key, _ in selected.select(min(.02, remaining)):
                            chunk = os.read(key.fd, 8192)
                            if not chunk:
                                selected.unregister(key.fd)
                                continue
                            stream = streams[key.data]
                            available = limit - len(stream)
                            stream.extend(chunk[:available])
                            if len(chunk) > available:
                                status = "output-limit"
                                break
                        if status == "output-limit":
                            break
                    if status != "running":
                        process.close(status.replace("-", "_"))
                    if status == "running":
                        try:
                            exit_code = process.wait(timeout=max(0.001, deadline - time.monotonic()))
                            status = "signaled" if exit_code < 0 else "exited" if exit_code else "completed"
                        except subprocess.TimeoutExpired:
                            status = "timeout"
                            process.close(status)
            cleanup = process.cleanup
    except (Exception, KeyboardInterrupt) as failure:
        cleanup = getattr(failure, "cleanup", None) or (process.cleanup if process else None) or cleanup
        error, error_type = str(failure), type(failure).__name__
        if isinstance(failure, KeyboardInterrupt):
            interruption = failure
            status = "interrupted"
        elif not isinstance(failure, CleanupFailure) or status == "running":
            status = "observer-failure" if process is not None else "unavailable"
    try:
        after = file_identity(Path(executable))
    except OSError as failure:
        if error is None:
            error, error_type = str(failure), type(failure).__name__
    if records:
        invocation = records[0]["invocation"]
        cleanup = records[0]["cleanup"]
    else:
        if not attempt:
            with scope(operation="batch", inputs=batch_inputs(before, data, first)):
                attempt = Attempt.plan([str(executable)], None, None)
        invocation = attempt.entry(None)["invocation"]
        if cleanup["status"] == "not_applicable":
            cleanup.update(launch="not_started", attempt=attempt.identity)
    row = campaign.parse_batch(inputs, bytes(streams["stdout"]), bytes(streams["stderr"]), exit_code, status)
    row.update(stdin=data.decode(), elapsed_seconds=time.monotonic() - started,
               invocation=invocation, executable=str(executable), executable_before=before, executable_after=after,
               timeout_seconds=timeout, output_limit_bytes=limit, cleanup=cleanup)
    settle_batch(row)
    if before != after and after is not None:
        row["identity_error"] = "executable changed during execution"
    if error is not None:
        row.update(error=error, error_type=error_type)
    if interruption is not None:
        interruption.batch = row
        raise interruption
    return row


def settle_batch(row):
    cleanup = row["cleanup"]
    campaign.require(isinstance(cleanup, dict) and cleanup.get("status") in
                     ("confirmed", "unconfirmed", "not_applicable"), "invalid batch cleanup")
    if cleanup["status"] == "not_applicable":
        campaign.require(row["process_status"] in ("unavailable", "interrupted") and row["exit_code"] is None,
                         "owned batch lacks retirement evidence")
    else:
        replay(cleanup)
        for key in ("direct_reaped", "group_empty", "exit_observed"):
            campaign.require(type(cleanup.get(key)) is bool, "missing batch retirement observation: " + key)
        campaign.require(isinstance(cleanup.get("errors"), list) and
                         all(isinstance(error, str) for error in cleanup["errors"]), "invalid batch cleanup diagnostics")
        code = cleanup.get("returncode")
        campaign.require("returncode" in cleanup and (type(code) is int if cleanup["direct_reaped"] else code is None),
                         "invalid batch reap status")
        if cleanup["status"] == "confirmed":
            campaign.require(cleanup["direct_reaped"] and cleanup["group_empty"] and not cleanup["errors"],
                             "confirmed batch cleanup contradicts retirement evidence")
        original = row["exit_code"]
        if original is not None:
            campaign.require(type(original) is int and cleanup["exit_observed"] and code == original,
                             "original status differs from observed exit")
        if row["process_status"] in ("completed", "signaled", "exited"):
            campaign.require(original is not None and (original < 0) == (row["process_status"] == "signaled"),
                             "batch termination classification contradicts observed status")
    if (not confirmed_cleanup(cleanup, row["exit_code"])
            or row["executable_before"] is None or row["executable_before"] != row["executable_after"]):
        row.update(status="incomplete", attempted_input_count=None)


def observe_batches(definition, executable, *, batch_size=campaign.MAX_BATCH, plan=None, configuration="local"):
    local = plan is None
    plan = plan or producer("campaign", Path(executable).absolute().parent)
    variant = configuration.removeprefix("forge-linux-")
    campaign.require(type(batch_size) is int and 1 <= batch_size <= campaign.MAX_BATCH, "invalid batch size")
    rows, batches = [], []
    stop = False
    interruption = None
    inputs = definition["inputs"]
    for first in range(0, len(inputs), batch_size):
        if stop:
            break
        pairs = inputs[first:first + batch_size]
        try:
            with scope(producer=plan, fixture=definition["identity"], config=configuration, variant=variant):
                batch = execute_batch(executable, pairs, first=first)
        except KeyboardInterrupt as error:
            if not hasattr(error, "batch"):
                raise
            interruption = error
            batch = error.batch
        batch["first_index"] = first
        batches.append(batch)
        for offset, pair in enumerate(pairs):
            row = {"index": first + offset, "input": pair}
            if offset < len(batch["observations"]):
                row.update(status="completed", actual=batch["observations"][offset])
            else:
                row.update(status="unresolved")
            rows.append(row)
        stop = batch["status"] != "completed"
    for index in range(len(rows), len(inputs)):
        rows.append({"index": index, "input": inputs[index], "status": "not-attempted"})
    summary = campaign.validate_matrix(definition, rows)
    if any(row["status"] != "completed" for row in batches):
        summary["status"] = "failed" if summary["failures"] else "incomplete"
    result = {"rows": rows, "batches": batches, "summary": summary}
    if local:
        result.update(local_plan=plan, local_executable=str(executable))
    if interruption is None and unsettled():
        interruption = KeyboardInterrupt("unsettled batch retirement")
    if interruption is not None:
        interruption.batch_result = dict(result, campaign_identity=definition["identity"], executable=str(executable))
        raise interruption
    return result


def observe_reference(definition, code):
    """Call the existing fresh-instance owner once for every ordered input."""
    rows = []
    begin = time.monotonic()
    for index, (a, b) in enumerate(definition["inputs"]):
        row = {"index": index, "input": [a, b]}
        try:
            value = execute(code, a, b)
            full = asdict(value)
            full["stack_local"] = full["stack_local"].hex()
            row.update(status="completed", actual=value.result, architectural_observation=full)
        except (AssertionError, ValueError, OSError, ImportError) as error:
            row.update(status="unavailable" if isinstance(error, ImportError) else "failed",
                       error=str(error), error_type=type(error).__name__)
            for field in ("outcome", "rip", "rsp"):
                if hasattr(error, field):
                    row[field] = getattr(error, field)
        rows.append(row)
    return {"rows": rows, "summary": campaign.validate_matrix(definition, rows),
            "elapsed_seconds": time.monotonic() - begin,
            "engine_ownership": "fresh Unicorn 2.1.4 instance for each input"}


def missing(definition, reason, *, preparation=None, status="unavailable"):
    campaign.require(status in ("unavailable", "not-attempted"), "invalid unexecuted configuration status")
    rows = [{"index": index, "input": pair, "status": status}
            for index, pair in enumerate(definition["inputs"])]
    result = {"rows": rows, "summary": campaign.validate_matrix(definition, rows), "reason": reason}
    if preparation is not None:
        result["preparation"] = preparation
    return result


def validate_batch_invocation(batch, plan, identity, config, executable, registered):
    from invocation import digest
    facts = batch["invocation"]
    campaign.require(plan["stage"] == "campaign" and facts["producer"] == digest(plan)
                     and facts["test"] is None and type(facts["ordinal"]) is int and facts["ordinal"] == 0
                     and batch["executable"] == str(executable), "batch producer or executable")
    entry = dict(command="batch", invocation=facts, cleanup=batch["cleanup"])
    validate_attempt(entry, diagnostic=True, registered=registered)
    expected(entry, "batch", [executable], plan, identity, config, config.removeprefix("forge-linux-"),
             inputs=batch_inputs(batch["executable_before"], batch["stdin"].encode(), batch["first_index"]))
    campaign.require(facts["command"] == "batch", "batch operation")


def validate_batch_evidence(definition, result, *, require_cleanup=False, plan=None, configuration="local", executable=None):
    """Bind retained streams, input ranges, per-input rows and summary."""
    inputs, expected_rows = definition["inputs"], []
    stopped = False
    for batch in result["batches"]:
        campaign.require(not stopped, "batch executed after the declared interrupted boundary")
        first = len(expected_rows)
        campaign.require(batch["first_index"] == first, "missing or reordered batch")
        count = batch["submitted_inputs"]
        campaign.require(type(count) is int and 0 < count <= campaign.MAX_BATCH, "invalid retained batch size")
        pairs = inputs[first:first + count]
        campaign.require(len(pairs) == count, "batch exceeds campaign inputs")
        stdin = "".join(f"{a:x} {b:x}\n" for a, b in pairs)
        campaign.require(batch["stdin"] == stdin, "batch input stream differs from ordered generated inputs")
        campaign.require(batch["process_status"] in ("completed", "signaled", "timeout", "output-limit",
                         "executable-changed", "unavailable", "exited", "interrupted", "observer-failure"), "invalid retained batch process status")
        parsed = campaign.parse_batch(pairs, bytes.fromhex(batch["stdout_hex"]), bytes.fromhex(batch["stderr_hex"]),
                                      batch["exit_code"], batch["process_status"])
        if require_cleanup or "cleanup" in batch:
            campaign.require("cleanup" in batch, "missing producer batch cleanup")
            validate_batch_invocation(batch, plan or result["local_plan"], definition["identity"], configuration,
                                      executable or result["local_executable"], plan is not None)
            parsed.update(cleanup=batch["cleanup"], executable_before=batch["executable_before"],
                          executable_after=batch["executable_after"])
            settle_batch(parsed)
        for key, value in parsed.items():
            campaign.require(batch.get(key) == value, "batch outcome differs from retained streams: " + key)
        for offset, pair in enumerate(pairs):
            row = {"index": first + offset, "input": pair}
            if offset < len(parsed["observations"]):
                row.update(status="completed", actual=parsed["observations"][offset])
            else:
                row.update(status="unresolved")
            expected_rows.append(row)
        stopped = parsed["status"] != "completed"
    for index in range(len(expected_rows), len(inputs)):
        expected_rows.append({"index": index, "input": inputs[index], "status": "not-attempted"})
    campaign.require(result["rows"] == expected_rows, "observations do not match retained batch streams")
    summary = campaign.validate_matrix(definition, expected_rows)
    if stopped:
        summary["status"] = "failed" if summary["failures"] else "incomplete"
    campaign.require(result["summary"] == summary, "invalid aggregate batch summary")
    return summary


def validate_executable_identity(batch, expected):
    """An unavailable launch supplies no observation, but retains its attempt."""
    if batch["process_status"] == "unavailable":
        campaign.require(batch["exit_code"] is None and batch["completed_observations"] == 0
                         and not batch["stdout_hex"] and not batch["stderr_hex"]
                         and type(batch.get("error")) is str and batch["error"],
                         "unavailable batch launch cannot claim completed execution")
        campaign.require(all(batch.get(field) in (None, expected) for field in ("executable_before", "executable_after")),
                         "unavailable batch executable content binding differs")
    else:
        campaign.require(batch.get("executable_before") == expected and batch.get("executable_after") == expected,
                         "batch executable content binding differs")


def reproduce_reference(failure):
    """A single retained failing input is runnable without its campaign prefix."""
    body = bytes.fromhex(failure["specimen_hex"])
    import hashlib
    campaign.require(hashlib.sha256(body).hexdigest() == failure["specimen_sha256"], "failure specimen identity changed")
    campaign.require(failure["initial_state"] == campaign.initial_state(), "failure state profile changed")
    code = ReferenceCode(0x100000, body, len(body), 0x100000)
    a, b = failure["input"]
    return execute(code, campaign.u64(a), campaign.u64(b)).result


def main():
    """Replay a retained input or bounded interrupted batch, without its prefix."""
    import argparse
    import json
    from pathlib import Path
    from campaign_evidence import artifact
    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument("failure", type=Path)
    parser.add_argument("--configuration", choices=("unicorn", "native-linux-x64", "forge-linux-baseline", "forge-linux-o2"), default="unicorn")
    parser.add_argument("--reduced", action="store_true")
    parser.add_argument("--batch", type=int, help="replay this retained interrupted batch; attribution remains unlocalized")
    args = parser.parse_args()
    failure = json.loads(args.failure.read_bytes())
    campaign.require(failure.get("schema") in ("forge.cpu3f-failure.v1", "forge.cpu3f-failure.v2"), "unknown failure schema")
    if args.batch is not None:
        campaign.require(not args.reduced and args.configuration != "unicorn", "batch replay requires its native configuration")
        batches = failure["interrupted_batches"]
        campaign.require(0 <= args.batch < len(batches), "missing interrupted batch")
        selected = batches[args.batch]
        campaign.require(selected["configuration"] == args.configuration, "batch configuration differs")
        pairs, expected = selected["ordered_inputs"], selected["expected"]
        if failure["schema"] == "forge.cpu3f-failure.v2":
            plan = failure["producer"]
            executable = Path(plan["root"]) / failure["execution_artifacts"][args.configuration]["executable"]["path"]
            validate_batch_invocation(selected["batch"], plan, failure["campaign_identity"], args.configuration,
                                      executable, True)
            campaign.require(selected["batch"]["stdin"] == "".join(f"{a:x} {b:x}\n" for a, b in pairs),
                             "interrupted batch input")
    else:
        campaign.require(failure["input"] is not None, "unlocalized process failure requires --batch")
        if args.reduced:
            campaign.require(failure.get("classification") == "deliberate-test-only-semantic-mutation", "unsupported reduction family")
            failure["input"] = failure["reduction"]["reduced_input"]
            failure["expected"] = campaign.pilot.expected(failure["name"], *failure["input"])
        pairs, expected = [failure["input"]], [failure["expected"]]
    if args.configuration == "unicorn":
        result = {"actual": reproduce_reference(failure), "expected": expected[0],
                  "configuration": "fresh-unicorn", "input": pairs[0]}
        result["matches"] = result["actual"] == result["expected"]
    else:
        record = failure["execution_artifacts"][args.configuration]["executable"]
        artifact(args.failure.parent, record)
        result = execute_batch(args.failure.parent / record["path"], pairs)
        result.update(expected=expected, configuration=args.configuration)
        result["matches"] = result["status"] == "completed" and result["observations"] == expected
    print(json.dumps(result, sort_keys=True))
    return int(not result["matches"])


if __name__ == "__main__":
    raise SystemExit(main())
