"""Καρτέλα «Αγορές»: TradingView Market Overview και ο ένας, ενιαίος scanner."""
from __future__ import annotations

from datetime import datetime

import streamlit as st

import data
import texts
import tv_widgets as tv
import ui
from fmt import day, gr, num
from ui import esc, tip

GROUPS = {"ΗΠΑ": "ΗΠΑ", "Ευρώπη": "Ευρώπη", "Ασία": "Ασία", "Εμπορεύματα": "Δολάριο, εμπορεύματα και Bitcoin"}
HEAD = [("Αγορά", ""), ("Τι βλέπω", ""), ("Τιμή", "n"), ("1 μέρα", "n"), ("5 μέρες", "n"), ("1 μήνας", "n"),
        (f"Από 200DMA {tip('ma200', right=True)}", "n"), ("Πότε", "")]


def reading(d1: float | None, vs200: float | None) -> str:
    """Δύο στοιχεία με λόγια: τι έκανε σήμερα και πού βρίσκεται στη μεγάλη εικόνα."""
    today = texts.move_words(d1)
    if vs200 is None:
        return today[0].upper() + today[1:]
    trend = "ακριβώς στον 200DMA" if abs(vs200) < 0.3 else "μακροπρόθεσμη τάση ανοδική" if vs200 > 0 else "μακροπρόθεσμη τάση καθοδική"
    return f"{today[0].upper()}{today[1:]}, {trend}"


def _from_desk(desk: dict, etf: str | None) -> dict | None:
    r = next((r for r in data.rows(desk, "scanner") if isinstance(r, dict) and r.get("t") == etf), None) if etf else None
    return r if r and num(r.get("p")) else None


def _summary(moves: list[float], above: list[bool]) -> str:
    if not moves:
        return ""
    up = sum(m > 0.2 for m in moves)
    down = sum(m < -0.2 for m in moves)
    side = "Οι περισσότεροι δείκτες ανεβαίνουν" if up > len(moves) * .6 else "Οι περισσότεροι δείκτες πέφτουν" if down > len(moves) * .6 else "Μικτή εικόνα"
    return f"<p><b>{side}:</b> {up} πάνω, {down} κάτω, {len(moves) - up - down} αμετάβλητοι. Πάνω από τον 200DMA βρίσκονται {sum(above)} από {len(above)}.</p>"


def render(mode: str) -> None:
    tv.market_overview(mode)
    desk = data.load_desk()
    ui.html(f'<div class="head" style="margin-top:10px"><b style="font-size:20px">Scanner αγορών {tip("scanner")}</b></div>')
    pick = st.segmented_control("Περιοχή", ["Όλες", *GROUPS], default="Όλες", key="region", label_visibility="collapsed") or "Όλες"

    @st.fragment(run_every=data.REFRESH)
    def scanner() -> None:
        now = datetime.now(data.ATHENS)
        q = data.quotes(tuple(data.MARKETS), now, wait=8)
        closed = data.desk_dates(desk).get("scanner")
        body, old, moves, above, missing = [], set(), [], [], 0
        for region, title in GROUPS.items():
            if pick not in ("Όλες", region):
                continue
            body.append(title)
            for t, (name, r, etf) in data.MARKETS.items():
                if r != region:
                    continue
                x, sub = q.get(t), ""
                if x:
                    price, d1, d5, m1, vs200, when = x.price, x.d1, x.d5, x.m1, x.vs200, x.when
                    at = x.at
                elif row := _from_desk(desk, etf):
                    ma = num(row.get("ma200"))
                    price, d1, d5, m1 = (num(row.get(k)) for k in ("p", "d1", "d5", "m1"))
                    vs200 = (price / ma - 1) * 100 if ma else None
                    when, at, sub = f"Κλείσιμο {day(closed)}", closed, f"μέσω του ETF {etf}"
                    missing += 1
                else:
                    price = d1 = d5 = m1 = vs200 = at = None
                    when = "χωρίς τιμή"
                    missing += 1
                if at is None or data.is_stale(at, now.date()):
                    old.add(len(body))
                if region != "Εμπορεύματα" and d1 is not None:
                    moves.append(d1)
                    if vs200 is not None:
                        above.append(vs200 > 0)
                dec = 4 if t == "EURUSD=X" else 2
                body.append([f"<b>{esc(name)}</b>" + (f"<br><small>{esc(sub)}</small>" if sub else ""), esc(reading(d1, vs200)),
                             gr(price, dec), ui.move(d1), ui.move(d5), ui.move(m1), ui.move(vs200),
                             f'<span class="{"up" if x and x.live else "stamp"}">{esc(when)}</span>'])
        note = ""
        if missing:
            note = (f'<div class="note">⚠ Το Yahoo δεν έδωσε τιμή για {missing} αγορές. Όπου υπάρχει, φαίνεται το αντίστοιχο ETF από την πρωινή '
                    "ενημέρωση: άλλη τιμή από τον δείκτη, ίδια περίπου μεταβολή.</div>")
        ui.html(_summary(moves, above) + note + ui.table(HEAD, body, old)
                + '<p class="stamp" style="margin-top:10px">Yahoo Finance, ανανέωση κάθε λεπτό, καθυστέρηση έως ~15 λεπτά. «Live» γράφει μόνο όταν η τιμή '
                  "είναι των τελευταίων λεπτών, αλλιώς βλέπεις από πότε είναι.</p>")
    scanner()
