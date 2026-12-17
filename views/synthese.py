# Prototype : synthèse des prévisions pour un lecteur non statisticien.
"""Page « Synthèse » : ce qu'un manager doit retenir des prévisions, sans vocabulaire statistique."""
import pickle
from html import escape
from math import ceil, exp, sqrt
from pathlib import Path
from statistics import NormalDist

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

RES = Path(__file__).resolve().parent.parent / "outputs" / "results.pkl"
MODEL = "LGBM | Full"
WEATHER_TEST = "LGBM (météo seule, vs +Macro)"
INK, MUTED, COLD, WARM = "#17303A", "#536972", "#2F78A8", "#D09A1E"

# nom interne -> (libellé, avec article, unité, facteur de conversion vers le dollar)
LABELS = {
    "WTI Crude":        ("Pétrole WTI", "Le pétrole WTI", "le baril", 1),
    "Brent Crude":      ("Pétrole Brent", "Le pétrole Brent", "le baril", 1),
    "Natural Gas (HH)": ("Gaz naturel américain", "Le gaz naturel américain", "le million de BTU", 1),
    "Wheat":            ("Blé", "Le blé", "le boisseau", 0.01),
    "Corn":             ("Maïs", "Le maïs", "le boisseau", 0.01),
    "Soybeans":         ("Soja", "Le soja", "le boisseau", 0.01),
    "Copper":           ("Cuivre", "Le cuivre", "la livre", 1),
}
REGIONS = {
    "Gulf of Mexico": "Golfe du Mexique", "North Sea": "Mer du Nord", "US Northeast": "Nord-Est des États-Unis",
    "Texas": "Texas", "Kansas": "Kansas", "Iowa": "Iowa", "Mato Grosso": "Mato Grosso (Brésil)",
    "Chile Andes": "Andes chiliennes",
}
MONTHS = ("janvier février mars avril mai juin juillet août septembre octobre novembre décembre").split()

CSS = """<style>
.gci { color:#17303A; font-variant-numeric:tabular-nums; }
.gci-head h1 { font-size:2.6rem; line-height:1.12; font-weight:600; letter-spacing:-.015em; max-width:24ch;
  margin:0 0 1rem; padding:0; text-wrap:balance; }
.gci-head p { font-size:1.15rem; line-height:1.5; max-width:66ch; margin:0 0 .6rem; }
.gci-note { color:#536972; font-size:1rem; line-height:1.5; max-width:72ch; margin:.75rem 0 0; }
.gci-table { width:100%; border-collapse:collapse; font-size:1.05rem; }
.gci-table th, .gci-table td { border:0; padding:.8rem 1.25rem .8rem 0; text-align:left; vertical-align:middle; }
.gci-table thead th { color:#536972; font-weight:500; font-size:.95rem; vertical-align:bottom; }
.gci-table tbody tr { border-top:1px solid #D5DFE3; }
.gci-table tbody th { font-weight:600; font-size:1.15rem; }
.gci-table small { display:block; color:#536972; font-size:.9rem; font-weight:400; }
.gci-table .gci-scale { width:44%; }
.gci-axis, .gci-bar { position:relative; display:block; }
.gci-axis { height:1.3rem; margin-top:.3rem; }
.gci-axis span { position:absolute; transform:translateX(-50%); white-space:nowrap; }
.gci-bar { height:2.1rem; }
.gci-bar i { position:absolute; display:block; }
.gci-bar .track { left:0; right:0; top:50%; height:1px; background:#D5DFE3; }
.gci-bar .cold, .gci-bar .warm { top:.55rem; height:1rem; }
.gci-bar .cold { background:#2F78A8; border-radius:.5rem 0 0 .5rem; }
.gci-bar .warm { background:#D09A1E; border-radius:0 .5rem .5rem 0; }
.gci-bar .zero { left:50%; top:0; bottom:0; width:1px; background:#17303A; }
.gci-bar .pred { top:.2rem; bottom:.2rem; width:5px; margin-left:-2.5px; background:#17303A; outline:2px solid #fff; }
.gci-range { display:none; }
.gci-detail p { font-size:1.1rem; line-height:1.5; margin:0 0 1.3rem; max-width:44ch; }
.gci-detail h3 { font-size:1.1rem; font-weight:600; margin:0 0 .2rem; padding:0; }
@media (max-width:760px) {
  .gci-head h1 { font-size:1.9rem; }
  .gci-table, .gci-table tbody { display:block; }
  .gci-table thead { display:none; }
  .gci-table tbody tr { display:grid; grid-template-columns:1fr 1fr; padding:.9rem 0; gap:.3rem 1rem; }
  .gci-table tbody th, .gci-table tbody td { padding:0; }
  .gci-table tbody th, .gci-table .gci-scale { grid-column:1 / -1; width:auto; }
  .gci-range { display:block; color:#536972; font-size:.95rem; }
  .gci-table td[data-label]::before { content:attr(data-label); display:block; color:#536972; font-size:.9rem; }
}
</style>"""


