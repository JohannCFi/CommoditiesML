"""Vue technique du prototype historique de prévision des rendements."""
import pickle
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from views.libelles import GROUPES, REGIONS, UNITES, date_fr, matiere, modele, nombre, pourcentage, variable


RES = Path(__file__).resolve().parent.parent / "outputs" / "results.pkl"
BLEU, GRIS, ORANGE, VIOLET = "#0072B2", "#71828B", "#D55E00", "#9467BD"
COULEURS = {"price": GRIS, "macro": ORANGE, "calendar": VIOLET, "weather": BLEU}
METRIQUES = {
    "IC": "Corrélation de rang", "DirAcc": "Sens correctement prévu", "R2_oos": "R² hors échantillon",
    "Sharpe": "Ratio de Sharpe", "AnnRet": "Rendement annualisé", "MaxDD": "Perte cumulée maximale",
    "Turnover": "Rotation annuelle", "N": "Observations",
}


@st.cache_data(show_spinner=False)
def charger(date_modification):
    with RES.open("rb") as fichier:
        return pickle.load(fichier)


def tableau(cadre):
    html = cadre.to_html(index=False, border=0, escape=True, na_rep="—")
    st.html('<div style="overflow-x:auto;" role="region" aria-label="Tableau de résultats" tabindex="0">' + html + '</div>')


def graphique(fig, question, lecture, formule, limite, *, temps=False, horizontal=False, hauteur=425):
    mention = "<br><sup>DONNÉES SYNTHÉTIQUES</sup>" if demo else ""
    fig.update_layout(
        title=dict(text=question + mention, font=dict(size=16), x=0, xanchor="left"),
        separators=", ", margin=dict(l=12, r=12, t=74 if demo else 58, b=14), height=hauteur,
        legend=dict(orientation="h", y=-0.16, yanchor="top"), hoverlabel=dict(namelength=-1),
    )
    if temps:
        fig.update_xaxes(type="date", tickformat="%d/%m/%y", hoverformat="%d/%m/%Y",
                         rangeslider=dict(visible=True, thickness=0.07))
    for trace in fig.data:
        if temps:
            survol = "%{x|%d/%m/%Y} · %{y:.3f}"
        elif horizontal:
            survol = "%{y} · %{x:.3f}"
        else:
            survol = "%{x} · %{y:.3f}"
        trace.hovertemplate = survol + "<extra>" + (trace.name or "") + "</extra>"
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False, "displaylogo": False, "locale": "fr"})
    st.caption(f"Source : {provenance}. Calcul du {date_calcul}.")
    st.markdown(f"**Comment lire ce graphique ?** {lecture}")
    with st.expander("Les mathématiques"):
        st.latex(formule)
        st.write(limite)
        st.caption("Démonstration à compléter par l’étudiant.")


st.title("Analyse technique")
with st.sidebar:
    st.header("Paramètres du calcul")
    source = st.selectbox("Données à utiliser", ["real", "synthetic"],
                          format_func={"real": "Observations réelles", "synthetic": "Démonstration synthétique"}.get)
    if source == "synthetic":
        st.caption("Ce calcul enregistre une démonstration à la place du résultat actuellement affiché.")
    if st.button("Recalculer les résultats"):
        from gci.pipeline import run
        try:
            with st.spinner("Calcul en cours…"):
                run(source, log=lambda *_: None)
        except Exception:
            st.error("Le calcul a échoué. Vérifie la disponibilité des sources et les droits d’accès au dossier des résultats.")
        else:
            st.cache_data.clear()
            st.rerun()

if not RES.exists():
    st.info("Aucun résultat n’a encore été enregistré. Choisis les données dans la barre latérale, puis sélectionne « Recalculer les résultats ».")
    st.stop()

R = charger(RES.stat().st_mtime_ns)
meta = R["meta"]
noms = [k for k in R if k != "meta"]
if not noms:
    st.info("Ce fichier de résultats ne contient aucune matière première.")
    st.stop()
h = meta["horizon"]
demo = meta["source"] == "synthetic"
provenance = "générateur de données synthétiques" if demo else "Yahoo Finance (prix et indices) et Open-Meteo (météo)"
date_calcul = date_fr(meta.get("run_at"), True)

