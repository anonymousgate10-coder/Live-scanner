"""Καρτέλα COT: Commitments of Traders της CFTC για S&P 500 (ES, MES, ES+MES) και χρυσό (COMEX).

Πηγή: CFTC Public Reporting Environment (publicreporting.cftc.gov), futures only.
- S&P 500: Traders in Financial Futures (TFF), dataset gpe5-46if, και Legacy, dataset 6dca-aqww
  κωδικοί 13874A (E-mini, $50 × δείκτης) και 13874U (Micro E-mini, $5 × δείκτης)
  ES + MES = άθροισμα σε ES-ισοδύναμα (1 ES = 10 MES)
- Χρυσός: Disaggregated, dataset 72hh-3qpy, κωδικός 088691
Υπολογισμοί: net = long − short, εβδομαδιαία αλλαγή, net ως % του open interest,
COT index = (net − min) / (max − min) × 100 σε 26/52/156 εβδομάδες, z-score 52 εβδομάδων.
"""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st
import yfinance as yf

API = "https://publicreporting.cftc.gov/resource/{ds}.json"
WEEKS = 156
ZOOM_CFG = {"scrollZoom": False, "displayModeBar": True, "displaylogo": False,
            "modeBarButtonsToRemove": ["lasso2d", "select2d"], "locale": "el"}  # 3 χρόνια για τον COT index

MARKETS = {
    "S&P 500 (E-mini)": {
        "ds": "gpe5-46if", "code": "13874A", "price": "ES=F", "unit": "συμβόλαια ($50 × S&P 500)",
        "groups": [
            # όνομα, long, short, χρώμα, περιγραφή
            ("Asset managers", "asset_mgr_positions_long", "asset_mgr_positions_short", "#4169E1",
             "Συνταξιοδοτικά ταμεία, αμοιβαία, ασφαλιστικές. Μακροπρόθεσμο «έξυπνο» χρήμα, συνήθως net long."),
            ("Leveraged funds", "lev_money_positions_long", "lev_money_positions_short", "#F59E0B",
             "Hedge funds και CTAs. Οι πιο κερδοσκοπικοί, ακολουθούν τάσεις και κινούνται γρήγορα."),
            ("Dealers", "dealer_positions_long_all", "dealer_positions_short_all", "#94A3B8",
             "Τράπεζες και market makers. Κυρίως αντισταθμίζουν, συχνά στην αντίθετη πλευρά των πελατών τους."),
        ],
        "spec": "Leveraged funds",
    },
    "Χρυσός (COMEX)": {
        "ds": "72hh-3qpy", "code": "088691", "price": "GC=F", "unit": "συμβόλαια (100 ουγκιές)",
        "groups": [
            ("Managed money", "m_money_positions_long_all", "m_money_positions_short_all", "#F59E0B",
             "Hedge funds και CTAs. Οι κερδοσκόποι που οδηγούν τις μεγάλες κινήσεις του χρυσού."),
            ("Swap dealers", "swap_positions_long_all", "swap__positions_short_all", "#94A3B8",
             "Τράπεζες που αντισταθμίζουν swaps πελατών. Συνήθως έντονα net short."),
            ("Producers / merchants", "prod_merc_positions_long", "prod_merc_positions_short", "#4169E1",
             "Μεταλλεία, διυλιστήρια, έμποροι. Αντισταθμίζουν φυσικό χρυσό (commercials)."),
        ],
        "spec": "Managed money",
    },
}

# ---- S&P 500: συμβόλαια και αναφορές ----
SP_CONTRACTS = {
    # επιλογή: [(κωδικός CFTC, συντελεστής σε ES-ισοδύναμα)], μονάδα
    "ES (E-mini)": ([("13874A", 1.0)], "συμβόλαια E-mini ($50 × S&P 500)"),
    "MES (Micro)": ([("13874U", 1.0)], "συμβόλαια Micro ($5 × S&P 500)"),
    "ES + MES": ([("13874A", 1.0), ("13874U", 0.1)], "ES-ισοδύναμα (1 ES = 10 MES)"),
}
SP_REPORTS = {
    "TFF": {
        "ds": "gpe5-46if", "title": "Traders in Financial Futures",
        "groups": [
            ("Asset managers", "asset_mgr_positions_long", "asset_mgr_positions_short", "#4169E1",
             "Συνταξιοδοτικά ταμεία, αμοιβαία, ασφαλιστικές. Μακροπρόθεσμο «έξυπνο» χρήμα, συνήθως net long."),
            ("Leveraged funds", "lev_money_positions_long", "lev_money_positions_short", "#F59E0B",
             "Hedge funds και CTAs. Οι πιο κερδοσκοπικοί, ακολουθούν τάσεις και κινούνται γρήγορα."),
            ("Dealers", "dealer_positions_long_all", "dealer_positions_short_all", "#94A3B8",
             "Τράπεζες και market makers. Κυρίως αντισταθμίζουν, συχνά στην αντίθετη πλευρά των πελατών τους."),
            ("Other reportables", "other_rept_positions_long", "other_rept_positions_short", "#A78BFA",
             "Λοιποί μεγάλοι traders, π.χ. εταιρικά treasuries και κεντρικές τράπεζες."),
            ("Non-reportables", "nonrept_positions_long_all", "nonrept_positions_short_all", "#F472B6",
             "Μικροί traders κάτω από το όριο αναφοράς της CFTC (κυρίως retail)."),
        ],
        "spec": "Leveraged funds", "inst": "Asset managers",
    },
    "Legacy": {
        "ds": "6dca-aqww", "title": "Legacy",
        "groups": [
            ("Commercials", "comm_positions_long_all", "comm_positions_short_all", "#4169E1",
             "Hedgers: τράπεζες, dealers, θεσμικοί που αντισταθμίζουν χαρτοφυλάκια. Κινούνται συνήθως αντίθετα από την τάση."),
            ("Non-commercials", "noncomm_positions_long_all", "noncomm_positions_short_all", "#F59E0B",
             "Μεγάλοι κερδοσκόποι (funds, CTAs). Η κλασική «κερδοσκοπική» θέση του COT."),
            ("Non-reportables", "nonrept_positions_long_all", "nonrept_positions_short_all", "#F472B6",
             "Μικροί traders κάτω από το όριο αναφοράς της CFTC (κυρίως retail)."),
        ],
        "spec": "Non-commercials", "inst": "Commercials",
    },
}
SP_PRICE = "ES=F"
FETCH_WEEKS = 312  # 6 χρόνια: δίνει 3 χρόνια ιστορικού για τον κυλιόμενο COT index 156 εβδομάδων
SHOW_WEEKS = 156   # τα γραφήματα δείχνουν τα τελευταία 3 χρόνια
LOOKBACKS = {"26 εβδομάδες": 26, "52 εβδομάδες": 52, "156 εβδομάδες (3 χρόνια)": 156}


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def fetch_cot(ds: str, code: str, cols: tuple[str, ...], weeks: int = WEEKS) -> pd.DataFrame:
    params = {
        "cftc_contract_market_code": code,
        "$order": "report_date_as_yyyy_mm_dd DESC",
        "$limit": weeks,
        "$select": ",".join(("report_date_as_yyyy_mm_dd", "open_interest_all") + cols),
    }
    r = requests.get(API.format(ds=ds), params=params, timeout=20)
    r.raise_for_status()
    df = pd.DataFrame(r.json())
    if df.empty:
        return df
    df["date"] = pd.to_datetime(df.pop("report_date_as_yyyy_mm_dd"))
    for c in df.columns:
        if c != "date":
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df.sort_values("date").reset_index(drop=True)


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def fetch_price(sym: str) -> pd.Series:
    try:
        px = yf.download(sym, period="3y", interval="1wk", progress=False, auto_adjust=False)
        s = px["Close"]
        if isinstance(s, pd.DataFrame):
            s = s.iloc[:, 0]
        return s.dropna()
    except Exception:
        return pd.Series(dtype=float)


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def fetch_ohlc(sym: str, interval: str = "1wk") -> pd.DataFrame:
    try:
        px = yf.download(sym, period="3y", interval=interval, progress=False, auto_adjust=False)
        if isinstance(px.columns, pd.MultiIndex):
            px.columns = px.columns.get_level_values(0)
        return px[["Open", "High", "Low", "Close"]].dropna()
    except Exception:
        return pd.DataFrame()