@st.cache_data(show_spinner=False)
def load(mtime: float):
    with open(RES, "rb") as f:
        return pickle.load(f)


def num(x: float, d: int) -> str:
    return f"{x:,.{d}f}".replace(",", "\u202f").replace(".", ",").replace("-", "−")


def pct(x: float) -> str:
    return ("+" if round(x * 100, 1) > 0 else "") + num(x * 100, 1) + "\u00a0%"


def usd(x: float) -> str:
    return num(x, 2) + "\u00a0$"


def day(d, year=False) -> str:
    return f"{'1er' if d.day == 1 else d.day} {MONTHS[d.month - 1]}" + (f" {d.year}" if year else "")


def summarize(name: str, c: dict, h: int, n_tests: int) -> dict:
    label, subject, unit, k = LABELS.get(name, (name, name, "", 1))
    last, m = c["latest"], c["metrics"].loc[MODEL]
    out = dict(name=name, label=label, subject=subject, unit=unit, k=k, price=last["price"] * k,
               hits=m["DirAcc"], cover=c["q_coverage"], ready="pred" in last)
    # Les rendements à h jours se chevauchent : N/h observations indépendantes environ.
    # Seuil unilatéral à 5 %, corrigé du nombre de matières testées (Bonferroni).
    out["reliable"] = m["DirAcc"] > 0.5 + NormalDist().inv_cdf(1 - 0.05 / n_tests) * 0.5 / sqrt(m["N"] / h)
    out["weather_helps"] = c["boot"][WEATHER_TEST]["p_value"] < 0.05 / n_tests
    if out["ready"]:
        out.update(pred=exp(last["pred"][MODEL]) - 1, low=exp(last["q10"]) - 1, high=exp(last["q90"]) - 1)
    return out


def table(rows: list[dict], target) -> str:
    ready = [r for r in rows if r["ready"]]
    lim = max([ceil(max(abs(r["low"]), abs(r["high"])) * 100 + 0.5) for r in ready] or [5])
    pos = lambda x: 50 + x * 100 / lim * 50                                     # noqa: E731
    step = 5 if lim >= 8 else 2
    ticks = [t for t in range(-lim, lim + 1) if t % step == 0]
    axis = "".join(f'<span style="left:{pos(t / 100):.1f}%">{"+" if t > 0 else "−" if t < 0 else ""}{abs(t)}\u00a0%</span>'
                   for t in ticks)
    body = ""
    for r in rows:
        if r["ready"]:
            lo, hi, p = pos(min(r["low"], 0)), pos(max(r["high"], 0)), pos(r["pred"])
            alt = f"Entre {pct(r['low'])} et {pct(r['high'])}, prévision {pct(r['pred'])}"
            scale = (f'<span class="gci-bar" role="img" aria-label="{alt}" title="{alt}"><i class="track"></i>'
                     f'<i class="cold" style="left:{lo:.2f}%;width:{50 - lo:.2f}%"></i>'
                     f'<i class="warm" style="left:50%;width:{hi - 50:.2f}%"></i>'
                     f'<i class="zero"></i><i class="pred" style="left:{p:.2f}%"></i></span>'
                     f'<span class="gci-range" aria-hidden="true">De {pct(r["low"])} à {pct(r["high"])}</span>')
            forecast = f'{usd(r["price"] * (1 + r["pred"]))}<small>{pct(r["pred"])}</small>'
        else:
            scale, forecast = "Données météo trop anciennes pour prévoir", "Indisponible"
        verdict = "Mieux que le hasard" if r["reliable"] else "Proche du hasard"
        body += (f'<tr><th scope="row">{escape(r["label"])}<small>{usd(r["price"])} {r["unit"]}</small></th>'
                 f'<td class="gci-scale">{scale}</td><td data-label="Prix prévu">{forecast}</td>'
                 f'<td data-label="Directions correctement prévues">{r["hits"] * 100:.0f} fois sur 100<small>{verdict}</small></td></tr>')
    return (f'<table class="gci gci-table"><thead><tr><th scope="col">Dernier prix observé</th>'
            f'<th scope="col" class="gci-scale">Variation possible d\'ici le {day(target)}'
            f'<span class="gci-axis" aria-hidden="true">{axis}</span></th><th scope="col">Prix prévu</th>'
            f'<th scope="col">Directions correctement prévues</th></tr></thead><tbody>{body}</tbody></table>')


