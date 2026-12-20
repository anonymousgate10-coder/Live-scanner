"""Εμφάνιση: χρώματα, κάρτες, tooltips, πίνακες. Καμία λογική αγοράς εδώ."""
from __future__ import annotations

import base64
from datetime import date, datetime
from html import escape
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

import texts
from data import Origin, age, is_stale
from fmt import DASH, DAYS_FULL, MONTHS, num, pct, stamp

HERE = Path(__file__).parent
ROYAL = "#4169E1"
PALETTE = {
    "dark": dict(bg="#000000", card="#070D1F", line="#1C2A5E", ink="#E8ECFF", strong="#FFFFFF", mute="#9AA5CC", accent="#7E9CFF",
                 up="#4ADE80", down="#F87171", warn="#FBBF24", warnbg="#241A05", tip="#13204A"),
    "light": dict(bg="#FFFFFF", card="#F5F8FF", line="#CBD8FB", ink="#0B1F5C", strong="#0B1F5C", mute="#50608F", accent="#1D4ED8",
                  up="#15803D", down="#B91C1C", warn="#92400E", warnbg="#FFF7E6", tip="#FFFFFF"),
}
LAMP = {"green": "#22C55E", "orange": "#F59E0B", "red": "#EF4444"}


def theme() -> str:
    try:
        return "light" if st.context.theme.type == "light" else "dark"
    except Exception:  # noqa: BLE001
        return "dark"


def embed(html: str, height: int | str) -> None:
    """HTML με JavaScript μέσα σε iframe (widgets, checklist)."""
    if hasattr(st, "iframe"):
        st.iframe(html, height=height)
    else:
        components.html(html, height=height if isinstance(height, int) else 420)


def esc(x) -> str:
    return escape(str(x if x is not None else ""))


