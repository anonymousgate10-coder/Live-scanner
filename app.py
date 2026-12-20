"""Win Dashboard: ένα εργαλείο για την προετοιμασία και το session σε ES/MES.

Σήμερα   η απόφαση της ημέρας: verdict, φανάρι VIX, futures, bias, ανακοινώσεις, checklist
Αγορές   πώς πάνε οι υπόλοιπες αγορές
Γράφημα  TradingView
Βάθος    ομόλογα & Fed, COT, εβδομάδα, κέρδη, νέα, πηγές

Ανάλυση και εκπαίδευση, όχι επενδυτική συμβουλή.
"""
from datetime import datetime

import streamlit as st

import data
import tab_depth
import tab_markets
import tab_today
import tv_widgets as tv
import ui

st.set_page_config(page_title="Win Dashboard", page_icon="📈", layout="wide", initial_sidebar_state="collapsed")
MODE = ui.theme()
ui.css(MODE)

now = datetime.now(data.ATHENS)
ui.header(now, data.market_status(now)[1])
tv.ticker_tape(MODE)

NAMES = ["Σήμερα", "Αγορές", "Γράφημα", "Βάθος"]
try:
    tabs = st.tabs(NAMES, key="tab", on_change="rerun")    # φορτώνει μόνο την ανοιχτή καρτέλα
    is_open = [t.open for t in tabs]
except TypeError:                                           # παλιότερο Streamlit: φορτώνει όλες
    tabs, is_open = st.tabs(NAMES), [True] * len(NAMES)


def chart() -> None:
    c1, c2 = st.columns([2, 1])
    sym = c1.selectbox("Σύμβολο", list(tv.CHART_SYMBOLS), index=0)
    tf = c2.selectbox("Timeframe", ["1", "5", "15", "60", "240", "D", "W"], index=2,
                      format_func=lambda x: {"1": "1 λεπτό", "5": "5 λεπτά", "15": "15 λεπτά", "60": "1 ώρα",
                                             "240": "4 ώρες", "D": "Ημέρα", "W": "Εβδομάδα"}[x])
    tv.advanced_chart(tv.CHART_SYMBOLS[sym], tf, MODE)


for tab, shown, render in zip(tabs, is_open, (lambda: tab_today.render(MODE), lambda: tab_markets.render(MODE), chart,
                                              lambda: tab_depth.render(MODE))):
    if shown:
        with tab:
            render()

# Όταν αλλάζει το θέμα από το μενού (⋮ → Light/Dark), ξαναφορτώνει τη σελίδα ΜΙΑ φορά,
# ώστε τα widgets του TradingView να πάρουν τα σωστά χρώματα.
ui.embed(f"""<script>
const want = "{MODE}";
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
</script>""", 1)
