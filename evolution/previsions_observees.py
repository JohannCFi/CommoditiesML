"""Statistiques ex post sur règlements observés : aucune prévision, aucun test de modèle."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .marches import actifs, cibles
from .previsions import POSITIONS


def _queue_empirique(pertes, alpha=.025):
    """Moyenne des pires alpha*n valeurs avec fraction de l'observation frontière."""
    classees=np.sort(np.asarray(pertes))[::-1]
    poids=alpha*len(classees)
    m=int(np.floor(poids))
    restant=poids-m
    frontiere=restant*classees[m] if restant>0 else 0
    return float((classees[:m].sum()+frontiere)/poids)


# Statistiques a posteriori sur le réel : aucune prévision ni test de modèle.
def decrire(table,fin_developpement):
    fin=pd.Timestamp(fin_developpement)
    if fin>=pd.Timestamp("2027-01-01"):
        raise ValueError("La réserve finale 2027 reste fermée.")
    table=table.loc[pd.to_datetime(table.date).le(fin)].copy()
    sortie={}
    for matiere,bloc in table.groupby("matiere"):
        vingt=actifs(cibles(bloc,20)); vingt=vingt[vingt.cible_active.eq(True)]
        cinq=actifs(cibles(bloc,5)); cinq=cinq[cinq.cible_active.eq(True)]
        if vingt.empty or cinq.empty:
            continue
        vol=[dict(debut=str(r.date.date()),fin=str(r.fin_cible.date()),contrat=r.contrat,
                   variance=float(r.variance_future),volatilite=float(np.sqrt(r.variance_future)))
             for r in vingt.itertuples()]
        risque=[]
        for cote,signe in POSITIONS.items():
            pertes=signe*cinq.rendement_futur.to_numpy()
            q95,q99=np.quantile(pertes,[.95,.99],method="inverted_cdf")
            risque.append(dict(position=cote,var95=float(q95),var99=float(q99),es975=_queue_empirique(pertes),
                               observations=len(pertes)))
        sortie[str(matiere)]=dict(source="USDA AMS · règlements CBOT repris dans les rapports 2850",
                    derniere_date=str(pd.Timestamp(bloc.date.max()).date()), volatilite=vol,risque=risque,
                    debut_risque=str(cinq.date.min().date()),fin_risque=str(cinq.fin_cible.max().date()),
                    interpretation="Description après publication. Les fenêtres successives se recouvrent. Aucune valeur p et aucun modèle évalué.")
    return sortie


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cours",type=Path,required=True)
    p.add_argument("--sortie",type=Path,required=True)
    p.add_argument("--fin",default="2026-12-08")
    a=p.parse_args()
    res=decrire(pd.read_csv(a.cours),a.fin)
    a.sortie.parent.mkdir(parents=True,exist_ok=True)
    a.sortie.write_text(json.dumps(res,ensure_ascii=False,allow_nan=False),encoding="utf-8")
