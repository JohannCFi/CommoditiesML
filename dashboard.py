"""Dashboard Streamlit - Global Commodity Intelligence.   Lancer :  streamlit run dashboard.py"""
import pickle
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

RES = Path(__file__).parent / "outputs" / "results.pkl"
BLUE, GREY, RED, GREEN, ORANGE = "#2563eb", "#8a8f98", "#dc2626", "#16a34a", "#f59e0b"
GROUP_COLORS = {"price": GREY, "macro": ORANGE, "calendar": "#a78bfa", "weather": BLUE}
LAYOUT = dict(template="plotly_white", margin=dict(l=10, r=10, t=40, b=10), height=380,
              legend=dict(orientation="h", y=1.12))

st.set_page_config(page_title="Global Commodity Intelligence", page_icon="🛢️", layout="wide")


@st.cache_data(show_spinner=False)
def load(mtime: float):
    with open(RES, "rb") as f:
        return pickle.load(f)


def pct(x, d=2):
    return "–" if x is None or pd.isna(x) else f"{x * 100:+.{d}f}%"


# --------------------------------------------------------------------------- données
st.title("🛢️ Global Commodity Intelligence")
st.caption("Prototype : données météo + macro + prix → modèles ML (walk-forward) → prévisions de rendement à horizon court")

with st.sidebar:
    st.header("Contrôles")
    source = st.selectbox("Source pour (re)lancer", ["auto", "synthetic", "real"],
                          help="auto = données réelles si le réseau le permet, sinon synthétique")
    if st.button("⟳ Relancer le pipeline"):
        from gci.pipeline import run
        with st.spinner("Pipeline en cours (quelques minutes)…"):
            run(source, log=lambda *_: None)
        st.cache_data.clear()
        st.rerun()

if not RES.exists():
    st.warning("Aucun résultat trouvé. Lance `python run_pipeline.py` ou utilise le bouton ⟳ dans la barre latérale.")
    st.stop()

R = load(RES.stat().st_mtime)
meta = R["meta"]
names = [k for k in R if k != "meta"]
h = meta["horizon"]

if meta["source"] == "synthetic":
    st.error("⚠️ **Données SYNTHÉTIQUES** (réseau indisponible ou source=synthetic). Des effets météo ont été *plantés* "
             "dans le générateur : les résultats valident la plomberie, pas une conclusion économique.")
else:
    st.success(f"Données réelles : {meta.get('note', '')}")

with st.sidebar:
    st.divider()
    com = st.selectbox("Matière première", names)
    model_sel = st.selectbox("Modèle pour le signal", ["LGBM | Full", "LGBM | Baseline", "LGBM | +Macro", "Ridge | Full", "Ridge | Baseline"])
    st.caption(f"Horizon : {h} jours ouvrés · coûts : {meta['cost_bps']} bps · vol cible : {meta['target_vol']:.0%}")
    st.caption(f"Run : {meta['run_at']}")

C = R[com]
L = C["latest"]

tabs = st.tabs(["Vue d'ensemble", "Prévision", "Météo", "Évaluation", "Features", "Méthodologie"])