def price_chart(c: dict, r: dict, asof, target) -> go.Figure:
    px = c["price"].iloc[-63:] * r["k"]
    fig = go.Figure(go.Scatter(x=px.index, y=px.values, line=dict(color=INK, width=2),
                               hovertemplate="%{x|%d/%m/%Y} : %{y:.2f} $<extra></extra>"))
    if r["ready"]:
        p0 = r["price"]
        for key, color in (("low", "rgba(47,120,168,.35)"), ("high", "rgba(208,154,30,.45)")):
            fig.add_trace(go.Scatter(x=[asof, target, target, asof], y=[p0, p0 * (1 + r[key]), p0, p0], fill="toself",
                                     fillcolor=color, line=dict(width=0), mode="lines", hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=[asof, target], y=[p0, p0 * (1 + r["pred"])], mode="lines", hoverinfo="skip",
                                 line=dict(color=INK, width=2, dash="dot")))
        for key, word in (("high", "Haut"), ("low", "Bas")):
            y = p0 * (1 + r[key])
            fig.add_annotation(x=target, y=y, text=f"{word} {usd(y)}", showarrow=False, xanchor="left", xshift=8,
                               font=dict(size=15, color=INK))
    fig.update_layout(template="plotly_white", height=390, showlegend=False, margin=dict(l=0, r=105, t=10, b=0),
                      font=dict(family="Barlow, sans-serif", size=14, color=MUTED), separators=", ")
    months = pd.date_range(px.index[0], target, freq="MS")
    fig.update_xaxes(showgrid=False, range=[px.index[0], target], tickvals=months, ticktext=[MONTHS[d.month - 1] for d in months])
    fig.update_yaxes(gridcolor="#E3EAED", ticksuffix=" $", nticks=6)
    return fig


def weather_text(c: dict) -> str:
    wx, parts = c["wx"].ffill(limit=7).iloc[-1], []
    for reg in c["regions"]:
        key = "wx_" + reg.replace(" ", "_")
        t, p = wx.get(f"{key}_temp_anom30"), wx.get(f"{key}_precip_anom30")
        if pd.isna(t) or pd.isna(p):
            continue
        temp = ("température normale" if abs(t) < 0.5 else
                f"{num(abs(t), 1)}\u00a0°C {'au-dessus' if t > 0 else 'au-dessous'} de la normale")
        rain = "pluie normale" if abs(p) < 5 else f"{abs(p):.0f}\u00a0mm de pluie {'en plus' if p > 0 else 'en moins'}"
        parts.append(f"{REGIONS.get(reg, reg)} : {temp}, {rain}.")
    return "<br>".join(parts) or "Pas de relevé récent."


def html(markup: str, where=st):
    """Affiche du HTML avec des apostrophes typographiques (les attributs utilisent des guillemets doubles)."""
    where.html(markup.replace("'", "’"))


def update_button():
    if st.button("Mettre à jour les prévisions"):
        from gci.pipeline import run
        try:
            # « real » et non « auto » : ne jamais remplacer de vrais résultats par des données fictives.
            with st.spinner("Mise à jour en cours, environ une minute"):
                run("real", log=lambda *_: None)
        except Exception as e:                                                  # noqa: BLE001
            st.error("La mise à jour a échoué : les données de marché ou de météo n'ont pas pu être téléchargées. "
                     "Les prévisions précédentes sont conservées. Vérifiez la connexion, puis réessayez dans une heure.")
            print(f"[dashboard] mise à jour échouée : {type(e).__name__}: {e}")
        else:
            st.cache_data.clear()
            st.rerun()


st.html(CSS)
if not RES.exists():
    html('<div class="gci gci-head"><h1>Aucune prévision pour le moment</h1>'
            "<p>Aucun résultat du prototype historique n’a été enregistré. La page Faisabilité présente les résultats de l’audit du maïs.</p></div>")
    update_button()
    st.stop()

R = load(RES.stat().st_mtime)
h = R["meta"]["horizon"]
names = [k for k in R if k != "meta"]
rows = [summarize(n, R[n], h, len(names)) for n in names]
asof = max(R[n]["latest"]["asof"] for n in names)
target = asof + pd.offsets.BDay(h)
good = [r["label"] for r in rows if r["reliable"]]
lo, hi = (round(f(r["hits"] for r in rows) * 100) for f in (min, max))
since = min(R[n]["preds"].index[0] for n in names).year

# --------------------------------------------------------------------------- réponse
if R["meta"]["source"] == "synthetic":
    title = "Démonstration sur données synthétiques"
    text = "Ces prix et ces résultats ont été simulés pour illustrer le fonctionnement du prototype."
