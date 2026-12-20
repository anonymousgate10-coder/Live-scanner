"""Καρτέλα «Βάθος»: ό,τι θέλει χρόνο. Μία ενότητα τη φορά, ώστε να μην υπάρχει μεγάλο scroll."""
from __future__ import annotations

from datetime import date, datetime
from itertools import groupby

import streamlit as st

import cot
import data
import texts
import ui
from data import Origin
from fmt import DASH, day, gr, num, signed
from tab_today import event_html
from ui import esc, tip

SECTIONS = ("Ομόλογα & Fed", "COT", "Εβδομάδα", "Κέρδη", "Νέα", "Πηγές")


def _title(text: str, key: str, stamp_html: str = "") -> str:
    return f'<div class="head" style="margin-top:8px"><b style="font-size:20px">{text} {tip(key)}</b>{stamp_html}</div>'


def _list(x) -> list:
    return x if isinstance(x, list) else []


# ---------- Ομόλογα & Fed ----------
def _yields(desk: dict, origin: dict, today: date) -> None:
    y, names = data.section(desk, "yields"), {"3M": "3 μήνες", "2Y": "2 χρόνια", "5Y": "5 χρόνια", "10Y": "10 χρόνια", "30Y": "30 χρόνια"}
    rows = [r for r in _list(y.get("rows")) if isinstance(r, (list, tuple)) and len(r) >= 3]
    head = _title("Αμερικανικά ομόλογα", "yields", ui.when(origin["yields"], today))
    if not rows:
        ui.html(head + '<p class="mute">Δεν υπάρχουν στοιχεία.</p>')
        return
    val = {r[0]: (num(r[1]), num(r[2])) for r in rows}
    body = []
    for k, (a, b) in val.items():
        bp = None if a is None or b is None else round((b - a) * 100)
        say = DASH if bp is None else "σχεδόν αμετάβλητο" if abs(bp) < 3 else "ανεβαίνει" if bp > 0 else "πέφτει"
        body.append([f"<b>{esc(names.get(k, k))}</b>", f"{gr(b)}%", f"{signed(bp, 0)} μ.β.", say])
    a, b = val.get("10Y", (None, None))
    ten = ""
    if a is not None and b is not None:
        bp = round((b - a) * 100)
        ten = ("Το 10ετές ανεβαίνει: πίεση στις μετοχές, κυρίως στο Nasdaq." if bp >= 5 else
               "Το 10ετές πέφτει: στήριξη στις μετοχές." if bp <= -5 else "Το 10ετές είναι σχεδόν σταθερό: δεν επηρεάζει ιδιαίτερα το ES.")
    two = val.get("2Y", (None, None))[1]
    curve = ""
    if two is not None and b is not None:
        sp = round((b - two) * 100)
        mean = ("θετική κλίση: η αγορά δεν τιμολογεί ύφεση" if sp > 10 else "σχεδόν επίπεδη: η αγορά είναι επιφυλακτική για την ανάπτυξη"
                if sp >= -10 else "ανεστραμμένη: η αγορά περιμένει επιβράδυνση")
        curve = f'<p><b>Καμπύλη 2s10s {signed(sp, 0)} μ.β.</b> {tip("2s10s")} {mean}.</p>'
    ui.html(head + f"<p>{ten}</p>" + ui.table([("Διάρκεια", ""), ("Απόδοση", "n"), (f"Από {esc(y.get('from') or DASH)}", "n"), ("Τι κάνει", "")], body)
            + f'<div style="margin-top:12px">{curve}</div>')


