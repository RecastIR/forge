"""One synthetic recording attempt, ending at the indivisible prepare offer."""
from facts import (ALLOCATION, NS, ORACLE, ROWS, SCHEDULE, TEST, check_inputs, digest,
                   natural, readings, require)
import driver


def budget():
    phases = ORACLE["phases"].copy()
    transfer = TEST["transfer_from_ctest_s"]
    phases["prepare"] += transfer
    phases["ctest"] -= transfer
    return dict(phases=phases, bounds=TEST["bounds_s"].copy(), basis="synthetic-only")


def reserve(plan):
    require(isinstance(plan, dict), "phase policy")
    phases = plan.get("phases")
    require(plan.get("basis") == "synthetic-only" and digest(phases) == digest(budget()["phases"]),
            "phase policy")
    costs = plan.get("bounds")
    require(isinstance(costs, dict), "remaining cost")
    for name, expected in TEST["bounds_s"].items():
        cost = costs.get(name)
        require(natural(cost) and cost == expected,
                "remaining cost" if name == "remaining" else name + " overhead")
        if name != "remaining":
            require(SCHEDULE["seconds"][name] + cost <= phases[name], "phase reserve")

    limits = ALLOCATION["limits"]
    require(sum(phases.values()) == limits["wall_seconds"]
            and sum(phases.values()) - phases["custody"] == limits["stop_seconds"], "phase policy")
    children = [row for row in ROWS if row["parent"] == "prepare"]
    execution, _, retirement = ORACLE["build_s"]
    require(len(children) == 5 and (execution, retirement) == (120, 1), "BUILD windows")
    return phases["prepare"], len(children) * (execution + retirement) + costs["remaining"]


def elapsed(external, producer):
    start, end, decision = readings(external, producer)
    require(producer["origin"] == start, "changed clock origin")
    a = end["ns"] - start["ns"]
    delay = decision["ns"] - end["ns"]
    error = start["error_ns"] + end["error_ns"]
    low = max(0, a - error)
    limit = TEST["test_A_limit_s"] * NS
    bound = "unproven"
    if low > limit:
        bound = "contradicted"
    elif a + error > limit:
        bound = "inconclusive"
    upper = a + start["error_ns"] + max(end["error_ns"], delay + decision["error_ns"])
    return dict(A_ns=a, delay_ns=delay, lower_ns=low, upper_ns=a + error,
                charged_ns=upper, charge_s=(upper + NS - 1) // NS, bound=bound)


def token():
    # V.0's test-only inputs to admit. No physical manifest or grant is accepted.
    model = dict(kind="synthetic", developers=1, heavy=1, isolated=True, exclusive=True, enforced=True)
    return model, {"manifest": digest(model), "from": 0, "until": 2400, "authority": "recording-only"}


def record(recorder, external, producer, plan):
    require(recorder.stopped is None, "already stopped")
    require(not recorder.rows, "already recorded")
    try:
        check_inputs(external, producer)
        timing = elapsed(external, producer)
        require(external.get("kind") == "synthetic", "external observation only")
        capacity, window = reserve(plan)
        model, approval = token()
        driver.admit(model, approval, 0)
        # The nominal first offer establishes order. Only the final reading
        # debits wall and phase, including all time spent reaching that offer.
        recorder.offer(ROWS[0], 0, capacity, 1)
        spent = timing["charge_s"]
        left = capacity - spent
        driver.admit(model, approval, spent)
        recorder.offer(ROWS[1], spent, left, window)
    except ValueError as failure:
        if recorder.stopped != "insufficient time reserve":
            if recorder.stopped is None:
                recorder.stopped = str(failure)
            raise

    return dict(**timing, left_s=left, window_s=window, rows=[r["id"] for r in recorder.rows],
                outcome=recorder.stopped or "recorded", dispatched=0, eligible=False, authorized=False)


def seal(external, producer, plan, decision):
    payload = dict(producer=producer, plan=plan, decision=decision)
    hashes = {name: digest(value) for name, value in payload.items()}
    return dict(**payload, hashes=dict(hashes, external=digest(external)))
