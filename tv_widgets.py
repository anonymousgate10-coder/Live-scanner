"""
Δωρεάν widgets του TradingView (https://www.tradingview.com/widget-docs/).
Οι τιμές φορτώνουν απευθείας από το TradingView στον browser και ενημερώνονται ζωντανά.
Για όσα σύμβολα δεν έχουν δωρεάν real-time, το TradingView δείχνει καθυστερημένες τιμές.
"""
import json

import ui

# Σύμβολα που δίνονται στα δημόσια widgets (CFD/δείκτες, όχι CME futures που απαιτούν άδεια).
# Το VIX (CFD) λείπει επίτηδες: ακολουθεί τα futures του VIX και δείχνει άλλο νούμερο από το VIX
# (π.χ. 19,18 όταν το VIX είχε κλείσει 17,39), άρα και άλλη ζώνη από το φανάρι.
TICKER_TAPE = [
    {"proName": "FOREXCOM:SPXUSD", "title": "S&P 500"},
    {"proName": "FOREXCOM:NSXUSD", "title": "Nasdaq 100"},
    {"proName": "FOREXCOM:DJI", "title": "Dow Jones"},
    {"proName": "CAPITALCOM:DXY", "title": "DXY"},
    {"proName": "INDEX:DEU40", "title": "DAX"},
    {"proName": "PEPPERSTONE:EUSTX50", "title": "Euro Stoxx 50"},
    {"proName": "INDEX:NKY", "title": "Nikkei 225"},
    {"proName": "OANDA:WTICOUSD", "title": "WTI"},
    {"proName": "OANDA:XAUUSD", "title": "Χρυσός"},
    {"proName": "OANDA:XAGUSD", "title": "Ασήμι"},
    {"proName": "BITSTAMP:BTCUSD", "title": "Bitcoin"},
    {"proName": "FX:EURUSD", "title": "EUR/USD"},
]

MARKET_TABS = [
    {"title": "ΗΠΑ", "symbols": [
        {"s": "FOREXCOM:SPXUSD", "d": "S&P 500"},
        {"s": "FOREXCOM:NSXUSD", "d": "Nasdaq 100"},
        {"s": "FOREXCOM:DJI", "d": "Dow Jones"},
        {"s": "PEPPERSTONE:US2000", "d": "Russell 2000"},
    ]},
    {"title": "Ευρώπη", "symbols": [
        {"s": "PEPPERSTONE:EUSTX50", "d": "Euro Stoxx 50"},
        {"s": "INDEX:DEU40", "d": "DAX"},
        {"s": "FOREXCOM:UKXGBP", "d": "FTSE 100"},
        {"s": "INDEX:CAC40", "d": "CAC 40"},
    ]},
    {"title": "Ασία", "symbols": [
        {"s": "INDEX:NKY", "d": "Nikkei 225"},
        {"s": "PEPPERSTONE:HK50", "d": "Hang Seng"},
        {"s": "SSE:000001", "d": "Shanghai Composite"},
        {"s": "PEPPERSTONE:CN50", "d": "China A50"},
    ]},
    {"title": "Δολάριο, εμπορεύματα & crypto", "symbols": [
        {"s": "CAPITALCOM:DXY", "d": "Δείκτης δολαρίου"},
        {"s": "FX:EURUSD", "d": "EUR/USD"},
        {"s": "OANDA:WTICOUSD", "d": "Πετρέλαιο WTI"},
        {"s": "OANDA:XAUUSD", "d": "Χρυσός"},
        {"s": "OANDA:XAGUSD", "d": "Ασήμι"},
        {"s": "BITSTAMP:BTCUSD", "d": "Bitcoin"},
    ]},
]

CHART_SYMBOLS = {
    "S&P 500": "FOREXCOM:SPXUSD",
    "Nasdaq 100": "FOREXCOM:NSXUSD",
    "Dow Jones": "FOREXCOM:DJI",
    "Russell 2000": "PEPPERSTONE:US2000",
    "VIX (CFD)": "PEPPERSTONE:VIX",
    "DAX": "INDEX:DEU40",
    "Nikkei 225": "INDEX:NKY",
    "Χρυσός": "OANDA:XAUUSD",
    "Ασήμι": "OANDA:XAGUSD",
    "Bitcoin": "BITSTAMP:BTCUSD",
}


def _widget(script: str, config: dict, height: int) -> None:
    cfg = json.dumps(config, ensure_ascii=False).replace("</", "<\\/")
    inner = height - 6
    html = f"""
<style>html,body{{margin:0;padding:0;height:100%;overflow:hidden}}</style>
<div class="tradingview-widget-container" style="height:{inner}px;width:100%">
  <div class="tradingview-widget-container__widget" style="height:{inner}px;width:100%"></div>
  <script type="text/javascript"
    src="https://s3.tradingview.com/external-embedding/{script}" async>
  {cfg}
  </script>
</div>"""
    ui.embed(html, height)


def ticker_tape(theme: str = "light") -> None:
    _widget("embed-widget-ticker-tape.js", {
        "symbols": TICKER_TAPE, "showSymbolLogo": False, "isTransparent": True,
        "displayMode": "regular", "colorTheme": theme, "locale": "el_GR",
    }, height=76)


def market_overview(theme: str = "light", height: int = 560) -> None:
    _widget("embed-widget-market-overview.js", {
        "tabs": MARKET_TABS, "colorTheme": theme, "dateRange": "1D", "showChart": True,
        "locale": "el_GR", "isTransparent": True, "showSymbolLogo": False,
        "showFloatingTooltip": True, "width": "100%", "height": height,
        "plotLineColorGrowing": "rgba(65,105,225,1)", "plotLineColorFalling": "rgba(239,83,80,1)",
        "belowLineFillColorGrowing": "rgba(65,105,225,0.18)", "belowLineFillColorFalling": "rgba(239,83,80,0.15)",
        "belowLineFillColorGrowingBottom": "rgba(65,105,225,0)", "belowLineFillColorFallingBottom": "rgba(239,83,80,0)",
        "symbolActiveColor": "rgba(65,105,225,0.25)", "gridLineColor": "rgba(65,105,225,0.08)",
    }, height=height + 10)


def advanced_chart(symbol: str, interval: str = "15", theme: str = "light", height: int = 780) -> None:
    _widget("embed-widget-advanced-chart.js", {
        "width": "100%", "height": height - 6, "symbol": symbol, "interval": interval, "timezone": "Europe/Athens",
        "theme": theme, "style": "1", "locale": "el_GR",
        "backgroundColor": "#000000" if theme == "dark" else "#FFFFFF",
        "gridColor": "rgba(65,105,225,0.10)", "allow_symbol_change": True,
        "hide_side_toolbar": False, "calendar": False,
        "studies": ["STD;EMA", "STD;VWAP"], "support_host": "https://www.tradingview.com",
    }, height=height)

