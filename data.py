"""Δεδομένα: το desk_data.json, οι επίσημες πηγές που το συμπληρώνουν και η φρεσκάδα κάθε στοιχείου.

Κανόνας: αν μια επίσημη πηγή έχει ίδια ή νεότερη ημερομηνία από το JSON, κερδίζει η πηγή. Αλλιώς μένει το JSON.
Καμία πηγή δεν χρειάζεται API key. Όταν μια πηγή δεν απαντά, το app συνεχίζει με ό,τι έχει και το λέει.
  VIX, IV Rank   Cboe (VIX_History.csv)
  Ομόλογα        U.S. Treasury (Daily Par Yield Curve, CSV)
  COT            CFTC (cot.py)
  Ανακοινώσεις   Forex Factory, μόνο όσες λείπουν από το JSON
  Live τιμές     Yahoo Finance (yfinance), καθυστέρηση έως ~15 λεπτά
"""
from __future__ import annotations

import csv
import io
import json
import os
import re
import threading
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import requests
import streamlit as st
import yfinance as yf
from pandas.tseries.holiday import (AbstractHolidayCalendar, GoodFriday, Holiday, USLaborDay, USMartinLutherKingJr,
                                    USMemorialDay, USPresidentsDay, USThanksgivingDay, nearest_workday, sunday_to_monday)

import cot
import events
from fmt import MONTHS, day as day_text

HERE = Path(__file__).parent
ATHENS, NY = ZoneInfo("Europe/Athens"), ZoneInfo("America/New_York")
HEADERS = {"User-Agent": "win-dashboard/1.0 (python-requests)"}
REFRESH = 60            # δευτερόλεπτα, για τις live τιμές
LIVE_MINUTES = 25       # 5λεπτο κερί + έως ~15' καθυστέρηση του Yahoo
STALE_DAYS = 3          # εργάσιμες, πάνω από αυτό το στοιχείο θεωρείται παλιό
STALE_COT = 9           # το COT μετράει Τρίτη και βγαίνει Παρασκευή: ως την επόμενη αναφορά περνάνε ~8 εργάσιμες

FUTURES = {"ES=F": ("ES", "S&P 500"), "NQ=F": ("NQ", "Nasdaq 100"), "YM=F": ("YM", "Dow Jones"), "RTY=F": ("RTY", "Russell 2000")}
TODAY_TICKERS = ("^VIX", *FUTURES)

# ticker Yahoo: (όνομα, περιοχή, ETF του JSON που το αντικαθιστά όταν λείπει το Yahoo)
MARKETS = {
    "^GSPC": ("S&P 500", "ΗΠΑ", "SPY"), "^NDX": ("Nasdaq 100", "ΗΠΑ", "QQQ"),
    "^DJI": ("Dow Jones", "ΗΠΑ", "DIA"), "^RUT": ("Russell 2000", "ΗΠΑ", "IWM"),
    "^STOXX50E": ("Euro Stoxx 50", "Ευρώπη", "FEZ"), "^GDAXI": ("DAX (Γερμανία)", "Ευρώπη", "EWG"),
    "^FTSE": ("FTSE 100 (Βρετανία)", "Ευρώπη", "EWU"), "^FCHI": ("CAC 40 (Γαλλία)", "Ευρώπη", "EWQ"),
    "^N225": ("Nikkei 225 (Ιαπωνία)", "Ασία", "EWJ"), "^HSI": ("Hang Seng (Χονγκ Κονγκ)", "Ασία", "EWH"),
    "000001.SS": ("Shanghai (Κίνα)", "Ασία", "FXI"), "^KS11": ("KOSPI (Κορέα)", "Ασία", "EWY"),
    "DX-Y.NYB": ("Δολάριο (DXY)", "Εμπορεύματα", None), "EURUSD=X": ("EUR/USD", "Εμπορεύματα", None),
    "CL=F": ("Πετρέλαιο WTI", "Εμπορεύματα", "USO"), "GC=F": ("Χρυσός", "Εμπορεύματα", "GLD"),
    "SI=F": ("Ασήμι", "Εμπορεύματα", "SLV"), "BTC-USD": ("Bitcoin", "Εμπορεύματα", "IBIT"),
}
_ZONES = {"^STOXX50E": "Europe/Berlin", "^GDAXI": "Europe/Berlin", "^FTSE": "Europe/London", "^FCHI": "Europe/Paris",
          "^N225": "Asia/Tokyo", "^HSI": "Asia/Hong_Kong", "000001.SS": "Asia/Shanghai", "^KS11": "Asia/Seoul",
          "BTC-USD": "UTC", "EURUSD=X": "Europe/London"}
