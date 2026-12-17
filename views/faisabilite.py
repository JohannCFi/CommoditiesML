# Prototype : relevé figé de l'audit initial des données (phase 0).
"""Relevés de l'audit initial du 8 décembre 2026. Aucune actualisation automatique."""
from pathlib import Path

import streamlit as st

SEANCES_TERME = ("2024-12-05", "2026-09-28")
SEANCES_OPTIONS = ("2026-09-28",)
ROULEMENTS_VERIFIES = 0

st.caption("ÉTUDE DU MAÏS  /  PHASE 0")
st.title("Peut-on mesurer le risque du maïs ?")
st.write(
    f"Nous avons retrouvé des prix par contrat sur {len(SEANCES_TERME)} séances. "
    f"Il reste à reconstituer une série quotidienne pour vérifier les changements de contrat."
)
a, b, c = st.columns(3)
a.metric("Séances avec prix par contrat", str(len(SEANCES_TERME)))
b.metric("Séance avec chaîne d’options", str(len(SEANCES_OPTIONS)))
c.metric("Changements de contrat vérifiés", str(ROULEMENTS_VERIFIES))
st.caption("Échantillons contrôlés le 8 décembre 2026. Ces comptes décrivent l’audit, pas la taille des archives des fournisseurs.")
st.divider()
st.subheader("Que montrent les documents d’origine ?")
st.markdown(
    "**Deux prix le même jour.** Le 5 décembre 2024, le maïs livrable en décembre cotait "
    "426,50 cents de dollar par boisseau, contre 435,00 pour mars 2025. Passer de l’un à l’autre "
    "dans une série de prix peut créer une variation qui ne s’est produite sur aucun des deux contrats. "
    "[Consulter le bulletin agricole du 5 décembre 2024](https://downloads.usda.library.cornell.edu/usda-esmis/files/ms35t8663/dn39zv73s/pk02f6203/AMS_2850.PDF)"
)
with st.expander("Contrats à terme et options"):
    st.write("Le bulletin final du 28 septembre 2026 identifie le contrat de maïs de décembre 2026 "
             "et des options d’achat et de vente sur ce contrat, expirant le 20 novembre 2026. Cette photographie "
             "permet d’étudier une échéance. Pour mesurer les variations de prix ou de volatilité, "
             "il faut retrouver les mêmes instruments sur plusieurs séances.")
    st.markdown("[Contrats à terme](https://webdoc.agsci.colostate.edu/koontz/Meeting-CLA/Section03_Agricultural_Futures.pdf)"
                " · [Options](https://webdoc.agsci.colostate.edu/koontz/Meeting-CLA/Section56_Corn_Oat_RoughRice_Options.pdf)")
with st.expander("Bilans agricoles et rendements"):
    st.write("Le bilan du 12 septembre 2024 estime les stocks américains de fin de campagne à "
             "2 057 millions de boisseaux. Le rapport de production publié le même jour décrit les "
             "cultures au 1er septembre et prévoit 183,6 boisseaux par acre. Une simulation au "
             "1er septembre ne peut pas employer cette publication du 12.")
    st.markdown("[Bilan mondial de l’offre et de la demande](https://esmis.nal.usda.gov/publication/world-agricultural-supply-and-demand-estimates/2024-09-12)"
                " · [Rapport sur la production](https://esmis.nal.usda.gov/publication/crop-production/2024-09-12)")
with st.expander("Positions de marché et météo"):
    st.write("Pour le maïs, la déclaration du 6 août 2024 recense 1 578 304 contrats ouverts, toutes échéances confondues. "
             "La réanalyse météo donne 28,3 °C de température maximale en Iowa le 1er août 2024. "
             "Ces extraits ne donnent ni l’heure de diffusion effective ni la première version de la valeur. "
             "Ils restent donc réservés à la description.")
    st.markdown("[Positions sur les contrats à terme](https://publicreporting.cftc.gov/resource/72hh-3qpy.csv?cftc_contract_market_code=002602&report_date_as_yyyy_mm_dd=2024-08-06T00:00:00.000)"
                " · [Archive météorologique](https://open-meteo.com/en/docs/historical-weather-api)")
st.subheader("Quelle décision prendre avant la suite ?")
st.write("Choisir une archive dont les droits autorisent l’étude, fixer la règle de changement de contrat "
         "et réserver la période d’évaluation finale. Les modèles précédents ont déjà été examinés "
         "jusqu’en décembre 2026 d’après le dossier de projet.")
st.caption("Outil de recherche et d’enseignement. Les pages Synthèse et Analyse technique présentent le prototype historique.")

rapport = Path(__file__).resolve().parents[1] / "docs" / "Audit-faisabilite-mais.pdf"
if rapport.is_file():
    st.download_button("Télécharger l’audit de deux pages", data=rapport.read_bytes(),
                       file_name=rapport.name, mime="application/pdf", on_click="ignore")