def cost_basis(net: pd.Series, price: pd.Series) -> pd.Series:
    """Εκτιμώμενη μέση τιμή εισόδου της net θέσης.
    Όταν η θέση μεγαλώνει προς την ίδια πλευρά, οι νέες θέσεις μπαίνουν στη μέση με την τιμή της εβδομάδας.
    Όταν μικραίνει, ο μέσος όρος μένει ίδιος. Όταν αλλάζει πλευρά, ξεκινάει από την τιμή της εβδομάδας."""
    out, avg, prev = [], None, 0.0
    for n, p in zip(net.values, price.values):
        if pd.isna(p):
            out.append(avg)
            continue
        if avg is None or prev == 0 or (n > 0) != (prev > 0):
            avg = p
        elif abs(n) > abs(prev):
            avg = (avg * abs(prev) + p * (abs(n) - abs(prev))) / abs(n)
        out.append(avg)
        prev = n
    return pd.Series(out, index=net.index, dtype=float)


LEVELS_HELP = """
<div class='cot-help' style='max-width:620px'>
<h4>Τι δείχνει αυτό το γράφημα</h4>
<p>Τα εβδομαδιαία κεριά του futures και πάνω τους επίπεδα που βγαίνουν από τις θέσεις του COT. Είναι
<b>ζώνες πλαισίου για weekly/daily</b>, όχι ακριβή επίπεδα εισόδου.</p>
<h4>Γραμμές μέσης τιμής εισόδου (cost basis)</h4>
<ul>
<li>Εκτίμηση της τιμής στην οποία «χτίστηκε» η σημερινή net θέση κάθε ομάδας. Όταν η θέση μεγαλώνει,
οι νέες θέσεις μπαίνουν στον μέσο όρο με την τιμή της εβδομάδας.</li>
<li><b>Ομάδα net short και τιμή πάνω από τη γραμμή</b>: τα short τους χάνουν. Αν η τιμή ανεβαίνει, αυξάνεται η πίεση
να καλύψουν (short squeeze). Η γραμμή συχνά λειτουργεί ως επίπεδο αντίστασης που, αν σπάσει, επιταχύνει την κίνηση.</li>
<li><b>Ομάδα net long και τιμή κάτω από τη γραμμή</b>: τα long τους χάνουν, αυξάνεται ο κίνδυνος ρευστοποιήσεων.
Πάνω από τη γραμμή, συχνά «αμύνονται» στις επαναφορές προς αυτήν (στήριξη).</li>
<li>Είναι εκτίμηση: δεν ξέρουμε ποια συμβόλαια έκλεισαν, και η τιμή αλλάζει μέσα στην εβδομάδα.</li>
</ul>
<h4>Τρίγωνα: ακραίες εβδομάδες</h4>
<ul>
<li>▲ πράσινο κάτω από το κερί: ο COT index των κερδοσκόπων ήταν ≤ 10 (πιο short από σχεδόν κάθε άλλη εβδομάδα της τριετίας).</li>
<li>▼ κόκκινο πάνω από το κερί: COT index ≥ 90 (πιο long από σχεδόν κάθε άλλη εβδομάδα).</li>
<li>Τέτοιες εβδομάδες συχνά συμπίπτουν με περιοχές κορυφής ή πυθμένα. Οι τιμές τους είναι ζώνες που αξίζει να ξέρεις.</li>
</ul>
<h4>Κύκλοι: εβδομάδες μεγάλης ροής</h4>
<ul>
<li>Εβδομάδες όπου οι κερδοσκόποι άλλαξαν τη θέση τους πολύ περισσότερο από το συνηθισμένο (πάνω από 2 τυπικές αποκλίσεις).
Πράσινος = μεγάλες αγορές, κόκκινος = μεγάλες πωλήσεις.</li>
<li>Το εύρος τιμής εκείνης της εβδομάδας είναι περιοχή όπου μπήκε ή βγήκε πολύ χρήμα. Όταν η τιμή επιστρέφει εκεί, συχνά αντιδρά.</li>
</ul>
<h4>Πώς το χρησιμοποιείς</h4>
<ul>
<li>Σημείωσε τις γραμμές και τις ζώνες στο δικό σου chart στο TradingView ως περιοχές ενδιαφέροντος στο weekly/daily.</li>
<li>Περίμενε επιβεβαίωση από το price action στο 1H/15M πριν από οποιαδήποτε είσοδο. Το COT δεν είναι σήμα.</li>
</ul>
</div>
"""


def _fmt(x: float) -> str:
    """Σύντομη μορφή: +211,7K / −1,05M."""
    a = abs(x)
    if a >= 1e6:
        t = f"{x/1e6:+.2f}M"
    elif a >= 1e3:
        t = f"{x/1e3:+.1f}K"
    else:
        t = f"{x:+.0f}"
    return t.replace(".", ",")


def _cot_index(s: pd.Series, n: int | None = None) -> float:
    s = s.dropna()
    if n:
        s = s.tail(n)
    lo, hi = s.min(), s.max()
    return float((s.iloc[-1] - lo) / (hi - lo) * 100) if hi > lo else 50.0


def _rolling_index(s: pd.Series, n: int) -> pd.Series:
    lo, hi = s.rolling(n, min_periods=n).min(), s.rolling(n, min_periods=n).max()
    return ((s - lo) / (hi - lo).where(hi > lo) * 100).astype(float)


