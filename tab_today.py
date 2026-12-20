"""Καρτέλα «Σήμερα»: η απόφαση της ημέρας σε μία οθόνη."""
from __future__ import annotations

from datetime import date, datetime

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import bias
import data
import events
import texts
import ui
from fmt import DASH, day, gr, num, stamp
from ui import esc, tip


def _now() -> datetime:
    return datetime.now(data.ATHENS)


def best_vix(desk: dict, origin: dict, q: dict) -> tuple[float | None, str, date | None, float | None]:
    """Το πιο πρόσφατο VIX: Yahoo ή επίσημο κλείσιμο. Επιστρέφει (τιμή, πότε, ημέρα, μεταβολή %)."""
    official, o = num(data.section(desk, "vix").get("last")), origin["vix"]
    live = q.get("^VIX")
    if live:
        d = live.at.date() if isinstance(live.at, datetime) else live.at
        if official is None or o.when is None or d >= o.when:
            return live.price, live.when, d, live.d1
    if official is None:
        return None, DASH, None, None
    series = data.section(desk, "vix").get("series") or []
    prev = num(series[-2][1]) if len(series) > 1 and len(series[-2]) > 1 else None
    return official, f"Κλείσιμο {day(o.when)}" if o.when else "άγνωστη ημερομηνία", o.when, (official / prev - 1) * 100 if prev else None


def _verdict(raw: dict, vix_now: float | None, now: datetime) -> str:
    v, up = data.section(raw, "verdict"), data.updated_at(raw)
    note = []
    if up and up.date() != now.date():
        note.append(f"Γράφτηκε {day(up)} στις {up:%H:%M} και περιγράφει εκείνη τη μέρα. Το επόμενο έρχεται εργάσιμη γύρω στις 16:00.")
    then = num(data.section(raw, "vix").get("last"))
    if then is not None and vix_now is not None and texts.vix_zone(then) != texts.vix_zone(vix_now):
        a, b = texts.vix_zone(then), texts.vix_zone(vix_now)
        note.append(f"Από τότε το VIX άλλαξε ζώνη: από {gr(then)} («{a[3]}») σε {gr(vix_now)} («{b[3]}»). Για το ρίσκο ισχύει το φανάρι.")
    return (f'<div class="card c-verdict"><div class="head"><b>Η εικόνα της ημέρας {tip("verdict")}</b>'
            f'<span class="stamp">ενημερώθηκε {stamp(up)}</span></div>'
            + (f'<div class="note" style="margin:0 0 12px">{" ".join(note)}</div>' if note else "")
            + f'<div class="big">{esc(v.get("title") or DASH)}</div><p style="margin:0">{esc(v.get("text") or DASH)}</p></div>')


