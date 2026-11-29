"""
Δωρεάν widgets του TradingView (https://www.tradingview.com/widget-docs/).
Οι τιμές φορτώνουν απευθείας από το TradingView στον browser και ενημερώνονται ζωντανά.
Για όσα σύμβολα δεν έχουν δωρεάν real-time, το TradingView δείχνει καθυστερημένες τιμές.
"""
import json

import streamlit.components.v1 as components

# Σύμβολα που δίνονται στα δημόσια widgets (CFD/δείκτες, όχι CME futures που απαιτούν άδεια).
TICKER_TAPE = [
    {"proName": "FOREXCOM:SPXUSD", "title": "S&P 500"},
    {"proName": "FOREXCOM:NSXUSD", "title": "Nasdaq 100"},
    {"proName": "FOREXCOM:DJI", "title": "Dow Jones"},
    {"proName": "TVC:VIX", "title": "VIX"},
    {"proName": "TVC:US10Y", "title": "US 10Y"},
    {"proName": "TVC:DXY", "title": "DXY"},
    {"proName": "INDEX:DEU40", "title": "DAX"},
    {"proName": "TVC:SX5E", "title": "Euro Stoxx 50"},
    {"proName": "INDEX:NKY", "title": "Nikkei 225"},
    {"proName": "TVC:USOIL", "title": "WTI"},
    {"proName": "TVC:GOLD", "title": "Χρυσός"},
    {"proName": "FX:EURUSD", "title": "EUR/USD"},
]

MARKET_TABS = [
    {"title": "ΗΠΑ", "symbols": [
        {"s": "FOREXCOM:SPXUSD", "d": "S&P 500"},
        {"s": "FOREXCOM:NSXUSD", "d": "Nasdaq 100"},
        {"s": "FOREXCOM:DJI", "d": "Dow Jones"},
        {"s": "TVC:RUT", "d": "Russell 2000"},
        {"s": "TVC:VIX", "d": "VIX"},
    ]},
    {"title": "Ευρώπη", "symbols": [
        {"s": "TVC:SX5E", "d": "Euro Stoxx 50"},
        {"s": "INDEX:DEU40", "d": "DAX"},
        {"s": "FOREXCOM:UKXGBP", "d": "FTSE 100"},
        {"s": "INDEX:CAC40", "d": "CAC 40"},
    ]},
    {"title": "Ασία", "symbols": [
        {"s": "INDEX:NKY", "d": "Nikkei 225"},
        {"s": "TVC:HSI", "d": "Hang Seng"},
        {"s": "SSE:000001", "d": "Shanghai Composite"},
        {"s": "TVC:KOSPI", "d": "KOSPI"},
    ]},
    {"title": "Ομόλογα", "symbols": [
        {"s": "TVC:US02Y", "d": "US 2Y"},
        {"s": "TVC:US05Y", "d": "US 5Y"},
        {"s": "TVC:US10Y", "d": "US 10Y"},
        {"s": "TVC:US30Y", "d": "US 30Y"},
    ]},
    {"title": "Δολάριο & εμπορεύματα", "symbols": [
        {"s": "TVC:DXY", "d": "Δείκτης δολαρίου"},
        {"s": "FX:EURUSD", "d": "EUR/USD"},
        {"s": "TVC:USOIL", "d": "Πετρέλαιο WTI"},
        {"s": "TVC:GOLD", "d": "Χρυσός"},
    ]},
]

CHART_SYMBOLS = {
    "S&P 500": "FOREXCOM:SPXUSD",
    "Nasdaq 100": "FOREXCOM:NSXUSD",
    "Dow Jones": "FOREXCOM:DJI",
    "VIX": "TVC:VIX",
    "US 10Y": "TVC:US10Y",
    "DAX": "INDEX:DEU40",
    "Nikkei 225": "INDEX:NKY",
}


def _widget(script: str, config: dict, height: int) -> None:
    cfg = json.dumps(config, ensure_ascii=False).replace("</", "<\\/")
    html = f"""
<div class="tradingview-widget-container" style="height:100%;width:100%">
  <div class="tradingview-widget-container__widget" style="height:100%;width:100%"></div>
  <script type="text/javascript"
    src="https://s3.tradingview.com/external-embedding/{script}" async>
  {cfg}
  </script>
</div>"""
    components.html(html, height=height)


def ticker_tape(theme: str = "light") -> None:
    _widget("embed-widget-ticker-tape.js", {
        "symbols": TICKER_TAPE, "showSymbolLogo": False, "isTransparent": True,
        "displayMode": "adaptive", "colorTheme": theme, "locale": "el_GR",
    }, height=78)


def market_overview(theme: str = "light", height: int = 560) -> None:
    _widget("embed-widget-market-overview.js", {
        "tabs": MARKET_TABS, "colorTheme": theme, "dateRange": "1D", "showChart": True,
        "locale": "el_GR", "isTransparent": True, "showSymbolLogo": False,
        "showFloatingTooltip": True, "width": "100%", "height": height,
        "plotLineColorGrowing": "rgba(17,112,63,1)", "plotLineColorFalling": "rgba(179,38,30,1)",
        "belowLineFillColorGrowing": "rgba(17,112,63,0.12)",
        "belowLineFillColorFalling": "rgba(179,38,30,0.12)",
    }, height=height + 10)


def advanced_chart(symbol: str, interval: str = "15", theme: str = "light", height: int = 560) -> None:
    _widget("embed-widget-advanced-chart.js", {
        "autosize": True, "symbol": symbol, "interval": interval, "timezone": "Europe/Athens",
        "theme": theme, "style": "1", "locale": "el_GR", "allow_symbol_change": True,
        "hide_side_toolbar": False, "calendar": False,
        "studies": ["STD;EMA", "STD;VWAP"], "support_host": "https://www.tradingview.com",
    }, height=height)

