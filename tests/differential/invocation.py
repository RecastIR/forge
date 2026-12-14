"""Immutable acquisition facts. Plans are checked separately by the evidence reader."""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import uuid


context = ContextVar("invocation_context", default={})


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def argv_digest(args):
    return sha256(b"\0".join(map(os.fsencode, args))).hexdigest()


def content(path):
    with Path(path).open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def producer(stage, root, forge=None, **facts):
    return dict(stage=stage, run_id=os.getenv("FORGE_TEST_RUN_ID"), attempt=uuid.uuid4().hex,
                root=str(root), forge=str(forge) if forge else None, cwd=os.getcwd(),
                source=str(Path(__file__).resolve().parents[2]), **facts)


@contextmanager
def scope(**values):
    token = context.set(context.get() | values)
    try:
        yield
    finally:
        context.reset(token)


class History(list):
    def __init__(self, parent):
        super().__init__()
        self.offset = 0 if parent is None else parent.offset + len(parent)


@dataclass(frozen=True)
class Attempt:
    payload: str

    @classmethod
    def plan(cls, args, cwd, records):
        facts = context.get()
        stage = facts.get("producer")
        role = facts.get("operation", "diagnostic")
        if stage and role == "diagnostic":
            raise ValueError("missing planned command operation")
        # No arbitrary diagnostic argv, environment or capability is exported.
        number = records.offset + len(records) if records is not None else 0
        data = dict(producer=digest(stage) if stage else uuid.uuid4().hex,
                    command=role, ordinal=number, cwd=str(cwd or os.getcwd()),
                    fixture=facts.get("fixture"), config=facts.get("config"),
                    test=facts.get("test"), variant=facts.get("variant"),
                    graph=facts.get("graph"), inputs=facts.get("inputs", {}),
                    argv=list(map(os.fsdecode, args)) if stage else None)
        return cls(json.dumps(data, sort_keys=True, separators=(",", ":")))

    @property
    def identity(self):
        return sha256(self.payload.encode()).hexdigest()

    def entry(self, cleanup):
        plan = json.loads(self.payload)
        return dict(command=plan["command"], invocation=plan, cleanup=cleanup)
