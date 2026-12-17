from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from settlementwindows.ledger import Event, Mark, Tape, project, state_hash
from settlementwindows.sample import ANCHORS

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "late_eth.jsonl"


class TapeTests(TestCase):
    def setUp(self):
        self.tape = Tape.read(EXAMPLE)

    def test_publication_cutoff(self):
        expected = [
            {},
            {("ETH", 1): Mark(300000, 0)},
            {("ETH", 1): Mark(310000, 1), ("ETH", 2): Mark(310000, 0)},
            {("ETH", 1): Mark(320000, 2), ("ETH", 2): Mark(311000, 1)},
        ]
        for day, marks in enumerate(expected):
            with self.subTest(day=day):
                self.assertEqual(project(self.tape, ANCHORS, day), marks)

    def test_revising_source_does_not_rewrite_frozen_fallback(self):
        prefix = Tape()
        for event in self.tape.events[:4]:
            prefix.append(event)
        self.assertEqual(project(prefix, ANCHORS, 3)[("ETH", 2)], Mark(310000, 0))

    def test_exact_redelivery_and_conflict(self):
        before = self.tape.hash()
        self.assertFalse(self.tape.append(self.tape.events[0]))
        with self.assertRaises(ValueError):
            self.tape.append(Event(6, "p1", 3, "ETH", 1, "print", 99, 1))
        self.assertEqual(self.tape.hash(), before)

    def test_bad_envelopes(self):
        for seq, arrival in ((7, 3), (6, 2), (5, 3)):
            with self.subTest(seq=seq, arrival=arrival), self.assertRaises(ValueError):
                self.tape.append(Event(seq, "new", arrival, "ETH", 1, "revision", 11, 3))

    def test_stale_official(self):
        self.tape.append(Event(6, "late", 3, "ETH", 1, "print", 310000, 1))
        self.assertEqual(project(self.tape, ANCHORS, 3)[("ETH", 1)], Mark(320000, 2))

    def test_conflicting_current_version(self):
        self.tape.append(Event(6, "conflict", 3, "ETH", 1, "revision", 3, 2))
        with self.assertRaises(ValueError):
            project(self.tape, ANCHORS, 3)

    def test_round_trip(self):
        with TemporaryDirectory() as d:
            path = Path(d) / "fixings.jsonl"
            self.tape.write(path)
            replay = Tape.read(path)
        self.assertEqual(replay.hash(), self.tape.hash())
        self.assertEqual(state_hash(project(replay, ANCHORS, 3)),
                         state_hash(project(self.tape, ANCHORS, 3)))