def _light(desk: dict, origin: dict, q: dict, today_events: list, now: datetime) -> str:
    v, when, d, chg = best_vix(desk, origin, q)
    head = f'<div class="head"><b>Φανάρι περιβάλλοντος {tip("light")}</b><span class="stamp">{esc(when)}</span></div>'
    if v is None:
        return f'<div class="card c-light">{head}<p>Δεν υπάρχει τιμή VIX από καμία πηγή. Χωρίς VIX δεν υπάρχει φανάρι.</p></div>'
    z = texts.vix_zone(v)
    old = data.is_stale(d, now.date())
    lamps = "".join(f'<i class="{"on" if c == z[4] else ""}"></i>' for c in ("red", "orange", "green"))
    lo, hi = 10.0, 30.0
    pos = lambda x: (min(max(x, lo), hi) - lo) / (hi - lo) * 100
    scale = "".join(f'<div class="{"on" if x is z else ""}"></div>' for x in texts.VIX_ZONES)
    ticks = "".join(f'<span style="left:{pos(t)}%">{t}</span>' for t in (13, 17, 20, 25))
    high = [e for e in today_events if e.impact == "h" and (e.at is None or e.at > now)]
    ivr = data.section(desk, "ivr")
    extra = ""
    if high:
        what = ", ".join(f"{e.time} {e.title}" for e in high)
        extra += f'<div class="note">Σήμερα υπάρχει ανακοίνωση υψηλής επίδρασης: {esc(what)}.</div>'
    if old:
        extra += f'<div class="note">⚠ Η τιμή του VIX είναι από {day(d)}. Μη βασιστείς στο φανάρι.</div>'
    reading = bias.vix_ivr_reading(v, ivr)
    rank = num(ivr.get("value"))
    if reading:
        extra += (f'<p style="margin:10px 0 0;font-size:15px"><b>IV Rank {gr(rank, 0)} στα 100</b> {tip("ivr")} '
                  f'<span class="mute">(κλείσιμο {stamp(origin["ivr"].when)})</span><br>{esc(reading)}</p>')
    return f"""<div class="card c-light{' old' if old else ''}" style="--lamp:{ui.LAMP[z[4]]}">{head}
<div class="light"><div class="lamps" role="img" aria-label="Φανάρι: {texts.LIGHT_NAMES[z[4]]}">{lamps}</div>
<div><div class="zone">{z[3]}</div><div class="vix mono">VIX {gr(v)} <span class="mute" style="font-size:15px">{gr(chg, 1) if chg is None else ("+" if chg > 0 else "") + gr(chg, 1) + "%"}</span> {tip("vix", right=True)}</div>
<div>{esc(z[5])}</div></div></div>
<div class="scale">{scale}<span class="mark" style="left:{pos(v)}%"></span></div><div class="ticks">{ticks}</div>{extra}</div>"""


def _futures(q: dict) -> str:
    got = [q[t] for t in data.FUTURES if t in q]
    whens = {x.when for x in got}
    note = f'<span class="stamp">{esc(whens.pop())}</span>' if len(whens) == 1 else ""
    tiles = []
    for t, (short, name) in data.FUTURES.items():
        x = q.get(t)
        body = (f'<div class="px mono">{gr(x.price)}</div><div class="chg mono">{ui.move(x.d1)}</div><div class="say">{texts.move_words(x.d1)}</div>'
                + ("" if note else f'<div class="stamp">{esc(x.when)}</div>') if x else
                f'<div class="px">{DASH}</div><div class="say">Το Yahoo δεν έδωσε τιμή</div>')
        tiles.append(f'<div class="tile"><b>{short}</b> {tip(t, right=short in ("YM", "RTY"))}<div class="stamp">{name}</div>{body}</div>')
    return (f'<div class="card c-fut"><div class="head"><b>Futures ΗΠΑ</b>{note}</div><div class="tiles">{"".join(tiles)}</div>'
            '<div class="stamp" style="margin-top:10px">Η μεταβολή είναι από το προηγούμενο κλείσιμο. Yahoo Finance, καθυστέρηση έως ~15 λεπτά: για εντολές κοίτα την πλατφόρμα σου.</div></div>')


def _limit(section: str) -> int:
    return data.STALE_COT if section == "cot" else data.STALE_DAYS


def _bias_card(b: bias.Bias, origin: dict, today: date) -> str:
    old = [f.name for f in b.factors if not f.missing and data.is_stale(origin[f.section].when, today, _limit(f.section))]
    sign = "up" if b.score >= 15 else "down" if b.score <= -15 else ""
    note = ""
    if old or b.missing:
        parts = ([f"παλιά στοιχεία: {', '.join(old)}"] if old else []) + ([f"λείπουν: {', '.join(b.missing)}"] if b.missing else [])
        note = f'<div class="note">⚠ {esc(" · ".join(parts))}</div>'
    plus, minus = sum(f.points > 0 for f in b.factors), sum(f.points < 0 for f in b.factors)
    return f"""<div class="card c-bias"><div class="head"><b>Bias της αγοράς {tip("bias")}</b><span class="stamp">11 παράγοντες</span></div>
<div style="display:flex;align-items:baseline;gap:12px;flex-wrap:wrap"><span class="zone {sign}">{b.label}</span><span class="vix mono">{"+" if b.score > 0 else ""}{gr(b.score, 0)} <span class="mute" style="font-size:14px">στα ±100</span></span></div>
<div class="meter"><i style="left:{(b.score + 100) / 2}%"></i></div><div class="ends"><span>−100 bearish</span><span>0</span><span>bullish +100</span></div>
<p style="margin:10px 0 0">{texts.BIAS_PLAIN[b.label]} {plus} {"παράγοντας" if plus == 1 else "παράγοντες"} υπέρ της ανόδου, {minus} κατά, {11 - plus - minus} {"ουδέτερος" if 11 - plus - minus == 1 else "ουδέτεροι"}.</p>{note}</div>"""