def _zscore(s: pd.Series, n: int = 52) -> float:
    w = s.dropna().tail(n)
    sd = w.std()
    return float((w.iloc[-1] - w.mean()) / sd) if sd and len(w) > 2 else 0.0


def _period(n: int) -> str:
    return {26: "εξαμήνου", 52: "έτους", 156: "3ετίας"}.get(n, f"{n} εβδ.")


def _zone(idx: float, n: int = 156) -> str:
    if idx >= 80:
        return f"υψηλό {_period(n)}"
    if idx <= 20:
        return f"χαμηλό {_period(n)}"
    return "ενδιάμεση ζώνη"


def week_ago(dates: pd.Series) -> int:
    """Θέση της αναφοράς που απέχει πιο κοντά στις 7 ημέρες από την τελευταία.
    Η CFTC δημοσιεύει καμιά φορά δύο αναφορές με 2 ημέρες διαφορά (π.χ. 14/12 και 16/12/2026)·
    η απλή προηγούμενη γραμμή δεν θα ήταν τότε εβδομαδιαία αλλαγή."""
    gaps = (dates.iloc[-1] - dates.iloc[:-1]).dt.days
    return int((gaps - 7).abs().to_numpy()[::-1].argmin() * -1 + len(gaps) - 1)


def load_sp(report: str, contract: str, weeks: int = FETCH_WEEKS) -> pd.DataFrame:
    """Θέσεις S&P 500 για μία αναφορά (TFF/Legacy) και ένα συμβόλαιο ή το άθροισμα ES + MES σε ES-ισοδύναμα."""
    rep = SP_REPORTS[report]
    cols = tuple(c for g in rep["groups"] for c in (g[1], g[2]))
    parts = []
    for code, k in SP_CONTRACTS[contract][0]:
        d = fetch_cot(rep["ds"], code, cols, weeks)
        if d.empty:
            return d
        d = d.set_index("date")[["open_interest_all", *cols]] * k
        parts.append(d)
    out = parts[0]
    for p in parts[1:]:
        out = out.add(p, fill_value=None).dropna()  # μόνο κοινές ημερομηνίες
    return out.round().reset_index()


def group_metrics(df: pd.DataFrame, groups: list, lookbacks=(26, 52, 156)) -> list[dict]:
    """Γραμμή σύνοψης ανά ομάδα: long, short, net, αλλαγή, % OI, COT index, z-score."""
    rows = []
    oi = df["open_interest_all"]
    prev = week_ago(df["date"])
    for name, lc, sc, *_ in groups:
        net = df[lc] - df[sc]
        r = {"Ομάδα": name, "Long": int(df[lc].iloc[-1]), "Short": int(df[sc].iloc[-1]),
             "Net": int(net.iloc[-1]), "Αλλαγή εβδ.": int(net.iloc[-1] - net.iloc[prev]),
             "Net % OI": round(float(net.iloc[-1] / oi.iloc[-1] * 100), 1)}
        for n in lookbacks:
            r[f"Index {n}w"] = round(_cot_index(net, n))
        r["z-score 52w"] = round(_zscore(net, 52), 2)
        rows.append(r)
    return rows


def bias_snapshot() -> dict | None:
    """Στοιχεία για τον παράγοντα COT του bias (leveraged funds στο E-mini S&P 500)."""
    m = MARKETS["S&P 500 (E-mini)"]
    df = fetch_cot(m["ds"], m["code"], tuple(c for g in m["groups"] for c in (g[1], g[2])))
    if len(df) < 2:
        return None
    lev = df["lev_money_positions_long"] - df["lev_money_positions_short"]
    am = df["asset_mgr_positions_long"] - df["asset_mgr_positions_short"]
    p = week_ago(df["date"])
    return {"date": f"{df['date'].iloc[-1]:%d/%m}", "iso": f"{df['date'].iloc[-1]:%Y-%m-%d}",
            "vs": f"{df['date'].iloc[p]:%d/%m}", "lev_net": int(lev.iloc[-1]),
            "lev_chg": int(lev.iloc[-1] - lev.iloc[p]), "lev_idx": round(_cot_index(lev)),
            "am_net": int(am.iloc[-1]), "am_chg": int(am.iloc[-1] - am.iloc[p]),
            "src": "CFTC Traders in Financial Futures, E-mini S&P 500"}


