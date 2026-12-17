# Mise en forme des pages sur les contrats, la courbe et les roulements.
"""Mise en forme hors ligne des résultats descriptifs pour les pages des contrats."""
from pathlib import Path

import numpy as np
import pandas as pd

from evolution.importer_options import BULLETIN_DATE
from evolution.marches import actifs, courbe, rendements, roulements

ECH = Path(__file__).resolve().parents[1] / "echantillons"
NOMS = {"mais": "Maïs", "ble": "Blé tendre de Chicago", "soja": "Soja"}
MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]


def nombre(valeur, decimales=2):
    if pd.isna(valeur):
        return "indisponible"
    return f"{valeur:,.{decimales}f}".replace(",", " ").replace(".", ",")


MOIS_LONGS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]


def _jour_fr(jour):
    jour = pd.Timestamp(jour)
    return f"{jour.day} {MOIS_LONGS[jour.month-1]} {jour.year}"


def _jours(serie):
    return pd.to_datetime(serie).dt.strftime("%Y-%m-%d").tolist()


def _serie(nom, x, y, type_trace="scatter"):
    return {"nom": nom, "x": list(x), "y": [None if pd.isna(v) else float(v) for v in y], "type": type_trace}


def _table(titre, colonnes, lignes, note):
    return dict(titre=titre, colonnes=colonnes, lignes=lignes, note=note)


def _interpretation(pente):
    if pd.isna(pente):
        return "Une seule échéance est cotée, ce qui empêche de mesurer la pente."
    if pente == 0:
        return "Les deux premières échéances ont le même prix."
    comparatif = "plus cher" if pente > 0 else "moins cher"
    return f"Le contrat suivant coûte {nombre(abs(pente))} cents par boisseau {comparatif} que le premier."


