"""Η σελίδα φορτώνει χωρίς σφάλμα με ελλιπές ή χαλασμένο JSON και χωρίς καμία πηγή δικτύου.

Κάθε σενάριο τρέχει όλες τις καρτέλες και όλες τις ενότητες του «Βάθους» μέσα στο Streamlit (AppTest)."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

SCRIPT = f"""
import sys
sys.path.insert(0, {str(ROOT)!r})
import os
from datetime import datetime
import streamlit as st
import cot, data, tab_depth, tab_markets, tab_today, ui
orig = sys.modules.setdefault("_win_orig", type(sys)("_win_orig"))   # τα modules μένουν φορτωμένα ανάμεσα στα σενάρια
if not hasattr(orig, "now"):
    orig.now, orig.attempt, orig.quotes, orig.fetch, orig.load = tab_today._now, data.attempt, data.quotes, cot.fetch_cot, cot.load_sp
def broken(*a, **k):
    raise ConnectionError("χωρίς δίκτυο")
off = bool(os.environ.get("WIN_OFFLINE"))
data.attempt = (lambda *a, **k: None) if off else orig.attempt
data.quotes = (lambda *a, **k: {{}}) if off else orig.quotes
cot.fetch_cot, cot.load_sp = (broken, broken) if off else (orig.fetch, orig.load)
tab_today._now = (lambda: datetime.fromisoformat(os.environ["WIN_NOW"])) if os.environ.get("WIN_NOW") else orig.now
ui.css("dark")
tab_today.render("dark")
tab_markets.render("light")
raw = data.load_desk(); desk, origin = data.refresh(raw); now = tab_today._now(); today = now.date()
tab_depth._yields(desk, origin, today); tab_depth._fed(desk, origin, today); tab_depth._week(raw, now)
tab_depth._earnings(raw, origin, today); tab_depth._news(raw, origin, today); tab_depth._sources(raw, origin, today)
cot.render("dark")
"""

FULL = json.loads((ROOT / "tests" / "fixtures" / "desk_2026-12-18.json").read_text(encoding="utf-8"))
BROKEN = {"updated": 5, "verdict": "x", "vix": {"last": "όχι αριθμός", "series": [[1], None]}, "scanner": [None, {"t": "SPY", "p": None}],
          "yields": {"rows": [["10Y", None, "x"]]}, "fed": {"next": None, "rows": [[1]]}, "calendar": [{"iso": "2026-13-40", "items": [[None, None]]}],
          "earnings": [{"cap": "x"}], "earningsSoon": None, "news": [{"u": "javascript:alert(1)", "h": "<b>x</b>"}], "cot": "x", "fg": [], "ivr": {"value": None}}


class Loads(unittest.TestCase):
    def run_app(self, desk, offline: bool, now: str | None = None) -> AppTest:
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
            f.write(desk if isinstance(desk, str) else json.dumps(desk, ensure_ascii=False))
        env = {"DESK_DATA": f.name, "WIN_OFFLINE": "1" if offline else "", "WIN_NOW": now or ""}
        old = {k: os.environ.get(k) for k in env}
        os.environ.update(env)
        try:
            at = AppTest.from_string(SCRIPT, default_timeout=90).run()
        finally:
            for k, v in old.items():
                os.environ.pop(k) if v is None else os.environ.__setitem__(k, v)
            os.unlink(f.name)
        self.assertFalse(at.exception, [e.message for e in at.exception])
        return at

    def html(self, at: AppTest) -> str:
        return " ".join(h.proto.body for h in at.get("html"))

    def test_offline_scenarios(self):
        for name, desk in (("πλήρες", FULL), ("άδειο", {}), ("χαλασμένο", BROKEN), ("όχι JSON", "{όχι json"), ("λίστα", [])):
            with self.subTest(name):
                text = self.html(self.run_app(desk, offline=True))
                self.assertIn("Bias της αγοράς", text)
                self.assertNotIn("<b>x</b>", text)              # το κείμενο του JSON δεν περνάει ως HTML
                self.assertNotIn("javascript:", text)

    def test_offline_full_keeps_json_values(self):
        text = self.html(self.run_app(FULL, offline=True))
        self.assertIn("−54", text)                            # χωρίς πηγές μένει το bias του JSON
        self.assertIn("παλιό", text)

    def test_events_of_the_day(self):
        text = self.html(self.run_app(FULL, offline=True, now="2026-12-18T16:00:00+02:00"))
        self.assertIn("Τριμηνιαία λήξη παραγώγων", text)
        self.assertIn("σε 30′", text)                         # quad witching 16:30
        self.assertIn("ανακοίνωση υψηλής επίδρασης", text)
        self.assertIn("+25 μ.β. στο 1,50%", text)              # πραγματική τιμή της BoJ
        self.assertNotIn("Γράφτηκε", text)                    # verdict της ίδιας μέρας: καμία προειδοποίηση


if __name__ == "__main__":
    unittest.main()