with st.sidebar:
    st.divider()
    com = st.selectbox("Matière première", noms, format_func=matiere)
    C = R[com]
    modeles = list(C["metrics"].index)
    selection = st.selectbox("Modèle étudié", modeles, format_func=modele,
                             index=modeles.index("LGBM | Full") if "LGBM | Full" in modeles else 0)
    st.caption(f"Horizon de {h} séances · coût de {nombre(meta['cost_bps'], 1)} points de base · volatilité cible de {pourcentage(meta['target_vol'], 0)}.")
    st.caption(f"Calcul du {date_calcul}.")

L = C["latest"]
nom = matiere(com)
unite = UNITES.get(com, "unité de cotation")
metriques = C["metrics"].loc[selection]
reussite = metriques["DirAcc"]
if demo:
    st.warning("DONNÉES SYNTHÉTIQUES · Les observations sont simulées. Les relations météo introduites dans la démonstration ne mesurent aucun effet économique réel.")
if pd.isna(reussite):
    st.write(f"{nom} · La fréquence des directions correctement prévues est indisponible.")
else:
    st.write(f"{nom} · Dans les résultats enregistrés, le modèle « {modele(selection)} » prévoit le bon sens de variation dans {pourcentage(reussite)} des cas. Cette fréquence seule ne démontre aucun avantage sur le hasard.")
a, b, c = st.columns(3)
a.metric("Séances évaluées", nombre(metriques["N"], 0))
b.metric("Direction correcte", pourcentage(reussite))
c.metric("Couverture de la fourchette", pourcentage(C["q_coverage"]))
st.caption("Ancien prototype de prévision du rendement. Les limites des séries continues et des dates de publication restreignent l’interprétation des résultats.")
onglets = st.tabs(["Vue d’ensemble", "Prévision", "Météo", "Évaluation", "Variables", "Méthodologie"])

with onglets[0]:
    lignes, gains, probabilites = [], [], []
    for cle in noms:
        jeu = R[cle]
        dernier, m = jeu["latest"], jeu["metrics"]
        resultat = jeu["boot"]["LGBM"]
        pred = dernier.get("pred", {}).get("LGBM | Full", np.nan)
        vol = dernier.get("vol20", np.nan)
        z = pred / (vol * np.sqrt(h)) if pd.notna(vol) and vol > 0 else np.nan
        sens = "Indéterminé" if pd.isna(z) else ("Hausse" if z > 0.25 else "Baisse" if z < -0.25 else "Neutre")
        lignes.append({
            "Matière": matiere(cle), "Observation": date_fr(dernier["asof"]),
            "Prix": nombre(dernier["price"]) + " " + UNITES.get(cle, "unité de cotation"),
            f"Prévision à {h} séances": pourcentage(pred, 2, True),
            "Quantile à 10 %": pourcentage(dernier.get("q10"), 2, True),
            "Quantile à 90 %": pourcentage(dernier.get("q90"), 2, True), "Orientation": sens,
            "Corrélation de référence": nombre(m.loc["LGBM | Baseline", "IC"], 3),
            "Corrélation du modèle complet": nombre(m.loc["LGBM | Full", "IC"], 3),
            "Écart de corrélation": nombre(resultat["diff"], 3), "Valeur p": nombre(resultat["p_value"], 3),
            "Ratio de Sharpe de référence": nombre(m.loc["LGBM | Baseline", "Sharpe"]),
            "Ratio de Sharpe du modèle complet": nombre(m.loc["LGBM | Full", "Sharpe"]),
        })
        gains.append(resultat["diff"])
        probabilites.append(resultat["p_value"])
    st.subheader("Prévisions et comparaison des modèles à arbres")
    tableau(pd.DataFrame(lignes))
    fig = go.Figure(go.Bar(x=[matiere(n) for n in noms], y=gains, name="Écart de corrélation",
                           marker_color=[BLEU if p < .10 else GRIS for p in probabilites],
                           text=["p = " + nombre(p) for p in probabilites], textposition="outside"))
    fig.update_yaxes(title="Écart de corrélation de rang")
    graphique(fig, "L’économie et la météo améliorent-elles le classement des rendements ?",
              "Une barre positive favorise le modèle complet. En bleu, la valeur p brute est inférieure à 10 %.",
              r"\Delta\rho=\rho_{\mathrm{complet}}-\rho_{\mathrm{référence}}",
              "La corrélation de Spearman compare les rangs. Cette comparaison inclut à la fois l’économie et la météo. Les tests multiples ne sont pas corrigés.")

