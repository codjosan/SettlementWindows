from pathlib import Path
from unittest import TestCase

from settlementwindows.engine import FixingLedger
from settlementwindows.ledger import Event, Tape, apply_reference
from settlementwindows.sample import ANCHORS

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "late_eth.jsonl"


class Ingestion(TestCase):
    def test_prefix_parity_and_atomic_retry(self):
        ledger = FixingLedger(ANCHORS)
        ref = {}
        events = Tape.read(EXAMPLE).events
        for event in events:
            changed = apply_reference(ref, event, ANCHORS)
            self.assertEqual(ledger.ingest(event), {event.key} if changed else set())
            self.assertEqual(ledger.marks, ref)
        self.assertEqual(ledger.ingest(events[0]), set())
        bad = Event(6, "bad", 3, "ETH", 2, "print", 9, 1)
        with self.assertRaises(ValueError):
            ledger.ingest(bad)
        self.assertEqual(ledger.marks, ref)
        good = Event(6, "good", 3, "ETH", 2, "revision", 311000, 2)
        self.assertEqual(ledger.ingest(good), set())
        apply_reference(ref, good, ANCHORS)
        self.assertEqual(ledger.marks, ref)
