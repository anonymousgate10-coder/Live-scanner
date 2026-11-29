"""
Live Market Scanner — συνοδευτικό του Pre-Session Desk.
Live: widgets του TradingView (ενημέρωση ζωντανά στον browser).
Ανάλυση: Yahoo Finance (yfinance), καθυστέρηση έως ~15 λεπτά, ανανέωση κάθε 60".
Αποδόσεις ομολόγων: FRED (Federal Reserve Bank of St. Louis), επίσημη ημερήσια σειρά του U.S. Treasury.
Ανάλυση/εκπαίδευση — όχι επενδυτική συμβουλή.
"""
import base64
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import yfinance as yf

import streamlit.components.v1 as components

import cot
import pre_session
import tv_widgets as tv

ATHENS = ZoneInfo("Europe/Athens")
NY = ZoneInfo("America/New_York")
REFRESH_SECONDS = 60

st.set_page_config(page_title="Live Market Scanner", page_icon="📈", layout="wide")

# ---------- Ρυθμίσεις ----------
FUTURES = {
    "ES=F": "S&P 500 futures (ES)",
    "NQ=F": "Nasdaq 100 futures (NQ)",
    "YM=F": "Dow futures (YM)",
    "RTY=F": "Russell 2000 futures (RTY)",
}
INDICES = {
    # ticker: (όνομα, περιοχή)
    "^GSPC": ("S&P 500", "ΗΠΑ"),
    "^NDX": ("Nasdaq 100", "ΗΠΑ"),
    "^DJI": ("Dow Jones", "ΗΠΑ"),
    "^RUT": ("Russell 2000", "ΗΠΑ"),
    "^STOXX50E": ("Euro Stoxx 50", "Ευρώπη"),
    "^GDAXI": ("DAX (Γερμανία)", "Ευρώπη"),
    "^FTSE": ("FTSE 100 (Βρετανία)", "Ευρώπη"),
    "^FCHI": ("CAC 40 (Γαλλία)", "Ευρώπη"),
    "^N225": ("Nikkei 225 (Ιαπωνία)", "Ασία"),
    "^HSI": ("Hang Seng (Χονγκ Κονγκ)", "Ασία"),
    "000001.SS": ("Shanghai Composite", "Ασία"),
    "^KS11": ("KOSPI (Κορέα)", "Ασία"),
}
MACRO = {
    "DX-Y.NYB": "Δείκτης δολαρίου (DXY)",
    "CL=F": "Πετρέλαιο WTI",
    "GC=F": "Χρυσός",
    "SI=F": "Ασήμι",
    "BTC-USD": "Bitcoin",
    "EURUSD=X": "EUR/USD",
}
FRED_YIELDS = {"DGS3MO": "3M", "DGS2": "2Y", "DGS5": "5Y", "DGS10": "10Y", "DGS30": "30Y"}

VIX_ZONES = [  # (από, έως, ετικέτα, χρώμα, οδηγία)
    (0, 13, "< 13", "#9ad1ff", "Πολύ χαμηλό: προσοχή στις απότομες ανατροπές"),
    (13, 17, "13–17", "#7ee2a8", "Ιδανικό"),
    (17, 20, "17–20", "#c8ef9a", "Καλό"),
    (20, 25, "20–25", "#ffd27a", "Προσοχή: μειωμένο ρίσκο, μόνο grade-A"),
    (25, 100, "> 25", "#ff8a80", "Εκτός αγοράς"),
]


# ---------- Δεδομένα ----------
@st.cache_data(ttl=REFRESH_SECONDS, show_spinner=False)
def daily_history(tickers: tuple[str, ...]) -> pd.DataFrame:
    """Ημερήσια κλεισίματα 1 έτους (για 1D/5D/1M και 200DMA)."""
    df = yf.download(list(tickers), period="1y", interval="1d", auto_adjust=False,
                     progress=False, group_by="ticker", threads=True)
    return df


@st.cache_data(ttl=REFRESH_SECONDS, show_spinner=False)
def intraday(ticker: str) -> pd.DataFrame:
    return yf.download(ticker, period="2d", interval="5m", progress=False, auto_adjust=False)


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def fred_yields() -> pd.DataFrame:
    frames = []
    for sid, label in FRED_YIELDS.items():
        url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"
        s = pd.read_csv(url, na_values=".")
        s.columns = ["date", label]
        s["date"] = pd.to_datetime(s["date"])
        frames.append(s.set_index("date"))
    return pd.concat(frames, axis=1).dropna(how="all").tail(30)


def close_series(hist: pd.DataFrame, ticker: str) -> pd.Series:
    try:
        s = hist[ticker]["Close"] if isinstance(hist.columns, pd.MultiIndex) else hist["Close"]
        return s.dropna()
    except KeyError:
        return pd.Series(dtype=float)


