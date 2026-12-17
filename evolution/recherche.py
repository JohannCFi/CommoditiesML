"""Reconstruction hors ligne des résultats scientifiques à partir des instantanés locaux."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .demos import construire
from .dependance import analyser_dependance, maturites_constantes, _acp
from .marches import actifs, calendrier, rendements
from .options import bilan_chaine
from .previsions import analyser
from .protocole import developpement, RELEVE, RESERVE_DEBUT


def sauver(chemin, objet):
    def nettoyer(val):
        if isinstance(val,dict): return {str(k):nettoyer(v) for k,v in val.items()}
        if isinstance(val,(list,tuple,np.ndarray)): return [nettoyer(v) for v in val]
        if isinstance(val,(pd.Timestamp,np.datetime64)): return str(pd.Timestamp(val).date())
        if val is pd.NA or val is pd.NaT: return None
        if isinstance(val,(np.floating,float)): return float(val) if np.isfinite(val) else None
        if isinstance(val,np.bool_): return bool(val)
        if isinstance(val,np.integer): return int(val)
        return val
    chemin.write_text(json.dumps(nettoyer(objet),ensure_ascii=False,allow_nan=False,separators=(",",":")),encoding="utf-8")


def courbe_standard(cours,coupure):
    d=cours.loc[cours.date<=coupure,["date","contrat","reglement"]].copy()
    def dernier(mois):
        quinze=pd.Timestamp(mois+"-15")
        return calendrier(quinze-pd.Timedelta(days=10),quinze-pd.Timedelta(days=1))[-1]
    d["echeance"]=d.contrat.map({c:dernier(c) for c in d.contrat.unique()})
    niveaux=maturites_constantes(d.rename(columns={"reglement":"prix"}))
    niveaux=niveaux.reindex(calendrier(d.date.min(),d.date.max()))
    return _acp(np.log(niveaux).diff())


# Calcule tout pour les deux modes, réel et démonstration synthétique, gardés
# dans des fichiers distincts. La coupure d'apprentissage est à 75 % des dates.
def calculer(racine,sortie):
    racine,sortie=Path(racine),Path(sortie)
    sortie.mkdir(parents=True,exist_ok=True)
    chemin=racine/"echantillons"/"reglements.csv"
    if not chemin.is_file():
        raise FileNotFoundError("Archive de règlements absente. Exécuter reconstruire.cmd avec collecte.")
    for mode,cours in (("reel",pd.read_csv(chemin,parse_dates=["date"])),("demo",construire())):
        cours=developpement(cours)
        cours.to_parquet(sortie/f"{mode}.parquet",index=False)
        a=actifs(rendements(cours))
        large=a.pivot(index="date", columns="matiere",values="rendement")
        coupure=large.index[int(len(large)*.75)-1]
        print(f"{mode} : dépendance sur trois marchés, coupure {coupure.date()}",flush=True)
        dependance=analyser_dependance(large,coupure,repetitions=49,graine=41)
        for mat,df in cours.groupby("matiere"):
            print(f"{mode} : {mat}, volatilité et risque",flush=True)
            dep={**dependance,"acp_courbe":courbe_standard(df,coupure)}
            sauver(sortie/f"dependance-{mode}-{mat}.json",dep)
            df.attrs["seances"]=calendrier(df.date.min(),df.date.max())
            res=analyser(df,source="reelle" if mode=="reel" else "synthetique",
                fin_developpement=RELEVE,debut_reserve=RESERVE_DEBUT,simulations=1999,graine=17)
            sauver(sortie/f"previsions-{mode}-{mat}.json",res)
    chaines=racine/"donnees_locales"/"options_mais.csv"
    if chaines.is_file():
        chaine=developpement(pd.read_csv(chaines))
        chaine.to_parquet(sortie/"chaine.parquet",index=False)
        sauver(sortie/"options.json",bilan_chaine(chaine,taux=.03,pas=121))


if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sortie",type=Path,required=True)
    args=p.parse_args()
    calculer(Path(__file__).resolve().parents[1],args.sortie)