YIELDS = {"3 Mo": "3M", "2 Yr": "2Y", "5 Yr": "5Y", "10 Yr": "10Y", "30 Yr": "30Y"}


# ---------- Ημερολόγιο NYSE ----------
class _NYSE(AbstractHolidayCalendar):
    rules = [Holiday("New Year", month=1, day=1, observance=sunday_to_monday), USMartinLutherKingJr, USPresidentsDay,
             GoodFriday, USMemorialDay, Holiday("Juneteenth", month=6, day=19, observance=nearest_workday),
             Holiday("Independence", month=7, day=4, observance=nearest_workday), USLaborDay, USThanksgivingDay,
             Holiday("Christmas", month=12, day=25, observance=nearest_workday)]


@st.cache_data(show_spinner=False)
def _closed_days(year: int) -> frozenset[date]:
    return frozenset(d.date() for d in _NYSE().holidays(f"{year}-01-01", f"{year}-12-31"))


def trading_day(d: date) -> bool:
    return d.weekday() < 5 and d not in _closed_days(d.year)


def market_status(now: datetime) -> tuple[bool, str]:
    """(ανοιχτή τώρα, κείμενο) για το χρηματιστήριο της Νέας Υόρκης, σε ώρα Ελλάδας."""
    ny = now.astimezone(NY)
    d = ny.date()
    early = d.month == 12 and d.day == 24 or (d.month, d.day) == (7, 3) or (d - timedelta(1)) in _closed_days(d.year) and d.month == 11
    opens, closes = (datetime(d.year, d.month, d.day, 9, 30, tzinfo=NY),
                     datetime(d.year, d.month, d.day, 13 if early else 16, tzinfo=NY))
    if trading_day(d) and opens <= ny < closes:
        return True, f"Νέα Υόρκη ανοιχτή ως {closes.astimezone(ATHENS):%H:%M}" + (" (νωρίτερα λόγω αργίας)" if early else "")
    if trading_day(d) and ny < opens:
        nxt = opens
    else:
        nxt = opens + timedelta(days=1)
        while not trading_day(nxt.date()):
            nxt += timedelta(days=1)
        nxt = datetime(nxt.year, nxt.month, nxt.day, 9, 30, tzinfo=NY)
    at = nxt.astimezone(ATHENS)
    return False, f"Νέα Υόρκη κλειστή, ανοίγει {'σήμερα' if at.date() == now.date() else day_text(at)} {at:%H:%M}"


# ---------- Φρεσκάδα ----------
def age(d: date | None, today: date) -> int | None:
    """Εργάσιμες ημέρες που πέρασαν από την ημερομηνία του στοιχείου."""
    if d is None:
        return None
    d = d.date() if isinstance(d, datetime) else d
    return max(0, int(np.busday_count(d + timedelta(1), today + timedelta(1))))


def is_stale(d: date | None, today: date, limit: int = STALE_DAYS) -> bool:
    a = age(d, today)
    return a is None or a > limit


@dataclass(frozen=True)
class Origin:
    """Από πού ήρθε μια ενότητα και πότε."""
    when: date | None
    source: str
    official: bool = False


# ---------- Ασφαλής κλήση πηγών ----------
@st.cache_resource(show_spinner=False)
def _health() -> dict:
    return {}