def pct(a: float, b: float) -> float | None:
    if a is None or b is None or pd.isna(a) or pd.isna(b) or b == 0:
        return None
    return (a / b - 1) * 100


def scan_rows(hist: pd.DataFrame, names: dict) -> pd.DataFrame:
    rows = []
    for t, meta in names.items():
        name, region = (meta if isinstance(meta, tuple) else (meta, ""))
        s = close_series(hist, t)
        if len(s) < 2:
            rows.append({"Αγορά": name, "Περιοχή": region, "Τιμή": None})
            continue
        last = s.iloc[-1]
        ma200 = s.tail(200).mean() if len(s) >= 150 else None
        rows.append({
            "Αγορά": name,
            "Περιοχή": region,
            "Τιμή": last,
            "1 μέρα %": pct(last, s.iloc[-2]),
            "5 μέρες %": pct(last, s.iloc[-6]) if len(s) > 5 else None,
            "1 μήνας %": pct(last, s.iloc[-22]) if len(s) > 21 else None,
            "vs 200DMA %": pct(last, ma200),
            "Τελ. ενημέρωση": s.index[-1].strftime("%d/%m"),
        })
    return pd.DataFrame(rows)


def color_pct(v):
    if v is None or pd.isna(v):
        return ""
    return "color:#11703f;font-weight:600" if v > 0 else ("color:#b3261e;font-weight:600" if v < 0 else "")


def show_table(df: pd.DataFrame):
    pct_cols = [c for c in df.columns if c.endswith("%")]
    fmt = {c: "{:+.2f}%" for c in pct_cols}
    fmt["Τιμή"] = "{:,.2f}"
    styled = df.style.format(fmt, na_rep="—").map(color_pct, subset=pct_cols)
    st.dataframe(styled, hide_index=True, width="stretch")


def vix_zone(v: float):
    for lo, hi, label, color, text in VIX_ZONES:
        if lo <= v < hi:
            return label, color, text
    return "—", "#ccc", ""


def vix_chart(series: pd.Series) -> go.Figure:
    fig = go.Figure()
    top = max(42, float(series.max()) + 2) if len(series) else 42
    for lo, hi, label, color, _ in VIX_ZONES:
        fig.add_hrect(y0=max(lo, 9), y1=min(hi, top), fillcolor=color, opacity=0.16, line_width=0,
                      annotation_text=label, annotation_position="left")
    fig.add_trace(go.Scatter(x=series.index, y=series.values, mode="lines",
                             line=dict(width=2.6, color=ROYAL), name="VIX",
                             hovertemplate="%{x|%d/%m %H:%M}<br>VIX %{y:.2f}<extra></extra>"))
    fig.update_layout(height=300, margin=dict(l=50, r=10, t=10, b=30), showlegend=False,
                      template="plotly_dark" if THEME == "dark" else "plotly_white",
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(color="#e8ecff" if THEME == "dark" else "#0b1f5c"),
                      yaxis=dict(range=[9, top]), transition=dict(duration=500, easing="cubic-in-out"))
    return fig


def market_status() -> str:
    now = datetime.now(NY)
    if now.weekday() >= 5:
        return "Σαββατοκύριακο: η αγορά των ΗΠΑ είναι κλειστή"
    t = now.hour * 60 + now.minute
    if 4 * 60 <= t < 9 * 60 + 30:
        return "Pre-market ΗΠΑ"
    if 9 * 60 + 30 <= t < 16 * 60:
        return "Η αγορά των ΗΠΑ είναι ανοιχτή"
    if 16 * 60 <= t < 20 * 60:
        return "After-hours ΗΠΑ"
    return "Η αγορά των ΗΠΑ είναι κλειστή (τα futures μπορεί να διαπραγματεύονται)"


# ---------- Σελίδα ----------
_HERO = Path(__file__).parent / "assets" / "hero.jpg"
_hero_bg = ""
if _HERO.exists():
    _hero_bg = "url(data:image/jpeg;base64," + base64.b64encode(_HERO.read_bytes()).decode() + ")"
_MASK = Path(__file__).parent / "assets" / "hero_mask.png"
_hero_mask = ""
if _MASK.exists():
    _hero_mask = "url(data:image/png;base64," + base64.b64encode(_MASK.read_bytes()).decode() + ")"