# --------------------------------------------------------------------------- Vue d'ensemble
with tabs[0]:
    rows = []
    for n in names:
        c = R[n]; l = c["latest"]; m = c["metrics"]; b = c["boot"]["LGBM"]
        pred = l.get("pred", {}).get("LGBM | Full", np.nan)
        z = pred / (l["vol20"] * np.sqrt(h)) if l.get("vol20") else np.nan
        sig = "—" if pd.isna(z) else ("LONG" if z > 0.25 else "SHORT" if z < -0.25 else "FLAT")
        rows.append({"Matière": n, "As-of": l["asof"].date(), "Prix": l["price"], f"Prév. {h}j": pred,
                     "q10": l.get("q10", np.nan), "q90": l.get("q90", np.nan), "Signal": sig,
                     "IC base": m.loc["LGBM | Baseline", "IC"], "IC full": m.loc["LGBM | Full", "IC"],
                     "ΔIC": b["diff"], "p-value ΔIC": b["p_value"],
                     "Sharpe base": m.loc["LGBM | Baseline", "Sharpe"], "Sharpe full": m.loc["LGBM | Full", "Sharpe"]})
    T = pd.DataFrame(rows)
    st.subheader("Prévisions courantes et gain incrémental de l'information physique")
    for c_ in (f"Prév. {h}j", "q10", "q90"):
        T[c_] = T[c_] * 100
    st.dataframe(T, hide_index=True, width="stretch", column_config={
        "Prix": st.column_config.NumberColumn(format="%.2f"),
        f"Prév. {h}j": st.column_config.NumberColumn(format="%.2f %%"),
        "q10": st.column_config.NumberColumn(format="%.2f %%"), "q90": st.column_config.NumberColumn(format="%.2f %%"),
        "IC base": st.column_config.NumberColumn(format="%.3f"), "IC full": st.column_config.NumberColumn(format="%.3f"),
        "ΔIC": st.column_config.NumberColumn(format="%.3f"), "p-value ΔIC": st.column_config.NumberColumn(format="%.3f"),
        "Sharpe base": st.column_config.NumberColumn(format="%.2f"), "Sharpe full": st.column_config.NumberColumn(format="%.2f"),
    })
    fig = go.Figure(go.Bar(x=T["Matière"], y=T["ΔIC"],
                           marker_color=[BLUE if p < 0.10 else GREY for p in T["p-value ΔIC"]],
                           text=[f"p={p:.2f}" for p in T["p-value ΔIC"]], textposition="outside"))
    fig.update_layout(title="ΔIC = IC(LGBM Full) − IC(LGBM Baseline) — bleu si p < 0.10 (bootstrap stationnaire)",
                      yaxis_title="ΔIC", **LAYOUT)
    st.plotly_chart(fig, width="stretch")
    st.caption("Question de recherche : l'information physique (météo) ajoute-t-elle du pouvoir prédictif "
               "au-delà du baseline prix + calendrier ? Un ΔIC non significatif est un résultat valide.")

# --------------------------------------------------------------------------- Prévision
with tabs[1]:
    st.subheader(f"{com} — prévision à {h} jours ouvrés")
    pred = L.get("pred", {}).get(model_sel, np.nan)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Dernier prix", f"{L['price']:.2f}", help=f"as-of {L['asof'].date()}")
    c2.metric(f"Rendement prévu ({model_sel})", pct(pred))
    c3.metric("Intervalle 10–90 % (LGBM Full)", f"{pct(L.get('q10'))} / {pct(L.get('q90'))}")
    c4.metric("Couverture OOS de l'intervalle", f"{C['q_coverage']:.0%}", help="Cible théorique : 80 %")

    px = C["price"].iloc[-300:]
    fig = go.Figure(go.Scatter(x=px.index, y=px.values, name="Prix", line=dict(color="#111827")))
    if "q10" in L and not pd.isna(pred):
        t1 = L["asof"] + pd.offsets.BDay(h)
        p0 = L["price"]
        fig.add_trace(go.Scatter(x=[L["asof"], t1], y=[p0, p0 * np.exp(pred)], name="Prévision", line=dict(color=BLUE, dash="dash")))
        fig.add_trace(go.Scatter(x=[t1, t1], y=[p0 * np.exp(L["q10"]), p0 * np.exp(L["q90"])], mode="lines+markers",
                                 name="q10–q90", line=dict(color=BLUE, width=6), marker=dict(size=6)))
    fig.update_layout(title="Prix (300 derniers jours) et cône de prévision", **LAYOUT)
    st.plotly_chart(fig, width="stretch")

    P = C["preds"]; y = C["y"].reindex(P.index)
    win = st.slider("Fenêtre (jours) pour prévu vs réalisé", 120, min(1500, len(P)), 500, step=20)
    Pw, yw = P.iloc[-win:], y.iloc[-win:]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=Pw.index, y=yw * 100, name=f"Réalisé {h}j", line=dict(color="#111827", width=1)))
    fig.add_trace(go.Scatter(x=Pw.index, y=Pw[model_sel] * 100, name=model_sel, line=dict(color=BLUE)))
    fig.add_trace(go.Scatter(x=Pw.index, y=Pw["q90"] * 100, line=dict(width=0), showlegend=False))
    fig.add_trace(go.Scatter(x=Pw.index, y=Pw["q10"] * 100, fill="tonexty", fillcolor="rgba(37,99,235,.12)",
                             line=dict(width=0), name="q10–q90"))
    fig.update_layout(title="Out-of-sample (walk-forward) : prévu vs réalisé (%)", yaxis_title="%", **LAYOUT)
    st.plotly_chart(fig, width="stretch")

