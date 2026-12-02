import csv
import os
import sys
import tempfile
import time
import unittest
from unittest import mock
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import collect as c  # noqa: E402

T = lambda *a: datetime(*a, tzinfo=timezone.utc)


class Collector(unittest.TestCase):
    def test_window_is_60_days_to_the_full_hour(self):
        self.assertEqual(c.window(T(2026, 12, 2, 5, 17)), (T(2026, 10, 3), T(2026, 12, 2, 5)))

    def test_chunks_split_at_utc_month_start_and_cover_everything(self):
        p = c.chunks(T(2026, 10, 3), T(2026, 12, 2, 5))
        self.assertEqual([a for a, _ in p], [T(2026, 10, 3), T(2026, 11, 1), T(2026, 12, 1)])
        self.assertEqual(p[-1][1], T(2026, 12, 2, 5))
        self.assertTrue(all(x[1] == y[0] for x, y in zip(p, p[1:])))

    def test_four_chunks_around_february(self):
        self.assertEqual(len(c.chunks(*c.window(T(2027, 3, 1, 5, 17)))), 4)

    def test_window_start_at_midnight_gives_no_empty_chunk(self):
        self.assertTrue(all(a < b for a, b in c.chunks(*c.window(T(2027, 1, 1, 0, 0)))))

    def test_jobs_are_unique_and_complete(self):
        names = [j[0] for j in c.jobs(T(2026, 12, 2, 5, 17))]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(len(names), 3 * (12 + 12 + 62 + 4) + 1)

    def test_retry_rules(self):
        self.assertEqual(c.should_retry(503, b""), 20)
        self.assertEqual(c.should_retry(429, b""), 90)
        self.assertEqual(c.should_retry(400, b"Timeout deadline: 5000"), 20)
        self.assertIsNone(c.should_retry(400, b"bad request"))
        self.assertIsNone(c.should_retry(401, b""))
        self.assertIsNone(c.should_retry(200, b""))

    def test_fetch_stops_after_three_new_tries(self):
        n = []
        r = c.fetch("u", "*/*", float("inf"), lambda u, a: (n.append(1), (503, b"", ""))[1], lambda s: None)
        self.assertEqual((len(n), r[3]), (4, 4))

    def test_key_and_url_are_scrubbed(self):
        s = c.scrub("fail at https://x/?securityToken=abc key abc", "abc")
        self.assertNotIn("abc", s)

    def test_run_stops_at_the_limit_and_logs_timeout(self):
        todo = [(f"x{i}", "xml", "entsoe", "http://invalid", {}) for i in range(3)]

        def slow(url, accept):
            try:
                if "x" not in slow.seen:
                    slow.seen.add("x")
                    return 200, b"<GL_MarketDocument>", ""
                time.sleep(30)
            except Exception:  # must not catch the run limit
                return 0, b"", "caught"
        slow.seen = set()
        with tempfile.TemporaryDirectory() as d, mock.patch.multiple(
                c, DATA=d, MAX_RUN=1, PAUSE=0, jobs=lambda now: todo, read_key=lambda: "KEY",
                stamp=lambda f: "stamped", mirror=lambda: "copied 0"), \
                mock.patch.object(c, "get", slow), \
                mock.patch.object(c.fetch, "__defaults__", (slow, lambda s: None)):
            t = time.time()
            c.run("trial-")
            self.assertLess(time.time() - t, 10)
            day = [x for x in os.listdir(d) if x.startswith("trial-")][0]
            with open(os.path.join(d, day, "requests.tsv")) as fh:
                kinds = [r["kind"] for r in csv.DictReader(fh, delimiter="\t")]
        self.assertEqual(kinds, ["data", "timeout", "timeout"])

    def test_kind(self):
        ack = b"<Acknowledgement_MarketDocument><Reason><code>999</code>"
        self.assertEqual(c.kind("entsoe", 200, ack), "no-data")
        self.assertEqual(c.kind("entsoe", 200, b"<GL_MarketDocument>"), "data")
        self.assertEqual(c.kind("elhub", 500, b""), "error")


if __name__ == "__main__":
    unittest.main()