# Εξηγήσεις για τις κάρτες (ανοίγουν με κλικ)
CARD_HELP = {
    "Leveraged funds": {
        "what": "Τη συνολική θέση (long − short) των hedge funds, CTAs και άλλων κερδοσκοπικών κεφαλαίων στα futures του E-mini S&P 500. Δουλεύουν με μόχλευση και αλλάζουν θέση γρήγορα.",
        "read": ["Θετικό νούμερο = συνολικά αγοραστές, αρνητικό = συνολικά πωλητές.",
                 "Πιο σημαντική είναι η <b>αλλαγή της εβδομάδας</b> (το βελάκι): δείχνει προς τα πού κινείται το «γρήγορο» χρήμα.",
                 "Μεγάλα short που αρχίζουν να μικραίνουν = κάλυψη short (short covering)."],
        "market": ["Όταν αγοράζουν μαζί με την άνοδο της τιμής, η τάση έχει στήριξη.",
                   "Όταν είναι πολύ short και η αγορά γυρίσει προς τα πάνω, αναγκάζονται να αγοράσουν για να κλείσουν. Αυτό επιταχύνει την άνοδο (short squeeze).",
                   "Είναι ο παράγοντας COT στο bias της αγοράς: αλλαγή ≥ +20K = +1, ≤ −20K = −1."],
    },
    "Asset managers": {
        "what": "Τη θέση των θεσμικών επενδυτών: συνταξιοδοτικά ταμεία, αμοιβαία κεφάλαια, ασφαλιστικές. Χρησιμοποιούν τα futures για να εκτεθούν ή να προστατέψουν μεγάλα χαρτοφυλάκια μετοχών.",
        "read": ["Είναι σχεδόν πάντα έντονα net long, γιατί έχουν μακροπρόθεσμη τοποθέτηση στις μετοχές.",
                 "Δεν μετράει τόσο το επίπεδο, όσο η <b>τάση</b>: αν μειώνουν σταθερά τα long για εβδομάδες, μειώνουν το ρίσκο.",
                 "Κινούνται αργά, οπότε δείχνουν την κατεύθυνση εβδομάδων και μηνών, όχι της ημέρας."],
        "market": ["Συνεχής αύξηση των long = σταθερή ροή χρήματος που στηρίζει μακροπρόθεσμα τον δείκτη.",
                   "Μεγάλη μείωση = οι θεσμικοί γίνονται αμυντικοί, συχνά πριν ή κατά τη διάρκεια διορθώσεων.",
                   "Συνδύασέ το με τα leveraged funds: αν και οι δύο αγοράζουν, η εικόνα είναι πιο καθαρή."],
    },
    "Non-commercials": {
        "what": "Τη θέση των μεγάλων κερδοσκόπων (funds, CTAs, traders) στην αναφορά Legacy. Είναι η κλασική «κερδοσκοπική» θέση που δείχνουν τα περισσότερα COT sites.",
        "read": ["Θετικό = net long, αρνητικό = net short.",
                 "Στο S&P η Legacy βάζει πολλούς θεσμικούς στους commercials, οπότε η κατηγορία είναι πιο «θολή» από τα leveraged funds του TFF.",
                 "Η <b>αλλαγή της εβδομάδας</b> και ο COT index λένε περισσότερα από το απόλυτο νούμερο."],
        "market": ["Αγορές μαζί με την άνοδο της τιμής = η τάση έχει στήριξη.",
                   "Ακραία θέση (index πάνω από 90 ή κάτω από 10) = αυξημένος κίνδυνος αντιστροφής.",
                   "Σύγκρινέ τα με τα leveraged funds του TFF: όταν δείχνουν το ίδιο, το σήμα είναι πιο καθαρό."],
    },
    "Commercials": {
        "what": "Τη θέση των hedgers στην αναφορά Legacy: τράπεζες, dealers και θεσμικοί που αντισταθμίζουν κίνδυνο.",
        "read": ["Κινούνται συνήθως αντίθετα από τους κερδοσκόπους: όταν οι non-commercials αγοράζουν, αυτοί πουλάνε.",
                 "Δεν είναι κατευθυντικό στοίχημα. Ακραίες θέσεις τους όμως συχνά συμπίπτουν με σημεία καμπής.",
                 "Μετράει η <b>τάση</b> των εβδομάδων, όχι μία αναφορά."],
        "market": ["Commercials σε ακραία long ζώνη (index πάνω από 80) = συχνά περιοχή πυθμένα.",
                   "Commercials σε ακραία short ζώνη = συχνά περιοχή κορυφής.",
                   "Χρησιμοποίησέ το ως φίλτρο πλαισίου για το weekly, όχι ως σήμα εισόδου."],
    },
    "Managed money": {
        "what": "Τη θέση των hedge funds και CTAs στα futures του χρυσού (COMEX). Είναι οι κερδοσκόποι που οδηγούν τις μεγάλες κινήσεις του χρυσού.",
        "read": ["Θετικό = net long, αρνητικό = net short. Στον χρυσό είναι συνήθως net long.",
                 "Η <b>αλλαγή της εβδομάδας</b> δείχνει αν μπαίνει ή φεύγει κερδοσκοπικό χρήμα.",
                 "Πολύ υψηλά long = «γεμάτο» trade, πολύ χαμηλά = λίγοι πιστεύουν στην άνοδο."],
        "market": ["Αύξηση των long μαζί με την τιμή = υγιής ανοδική τάση.",
                   "Ακραία long (COT index > 80) αυξάνει τον κίνδυνο απότομης πτώσης όταν αρχίσουν να κατοχυρώνουν κέρδη.",
                   "Ακραία χαμηλά long συχνά συμπίπτουν με περιοχές πυθμένα."],
    },
    "Swap dealers": {
        "what": "Τη θέση των τραπεζών που πουλάνε σε πελάτες προϊόντα συνδεδεμένα με τον χρυσό (swaps) και αντισταθμίζουν τον κίνδυνο στα futures.",
        "read": ["Είναι σχεδόν πάντα έντονα net short, γιατί αντισταθμίζουν τις αγορές των πελατών τους.",
                 "Κινούνται συνήθως αντίθετα από το managed money: όταν οι κερδοσκόποι αγοράζουν, αυτοί πουλάνε.",
                 "Δεν είναι κατευθυντικό στοίχημα, οπότε μην το διαβάζεις ως «οι τράπεζες ποντάρουν στην πτώση»."],
        "market": ["Χρήσιμο κυρίως ως επιβεβαίωση: αν μικραίνει το short τους ενώ η τιμή πέφτει, οι πωλήσεις εξαντλούνται.",
                   "Η κύρια πληροφορία για την κατεύθυνση έρχεται από το managed money."],
    },
    "COT index": {
        "what": "Πού βρίσκεται η σημερινή net θέση των κερδοσκόπων σε σχέση με τα τελευταία 3 χρόνια, σε κλίμακα 0–100. 0 = η πιο short (ή λιγότερο long) εβδομάδα της τριετίας, 100 = η πιο long.",
        "read": ["<b>Πάνω από 80:</b> οι κερδοσκόποι είναι πιο long από σχεδόν κάθε άλλη στιγμή της τριετίας.",
                 "<b>Κάτω από 20:</b> είναι πιο short από σχεδόν κάθε άλλη στιγμή.",
                 "<b>20–80:</b> ενδιάμεση ζώνη, χωρίς ακραία τοποθέτηση.",
                 "Προσοχή: μετράει τη <b>σχετική</b> θέση. Μπορεί να είναι 86 ενώ τα funds είναι ακόμα net short, απλώς λιγότερο short από συνήθως."],
        "market": ["Στα άκρα (πάνω από 90 ή κάτω από 10) η αγορά είναι «γεμάτη» από τη μία πλευρά. Μένουν λίγοι να συνεχίσουν την κίνηση, άρα αυξάνεται ο κίνδυνος αντιστροφής.",
                   "Δεν είναι σήμα αντιστροφής μόνο του. Μια τάση μπορεί να μείνει σε ακραία ζώνη για εβδομάδες.",
                   "Πρακτικά: σε ακραία ζώνη, πιο σφιχτά stops, μικρότερο μέγεθος, και μην κυνηγάς την κίνηση."],
    },
    "Open interest": {
        "what": "Τον συνολικό αριθμό ανοιχτών συμβολαίων futures, δηλαδή πόσες θέσεις δεν έχουν κλείσει ακόμα. Δείχνει πόσο χρήμα είναι «μέσα» στην αγορά.",
        "read": ["Αυξάνεται όταν ανοίγουν νέες θέσεις, μειώνεται όταν κλείνουν.",
                 "Δεν δείχνει κατεύθυνση μόνο του. Το διαβάζεις <b>μαζί με την τιμή</b>.",
                 "Μειώνεται συνήθως κοντά στη λήξη των τριμηνιαίων συμβολαίων (Μάρτιος, Ιούνιος, Σεπτέμβριος, Δεκέμβριος), λόγω rollover."],
        "market": ["Τιμή ↑ και open interest ↑ = νέο χρήμα μπαίνει στην άνοδο, η τάση είναι ισχυρή.",
                   "Τιμή ↑ και open interest ↓ = η άνοδος προέρχεται από κλείσιμο short, πιο αδύναμη.",
                   "Τιμή ↓ και open interest ↑ = νέα short, ισχυρή πτωτική πίεση.",
                   "Τιμή ↓ και open interest ↓ = κλείσιμο long, η πτώση μπορεί να εξαντλείται."],
    },
}