def css(mode: str) -> None:
    p = PALETTE[mode]
    st.html("<style>:root{" + "".join(f"--{k}:{v};" for k, v in p.items()) + """}
@import url("https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@500;600&display=swap");
.stMainBlockContainer{max-width:1360px;padding-top:3.9rem;padding-bottom:3rem}
.stMainBlockContainer>div>.stVerticalBlock{gap:.55rem}
.cols{display:grid;grid-template-columns:minmax(0,1.5fr) minmax(0,1fr);gap:14px}
.col{display:flex;flex-direction:column;gap:14px}.col>.card:last-child{flex:1}
@media(max-width:820px){.cols{display:flex;flex-direction:column}.col{display:contents}.col>.card:last-child{flex:none}.c-light{order:1}.c-verdict{order:2}.c-fut{order:3}.c-bias{order:4}}
@media(max-width:640px){.stMainBlockContainer{padding-left:.8rem;padding-right:.8rem}}
h1,h2,h3{color:var(--strong)}
[data-testid="stTabs"] button[aria-selected="true"] p{color:var(--accent);font-weight:600}
[data-testid="stMetric"]{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 14px}
[data-testid="stMetricValue"]{color:var(--strong);font-family:"IBM Plex Mono",ui-monospace,monospace;font-weight:600}
[data-testid="stExpander"] summary p{font-weight:600}
.stElementContainer:has(.tip:hover),.stElementContainer:has(.tip:focus){position:relative;z-index:60}

.w{color:var(--ink);font-size:15.5px;line-height:1.48}
.w *{box-sizing:border-box}
.w p{margin:0 0 8px}
.st-key-events{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px 18px}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px 18px}
.head{display:flex;justify-content:space-between;align-items:baseline;gap:6px 14px;flex-wrap:wrap;margin:0 0 8px}
.head b{font-size:15px;font-weight:600;color:var(--strong)}
.stamp{font-size:13px;color:var(--mute)}
.big{font-size:clamp(21px,2.1vw,27px);line-height:1.2;font-weight:700;color:var(--strong);margin:0 0 10px;text-wrap:balance;letter-spacing:-.01em}
.mono{font-family:"IBM Plex Mono",ui-monospace,monospace;font-variant-numeric:tabular-nums}
.up{color:var(--up)}.down{color:var(--down)}.mute{color:var(--mute)}
.note{background:var(--warnbg);color:var(--warn);border-radius:8px;padding:8px 12px;font-size:14px;margin:10px 0 0}
.old{filter:grayscale(1);opacity:.72}
.badge{display:inline-block;font-size:12px;font-weight:600;border-radius:6px;padding:1px 7px;white-space:nowrap;border:1px solid var(--line);color:var(--mute)}
.badge.h{background:var(--accent);border-color:transparent;color:var(--bg)}
.badge.m{color:var(--ink)}
.badge.warn{background:var(--warnbg);color:var(--warn);border-color:transparent;white-space:normal}

.tip{position:relative;display:inline-block;cursor:help;color:var(--accent);font-weight:400;font-size:15px;line-height:1;padding:2px 4px;margin:-2px 0;outline-offset:2px}
.tip>span{display:none;position:absolute;z-index:70;top:calc(100% + 6px);left:-60px;width:290px;background:var(--tip);color:var(--ink);border:1px solid var(--line);
 border-radius:10px;padding:10px 12px;font:400 14px/1.45 "IBM Plex Sans",system-ui,sans-serif;text-align:left;white-space:normal;box-shadow:0 8px 28px rgba(0,0,0,.35)}
.tip.r>span{left:auto;right:-20px}
.tip:hover>span,.tip:focus>span{display:block}
@media(max-width:640px){.tip{font-size:18px;padding:6px 8px;margin:-6px 0}.tip>span,.tip.r>span{position:fixed;left:12px;right:12px;top:auto;bottom:14px;width:auto}}

.light{display:grid;grid-template-columns:auto minmax(0,1fr);gap:16px;align-items:center}
.lamps{display:grid;gap:7px;background:#0A0F1E;border:1px solid var(--line);border-radius:999px;padding:9px}
.lamps i{width:26px;height:26px;border-radius:50%;background:#252C42}
.lamps i.on{background:var(--lamp);box-shadow:0 0 18px var(--lamp)}
.zone{font-size:26px;font-weight:700;line-height:1.1;color:var(--strong)}
.vix{font-size:20px;font-weight:600;color:var(--strong);margin:2px 0 4px}
.scale{position:relative;display:grid;grid-template-columns:3fr 4fr 3fr 5fr 5fr;gap:3px;margin:20px 0 2px}
.scale div{height:8px;border-radius:3px;background:var(--line)}
.scale div.on{background:var(--lamp)}
.scale .mark{position:absolute;top:-7px;width:3px;height:22px;border-radius:2px;background:var(--strong);transform:translateX(-1px)}
.ticks{position:relative;height:18px;font-size:12px;color:var(--mute)}
.ticks span{position:absolute;transform:translateX(-50%)}

.tiles{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px}
@media(max-width:900px){.tiles{grid-template-columns:repeat(2,minmax(0,1fr))}}
.tile{background:var(--bg);border:1px solid var(--line);border-radius:10px;padding:11px 12px}
.tile b{color:var(--strong)}
.tile .px{font-size:clamp(17px,1.55vw,21px);font-weight:600;color:var(--strong);margin:4px 0 0;white-space:nowrap}
.tile .chg{font-weight:600;font-size:15px}
.tile .say{font-size:14px;color:var(--mute)}

.meter{position:relative;height:10px;border-radius:99px;background:linear-gradient(90deg,var(--down),var(--mute) 50%,var(--up));margin:16px 0 5px}
.meter i{position:absolute;top:-5px;width:4px;height:20px;border-radius:2px;background:var(--strong);outline:2px solid var(--card);transform:translateX(-2px)}
.ends{display:flex;justify-content:space-between;font-size:12px;color:var(--mute)}

.tbl{width:100%;border-collapse:collapse;font-size:15px}
.tbl th{text-align:left;font-weight:600;font-size:13px;color:var(--mute);border-bottom:1px solid var(--line);padding:8px}
.tbl td{border-bottom:1px solid var(--line);padding:9px 8px;vertical-align:top}
.tbl .n{text-align:right;white-space:nowrap}
.tbl td.n{font-family:"IBM Plex Mono",ui-monospace,monospace;font-variant-numeric:tabular-nums}
.tbl tr.group td{font-weight:700;color:var(--strong);padding-top:18px}
.tbl tr.oldrow td{color:var(--mute)}
.tbl small{color:var(--mute);font-size:13px}
.pts{display:inline-block;min-width:34px;text-align:center;font-weight:600;border-radius:6px;padding:1px 6px;background:var(--line);color:var(--ink)}
.pts.up{background:color-mix(in srgb,var(--up) 18%,transparent);color:var(--up)}
.pts.down{background:color-mix(in srgb,var(--down) 18%,transparent);color:var(--down)}
@media(max-width:700px){.tbl thead{display:none}.tbl tr{display:block;border-bottom:1px solid var(--line);padding:10px 0}
 .tbl td,.tbl .n{display:grid;grid-template-columns:8.2em minmax(0,1fr);gap:8px;border:0;padding:3px 0;text-align:left;white-space:normal}
 .tbl td::before{content:attr(data-l);color:var(--mute);font:400 13px/1.6 "IBM Plex Sans",sans-serif}
 .tbl td>.pts,.tbl td>.badge{justify-self:start}.tbl td:first-child{display:block;font-size:16px}.tbl td:first-child::before{display:none}.tbl td:empty{display:none}}

.ev{border-bottom:1px solid var(--line)}
.ev:last-child{border-bottom:0}
.ev .sum{list-style:none;display:grid;grid-template-columns:3.6em minmax(0,1fr) auto;gap:4px 10px;padding:10px 0;align-items:baseline}
.ev summary::-webkit-details-marker{display:none}
.ev summary{cursor:pointer}
.ev .t{font-weight:600;color:var(--strong)}
.ev .nums{grid-column:2/-1;font-size:14px;color:var(--mute)}
.ev .nums b{color:var(--ink);font-weight:600}
.ev .more{color:var(--accent);font-size:13px}
.ev .body{padding:2px 0 14px 4.1em;font-size:15px}
.ev .body b{color:var(--strong)}
.ev.past .sum{opacity:.62}
@media(max-width:640px){.ev .body{padding-left:0}}
.dayhead{font-weight:700;color:var(--strong);padding:16px 0 2px}
.next{display:flex;flex-wrap:wrap;align-items:baseline;gap:2px 10px;border-left:3px solid var(--accent);padding:2px 0 2px 12px;margin:0 0 8px}
.next .cd{font-size:20px;font-weight:700;color:var(--strong)}

.gl{display:grid;grid-template-columns:repeat(auto-fit,minmax(290px,1fr));gap:14px 26px}
.gl b{color:var(--strong)}
.gl p{margin:2px 0 0;font-size:15px}
.links{display:flex;flex-wrap:wrap;gap:8px}
.links a{border:1px solid var(--line);border-radius:8px;padding:7px 11px;text-decoration:none;font-size:14px;color:var(--ink)}
.news a{color:var(--accent)}.news h4{margin:0 0 4px;font-size:17px;color:var(--strong)}.news article{padding:14px 0;border-bottom:1px solid var(--line);max-width:80ch}

.hero{position:relative;overflow:hidden;border-radius:14px;min-height:62px;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:2px 18px;
 padding:8px 20px;border:1px solid rgba(65,105,225,.5);background:#000614}
.hero .img,.hero .wave,.hero .shade{position:absolute;inset:0;background-size:cover;background-position:center 52%}
.hero .img{background-image:var(--hero)}
.hero .wave{-webkit-mask:var(--heromask) center 52%/cover no-repeat;mask:var(--heromask) center 52%/cover no-repeat;
 background:linear-gradient(100deg,rgba(80,140,255,.2) 38%,#fff 50%,rgba(80,140,255,.2) 62%) 0 0/300% 100% no-repeat;mix-blend-mode:screen;animation:wave 3.2s ease-in-out infinite alternate}
@keyframes wave{0%{background-position:100% 0}100%{background-position:0 0}}
.hero .shade{background:linear-gradient(90deg,rgba(0,4,20,.92) 0%,rgba(0,8,40,.5) 50%,rgba(0,6,30,.82) 100%)}
.hero .name{position:relative;color:#fff;font-size:26px;font-weight:700;letter-spacing:-.01em}
.hero .now{position:relative;color:#E8ECFF;font-size:15px;text-align:right}
@media(max-width:640px){.hero .now{text-align:left}}
@media(prefers-reduced-motion:reduce){.hero .wave{animation:none;background-position:50% 0}}
</style>""")