def bias_table(b: bias.Bias, origin: dict, today: date) -> str:
    body, old = [], set()
    for i, f in enumerate(b.factors):
        what, meaning = texts.FACTORS[f.key]
        o, limit = origin[f.section], _limit(f.section)
        if data.is_stale(o.when, today, limit) or f.missing:
            old.add(i)
        say = "Λείπει το στοιχείο: μετράει ως 0." if f.missing else meaning[f.raw]
        cls = "up" if f.points > 0 else "down" if f.points < 0 else ""
        body.append([f'<b>{esc(f.name)}</b> {ui.tip_text(what + " Βαθμός: " + f.rule + ".")}{" <small>μετράει διπλά</small>" if f.weight > 1 else ""}',
                     esc(say), f"<small>{esc(f.value)}</small>", f'<span class="pts {cls}">{"+" if f.points > 0 else ""}{gr(f.points, 0)}</span>',
                     ui.when(o, today, limit, short=True)])
    return ui.table([("Παράγοντας", ""), ("Τι σημαίνει", ""), ("Τιμή", ""), ("Βαθμός", "n"), ("Ημερομηνία και πηγή", "")], body, old)


def event_html(e: events.Event, now: datetime, passed: bool | None = None) -> str:
    past = passed if passed is not None else bool(e.at and e.at < now)
    nums = []
    if e.actual:
        nums.append(f"πραγματικό <b>{esc(e.actual)}</b>")
    if e.forecast:
        nums.append(f"πρόβλεψη <b>{esc(e.forecast)}</b>")
    if e.previous:
        nums.append(f"προηγούμενο <b>{esc(e.previous)}</b>")
    if past and not e.actual and (e.forecast or e.previous):
        nums.append("το πραγματικό δεν έχει καταχωρηθεί")
    nums.append(esc(e.source))
    x = e.explain
    head = (f'<span class="mono t">{esc(e.time or DASH)}</span><span class="t">{esc(e.title)}</span>'
            f'<span class="badge {e.impact}">{events.IMPACT[e.impact]} επίδραση</span>'
            f'<span class="nums">{" · ".join(n for n in nums if n)}{" · <span class=more>τι σημαίνει ▾</span>" if x else ""}</span>')
    cls = "ev past" if past else "ev"
    if not x:
        return f'<div class="{cls}"><div class="sum">{head}</div></div>'
    body = f'<p>{esc(x.get("what"))}</p>'
    if x.get("up") or x.get("down"):
        body += f'<p><b>Αν βγει υψηλότερο ή πιο σφιχτό:</b> {esc(x.get("up") or DASH)}</p><p><b>Αν βγει χαμηλότερο ή πιο χαλαρό:</b> {esc(x.get("down") or DASH)}</p>'
    if x.get("tip"):
        body += f'<p><b>Για το session:</b> {esc(x["tip"])}</p>'
    return f'<details class="{cls}"><summary class="sum">{head}</summary><div class="body">{body}</div></details>'