def _help_html(key: str, now: str) -> str:
    h = CARD_HELP[key]
    li = lambda xs: "".join(f"<li>{x}</li>" for x in xs)
    return (f"<div class='cot-help'><h4>Τι μετράει</h4><p>{h['what']}</p>"
            f"<h4>Πώς το διαβάζεις</h4><ul>{li(h['read'])}</ul>"
            f"<h4>Πώς επηρεάζει την αγορά</h4><ul>{li(h['market'])}</ul>"
            f"<h4>Τώρα</h4><p>{now}</p></div>")


def _card(col, key: str, label: str, value: str, delta: str, now: str, delta_color: str = "normal") -> None:
    col.metric(label, value, delta, delta_color=delta_color)
    with col.popover("Τι σημαίνει;", use_container_width=True):
        st.markdown(_help_html(key, now), unsafe_allow_html=True)


INFO = """
<div class="cot-info">
<h4>Τι είναι το COT report</h4>
<p>Το <b>Commitments of Traders</b> είναι εβδομαδιαία έκθεση της <b>CFTC</b>, της αμερικανικής ρυθμιστικής αρχής για τα futures.
Δείχνει πόσα συμβόλαια long και short κρατάει κάθε κατηγορία συμμετεχόντων. Είναι η μόνη επίσημη ματιά στο
<i>ποιος</i> είναι τοποθετημένος και <i>πώς</i>.</p>
<h4>Legacy και TFF</h4>
<ul>
<li><b>Legacy</b>: η παλιά, κλασική μορφή. Χωρίζει τους traders σε <b>commercials</b> (hedgers), <b>non-commercials</b>
(μεγάλοι κερδοσκόποι) και <b>non-reportables</b> (μικροί). Αυτή δείχνουν τα περισσότερα COT sites.</li>
<li><b>TFF</b> (Traders in Financial Futures): πιο λεπτομερής, μόνο για χρηματοοικονομικά futures. Χωρίζει σε
<b>dealers</b>, <b>asset managers</b>, <b>leveraged funds</b>, <b>other reportables</b> και <b>non-reportables</b>.
Για το S&P είναι πιο καθαρή, γιατί ξεχωρίζει τα hedge funds από τους θεσμικούς.</li>
<li><b>ES και MES</b>: το Micro (MES) είναι 1/10 του E-mini. Στο «ES + MES» οι θέσεις του MES διαιρούνται με το 10
και προστίθενται στο ES, ώστε όλα να μετρώνται σε ES-ισοδύναμα.</li>
</ul>
<h4>Πότε βγαίνει</h4>
<p>Οι θέσεις μετρώνται την <b>Τρίτη</b> και δημοσιεύονται την <b>Παρασκευή στις 22:30 ώρα Ελλάδας</b> (15:30 ET).
Όταν μεσολαβεί αργία, βγαίνει αργότερα. Άρα τα στοιχεία έχουν πάντα 3 ημέρες καθυστέρηση.</p>
<h4>Πώς το διαβάζουμε</h4>
<ul>
<li><b>Net θέση</b> = long − short. Πάνω από το 0 η ομάδα είναι συνολικά αγοραστής, κάτω από το 0 πωλητής.</li>
<li><b>Κερδοσκόποι</b> (Leveraged funds στο S&P, Managed money στον χρυσό): ακολουθούν την τάση. Όταν αυξάνουν
τα long μαζί με την τιμή, η τάση έχει «καύσιμα».</li>
<li><b>COT index</b> (0–100): πού βρίσκεται η σημερινή net θέση σε σχέση με την περίοδο που διαλέγεις (26, 52 ή 156 εβδομάδες).
Πάνω από 80 = πιο long (ή λιγότερο short) από σχεδόν κάθε άλλη εβδομάδα της περιόδου, κάτω από 20 = το αντίθετο. Μετράει τη σχετική θέση, όχι αν η ομάδα είναι net long ή short.</li>
<li><b>Net % OI</b>: η net θέση ως ποσοστό του open interest, για σύγκριση ανάμεσα σε συμβόλαια διαφορετικού μεγέθους.
<b>z-score</b>: πόσες τυπικές αποκλίσεις απέχει η net θέση από τον μέσο όρο του έτους (πάνω από ±2 = ασυνήθιστο).</li>
<li><b>Ακραίες θέσεις</b>: όταν όλοι είναι ήδη από τη μία πλευρά, μένουν λίγοι να αγοράσουν (ή να πουλήσουν).
Αυξάνεται ο κίνδυνος απότομης αντιστροφής ή short squeeze.</li>
</ul>
<h4>Πώς επηρεάζει την αγορά και το trading</h4>
<ul>
<li>Δεν είναι σήμα εισόδου. Είναι <b>φίλτρο πλαισίου</b> για το weekly και το daily bias.</li>
<li>Τιμή και κερδοσκόποι στην ίδια κατεύθυνση = υγιής τάση, ευνοεί το trend following.</li>
<li>Τιμή ανεβαίνει αλλά οι κερδοσκόποι μειώνουν long = η τάση χάνει δύναμη (απόκλιση).</li>
<li>COT index σε ακραία ζώνη = πιο σφιχτά stops, μην κυνηγάς την κίνηση.</li>
<li>Στο S&P μεγάλο μέρος των θέσεων είναι αντισταθμίσεις χαρτοφυλακίων. Γι' αυτό η <b>αλλαγή</b> από εβδομάδα
σε εβδομάδα λέει περισσότερα από το απόλυτο νούμερο.</li>
</ul>
</div>
"""


