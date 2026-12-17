"""Cours de règlement CBOT en cents par boisseau ; calculs indépendants de l'interface."""
from functools import lru_cache

import numpy as np
import pandas as pd
import pandas_market_calendars as mcal

MOIS_LIVRAISON = {
    "mais": (3, 5, 7, 9, 12), "ble": (3, 5, 7, 9, 12), "soja": (1, 3, 5, 7, 8, 9, 11),
}


@lru_cache(maxsize=32)
def _calendrier(debut, fin):
    dates = mcal.get_calendar("CMEGlobex_Grains").valid_days(debut, fin)
    return dates.tz_localize(None)


def calendrier(debut, fin):
    return _calendrier(pd.Timestamp(debut).date(), pd.Timestamp(fin).date())


# Un contrat à terme expire : on suit à chaque séance la prochaine livraison
# strictement après le mois courant (règle calendaire, donc reproductible).
def echeance_active(date, matiere):
    """Règle candidate : rouler à la dernière clôture du mois précédant la livraison."""
    date = pd.Timestamp(date)
    mois = MOIS_LIVRAISON[matiere]
    suivant = next((m for m in mois if m > date.month), None)
    return f"{date.year if suivant else date.year + 1}-{suivant or mois[0]:02d}"


def normaliser(table):
    necessaires = {"date", "matiere", "contrat", "reglement"}
    if not necessaires <= set(table):
        raise ValueError(f"Colonnes absentes : {', '.join(sorted(necessaires - set(table)))}")
    frame = table.copy()
    frame["date"] = pd.to_datetime(frame["date"]).dt.normalize()
    frame["contrat"] = frame["contrat"].astype(str)
    if not frame["contrat"].str.fullmatch(r"\d{4}-(0[1-9]|1[0-2])").all():
        raise ValueError("Échéance attendue au format AAAA-MM.")
    if not set(frame["matiere"]) <= set(MOIS_LIVRAISON):
        raise ValueError("Matière inconnue, attendue parmi mais, ble, soja.")
    if frame.duplicated(["date", "matiere", "contrat"]).any():
        raise ValueError("Règlements en double pour une même séance et une même échéance.")
    frame["reglement"] = pd.to_numeric(frame["reglement"], errors="raise")
    return frame.sort_values(["matiere", "contrat", "date"]).reset_index(drop=True)


# Le rendement compare deux prix du MÊME contrat sur deux séances consécutives.
# Raccorder deux échéances créerait un saut qu'aucun détenteur n'a subi.
# Une lacune n'est jamais comblée : le rendement reste manquant.
def rendements(table):
    """Log-rendements intra-contrat sur séances consécutives du calendrier des grains."""
    x = normaliser(table)
    if x.empty:
        raise ValueError("Aucun règlement.")
    dates = calendrier(x.date.min(), x.date.max())
    ordinal = pd.Series(np.arange(len(dates)), index=dates)
    x["_seance"] = x.date.map(ordinal)
    x["hors_calendrier"] = x["_seance"].isna()
    x["reglement_manquant"] = x.reglement.isna() | (x.reglement <= 0) | ~np.isfinite(x.reglement)
    x["limite_atteinte"] = pd.Series(pd.NA, index=x.index, dtype="boolean")
    groupes = x.groupby(["matiere", "contrat"], sort=False)
    precedent = groupes.reglement.shift()
    contigu = groupes["_seance"].diff().eq(1)
    x["seance_manquante_avant"] = groupes["_seance"].diff().gt(1)
    valide = contigu & (precedent > 0) & np.isfinite(precedent) & ~x.reglement_manquant
    ratio = (x.reglement.where(valide) / precedent.where(valide))
    x["rendement"] = np.log(ratio)
    if "limite_quotidienne" in x:
        seuil = x.limite_quotidienne
        connu = valide & seuil.notna() & (seuil > 0)
        # Le règlement peut toucher la limite. Un mouvement intrajournalier exige aussi les extrêmes.
        x.loc[connu, "limite_atteinte"] = (x.loc[connu, "reglement"] - precedent[connu]).abs() >= seuil[connu]
    identique = valide & x.reglement.eq(precedent)
    groupes_stables = (~identique).cumsum()
    x["prix_inchange_3_seances"] = identique.groupby(groupes_stables).cumsum().ge(2)
    return x.drop(columns="_seance")


