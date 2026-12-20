"""Επιβεβαιώνει ότι το bias.py δίνει το ίδιο αποτέλεσμα με το παλιό JavaScript του desk.html.

Τρέχει με:  python -m unittest discover tests
Τα αναμενόμενα αποτελέσματα βγήκαν από το tests/legacy/old_bias.js (ο παλιός κώδικας αυτούσιος)
πάνω σε όλα τα desk_data.json του ιστορικού και σε τιμές ακριβώς πάνω στα όρια."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import bias  # noqa: E402

CASES = json.loads((ROOT / "tests" / "fixtures" / "bias_cases.json").read_text(encoding="utf-8"))


class SameAsOldJavaScript(unittest.TestCase):
    def test_all_cases(self):
        for c in CASES:
            with self.subTest(c["name"]):
                b, e = bias.compute(c["desk"]), c["expected"]
                self.assertEqual([f.points for f in b.factors], e["points"])
                self.assertEqual((b.score, b.label, b.total, b.maximum), (e["score"], e["label"], e["total"], e["max"]))
                self.assertEqual(bias.vix_ivr_reading(c["desk"]["vix"]["last"], c["desk"].get("ivr")), e["reading"])

    def test_desk_of_18_december(self):
        c = next(c for c in CASES if c["name"].startswith("2026-12-18"))
        b = bias.compute(c["desk"])
        self.assertEqual((b.score, b.label, len(b.factors)), (-54, "Bearish", 11))


class Robust(unittest.TestCase):
    def test_current_file(self):
        b = bias.compute(json.loads((ROOT / "desk_data.json").read_text(encoding="utf-8")))
        self.assertEqual(len(b.factors), 11)
        self.assertTrue(-100 <= b.score <= 100)

    def test_missing_fields_score_zero(self):
        for desk in ({}, {"vix": None, "scanner": None, "yields": {"rows": None}, "fed": "x", "cot": [], "fg": 3},
                     {"vix": {"last": "—"}, "scanner": [None, {"t": "SPY"}], "yields": {"rows": [["10Y"]]}}):
            b = bias.compute(desk)
            self.assertEqual((b.score, len(b.missing)), (0, 11))

    def test_js_round(self):
        self.assertEqual([bias.js_round(x) for x in (2.5, -2.5, -53.846, 0.49999999999999994)], [3, -2, -54, 0])


if __name__ == "__main__":
    unittest.main()
