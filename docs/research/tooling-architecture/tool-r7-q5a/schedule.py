"""Freeze membership and dispositions without opening any supplied receipt."""
import gc
import json

import dispatch
import drivers
import gates
import lift
import negatives
from obligations import Work
from origins import HERE, check, encode, imports
import pairings
import process
import registration
import subtests

PROFILES = ("witness", "parent", "jump")
UNAVAILABLE = [
    "No platform attestation, original hosted ZIPs, allocation or independently observed settlement.",
    "No inference from simulated binaries, PE layout, toolchain paths, owner traces, effects or timestamps.",
    "No measurement of native work, compressed hosted size, transfer or readback time.",
    "Methods without inner traces retain static assertion sites and a producer claim only.",
    "PE-dependent labels can retain expressions. No proof of unobserved helper paths or real transient bytes.",
    "No fresh CPU3c pilot, Windows/Wine observers, Unicorn execution or hosted gate inputs.",
    "No production replay of process trees, BUILD claims or forensic reservation history.",
]


def build(folder, catalogue, name):
    check(name in PROFILES, "unknown trusted profile")
    with imports(folder / "candidate"):
        from invocation import argv_digest
    w = Work(name, catalogue, argv_digest)
    w.unknowns.extend(UNAVAILABLE)
    focused = name == "witness"
    if focused:
        w.unknowns.append("Controlled excerpt only, with a local worker partition. No suite completeness claim.")
    drivers.comparison(w, folder)
    catalog, cases, mandatory = pairings.definitions(folder)
    refs = {config: pairings.reference(w, catalog, config, focused=focused) for config in ("debug", "release")}
    if not focused:
        jobs = gates.Workflow(w, folder, catalogue)
        jobs.prepare(refs)
    env = subtests.reference_data(folder, "parent")
    for preset in (("dev",) if focused else registration.PRESETS):
        focus = ["fixtures", *drivers.FOCUS] if focused else ()
        names = registration.start(w, folder, preset, focused=focus)
        drivers.project(w, folder, preset, names, env)
        if not focused and preset in ("dev", "sanitize"):
            lift.reconcile(w, folder, preset)
            drivers.behavior(w, folder, preset)
        if not focused and not preset.startswith("xcode"):
            process.reconcile(w, folder, preset)
        registration.close(w, preset, names)
    for config in (("release",) if focused else ("debug", "release")):
        pairings.ordinary(w, folder, config, catalog, cases, refs)
    negatives.reconcile(w, folder, catalog, cases, refs, mandatory)
    if name == "parent":
        dispatch.controls(w, folder)
    if not focused:
        jobs.complete(refs)
    gc.collect()
    return w.finish()


def frozen(folder, catalogue, name):
    schedule = build(folder, catalogue, name)
    expected = json.loads((HERE / "freeze.json").read_bytes())["profiles"][name]
    check(encode(schedule.index()) == encode(expected), "schedule differs from freeze")
    return schedule
