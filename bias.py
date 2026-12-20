"""Bias της αγοράς: 11 παράγοντες, βαθμολογία από −100 (bearish) έως +100 (bullish).

Το μοναδικό σημείο όπου ζουν τα βάρη και τα όρια. Μεταφέρθηκε από το JavaScript του παλιού desk.html
και το tests/test_bias.py επιβεβαιώνει ότι δίνει τα ίδια αποτελέσματα.

Καθαρή λογική: δέχεται ένα dict με τη δομή του desk_data.json, δεν διαβάζει αρχεία και δεν καλεί δίκτυο.
Όταν λείπει ένα στοιχείο, ο παράγοντας παίρνει 0 και σημειώνεται ως ελλιπής.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from fmt import DASH, gr, num, pct, signed, thousands

VIX_LOW, VIX_IDEAL, VIX_GOOD, VIX_OUT = 13, 17, 20, 25

FG_LABELS = {"extreme fear": "ακραίος φόβος", "fear": "φόβος", "neutral": "ουδέτερο",
             "greed": "απληστία", "extreme greed": "ακραία απληστία"}


@dataclass(frozen=True)
class Factor:
    key: str
    name: str
    raw: int            # βαθμός πριν το βάρος
    weight: int
    value: str          # η τιμή, έτοιμη για εμφάνιση
    rule: str           # το όριο με απλά λόγια
    section: str        # ενότητα του JSON, για την ημερομηνία του στοιχείου
    worst: int = 1      # μέγιστη απόλυτη τιμή του βαθμού (2 μόνο για το επίπεδο VIX)
    missing: bool = False

    @property
    def points(self) -> int:
        return self.raw * self.weight


@dataclass(frozen=True)
class Bias:
    score: int
    label: str
    total: int
    maximum: int
    factors: tuple[Factor, ...]

    @property
    def missing(self) -> list[str]:
        return [f.name for f in self.factors if f.missing]


def js_round(x: float) -> int:
    """Math.round της JavaScript: τα .5 πάνε προς τα πάνω (η round της Python πάει στον ζυγό)."""
    low = math.floor(x)
    return low + 1 if x - low >= 0.5 else low


def label_for(score: int) -> str:
    if score >= 40:
        return "Bullish"
    if score >= 15:
        return "Ήπια bullish"
    if score > -15:
        return "Ουδέτερο / μικτό"
    if score > -40:
        return "Ήπια bearish"
    return "Bearish"


def _dict(x) -> dict:
    return x if isinstance(x, dict) else {}


def _row(desk: dict, ticker: str) -> dict:
    rows = desk.get("scanner")
    return next((r for r in rows if isinstance(r, dict) and r.get("t") == ticker), {}) if isinstance(rows, list) else {}


def ten_year(desk: dict) -> tuple[float | None, float | None]:
    """(πριν 5 εργάσιμες, τελευταία) απόδοση 10ετούς."""
    rows = _dict(desk.get("yields")).get("rows")
    for r in rows if isinstance(rows, list) else []:
        if isinstance(r, (list, tuple)) and len(r) >= 3 and r[0] == "10Y":
            return num(r[1]), num(r[2])
    return None, None


def _trend(r: dict) -> tuple[int, str, bool]:
    p, m50, m200 = num(r.get("p")), num(r.get("ma50")), num(r.get("ma200"))
    if not p or not m200:
        return 0, DASH, True
    above50 = p > m50 if m50 else None
    above200 = p > m200
    text = f"{gr(p)} · 50DMA {gr(m50) if m50 else DASH} · 200DMA {gr(m200)}"
    if above200 and above50 is not False:
        return 1, text, False
    if not above200 and above50 is not True:
        return -1, text, False
    return 0, text, False


def compute(desk: dict) -> Bias:
    vix_d, fed, cot = _dict(desk.get("vix")), _dict(_dict(desk.get("fed")).get("next")), _dict(desk.get("cot"))
    fg, ivr = _dict(desk.get("fg")), _dict(desk.get("ivr"))
    out: list[Factor] = []

    for key, name, ticker, weight, rule in (
        ("spy", "Τάση S&P 500 (SPY)", "SPY", 2, "Πάνω από 50 και 200DMA +1 · κάτω και από τους δύο −1 · ανάμεσα 0"),
        ("qqq", "Τάση Nasdaq 100 (QQQ)", "QQQ", 1, "Πάνω από 50 και 200DMA +1 · κάτω και από τους δύο −1 · ανάμεσα 0"),
        ("iwm", "Small caps (IWM): συμμετοχή", "IWM", 1, "Πάνω από 50 και 200DMA +1 · κάτω και από τους δύο −1 · ανάμεσα 0"),
    ):
        raw, text, missing = _trend(_row(desk, ticker))
        out.append(Factor(key, name, raw, weight, text, rule, "scanner", missing=missing))

    vix = num(vix_d.get("last"))
    raw = 0 if vix is None else 1 if vix < VIX_IDEAL else 0 if vix < VIX_GOOD else -1 if vix < VIX_OUT else -2
    out.append(Factor("vix", "Επίπεδο VIX", raw, 1, gr(vix), "Κάτω από 17 +1 · 17–20 0 · 20–25 −1 · πάνω από 25 −2",
                      "vix", worst=2, missing=vix is None))

    v = num(ivr.get("value"))
    text = DASH
    if v is not None:
        text = f"{js_round(v)}/100"
        if num(ivr.get("prev5")) is not None:
            text += f" (πριν 5 ημέρες {js_round(num(ivr['prev5']))})"
        text += f" · εύρος έτους {gr(ivr.get('lo'))}–{gr(ivr.get('hi'))}"
    out.append(Factor("ivr", "IV Rank του VIX (1 έτος)", 0 if v is None else 1 if v <= 30 else 0 if v <= 60 else -1, 1,
                      text, "Έως 30 +1 · 30–60 0 · πάνω από 60 −1", "ivr", missing=v is None))

    prev = num(vix_d.get("prev5"))
    chg = (vix / prev - 1) * 100 if prev and vix is not None else None
    out.append(Factor("vix5", "Τάση VIX 5 ημερών", 0 if chg is None else 1 if chg < -10 else -1 if chg > 10 else 0, 1,
                      DASH if chg is None else f"{pct(chg, 1)} (από {gr(prev)})",
                      "Πτώση πάνω από 10% +1 · άνοδος πάνω από 10% −1", "vix", missing=chg is None))

    y0, y1 = ten_year(desk)
    bp = js_round((y1 - y0) * 100) if y0 is not None and y1 is not None else None
    out.append(Factor("ten", "Απόδοση 10ετούς (5 ημέρες)", 0 if bp is None else 1 if bp <= -5 else -1 if bp >= 5 else 0, 1,
                      DASH if bp is None else f"{gr(y1)}% ({signed(bp, 0)} μ.β.)",
                      "Πτώση 5+ μ.β. +1 · άνοδος 5+ μ.β. −1", "yields", missing=bp is None))

    hike, cut = num(fed.get("hike")), num(fed.get("cut"))
    none = hike is None and cut is None
    raw = -1 if (hike or 0) >= 60 else 1 if (cut or 0) >= 60 else 0
    out.append(Factor("fed", "Fed: επόμενη συνεδρίαση", raw, 1,
                      DASH if none else f"Αύξηση {gr(hike, 1)}% · μείωση {gr(cut, 1)}% ({fed.get('meeting') or DASH})",
                      "Πιθανότητα αύξησης 60%+ −1 · μείωσης 60%+ +1", "fed", missing=none))

    s = num(fg.get("score"))
    text = DASH
    if s is not None:
        rating = fg.get("rating") or ""
        text = f"{js_round(s)} · {FG_LABELS.get(rating, rating) or DASH}"
        if num(fg.get("prev_week")) is not None:
            text += f" (πριν 1 εβδομάδα {js_round(num(fg['prev_week']))})"
    raw = 0 if s is None else -1 if s <= 45 else 0 if s < 55 else 1 if s <= 75 else 0
    out.append(Factor("fg", "CNN Fear & Greed", raw, 1, text,
                      "Έως 45 −1 · 45–55 0 · 55–75 +1 · πάνω από 75 0", "fg", missing=s is None))

    c = num(cot.get("lev_chg"))
    text = DASH
    if num(cot.get("lev_net")) is not None:
        idx = num(cot.get("lev_idx"))
        crowd = "" if idx is None else " (συνωστισμός long)" if idx >= 90 else " (συνωστισμός short)" if idx <= 10 else ""
        text = f"Net {thousands(cot['lev_net'])} · εβδομάδα {thousands(c)} · index {gr(idx, 0)}/100{crowd}"
    out.append(Factor("cot", "COT: leveraged funds", 0 if c is None else 1 if c >= 20000 else -1 if c <= -20000 else 0, 1,
                      text, "Εβδομαδιαία αλλαγή +20K και πάνω +1 · −20K και κάτω −1", "cot", missing=c is None))

    m = num(_row(desk, "SPY").get("m1"))
    out.append(Factor("mom", "Momentum 1 μήνα (SPY)", 0 if m is None else 1 if m > 2 else -1 if m < -2 else 0, 1,
                      pct(m), "Πάνω από +2% +1 · κάτω από −2% −1", "scanner", missing=m is None))

    total = sum(f.points for f in out)
    maximum = sum(f.worst * f.weight for f in out)
    score = js_round(total / maximum * 100)
    return Bias(score, label_for(score), total, maximum, tuple(out))


def vix_ivr_reading(vix: float | None, ivr: dict | None) -> str:
    """Μία πρόταση που συνδυάζει το επίπεδο του VIX με τη θέση του στο εύρος του έτους."""
    ivr = _dict(ivr)
    v, prev = num(ivr.get("value")), num(ivr.get("prev5"))
    if v is None or vix is None:
        return ""
    high = v >= 50
    if vix >= VIX_OUT:
        text = "VIX πάνω από 25: εκτός αγοράς, ό,τι κι αν δείχνει το IV Rank."
    elif vix >= VIX_GOOD:
        text = ("VIX πάνω από 20 και ψηλά στο εύρος της χρονιάς: μόνο grade-A με μειωμένο ρίσκο." if high else
                "VIX πάνω από 20, αλλά στο κάτω μισό του εύρους της χρονιάς: προσοχή, χωρίς ακραίο φόβο.")
    else:
        text = ("Χαμηλό VIX, αλλά ψηλά για τα δεδομένα της χρονιάς: πρόσεχε αλλαγή κλίματος." if high else
                "Ήρεμη αγορά, απόλυτα και σε σχέση με τη χρονιά: καλό περιβάλλον για trend following.")
    if prev is not None:
        if v < prev - 5:
            text += " Το IV Rank πέφτει: η μεταβλητότητα υποχωρεί."
        elif v > prev + 5:
            text += " Το IV Rank ανεβαίνει: η μεταβλητότητα φουσκώνει."
    return text


if __name__ == "__main__":
    # python bias.py [desk_data.json]: το bias όπως το βγάζει το app από το JSON, χωρίς τις επίσημες πηγές.
    import json
    import sys

    b = compute(json.load(open(sys.argv[1] if len(sys.argv) > 1 else "desk_data.json", encoding="utf-8")))
    print(f"Bias {b.score:+d} ({b.label}), {b.total}/{b.maximum}")
    for f in b.factors:
        print(f"  {f.points:+d}  {f.name}: {f.value}{'  [λείπει]' if f.missing else ''}")
