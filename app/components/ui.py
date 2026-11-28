"""Composants HTML/CSS de l'identité visuelle UrbanPulse (aucune donnée ici)."""
import html
from pathlib import Path

import streamlit as st

CSS_PATH = Path(__file__).resolve().parent.parent / "assets" / "style.css"
esc = html.escape

_PATHS = {
    "rain": '<path d="M7 15a4 4 0 0 1-.4-7.98A5.5 5.5 0 0 1 17.3 6.6 4.5 4.5 0 0 1 17 15"/><path d="M8 18l-1 3M12 18l-1 3M16 18l-1 3"/>',
    "hospital": '<rect x="3.5" y="3.5" width="17" height="17" rx="4"/><path d="M12 8v8M8 12h8"/>',
    "road": '<path d="M9 3 5 21M15 3l4 18M12 5v3M12 11v3M12 17v3"/>',
    "db": '<ellipse cx="12" cy="5.5" rx="7.5" ry="2.8"/><path d="M4.5 5.5v6.5c0 1.5 3.4 2.8 7.5 2.8s7.5-1.3 7.5-2.8V5.5M4.5 12v6.5c0 1.5 3.4 2.8 7.5 2.8s7.5-1.3 7.5-2.8V12"/>',
    "map": '<path d="M9 4 3 6.5v13.5L9 17.5l6 2.5 6-2.5V4L15 6.5 9 4zM9 4v13.5M15 6.5V20"/>',
    "clock": '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
    "layers": '<path d="m12 3 9 5-9 5-9-5 9-5zM3 13l9 5 9-5"/>',
    "shield": '<path d="M12 3 5 6v5.5c0 4.2 2.9 7.6 7 9.5 4.1-1.9 7-5.3 7-9.5V6l-7-3z"/><path d="m9 12 2 2 4-4"/>',
}


def icon(name):
    return ('<svg class="up-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" '
            'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + _PATHS[name] + "</svg>")


def _flat(s):
    # Une seule ligne : évite que Markdown interprète l'indentation comme du code
    return " ".join(line.strip() for line in s.strip().splitlines())


def render(s, sidebar=False):
    (st.sidebar if sidebar else st).markdown(_flat(s), unsafe_allow_html=True)


def inject_css():
    st.markdown(f"<style>{CSS_PATH.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def plot(fig):
    try:
        st.plotly_chart(fig, width="stretch")
    except TypeError:
        st.plotly_chart(fig, use_container_width=True)


def hero(title, subtitle, chips):
    chips_html = "".join(f'<span class="up-chip up-chip--{k}">{esc(t)}</span>' for t, k in chips)
    render(
        f'<section class="up-hero"><div class="up-hero__glow"></div><div class="up-hero__body">'
        f'<div class="up-brand"><span class="up-pulse"></span><span>URBANPULSE AI · TUNISIA</span></div>'
        f"<h1>{esc(title)}</h1><p>{esc(subtitle)}</p><div class=\"up-chips\">{chips_html}</div></div></section>"
    )


def section(title, caption=""):
    cap = f"<p>{esc(caption)}</p>" if caption else ""
    render(f'<div class="up-section"><h3>{esc(title)}</h3>{cap}</div>')


def kpi_grid(items):
    cards = ""
    for i in items:
        cards += (
            f'<div class="up-kpi up-kpi--{i.get("tone", "cyan")}"><div class="up-kpi__top">'
            f'<span class="up-kpi__ico">{icon(i["icon"])}</span><span class="up-kpi__label">{esc(i["label"])}</span></div>'
            f'<div class="up-kpi__value">{esc(str(i["value"]))}</div><div class="up-kpi__sub">{esc(i["sub"])}</div></div>'
        )
    render(f'<div class="up-kpi-grid">{cards}</div>')


def notice(kind, title, text):
    render(f'<div class="up-notice up-notice--{kind}"><b>{esc(title)}</b> {esc(text)}</div>')


def steps(phases):
    items = "".join(
        f'<li class="up-step up-step--{s}"><div class="up-step__n">{esc(n)}</div><div class="up-step__t">{esc(t)}</div></li>'
        for n, t, s in phases
    )
    render(f'<ol class="up-steps">{items}</ol>')


def table(headers, rows, right=()):
    def cls(i):
        return "r" if i in right else ""

    th = "".join(f'<th class="{cls(i)}">{esc(h)}</th>' for i, h in enumerate(headers))
    body = "".join(
        "<tr>" + "".join(f'<td class="{cls(i)}">{esc(str(c))}</td>' for i, c in enumerate(r)) + "</tr>" for r in rows
    )
    render(f'<div class="up-table-wrap"><table class="up-table"><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>')


def legend(dots=(), bars=()):
    rows = "".join(f'<div><span class="dot" style="background:{c}"></span>{esc(t)}</div>' for c, t in dots)
    rows += "".join(f'<div><span class="bar" style="background:{c}"></span>{esc(t)}</div>' for c, t in bars)
    render(f'<div class="up-legend">{rows}</div>')


def sidebar_brand():
    render(
        '<div class="up-side-brand"><span class="up-pulse"></span><div><div class="up-side-brand__t">UrbanPulse AI</div>'
        '<div class="up-side-brand__s">TUNISIA · LIGHT EDITION</div></div></div>',
        sidebar=True,
    )


def sidebar_title(text):
    render(f'<div class="up-side-title">{esc(text)}</div>', sidebar=True)


def sidebar_footer():
    render(
        '<div class="up-side-foot">Météo : <a href="https://open-meteo.com/" target="_blank">Open-Meteo.com</a> (CC BY 4.0).<br>'
        'Cartes et routes : © <a href="https://www.openstreetmap.org/copyright" target="_blank">OpenStreetMap contributors</a> (ODbL).<br>'
        "Projet universitaire. Résultats simulés ou estimés : jamais un système d'alerte officiel.</div>",
        sidebar=True,
    )
