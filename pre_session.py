"""Καρτέλα Pre-Session: το Pre-Session Desk μέσα στο app.
Τα στοιχεία ζουν στο desk_data.json, που ενημερώνεται αυτόματα κάθε μέρα."""
import json
from pathlib import Path

import streamlit.components.v1 as components

HERE = Path(__file__).parent


def render(theme: str = "dark", height: int = 6400) -> None:
    template = (HERE / "desk.html").read_text(encoding="utf-8")
    data = json.loads((HERE / "desk_data.json").read_text(encoding="utf-8"))
    try:  # ζωντανά στοιχεία COT από την CFTC, αν είναι διαθέσιμα
        import cot
        live = cot.bias_snapshot()
        if live:
            data["cot"] = live
    except Exception:
        pass
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    html = template.replace("__DESK_DATA__", payload).replace("__DESK_THEME__", theme)
    components.html(html, height=height, scrolling=True)