st.markdown(f"""
<div class="hero-banner" style="--hero:{_hero_bg or 'none'};--heromask:{_hero_mask or 'none'}">
  <div class="hero-img"></div>
  <div class="hero-wave"></div>
  <div class="hero-shade"></div>
  <h1>Live Market Scanner</h1>
</div>
<style>
.hero-banner{{position:relative;border-radius:18px;overflow:hidden;min-height:clamp(220px,34vw,360px);display:flex;align-items:flex-end;
  padding:clamp(20px,3vw,40px);margin:0 0 20px;border:1px solid rgba(65,105,225,.5);
  box-shadow:0 0 50px rgba(65,105,225,.28);background:#000614}}
.hero-img,.hero-wave{{position:absolute;inset:0;background-size:cover;background-position:center 42%}}
.hero-img{{background-image:var(--hero)}}
/* Κύμα φωτός μόνο πάνω στις γραμμές και τα βέλη του γραφήματος: αριστερά → δεξιά και πίσω */
.hero-wave{{
  -webkit-mask-image:var(--heromask);mask-image:var(--heromask);
  -webkit-mask-size:cover;mask-size:cover;-webkit-mask-position:center 42%;mask-position:center 42%;
  -webkit-mask-repeat:no-repeat;mask-repeat:no-repeat;
  background-image:linear-gradient(100deg,rgba(80,140,255,.25) 0%,rgba(80,140,255,.25) 38%,
    rgba(170,215,255,1) 46%,#ffffff 50%,rgba(170,215,255,1) 54%,rgba(80,140,255,.25) 62%,rgba(80,140,255,.25) 100%);
  background-size:300% 100%;background-repeat:no-repeat;mix-blend-mode:screen;
  filter:drop-shadow(0 0 6px rgba(120,180,255,.9));
  animation:heroWave 3.2s ease-in-out infinite alternate}}
@keyframes heroWave{{0%{{background-position:100% 0}}100%{{background-position:0% 0}}}}
.hero-shade{{position:absolute;inset:0;pointer-events:none;background:linear-gradient(90deg,rgba(0,4,20,.85) 0%,rgba(0,8,40,.35) 45%,rgba(0,8,40,0) 70%),
  linear-gradient(0deg,rgba(0,4,20,.55) 0%,transparent 40%)}}
.hero-banner h1{{position:relative;color:#fff !important;margin:0;padding:0;font-size:clamp(30px,4.6vw,56px);font-weight:700;
  letter-spacing:-.01em;text-shadow:0 2px 22px rgba(65,105,225,.7)}}
@media(prefers-reduced-motion:reduce){{.hero-wave{{animation:none;background-position:50% 0}}}}
</style>
""", unsafe_allow_html=True)

with st.sidebar:
    st.markdown("**Win Dashboard**")
try:
    THEME = "light" if (st.context.theme.type == "light") else "dark"
except Exception:
    THEME = "dark"
ROYAL = "#4169E1"
if THEME == "dark":
    CARD_BG, CARD_BORDER, VALUE, HEAD, TAB = "#060b1a", "#1c2f6b", "#ffffff", "#ffffff", "#7e9cff"
else:
    CARD_BG, CARD_BORDER, VALUE, HEAD, TAB = "#f3f6ff", "#c9d6ff", "#0b1f5c", "#0b1f5c", "#1d4ed8"

st.markdown(f"""
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@500;600&display=swap" rel="stylesheet">
<style>
[data-testid="stMetric"]{{background:{CARD_BG};border:1px solid {CARD_BORDER};border-radius:12px;padding:12px 14px}}
[data-testid="stMetricValue"]{{color:{VALUE};font-family:"IBM Plex Mono",ui-monospace,monospace;font-weight:600}}
[data-testid="stMetricDelta"]{{font-family:"IBM Plex Mono",ui-monospace,monospace}}
h1,h2,h3{{color:{HEAD}}}
[data-testid="stTabs"] button[aria-selected="true"] p{{color:{TAB}}}
</style>
""", unsafe_allow_html=True)

# Όταν αλλάζει το θέμα από το μενού (⋮ → Light/Dark), ξαναφορτώνει τη σελίδα
# ΜΙΑ φορά, ώστε τα widgets του TradingView να πάρουν τα σωστά χρώματα.
components.html(f"""<script>
const want = "{THEME}";
const timer = setInterval(() => {{
  try {{
    const app = window.parent.document.querySelector('.stApp');
    if (!app) return;
    const m = getComputedStyle(app).backgroundColor.match(/\\d+/g);
    if (!m) return;
    const now = (0.299*m[0] + 0.587*m[1] + 0.114*m[2]) > 128 ? "light" : "dark";
    const key = "tvThemeReloadedFor";
    if (now === want) {{ window.parent.sessionStorage.removeItem(key); return; }}
    if (window.parent.sessionStorage.getItem(key) === now) {{ clearInterval(timer); return; }}
    window.parent.sessionStorage.setItem(key, now);
    window.parent.location.reload();
  }} catch (e) {{ clearInterval(timer); }}
}}, 1500);
</script>""", height=0)