def _fed(desk: dict, origin: dict, today: date) -> None:
    f = data.section(desk, "fed")
    nxt = data.section(f, "next")
    probs = [(num(nxt.get(k)), w) for k, w in (("hike", "αύξηση"), ("hold", "καμία αλλαγή"), ("cut", "μείωση"))]
    probs = [(p, w) for p, w in probs if p is not None]
    line = ""
    if probs:
        p, w = max(probs)
        line = f"<p><b>Επόμενη συνεδρίαση {esc(nxt.get('meeting') or DASH)}:</b> η αγορά δίνει {gr(p, 0)}% σε {w}.</p>"
    rows = [[f"<b>{esc(r[0])}</b>", esc(r[1]), esc(r[2])] for r in _list(f.get("rows")) if isinstance(r, (list, tuple)) and len(r) >= 3]
    ui.html(_title("Fed: τι περιμένει η αγορά", "fed", ui.when(origin["fed"], today)) + f"<p>Σημερινό επιτόκιο: <b>{esc(f.get('range') or DASH)}</b></p>" + line
            + (ui.table([("Συνεδρίαση", ""), ("Καμία αλλαγή", ""), ("Πιθανότερο σενάριο", "")], rows) if rows else "")
            + f'<p class="stamp" style="margin-top:10px">{esc(f.get("note"))}</p>')


# ---------- Εβδομάδα ----------
def _week(raw: dict, now: datetime) -> None:
    coming = [e for e in data.calendar(raw) if e.day is None or e.day > now.date()]
    up = data.updated_at(raw)
    ui.html(_title("Ανακοινώσεις από αύριο", "week", ui.when(Origin(up.date() if up else None, "αυτόματη ενημέρωση και Forex Factory"), now.date()))
            + '<p class="mute">Ώρα Ελλάδας. Οι σημερινές είναι στην καρτέλα «Σήμερα».</p>')
    if not coming:
        ui.html("<p>Δεν έχει καταχωρηθεί καμία επόμενη ανακοίνωση.</p>")
    for label, items in groupby(coming, key=lambda e: day(e.day) if e.day else e.day_label or "Χωρίς ημερομηνία"):
        items = list(items)
        hot = any(e.impact == "h" for e in items)
        ui.html(f'<div class="dayhead">{esc(label)}{" <span class=stamp>· μέρα υψηλής επίδρασης</span>" if hot else ""}</div>'
                + "".join(event_html(e, now, passed=False) for e in items))
    if note := raw.get("calendarNote"):
        ui.html(f'<p class="stamp" style="margin-top:14px">Σημείωση της αυτόματης ενημέρωσης: {esc(note)}</p>')


# ---------- Κέρδη ----------
def _earnings(raw: dict, origin: dict, today: date) -> None:
    rows, soon = [r for r in _list(raw.get("earnings")) if isinstance(r, dict)], set(map(str, _list(raw.get("earningsSoon"))))
    body = []
    for i, e in enumerate(rows, 1):
        cap = num(e.get("cap"))
        size = DASH if cap is None else f"${gr(cap / 1000)} τρισ." if cap >= 1000 else f"${gr(cap, 0)} δισ."
        near = ' <span class="badge warn">μέσα σε 14 ημέρες</span>' if str(e.get("t")) in soon else ""
        note = f'<br><small>{esc(e["capNote"])}</small>' if e.get("capNote") else ""
        body.append([f'<b>{i}. {esc(e.get("n") or DASH)}</b> <small>{esc(e.get("t"))}</small>', f'{esc(e.get("next") or DASH)}{near}', esc(e.get("q") or ""),
                     size + note, f'${gr(e.get("p"))}', ui.move(e.get("d1")), ui.move(e.get("d5"))])
    names = [str(e.get("n")) for e in rows if str(e.get("t")) in soon]
    intro = (f"<p><b>Προσοχή τις επόμενες 14 ημέρες:</b> ανακοινώνουν {esc(', '.join(names))}.</p>" if names else
             "<p>Καμία από τις 20 μεγαλύτερες δεν ανακοινώνει μέσα στις επόμενες 14 ημέρες.</p>" if rows else '<p class="mute">Δεν υπάρχουν στοιχεία.</p>')
    ui.html(_title("Κέρδη: οι 20 μεγαλύτερες εταιρείες των ΗΠΑ", "earnings", ui.when(origin["earnings"], today)) + intro
            + (ui.table([("Εταιρεία", ""), ("Επόμενα κέρδη", ""), ("Τρίμηνο", ""), ("Κεφαλαιοποίηση", "n"), ("Τιμή", "n"), ("1 μέρα", "n"), ("5 μέρες", "n")], body) if rows else "")
            + f'<p class="stamp" style="margin-top:10px">{esc(raw.get("earningsSrc"))}</p>')