@st.cache_data(show_spinner=False)
def _asset(name: str) -> str:
    path = HERE / "assets" / name
    kind = "png" if name.endswith("png") else "jpeg"
    return f"url(data:image/{kind};base64,{base64.b64encode(path.read_bytes()).decode()})" if path.exists() else "none"


def header(now: datetime, status: str) -> None:
    st.html(f"""<div class="hero" style="--hero:{_asset('hero.jpg')};--heromask:{_asset('hero_mask.png')}">
<div class="img"></div><div class="wave"></div><div class="shade"></div>
<div class="name">Win Dashboard</div>
<div class="now">{DAYS_FULL[now.weekday()]} {now.day} {MONTHS[now.month - 1]}<br>{esc(status)}</div></div>""")


def html(body: str) -> None:
    st.html(f'<div class="w">{body}</div>')


def tip(key: str, right: bool = False) -> str:
    return tip_text(texts.TIPS[key], right)


def tip_text(text: str, right: bool = False) -> str:
    return f'<span class="tip{" r" if right else ""}" tabindex="0" role="note" aria-label="Τι είναι: {esc(text)}">ⓘ<span>{esc(text)}</span></span>'


def move(x, d: int = 2) -> str:
    """Μεταβολή με πρόσημο, πράσινη ή κόκκινη."""
    v = num(x)
    if v is None:
        return f'<span class="mute">{DASH}</span>'
    t = pct(v, d)
    return f'<span class="{"up" if t[0] == "+" else "down" if t[0] == "−" else ""}">{t}</span>'