with onglets[1]:
    st.subheader(f"{nom} · prévision à {h} séances")
    pred = L.get("pred", {}).get(selection, np.nan)
    a, b, c = st.columns(3)
    a.metric(f"Dernier prix ({unite})", nombre(L["price"]), help=f"Observation du {date_fr(L['asof'])}")
    b.metric("Rendement logarithmique prévu", pourcentage(pred, 2, True))
    c.metric("Fourchette du modèle complet", f"{pourcentage(L.get('q10'))} à {pourcentage(L.get('q90'))}")
    px = C["price"].iloc[-300:]
    fig = go.Figure(go.Scatter(x=px.index, y=px, name="Prix observé", line=dict(color=GRIS)))
    if pd.notna(pred):
        cible = L["asof"] + pd.offsets.BDay(h)
        fig.add_scatter(x=[L["asof"], cible], y=[L["price"], L["price"] * np.exp(pred)], name="Prévision",
                        line=dict(color=BLEU, dash="dash"))
        if pd.notna(L.get("q10")) and pd.notna(L.get("q90")):
            fig.add_scatter(x=[cible, cible], y=[L["price"] * np.exp(L[k]) for k in ("q10", "q90")],
                            mode="lines+markers", name="Fourchette du modèle complet", line=dict(color=ORANGE, width=5))
    fig.update_yaxes(title=unite)
    graphique(fig, "Où se situe la prévision par rapport aux derniers cours ?",
              "Le trait pointillé prolonge le dernier cours par le rendement prévu. La barre représente les quantiles du modèle complet.",
              r"\widehat P_{t+h}=P_t\exp(\widehat r_{t,h})",
              "La date d’arrivée compte les jours du lundi au vendredi sans corriger les fermetures de la bourse. La couverture réelle peut différer des 80 % visés.", temps=True)

    P = C["preds"]
    maximum = min(1500, len(P))
    taille = st.slider("Nombre de prévisions à afficher", 1, maximum, min(500, maximum)) if maximum > 1 else maximum
    P = P.tail(taille)
    y = C["y"].reindex(P.index)
    fig = go.Figure()
    fig.add_scatter(x=P.index, y=y * 100, name="Rendement observé", line=dict(color=GRIS, width=1))
    fig.add_scatter(x=P.index, y=P[selection] * 100, name=modele(selection), line=dict(color=BLEU))
    fig.add_scatter(x=P.index, y=P["q90"] * 100, name="Quantile à 90 %", line=dict(width=0), showlegend=False)
    fig.add_scatter(x=P.index, y=P["q10"] * 100, name="Fourchette du modèle complet", line=dict(width=0),
                    fill="tonexty", fillcolor="rgba(0,114,178,.18)")
    fig.update_yaxes(title="Rendement logarithmique (%)")
    graphique(fig, "Les rendements observés suivent-ils les prévisions ?",
              "Chaque point représente une date de prévision. Un rendement observé hors de la zone dépasse les bornes du modèle complet.",
              r"r_{t,h}=100\ln(P_{t+h}/P_t)",
              "Les horizons successifs se chevauchent. Les rendements du prototype peuvent aussi inclure un changement de contrat.", temps=True)