# ---------- Νέα ----------
def _news(raw: dict, origin: dict, today: date) -> None:
    items = [n for n in _list(raw.get("news")) if isinstance(n, dict)]
    art = []
    for n in items:
        url, src = str(n.get("u") or ""), esc(n.get("s") or DASH)
        link = f'<a href="{esc(url)}" target="_blank" rel="noopener">{src}</a>' if url.startswith("https://") else src
        art.append(f'<article><h4>{esc(n.get("h") or DASH)}</h4><p>{esc(n.get("b"))}</p><span class="stamp">Πηγή: {link}</span></article>')
    ui.html(_title("Τα νέα που κινούν την αγορά", "news", ui.when(origin["news"], today))
            + (f'<div class="news">{"".join(art)}</div>' if art else '<p class="mute">Δεν υπάρχουν νέα.</p>'))


# ---------- Πηγές ----------
def _sources(raw: dict, origin: dict, today: date) -> None:
    names = {"verdict": "Verdict", "vix": "VIX (κλείσιμο)", "ivr": "IV Rank", "scanner": "SPY, QQQ, IWM στο bias", "yields": "Ομόλογα", "cot": "COT",
             "fg": "CNN Fear & Greed", "fed": "Fed (FedWatch)", "calendar": "Ανακοινώσεις", "earnings": "Κέρδη", "news": "Νέα"}
    body = [[f"<b>{n}</b>", ui.when(origin[k], today, data.STALE_COT if k == "cot" else data.STALE_DAYS, short=True),
             "επίσημη πηγή, απευθείας" if origin[k].official else "αυτόματη ενημέρωση (desk_data.json)"] for k, n in names.items()]
    live = [[f"<b>{esc(n)}</b>", "απαντά" if h["ok"] else f'<span class="badge warn">⚠ δεν απαντά ({esc(h["why"])})</span>',
             f"{datetime.fromtimestamp(h['t'], data.ATHENS):%H:%M}"] for n, h in data.health().items()]
    ui.html('<div class="head" style="margin-top:8px"><b style="font-size:20px">Από πού και από πότε είναι κάθε στοιχείο</b></div>'
            + ui.table([("Στοιχείο", ""), ("Ημερομηνία", ""), ("Πώς έρχεται", "")], body)
            + (f'<div class="dayhead">Κατάσταση πηγών</div>{ui.table([("Πηγή", ""), ("Κατάσταση", ""), ("Τελευταίος έλεγχος", "")], live)}' if live else "")
            + (f'<p class="stamp" style="margin-top:14px">Σημείωση της αυτόματης ενημέρωσης: {esc(raw["marketsAsOf"])}</p>' if raw.get("marketsAsOf") else "")
            + '<div class="dayhead">Γρήγορα links</div><div class="links" style="margin-top:8px">'
            + "".join(f'<a href="{u}" target="_blank" rel="noopener">{esc(n)}</a>' for n, u in texts.LINKS) + "</div>")


def render(mode: str) -> None:
    raw = data.load_desk()
    now = datetime.now(data.ATHENS)
    today = now.date()
    desk, origin = data.refresh(raw)
    pick = st.segmented_control("Ενότητα", SECTIONS, default=SECTIONS[0], key="depth", label_visibility="collapsed") or SECTIONS[0]
    if pick == "Ομόλογα & Fed":
        a, b = st.columns(2, gap="large")
        with a:
            _yields(desk, origin, today)
        with b:
            _fed(desk, origin, today)
    elif pick == "COT":
        ui.html(_title("COT: πού είναι τοποθετημένοι οι μεγάλοι", "cot", ui.when(origin["cot"], today, data.STALE_COT)))
        cot.render(mode)
    elif pick == "Εβδομάδα":
        _week(raw, now)
    elif pick == "Κέρδη":
        _earnings(raw, origin, today)
    elif pick == "Νέα":
        _news(raw, origin, today)
    else:
        _sources(raw, origin, today)