# --------------------------------------------------------------------------- Météo
with tabs[2]:
    st.subheader(f"{com} — information météo utilisée")
    wx = C["wx"].dropna(how="all")
    st.caption("Régions : " + ", ".join(C["regions"]) + ". Anomalies vs climatologie des années strictement passées, "
               f"décalées de 1 jour ouvré.")
    feat = st.selectbox("Variable", list(wx.columns))
    fig = go.Figure(go.Scatter(x=wx.index, y=wx[feat], line=dict(color=BLUE, width=1)))
    fig.update_layout(title=feat, **LAYOUT)
    st.plotly_chart(fig, width="stretch")
    corr = wx.join(C["y"]).corr(method="spearman")["y"].drop("y").dropna()
    corr = corr.reindex(corr.abs().sort_values(ascending=False).index)[:15][::-1]
    fig = go.Figure(go.Bar(x=corr.values, y=corr.index, orientation="h",
                           marker_color=[GREEN if v > 0 else RED for v in corr.values]))
    fig.update_layout(title=f"Corrélation de rang (échantillon complet, DESCRIPTIVE) avec le rendement futur {h}j", **LAYOUT)
    st.plotly_chart(fig, width="stretch")
    st.caption("⚠️ Corrélation in-sample à titre exploratoire : la validation se fait dans l'onglet Évaluation (hors échantillon).")

# --------------------------------------------------------------------------- Évaluation
with tabs[3]:
    st.subheader(f"{com} — évaluation hors échantillon")
    M = C["metrics"].copy()
    st.dataframe(M.style.format({"IC": "{:.3f}", "DirAcc": "{:.1%}", "R2_oos": "{:.3f}", "Sharpe": "{:.2f}",
                                 "AnnRet": "{:.1%}", "MaxDD": "{:.1%}", "Turnover": "{:.0f}", "N": "{:.0f}"}),
                 width="stretch")
    b = pd.DataFrame(C["boot"]).T.rename(columns={"ic_full": "IC full", "ic_base": "IC référence", "diff": "ΔIC",
                                                  "ci_low": "IC90 bas", "ci_high": "IC90 haut", "p_value": "p-value"})
    st.markdown("**Test de gain incrémental** (bootstrap stationnaire, bloc = 21 j, H0 : ΔIC ≤ 0)")
    st.dataframe(b.style.format("{:.3f}"), width="stretch")

    eq = C["equity"]
    sel = st.multiselect("Courbes de capital (PnL cumulé, vol cible 10 %)", list(eq.columns),
                         default=["LGBM | Baseline", "LGBM | Full", "Long (vol-target)"])
    fig = go.Figure()
    pal = {"LGBM | Baseline": GREY, "LGBM | Full": BLUE, "Long (vol-target)": "#111827"}
    for s in sel:
        fig.add_trace(go.Scatter(x=eq.index, y=eq[s] * 100, name=s, line=dict(color=pal.get(s))))
    fig.update_layout(title="PnL cumulé net de coûts (%)", yaxis_title="%", **LAYOUT)
    st.plotly_chart(fig, width="stretch")

    ro = C["rolling"].dropna(how="all")
    fig = go.Figure()
    for s, col in (("LGBM | Baseline", GREY), ("LGBM | Full", BLUE)):
        fig.add_trace(go.Scatter(x=ro.index, y=ro[s], name=s, line=dict(color=col)))
    fig.add_hline(y=0, line_color="#9ca3af")
    fig.update_layout(title="Corrélation glissante 252 j prévu/réalisé (stabilité par régime)", **LAYOUT)
    st.plotly_chart(fig, width="stretch")

