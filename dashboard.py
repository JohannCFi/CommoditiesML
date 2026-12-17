# Tableau de bord Streamlit de l'ancien prototype (pages dans views/).
"""Point d’entrée du tableau de bord local."""
from pathlib import Path

import streamlit as st

st.set_page_config(page_title="Étude des matières premières", page_icon="🌽", layout="wide")
st.html(Path(__file__).parent / "views" / "navigation_fr.html", unsafe_allow_javascript=True)
st.navigation([
    st.Page("views/faisabilite.py", title="Faisabilité", default=True),
    st.Page("views/synthese.py", title="Synthèse", url_path="synthese"),
    st.Page("views/technique.py", title="Analyse technique", url_path="technique"),
], position="top").run()