def actifs(table):
    """Un contrat prévu par matière/séance ; laisse vide toute cote manquante."""
    x = normaliser(table)
    attendu = []
    for matiere, echantillon in x.groupby("matiere"):
        for date in calendrier(echantillon.date.min(), echantillon.date.max()):
            attendu.append((date, matiere, echeance_active(date, matiere)))
    base = pd.DataFrame(attendu, columns=["date", "matiere", "contrat"])
    res = base.merge(x, on=["date", "matiere", "contrat"], how="left", validate="one_to_one")
    return res.sort_values(["matiere", "date"]).reset_index(drop=True)


# Étiquettes futures : variance réalisée (somme des r^2) et rendement cumulé sur
# h séances, sur un seul contrat. Utilisables seulement après fin_cible.
def cibles(table, horizon=20):
    """Rendement et somme des rendements logarithmiques au carré des h prochaines séances.

    Les valeurs sont utilisables comme étiquettes seulement, après fin_cible.
    cible_active indique que le contrat reste le contrat actif sur tout l'intervalle.
    """
    if not isinstance(horizon, int) or horizon < 1:
        raise ValueError("L'horizon doit être un nombre positif de séances.")
    x = rendements(table)
    morceaux = []
    for (matiere, contrat), bloc in x.groupby(["matiere", "contrat"], sort=False):
        bloc = bloc.copy()
        r = bloc.rendement
        bloc["variance_future"] = r.pow(2).rolling(horizon, min_periods=horizon).sum().shift(-horizon)
        bloc["rendement_futur"] = r.rolling(horizon, min_periods=horizon).sum().shift(-horizon)
        bloc["fin_cible"] = bloc.date.shift(-horizon)
        debut_actif = bloc.date.map(lambda t: echeance_active(t, matiere) == contrat)
        fin_active = bloc.fin_cible.map(lambda t: pd.notna(t) and echeance_active(t, matiere) == contrat)
        bloc["cible_active"] = debut_actif & fin_active & bloc.variance_future.notna()
        # Jamais de cible livrée au-delà du dernier jour civil précédant le mois de livraison.
        invalide = bloc.fin_cible.ge(pd.Timestamp(contrat + "-01"))
        bloc.loc[invalide, ["variance_future", "rendement_futur"]] = np.nan
        morceaux.append(bloc)
    return pd.concat(morceaux, ignore_index=True)


def courbe(table, date, matiere):
    x = normaliser(table)
    date = pd.Timestamp(date)
    ligne = x[(x.matiere == matiere) & (x.date == date) & (x.contrat >= echeance_active(date, matiere))].copy()
    ligne = ligne.sort_values("contrat")
    prochain = ligne.reglement.shift(-1)
    ligne["ecart_suivant"] = prochain - ligne.reglement
    ligne["portage_indicatif"] = ligne.reglement.where(ligne.reglement > 0) / prochain.where(prochain > 0) - 1
    ligne["forme"] = np.select([ligne.ecart_suivant.gt(0), ligne.ecart_suivant.lt(0), ligne.ecart_suivant.eq(0)],
                              ["report", "déport", "plate"], default="indéterminée")
    return ligne


def roulements(table):
    """Vérification manuelle : anciens/nouveaux règlements la veille et nouveau le jour du changement."""
    x = normaliser(table)
    a = actifs(x)
    groupes = a.groupby("matiere")
    a["ancien"] = groupes.contrat.shift()
    a["date_precedente"] = groupes.date.shift()
    a["ancien_veille"] = groupes.reglement.shift()
    r = a[a.ancien.notna() & a.ancien.ne(a.contrat)].copy()
    au_precedent = x[["matiere", "contrat", "date", "reglement"]].rename(columns={"date":"date_precedente", "reglement":"nouveau_veille"})
    r = r.merge(au_precedent, on=["matiere", "contrat", "date_precedente"], how="left", validate="many_to_one")
    valide = r.reglement.gt(0) & r.nouveau_veille.gt(0)
    r["rendement"] = np.log(r.reglement.where(valide) / r.nouveau_veille.where(valide))
    r["ecart_changement"] = r.nouveau_veille - r.ancien_veille
    r["rendement_naif"] = np.log(r.reglement.where(r.reglement.gt(0)) / r.ancien_veille.where(r.ancien_veille.gt(0)))
    return r[["date", "date_precedente", "matiere", "ancien", "contrat", "ancien_veille",
              "nouveau_veille", "reglement", "ecart_changement", "rendement", "rendement_naif"]]


def saisonnalite(table):
    """Résumé descriptif des rendements du contrat actif ; n'est pas une variable d'entraînement."""
    x = actifs(rendements(table)).dropna(subset=["rendement"])
    return (x.assign(mois=x.date.dt.month).groupby(["matiere", "mois"]).rendement
            .agg(observations="count", moyenne="mean", ecart_type="std").reset_index())
