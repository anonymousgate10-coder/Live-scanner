"""Φρεσκάδα, ημερομηνίες, live τιμές και συγχώνευση ανακοινώσεων, χωρίς δίκτυο."""
import sys
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cot  # noqa: E402
import data  # noqa: E402
import events  # noqa: E402

A = data.ATHENS
at = lambda *x: datetime(*x, tzinfo=A)


def bars(*pairs):
    return pd.Series([p for _, p in pairs], index=pd.DatetimeIndex([pd.Timestamp(t).tz_convert("UTC") for t, _ in pairs]))


def days(end: date, values):
    d, out = end, []
    for v in reversed(values):
        while d.weekday() >= 5:
            d -= timedelta(1)
        out.append((d, v))
        d -= timedelta(1)
    return pd.Series([v for _, v in reversed(out)], index=pd.DatetimeIndex([x for x, _ in reversed(out)]))


class Freshness(unittest.TestCase):
    def test_business_age(self):
        sunday = date(2026, 12, 20)
        self.assertEqual([data.age(d, sunday) for d in (date(2026, 12, 18), date(2026, 12, 17), date(2026, 12, 4))], [0, 1, 10])
        self.assertTrue(data.is_stale(None, sunday))
        self.assertFalse(data.is_stale(date(2026, 12, 15), sunday))
        self.assertTrue(data.is_stale(date(2026, 12, 14), sunday))

    def test_desk_text_dates(self):
        desk = {"updated": "Παρασκευή 18 Δεκεμβρίου 2026, 16:10 ώρα Ελλάδας", "fed": {"src": "CME FedWatch (τιμές 29/11· όχι 7–18/12)"},
                "vix": {"date": "17/12"}, "cot": {"date": "08/12"}}
        self.assertEqual(data.updated_at(desk), at(2026, 12, 18, 16, 10))
        d = data.desk_dates(desk)
        self.assertEqual((d["fed"], d["vix"], d["cot"], d["fg"]), (date(2026, 11, 29), date(2026, 12, 17), date(2026, 12, 8), None))
        desk |= {"updatedISO": "2026-12-21T16:00:00+02:00", "asOf": {"vix": "2026-12-18", "fg": "άκυρο"}}
        self.assertEqual((data.updated_at(desk), data.desk_dates(desk)["vix"]), (at(2026, 12, 21, 16, 0), date(2026, 12, 18)))

    def test_year_rolls_back_in_january(self):
        self.assertEqual(data.short_date("30/12", date(2027, 1, 4)), date(2026, 12, 30))


class Session(unittest.TestCase):
    def test_market_status(self):
        for now, want in ((at(2026, 12, 20, 21, 0), (False, "Νέα Υόρκη κλειστή, ανοίγει Δευ 21/12 16:30")),
                          (at(2026, 12, 21, 16, 45), (True, "Νέα Υόρκη ανοιχτή ως 23:00")),
                          (at(2026, 12, 24, 17, 0), (True, "Νέα Υόρκη ανοιχτή ως 20:00 (νωρίτερα λόγω αργίας)")),
                          (at(2026, 12, 25, 17, 0), (False, "Νέα Υόρκη κλειστή, ανοίγει Δευ 28/12 16:30"))):
            self.assertEqual(data.market_status(now), want)


class Quotes(unittest.TestCase):
    daily = days(date(2026, 12, 18), [100.0] * 200 + [110.0])

    def test_weekend_is_never_live(self):
        q = data.make_quote("ES=F", self.daily, bars((at(2026, 12, 18, 23, 55), 110.5)), at(2026, 12, 20, 21, 0))
        self.assertFalse(q.live)
        self.assertEqual(q.when, "Κλείσιμο Παρ 18/12")
        self.assertEqual(q.price, 110.0)            # επίσημο κλείσιμο, όχι το τελευταίο 5λεπτο
        self.assertAlmostEqual(q.d1, 10.0)

    def test_sunday_night_futures_compare_with_friday(self):
        q = data.make_quote("ES=F", self.daily, bars((at(2026, 12, 21, 1, 30), 112.2)), at(2026, 12, 21, 1, 45))
        self.assertTrue(q.live)
        self.assertAlmostEqual(q.d1, 2.0)

    def test_live_then_old(self):
        b = bars((at(2026, 12, 21, 17, 0), 111.0))
        self.assertEqual(data.make_quote("^VIX", self.daily, b, at(2026, 12, 21, 17, 20)).when, "Live 17:00")
        self.assertEqual(data.make_quote("^VIX", self.daily, b, at(2026, 12, 21, 18, 0)).when, "Δευ 21/12 17:00, όχι live")

    def test_only_daily_or_nothing(self):
        none = pd.Series(dtype=float)
        self.assertEqual(data.make_quote("^GSPC", self.daily, none, at(2026, 12, 20, 21, 0)).when, "Κλείσιμο Παρ 18/12")
        self.assertIsNone(data.make_quote("^GSPC", none, none, at(2026, 12, 20, 21, 0)))


class Calendar(unittest.TestCase):
    desk = {"calendar": [{"d": "Τετ 23/12", "iso": "2026-12-23", "items": [
        ["15:30", "Νέες αιτήσεις ανεργίας · Πραγματικό: 221K", "225K", "230K", "m", "DOL"], ["15:30"], None]},
        {"d": "Επόμενη εβδομάδα", "items": [["Δευ 28/12 17:00", "ISM", "", "", "m", ""]]}]}
    ff = [{"title": "Core PCE Price Index m/m", "country": "USD", "date": "2026-12-23T08:30:00-05:00", "impact": "High", "forecast": "0.2%", "previous": "0.3%"},
          {"title": "Unemployment Claims", "country": "USD", "date": "2026-12-23T08:30:00-05:00", "impact": "Medium", "forecast": "", "previous": ""},
          {"title": "GDP m/m", "country": "GBP", "date": "2026-12-23T02:00:00-05:00", "impact": "High", "forecast": "", "previous": ""}]

    def test_merge_adds_only_what_is_missing(self):
        got = events.merge(events.from_desk(self.desk, date(2026, 12, 21)), events.from_forex_factory(self.ff))
        self.assertEqual([(e.title, e.actual, e.added) for e in got],
                         [("Core PCE: πυρήνας πληθωρισμού (μήνας)", "", True), ("Νέες αιτήσεις ανεργίας", "221K", False), ("ISM", "", False)])
        self.assertEqual(got[0].at, at(2026, 12, 23, 15, 30))
        self.assertEqual(got[2].at, at(2026, 12, 28, 17, 0))

    def test_garbage(self):
        for bad in ({}, {"calendar": None}, {"calendar": [None, {"items": 3}, {"iso": 5, "items": [["", ""]]}]}):
            events.from_desk(bad)
        self.assertEqual(events.from_forex_factory({"error": 1}), [])

    def test_countdown(self):
        now = at(2026, 12, 21, 15, 0)
        self.assertEqual([events.countdown(now + timedelta(minutes=m), now) for m in (-5, 0, 42, 90, 1500)],
                         ["βγήκε", "τώρα", "σε 42′", "σε 1 ώρ. 30′", "σε 1 μέρα και 1 ώρ."])


class Cot(unittest.TestCase):
    def test_week_ago_skips_the_two_day_gap(self):
        f = lambda *d: cot.week_ago(pd.Series(pd.to_datetime(list(d))))
        self.assertEqual(f("2026-12-01", "2026-12-08", "2026-12-14", "2026-12-16"), 1)
        self.assertEqual(f("2026-11-24", "2026-12-01", "2026-12-08"), 1)


if __name__ == "__main__":
    unittest.main()