tv.ticker_tape(THEME)
tab_desk, tab_live, tab_chart, tab_scan, tab_cot = st.tabs(["Pre-Session", "Live αγορές", "Γράφημα", "Ζώνες & 200DMA", "COT"])

with tab_desk:
    pre_session.render(THEME)

with tab_live:
    tv.market_overview(THEME)

with tab_chart:
    c1, c2 = st.columns([2, 1])
    sym = c1.selectbox("Σύμβολο", list(tv.CHART_SYMBOLS), index=0)
    tf = c2.selectbox("Timeframe", ["1", "5", "15", "60", "240", "D", "W"], index=2,
                      format_func=lambda x: {"1": "1 λεπτό", "5": "5 λεπτά", "15": "15 λεπτά", "60": "1 ώρα",
                                             "240": "4 ώρες", "D": "Ημέρα", "W": "Εβδομάδα"}[x])
    tv.advanced_chart(tv.CHART_SYMBOLS[sym], tf, THEME)


with tab_scan:
    @st.fragment(run_every=REFRESH_SECONDS)
    def live():
        now = datetime.now(ATHENS)
        all_tickers = tuple(list(FUTURES) + list(INDICES) + list(MACRO) + ["^VIX"])
        try:
            hist = daily_history(all_tickers)
        except Exception as e:  # δίκτυο/Yahoo
            st.error(f"Δεν ήρθαν τιμές από το Yahoo Finance: {e}")
            return


        # VIX
        vix_daily = close_series(hist, "^VIX")
        c1, c2 = st.columns([1, 2])
        with c1:
            if len(vix_daily) >= 2:
                v, prev = float(vix_daily.iloc[-1]), float(vix_daily.iloc[-2])
                label, color, text = vix_zone(v)
                st.metric("VIX", f"{v:.2f}", f"{v - prev:+.2f}", delta_color="inverse")
                st.markdown(
                    f"<div style='background:{color};padding:10px 14px;border-radius:10px;color:#111'>"
                    f"<b>Ζώνη {label}</b><br>{text}</div>", unsafe_allow_html=True)
            else:
                st.warning("Δεν υπάρχουν δεδομένα VIX.")
        with c2:
            try:
                iv = intraday("^VIX")
                s = iv["Close"].squeeze().dropna() if len(iv) else vix_daily.tail(30)
                if hasattr(s.index, "tz") and s.index.tz is not None:
                    s.index = s.index.tz_convert(ATHENS)
            except Exception:
                s = vix_daily.tail(30)
            st.plotly_chart(vix_chart(s), width="stretch", config={"displayModeBar": False})

        # Futures
        st.subheader("Futures ΗΠΑ")
        cols = st.columns(len(FUTURES))
        for col, (t, name) in zip(cols, FUTURES.items()):
            s = close_series(hist, t)
            if len(s) >= 2:
                col.metric(name, f"{s.iloc[-1]:,.2f}", f"{pct(s.iloc[-1], s.iloc[-2]):+.2f}%")
            else:
                col.metric(name, "—")

        # Scanner
        st.subheader("Scanner παγκόσμιων δεικτών")
        region = st.segmented_control("Περιοχή", ["Όλες", "ΗΠΑ", "Ευρώπη", "Ασία"], default="Όλες",
                                      key="region")
        df = scan_rows(hist, INDICES)
        if region and region != "Όλες":
            df = df[df["Περιοχή"] == region]
        show_table(df)

        st.subheader("Δολάριο, εμπορεύματα & Bitcoin")
        show_table(scan_rows(hist, MACRO).drop(columns=["Περιοχή"]))


    live()

    # Ομόλογα: ημερήσια επίσημα δεδομένα, δεν χρειάζονται ανανέωση κάθε λεπτό
    st.subheader("Αμερικανικά ομόλογα (U.S. Treasury μέσω FRED)")
    try:
        y = fred_yields()
        last, prev5 = y.ffill().iloc[-1], y.ffill().iloc[-6]
        ycols = st.columns(len(FRED_YIELDS))
        for col, lab in zip(ycols, FRED_YIELDS.values()):
            bp = round((last[lab] - prev5[lab]) * 100)
            col.metric(lab, f"{last[lab]:.2f}%", f"{bp:+d} μ.β. (5 μέρες)", delta_color="inverse")
        spread = round((last["10Y"] - last["2Y"]) * 100)
        st.caption(f"Καμπύλη 2s10s: {spread:+d} μ.β. · τελευταία ημερομηνία {y.index[-1]:%d/%m/%Y}")
    except Exception as e:
        st.warning(f"Δεν ήρθαν δεδομένα από το FRED: {e}")

with tab_cot:
    cot.render(THEME)
