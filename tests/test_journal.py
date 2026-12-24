import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from trading import feed


class JournalTests(unittest.TestCase):
    def test_restart_retry_and_immutable_fills(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(feed, "DB", Path(folder) / "journal.db"):
            for day in range(2, 6):
                def save():
                    feed.record(date(2026, 3, day), Decimal(20), Decimal(20 + day),
                                datetime(2026, 3, day, 8, tzinfo=timezone.utc))
                with ThreadPoolExecutor(2) as pool:
                    list(pool.map(lambda _: save(), range(2)))
            before = feed.paper_report()
            self.assertEqual(len(before["sessions"]), 4)
            fill = before["sessions"][-1]
            self.assertEqual((fill["quantity"], fill["cash"]), (1, 979.98))
            self.assertEqual(fill["order_decision_id"], before["sessions"][-2]["decision_id"])
            with patch("trading.feed.advance", side_effect=RuntimeError("engine changed")):
                save()
                with self.assertRaises(RuntimeError):
                    feed.record(date(2026, 3, 6), Decimal(20), Decimal(20), datetime.now(timezone.utc))
                self.assertEqual(before, feed.paper_report())
            with self.assertRaisesRegex(ValueError, "revised"):
                feed.record(date(2026, 3, 5), Decimal(21), Decimal(20), datetime.now(timezone.utc))
            self.assertEqual(before, feed.paper_report())
