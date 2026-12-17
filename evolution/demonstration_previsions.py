# Exemple autonome sur un seul contrat fictif pour exercer evolution/previsions.py.
"""Exemple reproductible, strictement synthétique, pour éprouver les calculs des phases 2 et 3."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .previsions import analyser


def observations_synthetiques(n=800, graine=197):
    rng=np.random.default_rng(graine)
    seances=pd.bdate_range("2017-01-03",periods=n)
    e=rng.normal(size=n)
    saison=1+.25*np.sin(2*np.pi*seances.day_of_year.to_numpy()/365.25)
    chocs=np.empty(n)
    variance=.0001
    for i in range(n):
        chocs[i]=saison[i]*np.sqrt(variance)*e[i]
        variance=.000004+.08*chocs[i]**2+.88*variance
    d=pd.DataFrame(dict(date=seances, matiere="mais",contrat="2022-12",
                        reglement=100*np.exp(chocs.cumsum()),source="synthetique"))
    d.attrs["contrat_synthetique_fixe"]="2022-12"
    return d


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sortie",type=Path,required=True)
    a=p.parse_args()
    cours=observations_synthetiques()
    resultat=analyser(cours,source="synthetique",fin_developpement=cours.date.max(),
                      debut_reserve="2027-01-01",min_apprentissage=252)
    a.sortie.parent.mkdir(parents=True,exist_ok=True)
    a.sortie.write_text(json.dumps(resultat,ensure_ascii=False,allow_nan=False),encoding="utf-8")
    print("DONNÉES SYNTHÉTIQUES :",resultat["statut"],a.sortie)


if __name__=="__main__":
    main()
