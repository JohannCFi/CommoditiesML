"""Mise en forme hors ligne. Aucun ajustement de modèle dans le serveur web."""
import json
import os
from pathlib import Path

import pandas as pd

from evolution.marches import actifs, courbe, rendements, roulements
from evolution.previsions_observees import decrire
from evolution.protocole import RELEVE
from evolution.recherche import sauver
from .lecture import page_apprendre
from .pages_dependance import page_dependance,page_options
from .pages_marche import page_terme
from .pages_risque import construire_pages

NOMS={"mais":"Maïs","ble":"Blé","soja":"Soja"}

def synthese(df,mat,demo):
    a=actifs(rendements(df))
    derniers=a.dropna(subset=["reglement"])
    dernier=derniers.iloc[-1]; jour=dernier.date
    c=courbe(df,jour,mat)
    if len(c)>=2:
        pente=c.iloc[1].reglement-c.iloc[0].reglement
        forme="en report" if pente>0 else "en déport" if pente<0 else "plate"
        phrase=f"Au {jour:%d/%m/%Y}, la courbe est {forme} entre les deux premières échéances."
    else:
        phrase=f"Au {jour:%d/%m/%Y}, une seule échéance disponible empêche de mesurer la pente."
    if demo: phrase="Sur ce marché fictif, "+phrase[0].lower()+phrase[1:]
    else: phrase+=" L’archive décrit le marché à cette date."
    rolls=roulements(df).dropna(subset=["rendement","rendement_naif"])
    return {"titre":f"{NOMS[mat]} · état du marché","conclusion":phrase,
        "indicateurs":{"Dernier règlement":f"{dernier.reglement:.2f} ¢".replace(".",","),
                       "Livraison":str(dernier.contrat),"Séances observées":str(df.date.nunique()),
                       "Changements vérifiables":str(len(rolls))},
        "graphiques":[{"titre":"Comment se répartissent les prix entre les livraisons ?","unite":"¢/boisseau",
            "axe":"Mois de livraison","courbes":[{"nom":"Règlement","x":c.contrat.tolist(),"y":c.reglement.tolist(),"type":"bar"}],
            "lecture":"Chaque barre est le règlement d’un contrat différent au cours de la même séance.",
            "formule":r"E_t(T_1,T_2)=F_t(T_2)-F_t(T_1)","limite":"L’écart entre deux prix de livraison n’est ni une variation quotidienne ni un rendement garanti.",
            "source":"Générateur pédagogique" if demo else "USDA AMS · rapport agricole de l’Iowa","actualise":str(jour.date()),"demo":demo}],
        "paragraphes":["Données synthétiques pour illustrer les calculs." if demo else
          "Les heures de première diffusion des bulletins historiques ne sont pas attestées. Les résultats réels décrivent les marchés a posteriori. Les comparaisons prédictives complètes se consultent en démonstration."]}


# Transforme les résultats en pages, puis bascule version.json d'un seul coup
# (os.replace) : publication atomique.
def assembler(dossier):
    dossier=Path(dossier)
    lire=lambda nom:json.loads((dossier/nom).read_text(encoding="utf-8"))
    contrats=[]
    for mode in ("reel","demo"):
        demo=mode=="demo"
        cours=pd.read_parquet(dossier/f"{mode}.parquet")
        desc={} if demo else decrire(cours,RELEVE)
        for mat,df in cours.groupby("matiere"):
            jour=str(df.date.max().date())
            prev=lire(f"previsions-{mode}-{mat}.json")
            dep=lire(f"dependance-{mode}-{mat}.json")
            dep["courbes_par_matiere"]={mat:dep["acp_courbe"]}
            pages={"synthese":synthese(df,mat,demo),"terme":page_terme(df,mat,demo=demo)}
            pages.update(construire_pages(prev,demo=demo,descriptif=desc.get(mat)))
            pages["dependance"]=page_dependance(dep,mat,demo,jour)
            if not demo and mat=="mais" and (dossier/"options.json").exists():
                options=page_options(lire("options.json"),pd.read_parquet(dossier/"chaine.parquet"),False)
                pages["options"]=options
                if options.get("contrat"):
                    contrats.append({"mode":mode,**options["contrat"]})
            pages["apprendre"]=page_apprendre()
            for f in pages.values():
                f["notes"]=[({"titre":f"Précision {i}","texte":n} if isinstance(n,str) else n) for i,n in enumerate(f.get("notes",[]),1)]
            sauver(dossier/f"{mode}-{mat}.json",{"date":jour,"mode":mode,"matiere":mat,"pages":pages})
    sauver(dossier/"contrats_options.json",contrats)
    if not all((dossier/f"{m}-{g}.json").is_file() for m in ("reel","demo") for g in NOMS):
        raise ValueError("Jeu de résultats incomplet.")
    temp=dossier.parent/(dossier.name+"-publication.tmp")
    sauver(temp,{"version":dossier.name})
    os.replace(temp,dossier.parent/"version.json")

if __name__=="__main__":
    import sys
    assembler(sys.argv[1])
