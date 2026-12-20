"""Μορφοποίηση αριθμών και ημερομηνιών στα ελληνικά (1.234,56)."""
from __future__ import annotations

import math
from datetime import date, datetime

DAYS = ("Δευ", "Τρί", "Τετ", "Πέμ", "Παρ", "Σάβ", "Κυρ")
DAYS_FULL = ("Δευτέρα", "Τρίτη", "Τετάρτη", "Πέμπτη", "Παρασκευή", "Σάββατο", "Κυριακή")
MONTHS = ("Ιανουαρίου", "Φεβρουαρίου", "Μαρτίου", "Απριλίου", "Μαΐου", "Ιουνίου", "Ιουλίου",
          "Αυγούστου", "Σεπτεμβρίου", "Οκτωβρίου", "Νοεμβρίου", "Δεκεμβρίου")
DASH = "—"


def num(x) -> float | None:
    """Αριθμός ή None. Δέχεται ό,τι μπορεί να γράψει το JSON χωρίς να σπάει."""
    if x is None or isinstance(x, bool):
        return None
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def gr(x, d: int = 2) -> str:
    v = num(x)
    if v is None:
        return DASH
    s = f"{abs(v):,.{d}f}".translate(str.maketrans(",.", ".,"))
    return ("−" if v < 0 and any(c in "123456789" for c in s) else "") + s


def signed(x, d: int = 2, unit: str = "") -> str:
    v = num(x)
    if v is None:
        return DASH
    s = gr(v, d)
    return ("+" if v > 0 and any(c in "123456789" for c in s) else "") + s + unit


def pct(x, d: int = 2) -> str:
    return signed(x, d, "%")


def thousands(x, d: int = 1) -> str:
    """−176.284 → −176,3K"""
    v = num(x)
    return DASH if v is None else signed(v / 1000, d, "K")


def day(d: date | datetime | None, year: bool = False) -> str:
    """Παρ 18/12"""
    if d is None:
        return DASH
    return f"{DAYS[d.weekday()]} {d.day}/{d.month}" + (f"/{d.year}" if year else "")


def stamp(d: date | datetime | None) -> str:
    """18/12 16:10 για στιγμή, 18/12 για ημέρα"""
    if d is None:
        return DASH
    return f"{d:%d/%m %H:%M}" if isinstance(d, datetime) else f"{d:%d/%m}"
