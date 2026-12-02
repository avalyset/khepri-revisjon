"""Made-up data with known answers. No retrieved data is read."""
import gzip
import hashlib
import json
import os
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import analyse as A  # noqa: E402

KHEPRI = os.environ.get("KHEPRI_V15", os.path.expanduser("~/khepri-v15"))
T0 = datetime(2030, 1, 1, tzinfo=timezone.utc)
D0 = date(2030, 1, 1)
H = lambda n: T0 + timedelta(hours=n)


def xml(points, start="2030-01-01T00:00Z", end="2030-01-01T02:00Z", res="PT15M", curve="A03",
        psr="B12", way="in", doc="A75"):
    pts = "".join(f"<Point><position>{p}</position><quantity>{q}</quantity></Point>" for p, q in points)
    psrx = f"<MktPSRType><psrType>{psr}</psrType></MktPSRType>" if doc == "A75" else ""
    return (f'<GL_MarketDocument xmlns="urn:x"><type>{doc}</type><TimeSeries>'
            f"<{way}BiddingZone_Domain.mRID>Z</{way}BiddingZone_Domain.mRID><curveType>{curve}</curveType>{psrx}"
            f"<Period><timeInterval><start>{start}</start><end>{end}</end></timeInterval>"
            f"<resolution>{res}</resolution>{pts}</Period></TimeSeries></GL_MarketDocument>").encode()


class Reading(unittest.TestCase):
    def test_a03_repeats_the_value_before(self):
        s = A.parse_entsoe(xml([(1, 10), (5, 20)]))
        self.assertEqual(s["B12 generation"], {H(0): (10.0, 15), H(1): (20.0, 15)})

    def test_a01_leaves_the_hour_missing(self):
        s = A.parse_entsoe(xml([(1, 10), (5, 20), (6, 20), (7, 20), (8, 20)], curve="A01"))
        self.assertEqual(list(s["B12 generation"]), [H(1)])

    def test_mean_of_the_quarters_and_pumping_is_its_own_series(self):
        s = A.parse_entsoe(xml([(1, 0), (2, 4), (3, 8), (4, 12), (5, 1)], way="out"))
        self.assertEqual(s["B12 consumption"][H(0)], (6.0, 15))

    def test_start_is_never_invented(self):
        self.assertNotIn(H(0), A.parse_entsoe(xml([(2, 10), (5, 20)]))["B12 generation"])

    def test_empty_answer(self):
        self.assertEqual(A.parse_entsoe(b"<Acknowledgement_MarketDocument/>"), {})

    def test_elhub_kwh_to_mw_in_utc(self):
        body = json.dumps({"data": [{"id": "NO1", "attributes": {"name": "x", "p": [
            {"startTime": "2030-01-01T01:00:00+01:00", "endTime": "2030-01-01T02:00:00+01:00",
             "productionGroup": "wind", "quantityKwh": 1500}]}}]})
        self.assertEqual(A.parse_elhub(body)["NO1"]["wind quantityKwh"], {H(0): (1.5, 60)})

    def test_datacentre_file(self):
        b = "BRUKSDØGN;PRISOMRÅDE;VOLUM_KWH;ANTALL_ORGANISASJONER;ANTALL_MÅLEPUNKT\n2030-01-01;NO1;12,5;1;1\n".encode()
        self.assertEqual(A.parse_datacentre(b)["NO1"]["data centres kWh"], {T0: (12.5, 1440)})