def _next_event(evs: list, now: datetime) -> str:
    coming = [e for e in evs if e.at and e.at > now]
    if not coming:
        return '<p class="mute">Δεν υπάρχει καταχωρημένη επόμενη ανακοίνωση.</p>'
    line = lambda label, e, big=False: (f'<div class="next"><span class="mute">{label}</span><span class="cd">{events.countdown(e.at, now)}</span>'
                             f'<span>{esc(e.title)} <span class="mute">({"σήμερα" if e.day == now.date() else day(e.day)} {e.time}{"" if big else f" · {events.IMPACT[e.impact].lower()} επίδραση"})</span></span></div>')
    out = line("Επόμενη:", coming[0])
    big = next((e for e in coming if e.impact == "h"), None)
    if big and big is not coming[0]:
        out += line("Επόμενη υψηλής επίδρασης:", big, True)
    return out


def _vix_chart(desk: dict, mode: str) -> None:
    p = ui.PALETTE[mode]
    choice = st.segmented_control("Διάστημα", ["12 κλεισίματα", "Τελευταίες 2 συνεδριάσεις"], default="12 κλεισίματα", key="vix_span",
                                  label_visibility="collapsed")
    if choice == "Τελευταίες 2 συνεδριάσεις":
        s = data.vix_intraday()
        x, y = [f"{t:%d/%m %H:%M}" for t in s.index], list(s.values)
    else:
        series = [r for r in data.section(desk, "vix").get("series") or [] if isinstance(r, (list, tuple)) and len(r) > 1 and num(r[1])]
        x, y = [str(r[0]) for r in series], [num(r[1]) for r in series]
    if not y:
        st.caption("Δεν υπάρχουν στοιχεία για αυτό το διάστημα.")
        return
    lo, hi = min(min(y) - 1, 12), max(max(y) + 1, 26)
    fig = go.Figure()
    for a, b, label, name, lamp, _ in texts.VIX_ZONES:
        a, b = max(a, lo), min(b, hi)
        if b > a:
            fig.add_hrect(y0=a, y1=b, fillcolor=ui.LAMP[lamp], opacity=.06 if name == "Καλό" else .12, line_width=0)
            fig.add_annotation(x=1.01, xref="paper", y=(a + b) / 2, text=name, showarrow=False, xanchor="left", font=dict(size=12, color=p["mute"]))
    fig.add_trace(go.Scatter(x=x, y=y, mode="lines+markers" if len(y) < 40 else "lines", line=dict(width=2.4, color=ui.ROYAL if mode == "light" else "#7E9CFF"),
                             hovertemplate="%{x}<br>VIX %{y:.2f}<extra></extra>"))
    fig.update_layout(height=270, margin=dict(l=8, r=100, t=8, b=8), showlegend=False, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(color=p["ink"], family="IBM Plex Sans"), separators=",.", yaxis=dict(range=[lo, hi], gridcolor=p["line"]),
                      xaxis=dict(type="category", nticks=8, showgrid=False))
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def _checklist(mode: str) -> None:
    """Σε iframe, γιατί το «τσεκαρισμένο» αποθηκεύεται στον browser (localStorage) και όχι στον server."""
    p = ui.PALETTE[mode]
    rows = "".join(f'<label><input type="checkbox" data-i="{i}"><span>{esc(t)}</span></label>' for i, t in enumerate(texts.CHECKLIST))
    ui.embed(f"""<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;600&display=swap" rel="stylesheet">
<style>:root{{color-scheme:{mode}}}html,body{{margin:0;background:transparent}}*{{box-sizing:border-box}}
.c{{font:400 15px/1.45 "IBM Plex Sans",system-ui,sans-serif;color:{p['ink']};background:{p['card']};border:1px solid {p['line']};border-radius:14px;padding:14px 18px 10px}}
.h{{display:flex;justify-content:space-between;align-items:baseline;gap:10px;margin-bottom:4px}}.h b{{color:{p['strong']};font-weight:600}}.h span{{color:{p['mute']};font-size:13px}}
label{{display:flex;gap:11px;padding:8px 0;border-bottom:1px solid {p['line']};cursor:pointer}}label:last-of-type{{border:0}}
input{{width:19px;height:19px;margin:1px 0 0;flex:none;accent-color:{ui.ROYAL}}}input:checked+span{{color:{p['mute']};text-decoration:line-through}}
button{{font:inherit;font-size:13px;background:none;border:0;color:{p['accent']};cursor:pointer;padding:4px 0}}</style>
<div class="c"><div class="h"><b>Checklist πριν το session</b><span id="n"></span></div>{rows}
<button type="button">Καθαρισμός</button> <span style="font-size:13px;color:{p['mute']}">Μένει σε αυτόν τον browser και μηδενίζεται κάθε μέρα.</span></div>
<script>
const key='desk-check-'+new Date().toLocaleDateString('sv-SE',{{timeZone:'Europe/Athens'}}),box=[...document.querySelectorAll('input')];
let s={{}};try{{s=JSON.parse(localStorage.getItem(key)||'{{}}')}}catch(e){{}}
const show=()=>{{box.forEach(b=>b.checked=!!s[b.dataset.i]);document.getElementById('n').textContent=box.filter(b=>b.checked).length+' από '+box.length}};
const save=()=>{{try{{localStorage.setItem(key,JSON.stringify(s))}}catch(e){{}}show()}};
box.forEach(b=>b.onchange=()=>{{s[b.dataset.i]=b.checked;save()}});document.querySelector('button').onclick=()=>{{s={{}};save()}};show();
</script>""", "content")