def when(o: Origin, today: date, limit: int = 3, short: bool = False) -> str:
    """«ενημερώθηκε 18/12 · Cboe» ή προειδοποίηση όταν το στοιχείο είναι παλιό ή χωρίς ημερομηνία."""
    if o.when is None:
        return f'<span class="badge warn">⚠ άγνωστη ημερομηνία · {esc(o.source)}</span>'
    if is_stale(o.when, today, limit):
        return f'<span class="badge warn">⚠ παλιό: {stamp(o.when)}, πριν {age(o.when, today)} εργάσιμες · {esc(o.source)}</span>'
    return f'<span class="stamp">{"" if short else "ενημερώθηκε "}{stamp(o.when)} · {esc(o.source)}</span>'


def table(head: list[tuple[str, str]], body: list[str | list[str]], old: set[int] = frozenset()) -> str:
    """Πίνακας που στο κινητό γίνεται κάρτες. head: (τίτλος, "n" για αριθμητική στήλη). Γραμμή str = τίτλος ομάδας."""
    out = ['<table class="tbl"><thead><tr>' + "".join(f'<th class="{c}">{t}</th>' for t, c in head) + "</tr></thead><tbody>"]
    plain = [t.split("<")[0].strip() for t, _ in head]
    for i, r in enumerate(body):
        if isinstance(r, str):
            out.append(f'<tr class="group"><td colspan="{len(head)}">{r}</td></tr>')
            continue
        out.append(f'<tr class="{"oldrow" if i in old else ""}">' + "".join(
            f'<td class="{c}" data-l="{esc(l)}">{v}</td>' for v, l, (_, c) in zip(r, plain, head)) + "</tr>")
    return "".join(out) + "</tbody></table>"