def render(theme: str = "dark") -> None:
    dark = theme == "dark"
    ink = "#E8ECFF" if dark else "#0B1F5C"
    card = "#060b1a" if dark else "#f3f6ff"
    line = "#1c2f6b" if dark else "#c9d6ff"
    st.markdown(f"""<style>
.cot-info{{background:{card};border:1px solid {line};border-left:3px solid #4169E1;border-radius:10px;
  padding:14px 18px;color:{ink};font-size:15px;line-height:1.55}}
.cot-info h4{{margin:12px 0 4px;font-size:13px;letter-spacing:.04em;text-transform:uppercase;color:{'#7E9CFF' if dark else '#1D4ED8'}}}
.cot-info h4:first-child{{margin-top:0}}
.cot-info p{{margin:0 0 6px}} .cot-info ul{{margin:0 0 6px;padding-left:20px}}
.cot-help{{font-size:14px;line-height:1.5;max-width:460px}}
.cot-help h4{{margin:10px 0 3px;font-size:12px;letter-spacing:.04em;text-transform:uppercase;color:{'#7E9CFF' if dark else '#1D4ED8'}}}
.cot-help h4:first-child{{margin-top:0}} .cot-help p{{margin:0 0 4px}} .cot-help ul{{margin:0 0 4px;padding-left:18px}}
</style>""", unsafe_allow_html=True)

    st.subheader("COT report: θέσεις των traders")
    with st.expander("Τι είναι το COT report και πώς επηρεάζει την αγορά", expanded=False):
        st.markdown(INFO, unsafe_allow_html=True)

    market = st.radio("Αγορά", ["S&P 500", "Χρυσός (COMEX)"], horizontal=True,
                      label_visibility="collapsed", key="cot_market")
    o1, o2, o3 = st.columns([1.2, 1, 1.2])
    lb = LOOKBACKS[o3.selectbox("Περίοδος COT index", list(LOOKBACKS), index=2, key="cot_lb")]
    sp = market == "S&P 500"
    try:
        if sp:
            contract = o1.radio("Συμβόλαιο", list(SP_CONTRACTS), index=0, horizontal=True, key="cot_contract")
            report = o2.radio("Αναφορά CFTC", list(SP_REPORTS), index=0, horizontal=True, key="cot_report",
                              help="TFF: dealers / asset managers / leveraged funds. Legacy: commercials / non-commercials.")
            rep = SP_REPORTS[report]
            m = {"groups": rep["groups"], "spec": rep["spec"], "inst": rep["inst"], "price": SP_PRICE,
                 "unit": SP_CONTRACTS[contract][1], "label": f"{contract} · {rep['title']}"}
            df = load_sp(report, contract)
        else:
            g = MARKETS[market]
            m = {**g, "inst": None, "label": "Χρυσός COMEX · Disaggregated"}
            df = fetch_cot(g["ds"], g["code"], tuple(c for x in g["groups"] for c in (x[1], x[2])), FETCH_WEEKS)
    except Exception as e:  # noqa: BLE001
        st.error(f"Δεν ήταν δυνατή η λήψη από την CFTC ({type(e).__name__}). Δοκίμασε ξανά σε λίγο.")
        return
    if len(df) < 3:
        st.error("Η CFTC δεν επέστρεψε στοιχεία.")
        return

    for name, lc, sc, *_ in m["groups"]:
        df[name] = df[lc] - df[sc]
    spec = m["spec"]
    roll = {g[0]: _rolling_index(df[g[0]], lb) for g in m["groups"]}
    full = df
    df = df.tail(SHOW_WEEKS).reset_index(drop=True)
    last, prev = df.iloc[-1], df.iloc[-2]

    # ---- Κάρτες ----
    c = st.columns(4)
    idx = _cot_index(full[spec], lb)
    win = full[spec].tail(lb)
    other = m["groups"][0][0] if m["groups"][0][0] != spec else m["groups"][1][0]
    d_spec, d_other = last[spec] - prev[spec], last[other] - prev[other]
    d_oi = last["open_interest_all"] - prev["open_interest_all"]
    side = lambda v: "net long" if v > 0 else "net short"
    flow = lambda d: "πρόσθεσαν αγορές / έκλεισαν short" if d > 0 else "πούλησαν / άνοιξαν short"
    _card(c[0], spec, f"{spec}: net", _fmt(last[spec]), _fmt(d_spec) + " εβδ.",
          f"{_fmt(last[spec])} συμβόλαια ({side(last[spec])}). Την τελευταία εβδομάδα {flow(d_spec)}: {_fmt(d_spec)}.")
    _card(c[1], "COT index", f"COT index ({spec}, {lb}w)", f"{idx:.0f}/100", _zone(idx, lb),
          f"{idx:.0f}/100: {_zone(idx, lb)}. Οι {spec} είναι {side(last[spec])} με {_fmt(last[spec])}, "
          f"σε σχέση με εύρος {_fmt(win.min())} έως {_fmt(win.max())} στις τελευταίες {lb} εβδομάδες.",
          delta_color="off")
    _card(c[2], other, f"{other}: net", _fmt(last[other]), _fmt(d_other) + " εβδ.",
          f"{_fmt(last[other])} συμβόλαια ({side(last[other])}), αλλαγή εβδομάδας {_fmt(d_other)}.")
    _card(c[3], "Open interest", "Open interest", _fmt(last['open_interest_all']).lstrip("+"), _fmt(d_oi) + " εβδ.",
          f"{_fmt(last['open_interest_all']).lstrip('+')} ανοιχτά συμβόλαια, "
          f"{'αυξήθηκαν' if d_oi > 0 else 'μειώθηκαν'} κατά {_fmt(abs(d_oi)).lstrip('+')} την τελευταία εβδομάδα.")
    st.markdown(f"**Αναφορά:** Τρίτη {last['date']:%d/%m/%Y} · {m['label']} · {m['unit']} · πηγή CFTC")

    tpl = "plotly_dark" if dark else "plotly_white"
    bg = "rgba(0,0,0,0)"

    # ---- Σύνοψη θέσεων (όλες οι ομάδες, και οι δύο αναφορές για το S&P) ----
    st.markdown("### Σύνοψη θέσεων")
    rows = []
    if sp:
        for rname, r in SP_REPORTS.items():
            try:
                d = full if rname == report else load_sp(rname, contract)
            except Exception:  # noqa: BLE001
                continue
            if len(d) < 3:
                continue
            for x in group_metrics(d, r["groups"]):
                rows.append({"Αναφορά": rname, **x})
    else:
        rows = [{"Αναφορά": "Disaggregated", **x} for x in group_metrics(full, m["groups"])]
    if rows:
        num = {k: st.column_config.NumberColumn(format="%d") for k in ("Long", "Short", "Net", "Αλλαγή εβδ.")}
        num.update({k: st.column_config.ProgressColumn(k, min_value=0, max_value=100, format="%d")
                    for k in ("Index 26w", "Index 52w", "Index 156w")})
        num["Net % OI"] = st.column_config.NumberColumn(format="%.1f%%")
        num["z-score 52w"] = st.column_config.NumberColumn(format="%+.2f")
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True, column_config=num)
        st.caption("Index = COT index 0–100 στην αντίστοιχη περίοδο. Net % OI = net θέση ως ποσοστό του open interest. "
                   "z-score 52w = απόσταση από τον μέσο όρο του έτους σε τυπικές αποκλίσεις."
                   + (" Στο ES + MES όλα είναι σε ES-ισοδύναμα." if sp and contract == "ES + MES" else ""))

    # ---- Κυλιόμενος COT index ----
    figi = go.Figure()
    show = [spec] + ([m["inst"]] if m.get("inst") and m["inst"] != spec else [])
    colors = {g[0]: g[3] for g in m["groups"]}
    for name in show:
        s = roll[name].tail(SHOW_WEEKS).reset_index(drop=True)
        figi.add_trace(go.Scatter(x=df["date"], y=s, name=name, mode="lines",
                                  line=dict(width=2.4 if name == spec else 1.6, color=colors.get(name, "#4169E1")),
                                  hovertemplate="%{x|%d/%m/%Y}<br>" + name + ": %{y:.0f}/100<extra></extra>"))
    figi.add_hrect(y0=80, y1=100, fillcolor="rgba(74,222,128,.12)", line_width=0)
    figi.add_hrect(y0=0, y1=20, fillcolor="rgba(248,113,113,.12)", line_width=0)
    figi.update_layout(template=tpl, height=320, margin=dict(l=10, r=10, t=44, b=10),
                       paper_bgcolor=bg, plot_bgcolor=bg, font=dict(color=ink), hovermode="x unified",
                       title=dict(text=f"COT index στον χρόνο (κυλιόμενο παράθυρο {lb} εβδομάδων)", font=dict(size=16)),
                       yaxis=dict(range=[0, 100], title="0–100"), legend=dict(orientation="h", y=-0.18))
    st.plotly_chart(figi, use_container_width=True, config=ZOOM_CFG)

    # ---- Διάγραμμα 1: net θέσεις + τιμή ----
    fig = go.Figure()
    for name, _, _, color, _ in m["groups"]:
        fig.add_trace(go.Scatter(x=df["date"], y=df[name], name=name, mode="lines",
                                 line=dict(width=2.6 if name == spec else 1.8, color=color),
                                 hovertemplate="%{x|%d/%m/%Y}<br>" + name + ": %{y:,.0f}<extra></extra>"))
    px = fetch_price(m["price"])
    if len(px):
        px = px[px.index >= df["date"].min()]
        fig.add_trace(go.Scatter(x=px.index, y=px.values, name="Τιμή (δεξιός άξονας)", yaxis="y2", mode="lines",
                                 line=dict(width=1.6, color=ink, dash="dot"),
                                 hovertemplate="%{x|%d/%m/%Y}<br>Τιμή %{y:,.1f}<extra></extra>"))
    fig.add_hline(y=0, line_width=1, line_color=line)
    fig.update_layout(template=tpl, height=440, margin=dict(l=10, r=10, t=40, b=10),
                      paper_bgcolor=bg, plot_bgcolor=bg, font=dict(color=ink),
                      title=dict(text="Net θέσεις ανά ομάδα (long − short) και τιμή", font=dict(size=16)),
                      legend=dict(orientation="h", y=-0.12), hovermode="x unified",
                      yaxis=dict(title="Net συμβόλαια", separatethousands=True),
                      yaxis2=dict(overlaying="y", side="right", showgrid=False, title="Τιμή"),
                      xaxis=dict(
                          rangeselector=dict(
                              buttons=[dict(count=3, label="3M", step="month", stepmode="backward"),
                                       dict(count=6, label="6M", step="month", stepmode="backward"),
                                       dict(count=1, label="1Y", step="year", stepmode="backward"),
                                       dict(count=2, label="2Y", step="year", stepmode="backward"),
                                       dict(step="all", label="Όλα")],
                              bgcolor=card, activecolor="#4169E1", bordercolor=line, borderwidth=1,
                              font=dict(color=ink), x=0, y=1.02),
                          rangeslider=dict(visible=True, thickness=0.08, bgcolor=card, bordercolor=line),
                          type="date"))
    fig.update_layout(height=560, margin=dict(l=10, r=10, t=80, b=10), legend=dict(orientation="h", y=-0.28))
    st.plotly_chart(fig, use_container_width=True, config=ZOOM_CFG)

    # ---- Διάγραμμα 2: εβδομαδιαία αλλαγή κερδοσκόπων (26 εβδ.) ----
    ch = df[["date", spec]].copy()
    ch["chg"] = ch[spec].diff()
    ch = ch.tail(26)
    up, dn = ("#4ADE80", "#F87171") if dark else ("#15803D", "#B91C1C")
    fig2 = go.Figure(go.Bar(x=ch["date"], y=ch["chg"], marker_color=[up if v >= 0 else dn for v in ch["chg"]],
                            hovertemplate="%{x|%d/%m/%Y}<br>Αλλαγή %{y:+,.0f}<extra></extra>"))
    fig2.update_layout(template=tpl, height=280, margin=dict(l=10, r=10, t=40, b=10),
                       paper_bgcolor=bg, plot_bgcolor=bg, font=dict(color=ink),
                       title=dict(text=f"{spec}: εβδομαδιαία αλλαγή net θέσης (6 μήνες)", font=dict(size=16)),
                       yaxis=dict(separatethousands=True), showlegend=False)

    # ---- Διάγραμμα 3: COT index gauge ----
    fig3 = go.Figure(go.Indicator(
        mode="gauge+number", value=idx, number=dict(suffix="/100", valueformat=".0f", font=dict(size=34, color=ink)),
        title=dict(text=f"COT index {spec} ({lb} εβδομάδες)", font=dict(size=15, color=ink)),
        gauge=dict(axis=dict(range=[0, 100], tickcolor=ink), bar=dict(color="#4169E1", thickness=0.3),
                   bgcolor=bg, borderwidth=0,
                   steps=[dict(range=[0, 20], color="rgba(248,113,113,.35)"),
                          dict(range=[20, 80], color="rgba(148,163,184,.18)"),
                          dict(range=[80, 100], color="rgba(74,222,128,.35)")])))
    fig3.update_layout(height=280, margin=dict(l=20, r=20, t=50, b=10), paper_bgcolor=bg, font=dict(color=ink))

    a, b = st.columns([3, 2])
    a.plotly_chart(fig2, use_container_width=True, config=ZOOM_CFG)
    b.plotly_chart(fig3, use_container_width=True)

    # ---- Επίπεδα COT πάνω στην τιμή ----
    _levels_section(df, m, spec, tpl, bg, ink, card, line, dark)

    # ---- Πίνακας τελευταίας εβδομάδας ----
    rows = []
    for name, lc, sc, _, desc in m["groups"]:
        rows.append({"Ομάδα": name, "Long": int(last[lc]), "Short": int(last[sc]), "Net": int(last[name]),
                     "Αλλαγή net (εβδ.)": int(last[name] - prev[name]), "Ποιοι είναι": desc})
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True,
                 column_config={k: st.column_config.NumberColumn(format="%d")
                                for k in ("Long", "Short", "Net", "Αλλαγή net (εβδ.)")})