def attempt(name: str, fn, *args):
    """Καλεί μια πηγή. Αν αποτύχει, επιστρέφει None και δεν ξαναδοκιμάζει για 3 λεπτά, ώστε να μην κολλάει η σελίδα."""
    h = _health()
    if (bad := h.get(name)) and not bad["ok"] and time.time() - bad["t"] < 180:
        return None
    try:
        out = fn(*args)
    except Exception as e:  # noqa: BLE001  (δίκτυο, μορφή αρχείου, αλλαγή στην πηγή)
        h[name] = {"ok": False, "t": time.time(), "why": type(e).__name__}
        return None
    h[name] = {"ok": True, "t": time.time(), "why": ""}
    return out


def health() -> dict:
    return dict(_health())


def _get(url: str, **kw) -> requests.Response:
    r = requests.get(url, headers=HEADERS, timeout=12, **kw)
    r.raise_for_status()
    return r


# ---------- Επίσημες πηγές ----------
@st.cache_data(ttl=1800, show_spinner=False)
def cboe_vix() -> pd.Series:
    """Ημερήσια κλεισίματα του VIX, τα τελευταία ~2 χρόνια."""
    rows = list(csv.DictReader(io.StringIO(_get("https://cdn-api.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv").text)))[-500:]
    s = pd.Series({datetime.strptime(r["DATE"], "%m/%d/%Y").date(): float(r["CLOSE"]) for r in rows}).sort_index()
    if len(s) < 252:
        raise ValueError("λίγες γραμμές")
    return s


@st.cache_data(ttl=3600, show_spinner=False)
def treasury_yields() -> pd.DataFrame:
    """Ημερήσιες αποδόσεις του U.S. Treasury, παλιότερη → νεότερη."""
    def year(y: int) -> pd.DataFrame:
        r = _get(f"https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{y}/all",
                 params={"type": "daily_treasury_yield_curve", "field_tdr_date_value": y, "_format": "csv"})
        df = pd.read_csv(io.StringIO(r.text))
        df.index = pd.to_datetime(df.pop("Date"), format="%m/%d/%Y").dt.date
        return df[list(YIELDS)].rename(columns=YIELDS)
    this = datetime.now(NY).year
    try:
        df = year(this)
    except (KeyError, ValueError, pd.errors.ParserError):   # αρχές Ιανουαρίου: το αρχείο της χρονιάς είναι άδειο
        df = pd.DataFrame()
    if len(df) < 30:
        df = pd.concat([df, year(this - 1)])
    df = df.sort_index().dropna().tail(60)
    if len(df) < 6:
        raise ValueError("λίγες γραμμές")
    return df


@st.cache_data(ttl=1800, show_spinner=False)
def forex_factory() -> list:
    return _get("https://nfs.faireconomy.media/ff_calendar_thisweek.json").json()


# ---------- Το JSON ----------
@st.cache_data(show_spinner=False)
def _read(path: Path, mtime: float) -> dict:
    d = json.loads(path.read_text(encoding="utf-8"))
    return d if isinstance(d, dict) else {}


def load_desk() -> dict:
    path = Path(os.environ.get("DESK_DATA") or HERE / "desk_data.json")     # DESK_DATA: άλλο αρχείο, μόνο για δοκιμές
    try:
        return _read(path, path.stat().st_mtime)
    except (OSError, ValueError):
        return {}


def section(desk: dict, key: str) -> dict:
    v = desk.get(key)
    return v if isinstance(v, dict) else {}


def rows(desk: dict, key: str) -> list:
    v = desk.get(key)
    return v if isinstance(v, list) else []


def updated_at(desk: dict) -> datetime | None:
    """Πότε γράφτηκε το JSON: από το updatedISO ή, αν λείπει, από το ελληνικό κείμενο του updated."""
    try:
        t = datetime.fromisoformat(str(desk.get("updatedISO")))
        return t.astimezone(ATHENS) if t.tzinfo else t.replace(tzinfo=ATHENS)
    except ValueError:
        pass
    m = re.search(r"(\d{1,2})\s+(\S+)\s+(\d{4})(?:\D+(\d{1,2}):(\d{2}))?", str(desk.get("updated") or ""))
    if not m or m[2] not in MONTHS:
        return None
    try:
        return datetime(int(m[3]), MONTHS.index(m[2]) + 1, int(m[1]), int(m[4] or 0), int(m[5] or 0), tzinfo=ATHENS)
    except ValueError:
        return None