with onglets[2]:
    st.subheader(f"{nom} · observations météorologiques")
    wx = C["wx"].dropna(how="all")
    st.caption("Régions suivies : " + ", ".join(REGIONS.get(r, "région non répertoriée") for r in C["regions"]) + ".")
    if wx.empty:
        st.info("Aucune observation météorologique n’est disponible pour cette matière.")
    else:
        cle = st.selectbox("Mesure météorologique", list(wx.columns), format_func=lambda k: variable(k)[0])
        intitule, unite_wx = variable(cle)
        fig = go.Figure(go.Scatter(x=wx.index, y=wx[cle], name=intitule, line=dict(color=BLEU)))
        fig.update_yaxes(title=unite_wx)
        graphique(fig, "Comment évolue la mesure météorologique choisie ?", intitule + ". Un écart positif indique un dépassement de la référence historique. Le maximum de vent est une mesure absolue.",
                  r"a_d=x_d-\overline{x}_{\mathrm{même\ jour,\ années\ antérieures}}",
                  "Les anomalies sont ensuite cumulées ou moyennées. Le retard d’une séance utilisé par le prototype ne garantit pas la disponibilité de l’observation.", temps=True)
        correlations = wx.join(C["y"]).corr(method="spearman")["y"].drop("y").dropna()
        correlations = correlations.reindex(correlations.abs().nlargest(15).index).iloc[::-1]
        fig = go.Figure(go.Bar(x=correlations, y=[variable(k)[0] for k in correlations.index], orientation="h",
                               name="Corrélation de rang", marker_color=[BLEU if v >= 0 else ORANGE for v in correlations]))
        fig.update_xaxes(title="Corrélation de rang")
        graphique(fig, "Quelles mesures météo évoluent avec les rendements futurs ?",
                  "Plus la barre s’éloigne de zéro, plus l’association historique est forte, dans un sens ou dans l’autre.",
                  r"\rho_S=\operatorname{corr}(\operatorname{rang}(x_t),\operatorname{rang}(r_{t,h}))",
                  "Ces corrélations utilisent tout l’historique disponible. Elles sont descriptives et ne démontrent aucune causalité.", horizontal=True, hauteur=490)

with onglets[3]:
    st.subheader(f"{nom} · résultats hors échantillon")
    lignes = []
    for cle, ligne in C["metrics"].iterrows():
        valeurs = {"Modèle": modele(cle)}
        for mesure, libelle in METRIQUES.items():
            if mesure in ("DirAcc", "AnnRet", "MaxDD"):
                valeurs[libelle] = pourcentage(ligne[mesure])
            elif mesure in ("N", "Turnover"):
                valeurs[libelle] = nombre(ligne[mesure], 0)
            else:
                valeurs[libelle] = nombre(ligne[mesure], 3)
        lignes.append(valeurs)
    tableau(pd.DataFrame(lignes))
    st.markdown("**L’ajout de variables améliore-t-il la corrélation de rang ?**")
    st.caption("Rééchantillonnage par blocs de 21 séances en moyenne. L’hypothèse testée est que le gain de corrélation est nul ou négatif.")
    comparaison = {
        "ic_full": "Modèle complet", "ic_base": "Comparaison", "diff": "Écart",
        "ci_low": "Borne basse à 90 %", "ci_high": "Borne haute à 90 %", "p_value": "Valeur p",
    }
    lignes = [{"Modèle": modele(cle), **{label: nombre(valeurs[k], 3) for k, label in comparaison.items()}}
              for cle, valeurs in C["boot"].items()]
    tableau(pd.DataFrame(lignes))

    courbes = C["equity"]
    defauts = [k for k in ("LGBM | Baseline", "LGBM | Full", "Long (vol-target)") if k in courbes]
    selectionnees = st.multiselect("Stratégies à comparer", list(courbes.columns), default=defauts,
                                   format_func=modele, placeholder="Choisir une ou plusieurs stratégies")
    if selectionnees:
        fig = go.Figure()
        for k in selectionnees:
            fig.add_scatter(x=courbes.index, y=courbes[k] * 100, name=modele(k))
        fig.update_yaxes(title="Somme des rendements nets (%)")
        graphique(fig, "Comment les rendements nets s’accumulent-ils ?",
                  "Une courbe qui descend traduit une perte cumulée sur la période observée. La rotation de la position entraîne des frais.",
                  r"G_T=\sum_{t<T}\bigl(w_t r_{t+1}-c\,|w_t-w_{t-1}|\bigr)",
                  "Le calcul additionne les rendements logarithmiques pondérés et les frais. Il ne représente pas une valeur liquidative avec capitalisation.", temps=True)
    ro = C["rolling"].dropna(how="all")
    fig = go.Figure()
    for k, couleur in (("LGBM | Baseline", GRIS), ("LGBM | Full", BLEU)):
        fig.add_scatter(x=ro.index, y=ro[k], name=modele(k), line=dict(color=couleur))
    fig.add_hline(y=0, line_color=GRIS)
    fig.update_yaxes(title="Corrélation linéaire")
    graphique(fig, "Le lien entre prévisions et observations reste-t-il stable ?",
              "Une courbe sous zéro indique que, sur les 252 dernières observations, les prévisions élevées correspondent plutôt à des rendements faibles.",
              r"\rho_t=\operatorname{corr}_{252}(\widehat r,r)",
              "Cette courbe utilise la corrélation linéaire de Pearson. Les fenêtres successives se recoupent fortement.", temps=True)

