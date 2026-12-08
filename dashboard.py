"""Dashboard Streamlit - Global Commodity Intelligence.   Lancer :  streamlit run dashboard.py"""
import streamlit as st

st.set_page_config(page_title="Prévisions matières premières", page_icon=":material/show_chart:", layout="wide")

st.navigation([
    st.Page("views/synthese.py", title="Synthèse", default=True),
    st.Page("views/technique.py", title="Analyse technique", url_path="technique"),
], position="top").run()
