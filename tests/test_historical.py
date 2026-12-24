import unittest
from trading.historical import validate
from trading.replay import ROOT


class HistoricalTests(unittest.TestCase):
    def setUp(self):
        samples = ROOT / "data/samples"
        self.raw = (samples / "historical.csv").read_bytes()
        self.schedule = (samples / "sessions.csv").read_bytes()
        self.cutoff = "2025-01-14T22:00:00Z"

    def test_closed_day_and_missing_session(self):
        # Model an announced closure by omitting the session in both files.
        def omit(raw):
            return b"\n".join(line for line in raw.splitlines() if not line.startswith(b"2025-01-08"))
        rows, _ = validate(omit(self.raw), omit(self.schedule), self.cutoff)
        self.assertEqual(len(rows), 6)
        with self.assertRaisesRegex(ValueError, "missing scheduled"):
            validate(omit(self.raw), self.schedule, self.cutoff)

    def test_rejects_wrong_session_label(self):
        bad = self.schedule.replace(b"2025-01-06,", b"2025-01-05,")
        with self.assertRaisesRegex(ValueError, "Invalid session schedule"):
            validate(self.raw, bad, self.cutoff)

    def test_rejects_unobservable_bar(self):
        for old, new in [(b"14T21:05", b"14T23:05"), (b"06T21:05", b"07T14:30"),
                         (b"06T21:05", b"06T20:59")]:
            with self.subTest(new=new), self.assertRaises(ValueError):
                validate(self.raw.replace(old, new), self.schedule, self.cutoff)