def render(mode: str) -> None:
    raw = data.load_desk()
    if not raw:
        st.error("Το desk_data.json λείπει ή δεν διαβάζεται. Τα live στοιχεία συνεχίζουν κανονικά.")

    @st.fragment(run_every=data.REFRESH)
    def live() -> None:
        now = _now()
        desk, origin = data.refresh(raw)
        evs = data.calendar(raw)
        q = data.quotes(data.TODAY_TICKERS, now)
        b = bias.compute(desk)
        vix_now = best_vix(desk, origin, q)[0]
        ui.html(f'<div class="cols"><div class="col">{_verdict(raw, vix_now, now)}{_futures(q)}</div><div class="col">'
                f'{_light(desk, origin, q, [e for e in evs if e.day == now.date()], now)}{_bias_card(b, origin, now.date())}</div></div>')
        with st.expander(f"Γιατί {'+' if b.score > 0 else ''}{gr(b.score, 0)}; Δες τους 11 παράγοντες"):
            ui.html(bias_table(b, origin, now.date()))
        with st.expander("Η πορεία του VIX"):
            _vix_chart(desk, mode)

    live()
    left, right = st.columns([1.5, 1])
    with left.container(key="events"):
        @st.fragment(run_every=data.REFRESH)
        def today_events() -> None:
            now = _now()
            evs = data.calendar(raw)
            mine = [e for e in evs if e.day == now.date()]
            ui.html(f'<div class="head"><b>Ανακοινώσεις σήμερα {tip("events")}</b><span class="stamp">ώρα Ελλάδας</span></div>{_next_event(evs, now)}')
            if mine:
                ui.html("".join(event_html(e, now) for e in mine))
            else:
                ui.html('<p class="mute">Δεν έχει καταχωρηθεί ανακοίνωση για σήμερα'
                        + (" (Σαββατοκύριακο)." if now.weekday() >= 5 else ". Αυτό δεν αποκλείει να υπάρχει κάποια: ρίξε μια ματιά στο Forex Factory.") + "</p>")
        today_events()
    with right:
        _checklist(mode)
    with st.expander("Γλωσσάρι: οι όροι με απλά λόγια"):
        ui.html('<div class="gl">' + "".join(f"<div><b>{esc(t)}</b><p>{esc(d)}</p></div>" for t, d in texts.GLOSSARY) + "</div>")