class Comparing(unittest.TestCase):
    def store(self, obs):
        s = A.Store()
        for day, zone, name, t, v in sorted(obs, key=lambda o: o[0]):
            s.add("A75", zone, {name: {t: (v, 60)}}, D0 + timedelta(days=day))
        return s

    def test_threshold_is_strictly_above(self):
        r = A.summarise([(10, 10.001), (10, 10.002), (10, 11), (10, 10)])
        self.assertEqual((r["compared"], r["changed"], r["changed_abs_sensitivity"]), (4, 2, 1))

    def test_relative_only_from_5_mw(self):
        r = A.summarise([(4.9, 9), (5, 10), (100, 101), (100, 100.5)])
        self.assertEqual((r["relative_base"], r["changed_1pct"]), (3, 2))

    def test_first_against_last_hides_an_undone_change_but_steps_count_it(self):
        s = self.store([(1, "NO1", "a", T0, 10), (2, "NO1", "a", T0, 12), (3, "NO1", "a", T0, 10)])
        d = [r for r in A.describe(s) if r["series"] == "a"][0]
        self.assertEqual((d["changed"], A.delay(s)[0]["steps"]), (0, 2))

    def test_h1_hour_changed_after_32_days(self):
        # two values: one changes at age 40, one changes only at age 20
        obs = [(33, "NO1", "a", T0, 10), (40, "NO1", "a", T0, 11), (41, "NO1", "a", T0, 11),
               (10, "NO1", "b", T0, 5), (20, "NO1", "b", T0, 6), (33, "NO1", "b", T0, 6), (50, "NO1", "b", T0, 6)]
        r = A.h1(self.store(obs))
        self.assertEqual((r["old"]["ALL"]["compared"], r["old"]["ALL"]["changed"]), (2, 1))
        self.assertEqual((r["recent"]["ALL"]["compared"], r["recent"]["ALL"]["changed"]), (1, 1))
        self.assertFalse(r["holds"])

    def test_day_32_is_not_old_and_day_33_is(self):
        r = A.h1(self.store([(32, "NO1", "a", T0, 10), (33, "NO1", "a", T0, 11), (34, "NO1", "a", T0, 11)]))
        self.assertEqual((r["old"]["ALL"]["compared"], r["old"]["ALL"]["changed"]), (1, 0))

    def test_h1_leaves_out_denmark_and_finland(self):
        r = A.h1(self.store([(40, "DK1", "a", T0, 10), (41, "DK1", "a", T0, 11)]))
        self.assertIsNone(r["holds"])

    def test_h1_limit(self):
        obs = [(d, "NO1", f"s{i}", T0, 1.0 + (d == 41 and i < 1)) for i in range(101) for d in (40, 41)]
        self.assertTrue(A.h1(self.store(obs))["holds"])   # 1 of 101
        obs = [(d, "NO1", f"s{i}", T0, 1.0 + (d == 41 and i < 1)) for i in range(100) for d in (40, 41)]
        self.assertFalse(A.h1(self.store(obs))["holds"])  # exactly 1 %

    def test_delay_ages(self):
        s = self.store([(1, "NO1", "a", T0, 10), (2, "NO1", "a", T0, 11), (40, "NO1", "a", T0, 12)])
        r = A.delay(s)[0]
        self.assertEqual((r["steps_by_age"], r["within_2_days"]), ({2: 1, 40: 1}, 0.5))

    def test_appeared_disappeared_and_seen_once(self):
        s = A.Store()
        s.add("A75", "NO1", {"a": {T0: (1, 60)}, "c": {T0: (1, 60)}}, D0)
        s.add("A75", "NO1", {"a": {T0: (1, 60)}, "b": {T0: (1, 15)}}, D0 + timedelta(days=1))
        r = {x["series"]: x for x in A.describe(s) if x["zone"] == "NO1"}
        self.assertEqual((r["b"]["appeared"], r["c"]["disappeared"], r["a"]["seen_once"], r["ALL"]["seen_once"]), (1, 1, 0, 2))

    def test_resolution_change_is_counted(self):
        s = A.Store()
        s.add("A75", "NO1", {"a": {T0: (1, 60)}}, D0)
        s.add("A75", "NO1", {"a": {T0: (1, 15)}}, D0 + timedelta(days=1))
        self.assertEqual([x for x in A.describe(s) if x["series"] == "a"][0]["resolution_changed"], 1)


class Days(unittest.TestCase):
    def test_49_of_56_gives_no_extra(self):
        ok = {D0 + timedelta(days=i): i < 49 for i in range(56)}
        self.assertEqual((len(A.select_days(ok, D0)[0]), A.select_days(ok, D0)[1]), (56, 49))

    def test_extra_days_stop_at_49(self):
        ok = {D0 + timedelta(days=i): i < 47 or i >= 56 for i in range(70)}
        self.assertEqual((len(A.select_days(ok, D0)[0]), A.select_days(ok, D0)[1]), (58, 49))

    def test_at_most_14_extra(self):
        self.assertEqual(len(A.select_days({}, D0)[0]), 70)

    def test_day_needs_all_nine_zones(self):
        rows = [{"file": f"A75_{z}_2030-01.xml.gz", "kind": "data"} for z in A.KHEPRI_ZONES]
        self.assertTrue(A.day_ok(rows))
        self.assertFalse(A.day_ok(rows[1:]))
        self.assertFalse(A.day_ok(rows + [{"file": "A75_NO1_2030-02.xml.gz", "kind": "timeout"}]))
        self.assertTrue(A.day_ok(rows + [{"file": "A75_DK1_2030-02.xml.gz", "kind": "no-data"}]))