def short_date(text, ref: date | None) -> date | None:
    """Η πρώτη ημερομηνία «17/12» ή «24/12/2025» μέσα σε ένα κείμενο. Χωρίς έτος, παίρνει την πιο πρόσφατη πριν το ref."""
    m = re.search(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{4}))?(?![\d/])", str(text or ""))
    if not m or (ref is None and not m[3]):
        return None
    try:
        if m[3]:
            return date(int(m[3]), int(m[2]), int(m[1]))
        d = date(ref.year, int(m[2]), int(m[1]))
        return d if d <= ref + timedelta(days=7) else d.replace(year=d.year - 1)
    except ValueError:
        return None


def desk_dates(desk: dict) -> dict[str, date | None]:
    """Ημερομηνία κάθε ενότητας: από το asOf ή, αν λείπει, από τα κείμενα του JSON."""
    up = updated_at(desk)
    ref = up.date() if up else None
    out = {
        "vix": short_date(section(desk, "vix").get("date"), ref), "ivr": short_date(section(desk, "ivr").get("date"), ref),
        "fg": short_date(section(desk, "fg").get("date"), ref), "cot": short_date(section(desk, "cot").get("date"), ref),
        "yields": short_date(section(desk, "yields").get("to"), ref), "fed": short_date(section(desk, "fed").get("src"), ref),
        "scanner": short_date(desk.get("scannerSrc"), ref), "earnings": short_date(desk.get("earningsSrc"), ref),
        "verdict": ref, "calendar": ref, "news": ref,
    }
    for k, v in section(desk, "asOf").items():
        try:
            out[k] = date.fromisoformat(str(v)[:10])
        except ValueError:
            pass
    return out


# ---------- JSON + επίσημες πηγές ----------
def vix_from_series(s: pd.Series) -> tuple[dict, dict]:
    """Τα πεδία vix και ivr του JSON, υπολογισμένα από τα κλεισίματα: 252 τελευταίες συνεδριάσεις, 5 εργάσιμες πριν."""
    w = s.tail(252)
    lo, hi, last, prev = w.min(), w.max(), w.iloc[-1], w.iloc[-6]
    rank = lambda x: round(float((x - lo) / (hi - lo) * 100), 1) if hi > lo else 50.0
    dm = lambda d: f"{d.day}/{d.month}" + (f"/{d.year}" if d.year != w.index[-1].year else "")
    vix = {"last": float(last), "date": dm(w.index[-1]), "prev5": float(prev), "prev5date": dm(w.index[-6]),
           "series": [[dm(d), float(v)] for d, v in w.tail(12).items()], "src": "Cboe, επίσημα κλεισίματα"}
    ivr = {"value": rank(last), "prev5": rank(prev), "pct": round(float((w.iloc[:-1] < last).mean() * 100), 1),
           "lo": float(lo), "hi": float(hi), "lodate": dm(w.idxmin()), "hidate": dm(w.idxmax()), "date": dm(w.index[-1]),
           "src": "Cboe, 252 συνεδριάσεις"}
    return vix, ivr