else:
    title = (f"Le seuil indicatif du prototype est dépassé pour {', '.join(good)}" if good else
             "Aucune matière ne dépasse le seuil de fiabilité du prototype")
    text = (f"Depuis {since}, le modèle a trouvé le bon sens de variation "
            + (f"{lo} fois sur 100" if lo == hi else f"entre {lo} et {hi} fois sur 100 selon la matière")
            + ". Une pièce lancée en l'air ferait 50. "
            + ("Pour les autres matières, ne vous fiez pas au sens prévu." if good else
               "Utilisez cette page pour voir l'ampleur des variations possibles, pas pour parier sur leur sens."))
html(f'<div class="gci gci-head"><h1>{escape(title, quote=False)}</h1><p>{text}</p></div>')

age = (pd.Timestamp.now().normalize() - asof).days
left, right = st.columns([3, 1], vertical_alignment="center")
html(f'<p class="gci gci-note" style="margin:0">Prix du {day(asof, True)}, prévisions pour le {day(target, True)}.'
          + (f" <strong>Ces prévisions ont {age} jours : mettez-les à jour.</strong>" if age > 5 else "") + "</p>", left)
with right:
    update_button()

# --------------------------------------------------------------------------- vue d'ensemble
synthetique = R["meta"]["source"] == "synthetic"
origine = "DONNÉES SYNTHÉTIQUES" if synthetique else "Yahoo Finance, contrats à terme continus"
st.subheader("Quelles variations le prototype envisage-t-il ?")
st.caption(f"{origine} · Dernière séance affichée le {day(asof, True)}")
html(table(rows, target))
miss = [round((1 - f(r["cover"] for r in rows)) * 100) for f in (max, min)]
html('<p class="gci gci-note">La barre montre la fourchette de prix estimée : bleu pour la baisse, ocre pour la hausse. '
        f"Le trait épais est la prévision. Dans le passé, le prix est sorti de la fourchette {miss[0]} à {miss[1]} fois sur 100, "
        "gardez donc une marge.</p>")

# --------------------------------------------------------------------------- détail
st.subheader("Voir une matière en détail")
by_label = {r["label"]: r for r in rows}
choice = st.segmented_control("Matière première", list(by_label), default=rows[0]["label"], label_visibility="collapsed")
r = by_label[choice or rows[0]["label"]]
c = R[r["name"]]
chart, side = st.columns([5, 3], gap="large")
date_matiere = c["latest"]["asof"]
date_prevue = date_matiere + pd.offsets.BDay(h)
figure = price_chart(c, r, date_matiere, date_prevue)
titre = f"Comment évolue le prix affiché pour la matière « {r['label']} » ?"
chart.markdown(f"**{titre}**")
if synthetique:
    figure.update_layout(title=dict(text="DONNÉES SYNTHÉTIQUES", font=dict(size=14)), margin_t=45)
figure.update_yaxes(title_text=f"Dollars par unité ({r['unit']})")
figure.update_xaxes(rangeslider_visible=True)
chart.plotly_chart(figure, width="stretch", config={"displayModeBar": False, "locale": "fr"})
chart.caption(f"{origine} · Dernière séance affichée le {day(date_matiere, True)}. "
              "La ligne continue retrace le prix. Les bandes colorées indiquent les bornes estimées.")
with chart.expander("Les mathématiques"):
    st.latex(r"P_{t+h}^{(q)} = P_t \exp(\hat r_{t,h}^{(q)})")
    st.write("Le prix projeté convertit un quantile de rendement logarithmique en dollars. "
             "Les bornes visent 80 % de couverture. Les changements de contrat peuvent fausser cette estimation.")
if r["ready"]:
    p0 = r["price"]
    outlook = (f"{r['subject']} vaut {usd(p0)} {r['unit']}. Le modèle prévoit {usd(p0 * (1 + r['pred']))} le {day(date_prevue)}, "
               f"dans une fourchette de {usd(p0 * (1 + r['low']))} à {usd(p0 * (1 + r['high']))}.")
else:
    outlook = f"{r['subject']} vaut {usd(r['price'])} {r['unit']}. Mettez à jour les données pour obtenir une prévision."
helps = ("Le test du prototype indique un gain associé à la météo. Son délai de publication reste à vérifier." if r["weather_helps"] else
         "Le test du prototype ne met pas en évidence de gain lié à la météo.")
html(f'<div class="gci gci-detail"><h3>Prix attendu</h3><p>{outlook}</p>'
          f'<h3>Météo des 30 derniers jours</h3><p>{weather_text(c)}</p>'
          f'<h3>Effet de la météo</h3><p>{helps}</p></div>', side)
