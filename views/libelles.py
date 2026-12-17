# Prototype : traduction française des noms internes.
"""Libellés français des clés historiques enregistrées par le moteur de calcul."""
import re

import pandas as pd


MATIERES = {
    "WTI Crude": "Pétrole brut WTI", "Brent Crude": "Pétrole brut Brent",
    "Natural Gas (HH)": "Gaz naturel américain", "Wheat": "Blé",
    "Corn": "Maïs", "Soybeans": "Soja", "Copper": "Cuivre",
}
REGIONS = {
    "Gulf of Mexico": "golfe du Mexique", "North Sea": "mer du Nord",
    "US Northeast": "nord-est des États-Unis", "Texas": "Texas", "Kansas": "Kansas",
    "Iowa": "Iowa", "Mato Grosso": "Mato Grosso", "Chile Andes": "Andes chiliennes",
}
UNITES = {
    "Corn": "cents US/boisseau", "Wheat": "cents US/boisseau", "Soybeans": "cents US/boisseau",
    "WTI Crude": "$ US/baril", "Brent Crude": "$ US/baril", "Natural Gas (HH)": "$ US/million de BTU",
    "Copper": "$ US/livre",
}
GROUPES = {"price": "Prix", "calendar": "Calendrier", "macro": "Économie", "weather": "Météo"}
JEUX = {"Baseline": "référence", "+Macro": "avec économie", "Full": "complet"}
ALGORITHMES = {"LGBM": "Arbres", "Ridge": "Régression pénalisée"}


def matiere(cle):
    return MATIERES.get(cle, "Matière non répertoriée")


def modele(cle):
    if cle == "Long (vol-target)":
        return "Position acheteuse à volatilité cible"
    if cle.startswith("LGBM ("):
        return "Arbres · apport isolé de la météo"
    algo, _, jeu = cle.partition(" | ")
    titre = ALGORITHMES.get(algo, "Modèle non répertorié")
    return f"{titre} · {JEUX[jeu]}" if jeu in JEUX else titre


METEO = {
    "precip_anom30": ("Écart de précipitations sur 30 jours", "mm"),
    "precip_anom90": ("Écart de précipitations sur 90 jours", "mm"),
    "temp_anom7": ("Écart de température sur 7 jours", "°C"),
    "temp_anom30": ("Écart de température sur 30 jours", "°C"),
    "wind_anom7": ("Écart de vitesse du vent sur 7 jours", "km/h"),
    "wind_peak7": ("Maximum de vitesse du vent sur 7 jours", "km/h"),
}
MACRO = {"DXY": "Indice du dollar", "SPX": "Indice S&P 500", "US10Y": "Taux américain à dix ans", "VIX": "Indice VIX"}


def variable(cle):
    """Noms de toutes les colonnes créées par gci.features, avec unités météo."""
    for region, francais in REGIONS.items():
        prefixe = "wx_" + re.sub(r"\W+", "_", region) + "_"
        if cle.startswith(prefixe):
            nom, unite = METEO.get(cle[len(prefixe):], ("Mesure météo", ""))
            return f"{nom} · {francais}", unite
    noms = {
        "px_z_50": "Écart à la moyenne sur 50 séances, ajusté de la volatilité",
        "px_dd_120": "Recul par rapport au maximum sur 120 séances",
        "cal_sin": "Cycle annuel · sinus", "cal_cos": "Cycle annuel · cosinus",
        "mac_VIX_lvl": "Niveau de l’indice VIX",
    }
    if cle in noms:
        return noms[cle], ""
    morceaux = cle.split("_")
    if len(morceaux) == 3 and morceaux[0] == "px":
        texte = {"vol": "Volatilité", "ret": "Rendement"}.get(morceaux[1], "Variation")
        return f"{texte} sur {morceaux[2]} séance(s)", ""
    if len(morceaux) == 4 and morceaux[0] == "mac":
        texte = "rendement" if morceaux[2] == "ret" else "variation"
        return f"{MACRO.get(morceaux[1], 'Indice économique')} · {texte} sur {morceaux[3]} séances", ""
    return "Variable non répertoriée", ""


def nombre(valeur, decimales=2, signe=False):
    if valeur is None or pd.isna(valeur):
        return "—"
    return format(valeur, ("+" if signe else "") + f",.{decimales}f").replace(",", " ").replace(".", ",")


def pourcentage(valeur, decimales=1, signe=False):
    if valeur is None or pd.isna(valeur):
        return "—"
    return nombre(100 * valeur, decimales, signe) + " %"


def date_fr(valeur, heure=False):
    if valeur is None or pd.isna(valeur):
        return "date inconnue"
    return pd.Timestamp(valeur).strftime("%d/%m/%Y à %H h %M" if heure else "%d/%m/%Y")