def refresh(desk: dict) -> tuple[dict, dict[str, Origin]]:
    """Το JSON με τις ενότητες vix, ivr, yields και cot ανανεωμένες όπου η επίσημη πηγή είναι ίδια ή νεότερη."""
    out, dates = dict(desk), desk_dates(desk)
    names = {"fg": "CNN", "fed": "CME FedWatch", "scanner": "Bigdata.com", "earnings": "Bigdata.com", "vix": "Cboe", "ivr": "Cboe",
             "yields": "U.S. Treasury", "cot": "CFTC"}
    origin = {k: Origin(v, names.get(k, "αυτόματη ενημέρωση")) for k, v in dates.items()}

    def take(key: str, value: dict, when: date) -> None:
        if dates.get(key) is None or when >= dates[key]:
            out[key] = value
            origin[key] = Origin(when, names[key], official=True)

    s = attempt("Cboe (VIX)", cboe_vix)
    if s is not None:
        vix, ivr = vix_from_series(s)
        take("vix", vix, s.index[-1])
        take("ivr", ivr, s.index[-1])
    y = attempt("U.S. Treasury (ομόλογα)", treasury_yields)
    if y is not None:
        a, b = y.iloc[-6], y.iloc[-1]
        dm = lambda d: f"{d.day}/{d.month}"
        take("yields", {"rows": [[c, float(a[c]), float(b[c])] for c in y.columns], "from": dm(y.index[-6]),
                        "to": dm(y.index[-1]), "src": "U.S. Treasury, Daily Par Yield Curve"}, y.index[-1])
    c = attempt("CFTC (COT)", cot.bias_snapshot)
    if c:
        take("cot", c, date.fromisoformat(c["iso"]))
    return out, origin


def calendar(desk: dict) -> list[events.Event]:
    up = updated_at(desk)
    mine = events.from_desk(desk, up.date() if up else None)
    ff = attempt("Forex Factory (ανακοινώσεις)", forex_factory)
    return events.merge(mine, events.from_forex_factory(ff))


# ---------- Live τιμές ----------
@dataclass(frozen=True)
class Quote:
    price: float
    at: datetime | date            # στιγμή του τελευταίου κεριού (ώρα Ελλάδας) ή μόνο ημέρα
    live: bool
    d1: float | None = None
    d5: float | None = None
    m1: float | None = None
    vs50: float | None = None
    vs200: float | None = None

    @property
    def when(self) -> str:
        """Ποτέ «live» σε παλιά τιμή: γράφει πάντα από πότε είναι."""
        if self.live:
            return f"Live {self.at:%H:%M}"
        if isinstance(self.at, datetime):
            return f"{day_text(self.at)} {self.at:%H:%M}, όχι live"
        return f"Κλείσιμο {day_text(self.at)}"


class Prices:
    """Αποθήκη τιμών Yahoo που γεμίζει στο παρασκήνιο, ένα σύμβολο κάθε φορά.

    Το Yahoo είναι ανεπίσημη πηγή: άλλοτε απαντά σε 0,1 δευτ., άλλοτε κολλάει ή δεν δίνει κάποιο σύμβολο.
    Γι' αυτό η σελίδα περιμένει ως λίγα δευτερόλεπτα και μετά δείχνει ό,τι υπάρχει. Αν μια λήψη αποτύχει,
    μένει η τελευταία καλή σειρά, που κουβαλάει τη δική της ώρα, άρα δεν εμφανίζεται ποτέ ως live."""
    KINDS = {"1d": ("1y", 900), "5m": ("2d", REFRESH - 5)}     # διάστημα: (περίοδος, κάθε πόσα δευτ. ανανεώνεται)

    def __init__(self) -> None:
        self.series: dict[tuple[str, str], pd.Series] = {}
        self.tried: dict[tuple[str, str], float] = {}
        self.failed: dict[str, float] = {}                       # σύμβολο: πότε απέτυχε τελευταία φορά
        self.busy: set[tuple[str, str]] = set()
        self.lock = threading.Lock()

    def _due(self, ticker: str, kind: str) -> bool:
        key = (ticker, kind)
        return key not in self.busy and time.time() - self.tried.get(key, 0) > (
            self.KINDS[kind][1] if key in self.series else REFRESH - 5)

    def _work(self, jobs: list[tuple[str, str]]) -> None:
        for key in jobs:
            ticker, kind = key
            try:
                df = yf.Ticker(ticker).history(period=self.KINDS[kind][0], interval=kind, auto_adjust=False, timeout=6)
                got = pd.to_numeric(df["Close"], errors="coerce").dropna()
            except Exception:  # noqa: BLE001  (δίκτυο, όριο κλήσεων, αλλαγή στο Yahoo)
                got = pd.Series(dtype=float)
            with self.lock:
                if len(got):
                    self.series[key] = got
                    self.failed.pop(ticker, None)
                else:
                    self.failed[ticker] = time.time()
                self.tried[key] = time.time()
                self.busy.discard(key)

    def get(self, tickers: tuple[str, ...], wait: float = 5) -> dict[tuple[str, str], pd.Series]:
        with self.lock:
            jobs = [(t, k) for k in ("5m", "1d") for t in tickers if self._due(t, k)]
            self.busy.update(jobs)
        if jobs:
            threading.Thread(target=self._work, args=(jobs,), daemon=True).start()
        keys = {(t, k) for t in tickers for k in self.KINDS}
        end = time.time() + wait
        while self.busy & keys and time.time() < end:
            time.sleep(0.05)
        with self.lock:
            return {k: self.series[k] for k in keys if k in self.series}