with onglets[4]:
    st.subheader(f"{nom} · variables utilisées par le modèle à arbres complet")
    importance = C["importance"]
    if importance.empty:
        st.info("Aucun ajustement final du modèle n’est disponible.")
    else:
        groupes = importance.groupby("group")["gain"].sum().sort_values()
        fig = go.Figure(go.Bar(x=100 * groupes, y=[GROUPES.get(k, "Autres") for k in groupes.index],
                               orientation="h", name="Part du gain (%)",
                               marker_color=[COULEURS.get(k, GRIS) for k in groupes.index]))
        fig.update_xaxes(title="Part du gain total (%)")
        graphique(fig, "Quels groupes de variables le modèle utilise-t-il le plus ?",
                  "Une barre longue correspond à un groupe qui réduit davantage l’erreur pendant la construction des arbres.",
                  r"I_G=100\sum_{j\in G}g_j/\sum_k g_k",
                  "Les gains proviennent du dernier ajustement. Une variable utilisée fréquemment ne garantit aucun avantage prédictif hors échantillon.", horizontal=True)
        meilleures = importance.head(20).iloc[::-1]
        fig = go.Figure(go.Bar(x=100 * meilleures.gain, y=[variable(k)[0] for k in meilleures.feature],
                               orientation="h", name="Part du gain (%)",
                               marker_color=[COULEURS.get(k, GRIS) for k in meilleures.group]))
        fig.update_xaxes(title="Part du gain total (%)")
        graphique(fig, "Quelles variables contribuent le plus aux décisions des arbres ?",
                  "Les vingt premières variables au maximum sont classées selon leur contribution à l’ajustement.",
                  r"I_j=100g_j/\sum_k g_k",
                  "Des variables corrélées peuvent se partager le gain. Ce classement ne démontre pas de relation causale.", horizontal=True, hauteur=620)

with onglets[5]:
    st.subheader("Comment le prototype produit-il une prévision ?")
    st.markdown(f"""
1. Les entrées combinent les cours de clôture des contrats continus, des indices économiques, le calendrier et les observations météorologiques.
2. La cible est la variation logarithmique du prix sur les {h} séances suivantes. Les variables de prix résument les variations, la volatilité et les écarts aux niveaux passés.
3. La régression linéaire pénalisée réduit les coefficients trop élevés. L’autre famille de modèles ajuste des arbres successifs pour corriger les erreurs précédentes. Deux modèles à arbres distincts estiment les quantiles à 10 % et à 90 %.
4. Le jeu de référence comprend les prix et le calendrier. Le modèle économique ajoute les indices, et le modèle complet ajoute aussi la météo.
5. La validation avance dans le temps. Le premier bloc d’essai commence après 756 observations admissibles. Les modèles sont réajustés toutes les 126 observations. Les variables de la régression sont normalisées sur son bloc d’apprentissage.
6. La dernière cible d’apprentissage peut se terminer à la clôture du premier jour d’essai. L’interprétation suppose que cette clôture était déjà connue au moment du calcul.
""")
    st.subheader("Quelles limites faut-il défendre devant le jury ?")
    st.markdown("""
- **Prix.** Les cours continus mélangent des échéances différentes. Un changement de contrat peut créer une variation apparente. Des prix manquants sont prolongés depuis la séance précédente.
- **Météo.** Le prototype utilise une archive de réanalyse. Il ne conserve ni les premières versions ni l’heure de publication. Un décalage d’une séance est insuffisant pour prouver que chaque valeur était connue.
- **Fourchettes.** Les bornes proviennent de deux modèles distincts. La couverture constatée dans les résultats se compare à la cible de 80 %. Aucune étape de recalibrage ne corrige automatiquement un écart.
- **Signification.** Les comparaisons entre matières et modèles sont nombreuses et leurs valeurs p restent brutes. Le ratio de Sharpe décrit les rendements nets simulés avec des coûts proportionnels et sans contrainte de liquidité.
""")
