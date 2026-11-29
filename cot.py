"""Καρτέλα COT: Commitments of Traders της CFTC για S&P 500 (E-mini) και χρυσό (COMEX).

Πηγή: CFTC Public Reporting Environment (publicreporting.cftc.gov), futures only.
- S&P 500: Traders in Financial Futures (TFF), dataset gpe5-46if, κωδικός 13874A
- Χρυσός: Disaggregated, dataset 72hh-3qpy, κωδικός 088691
"""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st
import yfinance as yf

API = "https://publicreporting.cftc.gov/resource/{ds}.json"
WEEKS = 156
ZOOM_CFG = {"scrollZoom": True, "displayModeBar": True, "displaylogo": False,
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


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def fetch_cot(ds: str, code: str, cols: tuple[str, ...]) -> pd.DataFrame:
    params = {
        "cftc_contract_market_code": code,
        "$order": "report_date_as_yyyy_mm_dd DESC",
        "$limit": WEEKS,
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


def _cot_index(s: pd.Series) -> float:
    lo, hi = s.min(), s.max()
    return float((s.iloc[-1] - lo) / (hi - lo) * 100) if hi > lo else 50.0


def _zone(idx: float) -> str:
    if idx >= 80:
        return "υψηλό 3ετίας"
    if idx <= 20:
        return "χαμηλό 3ετίας"
    return "ενδιάμεση ζώνη"


def bias_snapshot() -> dict | None:
    """Στοιχεία για τον παράγοντα COT του bias (leveraged funds στο E-mini S&P 500)."""
    m = MARKETS["S&P 500 (E-mini)"]
    df = fetch_cot(m["ds"], m["code"], tuple(c for g in m["groups"] for c in (g[1], g[2])))
    if len(df) < 2:
        return None
    lev = df["lev_money_positions_long"] - df["lev_money_positions_short"]
    am = df["asset_mgr_positions_long"] - df["asset_mgr_positions_short"]
    return {"date": f"{df['date'].iloc[-1]:%d/%m}", "lev_net": int(lev.iloc[-1]),
            "lev_chg": int(lev.iloc[-1] - lev.iloc[-2]), "lev_idx": round(_cot_index(lev)),
            "am_net": int(am.iloc[-1]), "am_chg": int(am.iloc[-1] - am.iloc[-2]),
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
<h4>Πότε βγαίνει</h4>
<p>Οι θέσεις μετρώνται την <b>Τρίτη</b> και δημοσιεύονται την <b>Παρασκευή στις 22:30 ώρα Ελλάδας</b> (15:30 ET).
Όταν μεσολαβεί αργία, βγαίνει αργότερα. Άρα τα στοιχεία έχουν πάντα 3 ημέρες καθυστέρηση.</p>
<h4>Πώς το διαβάζουμε</h4>
<ul>
<li><b>Net θέση</b> = long − short. Πάνω από το 0 η ομάδα είναι συνολικά αγοραστής, κάτω από το 0 πωλητής.</li>
<li><b>Κερδοσκόποι</b> (Leveraged funds στο S&P, Managed money στον χρυσό): ακολουθούν την τάση. Όταν αυξάνουν
τα long μαζί με την τιμή, η τάση έχει «καύσιμα».</li>
<li><b>COT index</b> (0–100): πού βρίσκεται η σημερινή net θέση σε σχέση με τα τελευταία 3 χρόνια.
Πάνω από 80 = πιο long (ή λιγότερο short) από σχεδόν κάθε άλλη εβδομάδα των 3 ετών, κάτω από 20 = το αντίθετο. Μετράει τη σχετική θέση, όχι αν η ομάδα είναι net long ή short.</li>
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

    choice = st.radio("Αγορά", list(MARKETS), horizontal=True, label_visibility="collapsed")
    m = MARKETS[choice]
    cols = tuple(c for g in m["groups"] for c in (g[1], g[2]))
    try:
        df = fetch_cot(m["ds"], m["code"], cols)
    except Exception as e:  # noqa: BLE001
        st.error(f"Δεν ήταν δυνατή η λήψη από την CFTC ({type(e).__name__}). Δοκίμασε ξανά σε λίγο.")
        return
    if df.empty:
        st.error("Η CFTC δεν επέστρεψε στοιχεία.")
        return

    for name, lc, sc, *_ in m["groups"]:
        df[name] = df[lc] - df[sc]
    last, prev = df.iloc[-1], df.iloc[-2]
    spec = m["spec"]

    # ---- Κάρτες ----
    c = st.columns(4)
    idx = _cot_index(df[spec])
    other = m["groups"][0][0] if m["groups"][0][0] != spec else m["groups"][1][0]
    d_spec, d_other = last[spec] - prev[spec], last[other] - prev[other]
    d_oi = last["open_interest_all"] - prev["open_interest_all"]
    side = lambda v: "net long" if v > 0 else "net short"
    flow = lambda d: "πρόσθεσαν αγορές / έκλεισαν short" if d > 0 else "πούλησαν / άνοιξαν short"
    _card(c[0], spec, f"{spec}: net", _fmt(last[spec]), _fmt(d_spec) + " εβδ.",
          f"{_fmt(last[spec])} συμβόλαια ({side(last[spec])}). Την τελευταία εβδομάδα {flow(d_spec)}: {_fmt(d_spec)}.")
    _card(c[1], "COT index", f"COT index ({spec})", f"{idx:.0f}/100", _zone(idx),
          f"{idx:.0f}/100: {_zone(idx)}. Οι {spec} είναι {side(last[spec])} με {_fmt(last[spec])}, "
          f"σε σχέση με εύρος {_fmt(df[spec].min())} έως {_fmt(df[spec].max())} στα 3 χρόνια.", delta_color="off")
    _card(c[2], other, f"{other}: net", _fmt(last[other]), _fmt(d_other) + " εβδ.",
          f"{_fmt(last[other])} συμβόλαια ({side(last[other])}), αλλαγή εβδομάδας {_fmt(d_other)}.")
    _card(c[3], "Open interest", "Open interest", _fmt(last['open_interest_all']).lstrip("+"), _fmt(d_oi) + " εβδ.",
          f"{_fmt(last['open_interest_all']).lstrip('+')} ανοιχτά συμβόλαια, "
          f"{'αυξήθηκαν' if d_oi > 0 else 'μειώθηκαν'} κατά {_fmt(abs(d_oi)).lstrip('+')} την τελευταία εβδομάδα.")
    st.markdown(f"**Αναφορά:** Τρίτη {last['date']:%d/%m/%Y} · {m['unit']} · πηγή CFTC")

    tpl = "plotly_dark" if dark else "plotly_white"
    bg = "rgba(0,0,0,0)"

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
        title=dict(text=f"COT index {spec} (3 χρόνια)", font=dict(size=15, color=ink)),
        gauge=dict(axis=dict(range=[0, 100], tickcolor=ink), bar=dict(color="#4169E1", thickness=0.3),
                   bgcolor=bg, borderwidth=0,
                   steps=[dict(range=[0, 20], color="rgba(248,113,113,.35)"),
                          dict(range=[20, 80], color="rgba(148,163,184,.18)"),
                          dict(range=[80, 100], color="rgba(74,222,128,.35)")])))
    fig3.update_layout(height=280, margin=dict(l=20, r=20, t=50, b=10), paper_bgcolor=bg, font=dict(color=ink))

    a, b = st.columns([3, 2])
    a.plotly_chart(fig2, use_container_width=True, config=ZOOM_CFG)
    b.plotly_chart(fig3, use_container_width=True)

    # ---- Πίνακας τελευταίας εβδομάδας ----
    rows = []
    for name, lc, sc, _, desc in m["groups"]:
        rows.append({"Ομάδα": name, "Long": int(last[lc]), "Short": int(last[sc]), "Net": int(last[name]),
                     "Αλλαγή net (εβδ.)": int(last[name] - prev[name]), "Ποιοι είναι": desc})
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True,
                 column_config={k: st.column_config.NumberColumn(format="%d")
                                for k in ("Long", "Short", "Net", "Αλλαγή net (εβδ.)")})
