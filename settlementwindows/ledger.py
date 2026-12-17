"""Append-order JSONL tape and a small, full-scan reference projection."""
from dataclasses import asdict, dataclass
from hashlib import sha256
import json

from .contracts import ASSETS


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(obj):
    return sha256(canonical(obj).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Event:
    seq: int
    event_id: str
    received: int
    asset: str
    day: int
    kind: str
    cents: int | None = None
    version: int = 0

    @property
    def key(self):
        return self.asset, self.day

    def __post_init__(self):
        if any(type(v) is not int for v in (self.seq, self.received, self.day, self.version)):
            raise ValueError("invalid integer field")
        if self.seq < 1 or not isinstance(self.event_id, str) or not self.event_id:
            raise ValueError("invalid event identity")
        if self.asset not in ASSETS or self.day < 1 or self.received < self.day:
            raise ValueError("invalid fixing key or arrival")
        if self.kind == "fallback":
            if self.cents is not None or self.version != 0:
                raise ValueError("a fallback derives its own price")
        elif self.kind in ("print", "revision"):
            if type(self.cents) is not int or self.cents <= 0:
                raise ValueError("print price must be positive integer cents")
            if self.version < 1 or (self.version == 1) != (self.kind == "print"):
                raise ValueError("invalid official version")
        else:
            raise ValueError("unknown event kind")


@dataclass(frozen=True)
class Mark:
    cents: int
    version: int


class Tape:
    def __init__(self):
        self._events = []
        self._ids = {}

    @property
    def events(self):
        return tuple(self._events)

    def append(self, event):
        previous = self._ids.get(event.event_id)
        if previous == event:
            return False
        if previous is not None:
            raise ValueError("conflicting event ID")
        if event.seq != len(self._events) + 1:
            raise ValueError("sequence gap or reused sequence")
        if self._events and event.received < self._events[-1].received:
            raise ValueError("received day moved backwards")
        self._events.append(event)
        self._ids[event.event_id] = event
        return True

    def hash(self):
        return digest([asdict(e) for e in self._events])

    @classmethod
    def read(cls, path):
        tape = cls()
        with open(path, encoding="utf-8") as stream:
            for line in stream:
                tape.append(Event(**json.loads(line)))
        return tape

    def write(self, path):
        with open(path, "w", encoding="utf-8", newline="\n") as stream:
            for event in self._events:
                stream.write(canonical(asdict(event)) + "\n")


def apply_reference(marks, event, anchors):
    """Returns whether the effective numeric price changed. Keeps version-only changes."""
    old = marks.get(event.key)
    if event.kind == "fallback":
        if old is not None:
            return False
        days = [d for asset, d in marks if asset == event.asset and d < event.day]
        price = marks[(event.asset, max(days))].cents if days else anchors[event.asset]
    else:
        if old and event.version == old.version and old.cents != event.cents:
            raise ValueError("conflicting official price for same version")
        if old and event.version <= old.version:
            return False
        price = event.cents
    marks[event.key] = Mark(price, event.version)
    return old is None or price != old.cents


def project(tape, anchors, asof):
    marks = {}
    for event in tape.events:
        if event.received > asof:
            break
        apply_reference(marks, event, anchors)
    return marks


def prices(marks):
    return {key: mark.cents for key, mark in marks.items()}


def state_hash(marks):
    return digest([[a, d, m.cents, m.version] for (a, d), m in sorted(marks.items())])
