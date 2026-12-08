"""Reconstruction hors ligne, rétrospective, de la dépendance et de la photo d'options."""
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
from .dependance import analyser_dependance, maturites_constantes, _acp
from .marches import actifs, calendrier, rendements
from .options import bilan_chaine


def construire(reglements, sortie, options=None, repetitions=49):
    dest=Path(sortie);dest.mkdir(exist_ok=True,parents=True)
    df=pd.read_csv(reglements)
    # La réserve 2027 ne doit jamais entrer dans un calcul de développement.
    df=df[df.date<"2027-01-01"].copy()
    if df.empty: raise ValueError("Aucune donnée de développement.")
    df.date=pd.to_datetime(df.date)
    r=actifs(rendements(df)).pivot(index="date",columns="matiere",values="rendement")
    # Coupure chronologique descriptive : le dernier quart ne sert qu'au filtrage.
    fin=r.index[int(len(r)*.75)-1]
    b=analyser_dependance(r,fin,repetitions=repetitions)
    b["date"]=r.index.max().date().isoformat()
    b["origine"]="Rapports historiques USDA AMS Iowa ; heures de première publication non établies."
    b["courbes_par_matiere"]={}
    # Dernière séance précédant le 15 du mois du contrat, convention CBOT.
    dates={}
    for mois in df.contrat.unique():
        date=pd.Timestamp(mois+"-15")
        dates[mois]=calendrier(date-pd.Timedelta(days=12),date-pd.Timedelta(days=1))[-1]
    for mat,g in df[df.date<=fin].groupby("matiere"):
        f=g.assign(echeance=g.contrat.map(dates),prix=g.reglement)
        prix=maturites_constantes(f)
        b["courbes_par_matiere"][mat]=_acp(np.log(prix.reindex(r.index[r.index<=fin])).diff())
    with (dest/"dependance.json").open("w",encoding="utf-8") as fh:
        json.dump(b,fh,ensure_ascii=False,allow_nan=False)
    if options:
        with (dest/"bilan_options.json").open("w",encoding="utf-8") as fh:
            json.dump(bilan_chaine(pd.read_csv(options),.03),fh,ensure_ascii=False,allow_nan=False)
    return b


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--reglements",default="echantillons/reglements.csv")
    p.add_argument("--sortie",default="donnees_locales")
    p.add_argument("--options")
    p.add_argument("--repetitions",type=int,default=49)
    a=p.parse_args()
    construire(a.reglements,a.sortie,a.options,a.repetitions)