def page_terme(cours, mat, *, demo):
    donnees = cours[cours["matiere"].eq(mat)].copy()
    if donnees.empty:
        return dict(titre=NOMS[mat], conclusion="Aucun règlement disponible sur la période.", indicateurs={})
    r = rendements(donnees)
    a = actifs(r)
    dernier = a.dropna(subset=["reglement"])
    if dernier.empty:
        return dict(titre=NOMS[mat], conclusion="L’échéance prévue ne dispose d’aucun règlement.", indicateurs={})
    t = dernier.iloc[-1]
    c = courbe(donnees, t.date, mat)
    pente = c.ecart_suivant.iloc[0] if not c.empty else np.nan
    fin = t.date.strftime("%Y-%m-%d")
    origine = "Générateur pédagogique à graine fixe" if demo else "USDA AMS, rapport Iowa 2850, règlements du CBOT"
    graphiques = []
    def graphique(titre, unite, courbes, lecture, formule, limite, temporel=True, source=None, date=None):
        graphiques.append(dict(titre=titre, unite=unite, date=temporel, courbes=courbes, lecture=lecture,
                               formule=formule, limite=limite, source=source or origine, actualise=date or fin, demo=demo))
    dates, prix = [], []
    precedent = None
    for row in a.itertuples():
        date = row.date.date().isoformat()
        if precedent is not None and row.contrat != precedent:
            dates.append(date)
            prix.append(None)
        dates.append(date)
        prix.append(row.reglement)
        precedent = row.contrat
    graphique("À quel prix se règle le contrat suivi ?", "cents US par boisseau",
              [_serie("Règlement", dates, prix)], "Une interruption sépare les échéances. Une cote absente reste vide.",
              r"F_{t,T}", "Prix de règlement, distinct d’un prix de transaction garanti.")
    graphique("De combien le même contrat varie-t-il d’une séance à l’autre ?", "%",
              [_serie("Variation logarithmique", _jours(a.date), 100*a.rendement)],
              "Une valeur de 1 représente environ 1 % de hausse sur la même échéance.",
              r"100\log(F_{t,T}/F_{t-1,T})", "Deux séances consécutives du même contrat sont nécessaires.")
    graphique("Le prix augmente-t-il avec le délai de livraison ?", "cents US par boisseau",
              [_serie("Règlement par échéance", c.contrat, c.reglement)],
              _interpretation(pente), r"T\mapsto F_{t,T}", "La pente combine notamment coûts de stockage et disponibilité.", False)
    mensuel = a.dropna(subset=["rendement"]).assign(mois=lambda x: x.date.dt.month).groupby("mois").rendement.agg(["count","std"])
    graphique("Quels mois présentent les plus grands écarts de rendement ?", "% par séance",
              [_serie("Écart type des rendements", [MOIS[int(m)-1] for m in mensuel.index], 100*mensuel["std"], "bar")],
              "Une grande barre signale des variations plus dispersées pendant ce mois dans l’archive étudiée.",
              r"s_m=\sqrt{\sum_{t\in m}(r_t-\bar r_m)^2/(n_m-1)}",
              "Mois regroupés sur l’ensemble de la période. Cet indicateur rétrospectif n’entre dans aucune prévision.", False)
    rolls = roulements(donnees)
    controles = rolls.dropna(subset=["ancien_veille", "nouveau_veille", "reglement"]).head(3)
    tableaux = [_table("Comment vérifier les trois premiers changements d’échéance observés ?",
                       ["Date", "Ancienne → nouvelle", "Ancienne, veille", "Nouvelle, veille", "Nouvelle, jour", "Variation ln (%)"],
                       [[v.date.strftime("%d/%m/%Y"), f"{v.ancien} → {v.contrat}", nombre(v.ancien_veille), nombre(v.nouveau_veille),
                         nombre(v.reglement), nombre(100*v.rendement, 3)] for v in controles.itertuples()],
                       "Prix en cents US par boisseau. Diviser le dernier prix par le prix de la veille de la nouvelle échéance, puis prendre le logarithme.")]
    portage = c.portage_indicatif.iloc[0] if not c.empty else np.nan
    notes = [{"titre":"Quand change-t-on d’échéance ?", "texte":"Règle de recherche calendaire : à la dernière clôture précédant son mois de livraison, le contrat est remplacé par le prochain mois coté prévu par le calendrier du produit. Le rendement du jour suivant utilise les deux prix du nouveau contrat."},
             {"titre":"Que représente le portage indicatif ?", "texte":f"Au {t.date:%d/%m/%Y}, l’écart relatif entre l’échéance proche et la suivante vaut {nombre(100*portage)} %. Il est calculé par prix proche / prix suivant − 1. Il ne chiffre ni un profit garanti ni les frais d’exécution."}]
    if demo:
        if pd.notna(t.get("volume")) and pd.notna(t.get("interet_ouvert")):
            tableaux.append(_table("Quelle activité simule le générateur ?", ["Date","Contrat","Volume","Positions ouvertes"],
                                   [[fin,t.contrat,nombre(t.volume,0),nombre(t.interet_ouvert,0)]],
                                   "Exemple entièrement synthétique, en contrats."))
    else:
        if mat == "mais":
            if (ECH / "liquidite_mais.csv").is_file():
                liq = pd.read_csv(ECH / "liquidite_mais.csv")
                jour_liq = pd.Timestamp(liq["date"].iloc[0] if "date" in liq else BULLETIN_DATE)
                tableaux.append(_table(f"Quelles échéances concentraient les échanges le {_jour_fr(jour_liq)} ?",
                                       ["Échéance","Règlement (¢/boisseau)","Volume électronique","Positions ouvertes"],
                                       [[v.contrat,nombre(v.reglement),nombre(v.volume_electronique,0),
                                         nombre(v.interet_ouvert,0)] for v in liq.itertuples()],
                                       f"Bulletin final CME, section 03, séance du {jour_liq:%d/%m/%Y}. Instantané distinct de la série USDA. Volumes électroniques et positions ouvertes en contrats."))
            rapports = pd.read_csv(ECH / "rapports_agricoles.csv")
            jours_pub = sorted(pd.to_datetime(rapports.publication_date).unique())
            titre_pub = " et le ".join(_jour_fr(j) for j in jours_pub)
            tableaux.append(_table(f"Quelles informations agricoles ont été publiées le {titre_pub} ?",
                                   ["Publication","Date de publication","Période de référence","Indicateur","Valeur"],
                                   [[v.publication, v.publication_date,v.reference,v.variable,f"{nombre(v.valeur,1)} {v.unite}"] for v in rapports.itertuples()],
                                   "Deux publications datées de l’USDA. Heure de première publication non vérifiée. Ces valeurs sont exclues des modèles."))
        positions = pd.read_csv(ECH / "positions.csv")
        pos = positions[positions.matiere.eq(mat)].sort_values("reference")
        if not pos.empty:
            net = pos.longues - pos.courtes
            graphique("Les gérants détenaient-ils davantage de positions acheteuses ou vendeuses ?", "contrats",
                      [_serie("Positions nettes des gérants", pos.reference, net)],
                      "Un solde négatif signifie davantage de positions vendeuses que de positions acheteuses.",
                      r"N_t=L_t-S_t", "Marché agrégé sur toutes les échéances. L’axe indique la date de référence, antérieure à la publication. Série exclue des prévisions.",
                      source="CFTC, positions désagrégées sur contrats à terme", date=pos.reference.iloc[-1])
        notes.append({"titre":"Quand ces chiffres étaient-ils connus ?", "texte":"Les rapports de règlements archivés comportent une date de référence et une date d’édition, mais leur heure de première diffusion manque. Les vendredis et jours fériés peuvent décaler les publications CFTC. Les dates de référence ne sont jamais traitées comme des dates de disponibilité."})
    manquants = int(a.reglement.isna().sum())
    stables = int(a.prix_inchange_3_seances.eq(True).sum())
    corrections = int(a.get("version", pd.Series("",index=a.index)).eq("corrigé").sum())
    tableaux.append(_table("Que signalent les contrôles de qualité du contrat suivi ?", ["Contrôle","Résultat"],
                           [["Séances prévues sans règlement",str(manquants)],["Prix identique pendant au moins trois séances",str(stables)],
                            ["Séances avec rapport marqué corrigé",str(corrections)],["Dépassement ou atteinte d’une limite réglementaire","Indéterminé"]],
                           "Un règlement identique peut être légitime. Les barèmes de limites historiques et les extrêmes intrajournaliers sont nécessaires pour confirmer les journées de limite."))
    return dict(titre=f"Contrats à terme · {NOMS[mat]}", conclusion=f"Au {t.date:%d/%m/%Y}, le contrat {t.contrat} se règle à {nombre(t.reglement)} cents US par boisseau. {_interpretation(pente)}",
                indicateurs={"Règlement (¢/boisseau)":nombre(t.reglement), "Échéance suivie":t.contrat,
                             "Variation sur une séance":nombre(100*t.rendement)+" %" if pd.notna(t.rendement) else "indisponible", "Séances avec règlement":nombre(len(dernier),0)},
                graphiques=graphiques, tableaux=tableaux, notes=notes)