# --------------------------------------------------------------------------- Features
with tabs[4]:
    imp = C["importance"]
    st.subheader(f"{com} — importance des features (LGBM Full, gain)")
    if imp.empty:
        st.info("Pas de modèle final disponible.")
    else:
        g = imp.groupby("group")["gain"].sum().sort_values()
        fig = go.Figure(go.Bar(x=g.values, y=g.index, orientation="h", marker_color=[GROUP_COLORS[k] for k in g.index]))
        fig.update_layout(title="Part du gain par modalité", xaxis_tickformat=".0%", height=260,
                          template="plotly_white", margin=dict(l=10, r=10, t=40, b=10))
        st.plotly_chart(fig, width="stretch")
        top = imp.head(20)[::-1]
        fig = go.Figure(go.Bar(x=top.gain, y=top.feature, orientation="h", marker_color=[GROUP_COLORS[k] for k in top.group]))
        fig.update_layout(title="Top 20 features", xaxis_tickformat=".0%", **{**LAYOUT, "height": 520})
        st.plotly_chart(fig, width="stretch")
        st.caption("L'importance en gain mesure l'usage du modèle, pas la causalité ni le gain prédictif hors échantillon "
                   "(voir ΔIC).")

# --------------------------------------------------------------------------- Méthodologie
with tabs[5]:
    st.markdown(f"""
### Pipeline
1. **Données** : prix de futures continus (Yahoo), macro (DXY, US10Y, S&P 500, VIX), météo ERA5 via Open-Meteo sur des régions liées à chaque matière première.
2. **Features** (par modalité) : prix/volatilité/momentum ; macro ; calendrier (sin/cos) ; météo (anomalies de température, précipitations cumulées 30/90 j, vent).
3. **Cible** : rendement log à {h} jours ouvrés.
4. **Validation** : walk-forward expansif (3 ans minimum, ré-estimation tous les 126 j) avec **embargo de {h} jours** car les cibles se chevauchent.
5. **Modèles** : Ridge et LightGBM sur trois jeux de features (Baseline = prix+calendrier ; +Macro ; Full = +météo) ; LightGBM quantile (10 %/90 %) pour l'intervalle.
6. **Évaluation** : IC de Spearman, précision directionnelle, R² OOS vs rendement nul, ΔIC avec bootstrap stationnaire, backtest vol-ciblé net de coûts.

### Contrôles contre le biais
- Anomalies météo vs climatologie des années **strictement passées** ; features météo décalées d'un jour.
- Aucune statistique estimée sur l'échantillon de test (scalers, hyper-paramètres fixes).

### Limites connues (à traiter avant tout usage réel)
- **ERA5 est une réanalyse** (disponible avec ~5 jours de retard, révisée) : en production il faut les *prévisions* météo archivées telles que publiées à l'époque (point-in-time).
- **Futures continus Yahoo** : sauts de roulement non traités ; pas de term structure, stocks (EIA/USDA), positionnement (COT) ni AIS maritime.
- Un seul jeu d'hyper-paramètres, pas de correction de tests multiples sur 7 matières × plusieurs modèles.
- Backtest simplifié : exécution à la clôture, coûts proportionnels uniques, pas de contraintes de liquidité.
""")