class Carbon(unittest.TestCase):
    def test_levels(self):
        self.assertEqual([A.level(*x) for x in ((.04, 0), (.05, 0), (.6, 0), (.6, 15.1), (-.6, -1))],
                         ["below visible", "visible", "material", "changes the reading", "material"])

    def whole_run(self, change):
        """Nine zones, two days. Hydro 900 and gas 100, then gas + change in the last retrieval, every hour.

        Known answer: (900*24 + g*490) / (900 + g).
        """
        with tempfile.TemporaryDirectory() as d:
            data = os.path.join(d, "data")
            for day in (0, 1):
                f = os.path.join(data, (D0 + timedelta(days=day)).isoformat())
                os.makedirs(f)
                rows = ["file\tsource\tstarted_utc\tended_utc\tstatus\ttries\tbytes\tsha256\tkind\terror"]
                for z in A.KHEPRI_ZONES:
                    a = xml([(1, 900)], end="2030-01-02T00:00Z").decode()
                    b = xml([(1, 100 + change * day)], end="2030-01-02T00:00Z", psr="B04").decode()
                    ts = b[b.index("<TimeSeries>"):b.index("</GL_")]
                    body = a.replace("</GL_MarketDocument>", ts + "</GL_MarketDocument>").encode()
                    n = f"A75_{z}_2030-01.xml.gz"
                    with gzip.open(os.path.join(f, n), "wb") as fh:
                        fh.write(body)
                    rows.append(f"{n}\tentsoe\t\t\t200\t1\t{len(body)}\t{hashlib.sha256(body).hexdigest()}\tdata\t")
                with open(os.path.join(f, "requests.tsv"), "w") as fh:
                    fh.write("\n".join(rows) + "\n")
            return A.run(data, KHEPRI, D0, os.path.join(d, "out"))

    def test_h2_known_answer_and_fails(self):
        r = self.whole_run(10)
        z = r["H2"]["zones"]["SE3"]
        self.assertAlmostEqual(z["ci_first"], (900 * 24 + 100 * 490) / 1000, 9)
        self.assertAlmostEqual(z["ci_last"], (900 * 24 + 110 * 490) / 1010, 9)
        self.assertEqual((z["hours"], z["level"], r["H2"]["holds"]), (24, "material", False))
        self.assertEqual((r["successful_days"], len(r["missing_days"])), (2, 68))

    def test_h2_holds_without_change(self):
        r = self.whole_run(0)
        self.assertEqual((r["H2"]["holds"], r["H2"]["zones"]["NO1"]["change_g"]), (True, 0.0))

    def test_gap_in_hours_is_not_stretched(self):
        ci = A.load_khepri(KHEPRI)
        s = A.Store()
        for day in (0, 1):
            for n, gas in ((0, 100.0), (50, 900.0)):
                body = xml([(1, 900)], start=H(n).strftime("%Y-%m-%dT%H:%MZ"), end=H(n + 1).strftime("%Y-%m-%dT%H:%MZ"))
                A.feed(s, "A75_NO1_2030-01.xml.gz", body, D0 + timedelta(days=day))
                body = xml([(1, gas)], start=H(n).strftime("%Y-%m-%dT%H:%MZ"), end=H(n + 1).strftime("%Y-%m-%dT%H:%MZ"), psr="B04")
                A.feed(s, "A75_NO1_2030-01.xml.gz", body, D0 + timedelta(days=day))
        z = A.h2(s, ci)["zones"]["NO1"]
        self.assertEqual((z["hours"], z["grid_hours"], z["clean_first"]), (2, 51, 2))
        self.assertAlmostEqual(z["ci_first"], (1800 * 24 + 1000 * 490) / 2800, 9)


if __name__ == "__main__":
    unittest.main()