def _levels_section(df, m, spec, tpl, bg, ink, card, line, dark) -> None:
    st.markdown("### Επίπεδα από το COT πάνω στην τιμή")
    tf = st.radio("Κεριά", ["Ημερήσια", "Εβδομαδιαία"], horizontal=True, key="cot_tf")
    weekly = fetch_ohlc(m["price"], "1wk")
    ohlc = weekly if tf == "Εβδομαδιαία" else fetch_ohlc(m["price"], "1d")
    if ohlc.empty:
        ohlc = weekly
    if ohlc.empty:
        st.info("Δεν ήρθαν τιμές για το γράφημα επιπέδων. Δοκίμασε ξανά σε λίγο.")
        return
    ohlc = ohlc[ohlc.index >= df["date"].min() - pd.Timedelta(days=7)]
    # τιμή της εβδομάδας κάθε αναφοράς (εβδομαδιαίο κερί που περιέχει την Τρίτη)
    base = weekly if not weekly.empty else ohlc
    wk = base.reindex(df["date"], method="ffill")
    wk.index = df.index
    close = wk["Close"]

    groups = [spec]
    inst = m.get("inst")
    if inst and inst in df.columns and inst != spec:
        groups.append(inst)
    colors = {g[0]: g[3] for g in m["groups"]}

    fig = go.Figure(go.Candlestick(x=ohlc.index, open=ohlc["Open"], high=ohlc["High"], low=ohlc["Low"],
                                   close=ohlc["Close"], name=f"Τιμή ({tf.lower()})",
                                   increasing_line_color="#4ADE80" if dark else "#15803D",
                                   decreasing_line_color="#F87171" if dark else "#B91C1C"))
    levels = []
    for g in groups:
        cb = cost_basis(df[g], close)
        side = "short" if df[g].iloc[-1] < 0 else "long"
        fig.add_trace(go.Scatter(x=df["date"], y=cb, mode="lines", name=f"Μέση τιμή εισόδου {g} (net {side})",
                                 line=dict(color=colors.get(g, "#4169E1"), width=2.4, shape="hv"),
                                 hovertemplate="%{x|%d/%m/%Y}<br>" + g + ": %{y:,.1f}<extra></extra>"))
        if pd.notna(cb.iloc[-1]):
            levels.append((f"Μέση τιμή εισόδου {g} (net {side})", float(cb.iloc[-1]), colors.get(g, "#4169E1")))

    # ακραίες εβδομάδες
    n = df[spec]
    rng = n.max() - n.min()
    idx = (n - n.min()) / rng * 100 if rng else n * 0 + 50
    hi, lo = idx >= 90, idx <= 10
    fig.add_trace(go.Scatter(x=df["date"][hi], y=wk["High"][hi] * 1.012, mode="markers", name="COT index ≥ 90",
                             marker=dict(symbol="triangle-down", size=11, color="#F87171"),
                             hovertemplate="%{x|%d/%m/%Y}<br>COT index ≥ 90<extra></extra>"))
    fig.add_trace(go.Scatter(x=df["date"][lo], y=wk["Low"][lo] * 0.988, mode="markers", name="COT index ≤ 10",
                             marker=dict(symbol="triangle-up", size=11, color="#4ADE80"),
                             hovertemplate="%{x|%d/%m/%Y}<br>COT index ≤ 10<extra></extra>"))

    # εβδομάδες μεγάλης ροής
    chg = n.diff()
    big = chg.abs() > 2 * chg.std()
    fig.add_trace(go.Scatter(x=df["date"][big], y=close[big], mode="markers", name="Μεγάλη ροή (> 2σ)",
                             marker=dict(size=13, color=["#4ADE80" if v > 0 else "#F87171" for v in chg[big]],
                                         line=dict(width=2, color=ink), opacity=0.85),
                             customdata=chg[big],
                             hovertemplate="%{x|%d/%m/%Y}<br>Αλλαγή %{customdata:+,.0f}<br>Τιμή %{y:,.1f}<extra></extra>"))
    for t, v, c in levels:
        fig.add_hline(y=v, line_dash="dot", line_color=c, line_width=1.2,
                      annotation_text=f"{v:,.0f}", annotation_position="right", annotation_font_color=c)

    fig.update_layout(template=tpl, height=620, margin=dict(l=10, r=60, t=70, b=10),
                      paper_bgcolor=bg, plot_bgcolor=bg, font=dict(color=ink), hovermode="x unified",
                      title=dict(text=f"{m['price']}: {tf.lower()} κεριά και επίπεδα COT", font=dict(size=16)),
                      legend=dict(orientation="h", y=-0.22),
                      xaxis=dict(rangeslider=dict(visible=False), type="date",
                                 rangeselector=dict(
                                     buttons=[dict(count=1, label="1M", step="month", stepmode="backward"),
                                              dict(count=3, label="3M", step="month", stepmode="backward"),
                                              dict(count=6, label="6M", step="month", stepmode="backward"),
                                              dict(count=1, label="1Y", step="year", stepmode="backward"),
                                              dict(count=2, label="2Y", step="year", stepmode="backward"),
                                              dict(step="all", label="Όλα")],
                                     bgcolor=card, activecolor="#4169E1", bordercolor=line, borderwidth=1,
                                     font=dict(color=ink), x=0, y=1.02)),
                      yaxis=dict(title="Τιμή", side="left"))
    if tf == "Ημερήσια":
        x1 = ohlc.index.max() + pd.Timedelta(days=5)
        fig.update_xaxes(range=[x1 - pd.Timedelta(days=183), x1],
                         rangebreaks=[dict(bounds=["sat", "mon"])])
        win = ohlc[ohlc.index >= x1 - pd.Timedelta(days=183)]
        ys = [win["Low"].min(), win["High"].max()] + [v for _, v, _ in levels]
        pad = (max(ys) - min(ys)) * 0.06
        fig.update_yaxes(range=[min(ys) - pad, max(ys) + pad])
    st.plotly_chart(fig, use_container_width=True, config=ZOOM_CFG)
    with st.popover("Τι σημαίνει αυτό το γράφημα;", use_container_width=True):
        st.markdown(LEVELS_HELP, unsafe_allow_html=True)

    # πίνακας επιπέδων
    rows = []
    last_px = float(ohlc["Close"].iloc[-1])
    for t, v, _ in levels:
        rows.append({"Επίπεδο": t, "Τιμή": round(v, 1), "Απόσταση από τιμή": f"{(last_px / v - 1) * 100:+.1f}%"})
    for d in df["date"][big].tail(5)[::-1]:
        i = df.index[df["date"] == d][0]
        rows.append({"Επίπεδο": f"Μεγάλη ροή {d:%d/%m/%Y} ({_fmt(chg[i])})",
                     "Τιμή": f"{wk['Low'][i]:,.0f} – {wk['High'][i]:,.0f}",
                     "Απόσταση από τιμή": f"{(last_px / close[i] - 1) * 100:+.1f}%"})
    ext = df["date"][hi | lo]
    if len(ext):
        d = ext.iloc[-1]; i = df.index[df["date"] == d][0]
        rows.append({"Επίπεδο": f"Τελευταία ακραία εβδομάδα {d:%d/%m/%Y} (index {idx[i]:.0f})",
                     "Τιμή": f"{wk['Low'][i]:,.0f} – {wk['High'][i]:,.0f}",
                     "Απόσταση από τιμή": f"{(last_px / close[i] - 1) * 100:+.1f}%"})
    st.dataframe(pd.DataFrame(rows).astype(str), hide_index=True, use_container_width=True)