@st.cache_resource(show_spinner=False)
def prices() -> Prices:
    return Prices()


def session_day(ticker: str, at: datetime) -> date:
    """Σε ποια συνεδρίαση ανήκει μια τιμή. Τα futures ξεκινούν την επόμενη ημέρα στις 18:00 Νέας Υόρκης."""
    if ticker.endswith("=F"):
        d = (at.astimezone(NY) + timedelta(hours=6)).date()
        while d.weekday() >= 5:
            d += timedelta(days=1)
        return d
    return at.astimezone(ZoneInfo(_ZONES.get(ticker, "America/New_York"))).date()


def make_quote(ticker: str, daily: pd.Series, intra: pd.Series, now: datetime) -> Quote | None:
    """Ενώνει την τελευταία ενδοσυνεδριακή τιμή με τα ημερήσια κλεισίματα."""
    closes = pd.Series(daily.values, index=[d.date() for d in pd.to_datetime(daily.index)], dtype=float)
    if ticker != "BTC-USD":
        closes = closes[[d.weekday() < 5 for d in closes.index]]
    if len(intra):
        at = pd.Timestamp(intra.index[-1]).tz_convert(ATHENS).to_pydatetime()
        price, sess = float(intra.iloc[-1]), session_day(ticker, at)
        live = timedelta(0) <= now - at <= timedelta(minutes=LIVE_MINUTES)
        past = closes[closes.index < sess]
        # 3 ώρες χωρίς νέα τιμή = τελείωσε η συνεδρίαση: κρατάμε το επίσημο ημερήσιο κλείσιμο αντί για το τελευταίο 5λεπτο
        if now - at > timedelta(hours=3) and len(closes) and closes.index[-1] >= sess:
            at, price = sess, float(closes.iloc[-1])
    elif len(closes):
        at, price, live, past = closes.index[-1], float(closes.iloc[-1]), False, closes.iloc[:-1]
    else:
        return None
    back = lambda n: (price / past.iloc[-n] - 1) * 100 if len(past) >= n else None
    mean = lambda n, need: (price / ((past.tail(n - 1).sum() + price) / (min(len(past), n - 1) + 1)) - 1) * 100 if len(past) >= need else None
    return Quote(price, at, live, back(1), back(5), back(21), mean(50, 49), mean(200, 149))


def quotes(tickers: tuple[str, ...], now: datetime, wait: float = 5) -> dict[str, Quote]:
    got, none = prices().get(tickers, wait), pd.Series(dtype=float)
    out = {t: make_quote(t, got.get((t, "1d"), none), got.get((t, "5m"), none), now) for t in tickers}
    bad = [t for t in tickers if t in prices().failed]
    _health()["Yahoo Finance (live τιμές)"] = {"ok": not bad, "t": time.time(), "why": "χωρίς απάντηση: " + ", ".join(bad) if bad else ""}
    return {t: q for t, q in out.items() if q}


def vix_intraday() -> pd.Series:
    s = prices().series.get(("^VIX", "5m"), pd.Series(dtype=float))
    return s.tz_convert(ATHENS) if len(s) else s
