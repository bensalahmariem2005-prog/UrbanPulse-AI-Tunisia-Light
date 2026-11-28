"""Graphiques Plotly à l'identité visuelle UrbanPulse."""
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from .data import MONTHS_FR

PALETTE = {"Tunis": "#22d3ee", "Ariana": "#60a5fa", "Ben Arous": "#a78bfa", "Manouba": "#2dd4bf"}
GRID = "rgba(148,163,184,.12)"


def _style(fig, title, height=360):
    fig.update_layout(
        template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", color="#cbd5e1"), margin=dict(l=10, r=10, t=48, b=10),
        legend=dict(orientation="h", y=-0.25, title_text=""), hoverlabel=dict(bgcolor="#0e1a36"),
        height=height, title=dict(text=title, x=0.01, font=dict(size=15)),
    )
    fig.update_xaxes(gridcolor=GRID, zeroline=False)
    fig.update_yaxes(gridcolor=GRID, zeroline=False)
    return fig


def annual_bars(df):
    t = df.groupby(["year", "location"], as_index=False)["precip_day_mm"].sum()
    fig = px.bar(t, x="year", y="precip_day_mm", color="location", barmode="group", color_discrete_map=PALETTE,
                 labels={"precip_day_mm": "mm", "year": "Année", "location": "Ville"})
    fig.update_xaxes(type="category", tickangle=-45)
    return _style(fig, "Cumul annuel de précipitations (mm)")


def monthly_climatology(df):
    m = df.groupby(["location", "year", "month"])["precip_day_mm"].sum().reset_index()
    c = m.groupby(["location", "month"])["precip_day_mm"].mean().reset_index()
    c["mois"] = c["month"].map(lambda k: MONTHS_FR[k - 1])
    fig = px.line(c, x="mois", y="precip_day_mm", color="location", markers=True, color_discrete_map=PALETTE,
                  category_orders={"mois": MONTHS_FR}, labels={"precip_day_mm": "mm / mois", "mois": "", "location": "Ville"})
    fig.update_xaxes(tickangle=0, tickfont=dict(size=11))
    return _style(fig, "Saisonnalité : pluie mensuelle moyenne (mm)")


def daily_explorer(w, city):
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(go.Bar(x=w["date"], y=w["precip_day_mm"], name="Pluie du jour (mm)", marker_color=PALETTE.get(city, "#22d3ee"),
                         hovertemplate="%{x|%d/%m/%Y} : %{y:.1f} mm<extra></extra>"), secondary_y=False)
    fig.add_trace(go.Scatter(x=w["date"], y=w["precip_7d_mm"], name="Cumul sur 7 jours (mm)", mode="lines",
                             line=dict(color="#f8fafc", width=1.6), hovertemplate="%{x|%d/%m/%Y} : %{y:.1f} mm sur 7 j<extra></extra>"),
                  secondary_y=True)
    _style(fig, f"Pluie quotidienne · {city}", 400)
    fig.update_yaxes(title_text="mm / jour", rangemode="tozero", secondary_y=False)
    fig.update_yaxes(title_text="mm / 7 jours", rangemode="tozero", secondary_y=True, showgrid=False)
    return fig


def heatmap(cdf, city):
    pv = cdf.pivot_table(index="year", columns="month", values="precip_day_mm", aggfunc="sum").reindex(columns=range(1, 13))
    fig = go.Figure(go.Heatmap(
        z=pv.values, x=MONTHS_FR, y=[str(y) for y in pv.index],
        colorscale=[[0, "#0a1530"], [0.4, "#1d4ed8"], [1, "#67e8f9"]], colorbar=dict(title="mm"),
        hovertemplate="%{y} · %{x} : %{z:.0f} mm<extra></extra>",
    ))
    _style(fig, f"Cumul mensuel de pluie · {city}", 380)
    fig.update_yaxes(type="category", autorange="reversed")
    return fig


def timings_bar(t):
    t = t.copy()
    t["tâche"] = t["moteur"] + " · " + t["job"]
    fig = px.bar(t, x="seconds", y="tâche", color="moteur", orientation="h", text="seconds",
                 color_discrete_sequence=["#60a5fa", "#22d3ee"], labels={"seconds": "secondes", "tâche": ""})
    fig.update_traces(texttemplate="%{text:.1f} s", textposition="outside")
    fig.update_xaxes(range=[0, float(t["seconds"].max()) * 1.3])
    return _style(fig, "Durées mesurées (1 exécution, démarrage du conteneur inclus)", 300)
