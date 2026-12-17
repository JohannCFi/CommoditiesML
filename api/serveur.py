# FastAPI : sert les résultats déjà calculés et l'interface compilée.
# Seul /api/strategie calcule à la demande (arbre d'options).
"""L’API lit les résultats archivés. Seul le calculateur d’options fonctionne à la demande."""
import json
from datetime import date
from pathlib import Path
from typing import Literal

import numpy as np
import plotly
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from evolution.options import prix_arbre, strategie

RACINE = Path(__file__).resolve().parents[1]
app = FastAPI(title="Observatoire des grains", docs_url=None, redoc_url=None)


def version():
    pointeur = RACINE / "resultats_locaux" / "version.json"
    if not pointeur.is_file():
        raise HTTPException(503, "Exécuter la reconstruction des résultats.")
    return pointeur.parent / json.loads(pointeur.read_text(encoding="utf-8"))["version"]


@app.get("/api/etude/{mode}/{matiere}")
def etude(mode:Literal["reel","demo"], matiere:Literal["mais","ble","soja"]):
    return FileResponse(version() / f"{mode}-{matiere}.json", media_type="application/json")


@app.get("/api/audit")
def audit():
    return FileResponse(RACINE / "docs" / "Audit-faisabilite-mais.pdf",media_type="application/pdf")


@app.get("/api/methodes")
def methodes():
    return FileResponse(RACINE / "docs" / "soutenance.html",media_type="text/html")


@app.get("/ressources/plotly.js")
def graphique():
    return FileResponse(Path(plotly.__file__).parent / "package_data" / "plotly.min.js",media_type="text/javascript")


class Jambe(BaseModel):
    sens: Literal["achat","vente"]
    quantite: int = Field(ge=-50,le=50)
    exercice: float = Field(gt=0,le=100000)


class Demande(BaseModel):
    contrat: str = Field(max_length=32)
    date: date
    echeance: date
    terme: float = Field(gt=0,le=100000)
    mode: Literal["reel","demo"]
    taux: float = Field(ge=0,le=.25)
    volatilite: float = Field(ge=.01,le=2.)
    choc_vol: float = Field(ge=-1.99,le=2.49)
    jambes: list[Jambe] = Field(min_length=1,max_length=4)


@app.post("/api/strategie")
def simuler(d:Demande):
    if not .009999 <= d.volatilite + d.choc_vol <= 2.500001:
        raise HTTPException(422,"Volatilité du scénario hors limites.")
    etat = json.loads((version() / "contrats_options.json").read_text(encoding="utf-8"))
    ident = (d.mode, d.contrat, d.date.isoformat(), d.echeance.isoformat())
    connu = next((c for c in etat if (c["mode"],c["contrat"],c["date"],c["echeance_option"])==ident),None)
    if not connu or not np.isclose(connu["terme"],d.terme) or any(j.exercice not in connu["exercices"] for j in d.jambes):
        raise HTTPException(422,"Contrat, date ou prix d’exercice absent de la chaîne enregistrée.")
    h = (d.echeance-d.date).days/365
    jambes = [dict(**j.model_dump(),contrat=d.contrat,echeance=d.echeance,volatilite=d.volatilite,
                   prime=prix_arbre(d.terme,j.exercice,h,d.taux,d.volatilite,j.sens,81)) for j in d.jambes]
    r = strategie(jambes,d.terme,h,d.taux,np.linspace(-.20,.20,15),[d.choc_vol],pas=81)
    gr = r["sensibilites"]
    series = [{"nom":nom,"x":[round(s["terme"],3) for s in r["scenarios"]],
               "y":[s[cle] for s in r["scenarios"]]} for nom,cle in [
                ("À l’échéance","resultat_a_echeance"),("Réévaluation théorique","resultat_modele")]]
    cles={"Prime (¢/boisseau)":"prime","Delta":"delta","Gamma":"gamma","Véga par point":"vega_par_point","Thêta par jour":"theta_par_jour","Rhô par point":"rho_par_point"}
    indicateurs = {n:f"{gr[k]:.4f}".replace(".",",") for n,k in cles.items()}
    observees = {(p["sens"],p["exercice"]):p["prime"] for p in connu.get("primes",[])}
    if all((j.sens,j.exercice) in observees for j in d.jambes):
        nette = sum(j.quantite*observees[j.sens,j.exercice] for j in d.jambes)
        theorique = indicateurs.pop("Prime (¢/boisseau)")
        indicateurs = {"Prime observée (¢/boisseau)":f"{nette:.4f}".replace(".",","),
                       "Prime théorique (¢/boisseau)":theorique, **indicateurs}
    return {"indicateurs":indicateurs,
            "graphique":{"titre":"Quel résultat pour chaque niveau du contrat à terme ?","courbes":series,"axe":"Cours du contrat (¢/boisseau)","unite":"¢/boisseau",
             "lecture":"La ligne à échéance retranche les primes théoriques initiales. L’autre ligne applique le choc de volatilité avant échéance.",
             "formule":r"G_T=\sum_j n_j\,[\max(s_j(F_T-K_j),0)-P_j]",
             "limite":"Taux et volatilité sont des hypothèses modifiables. Frais, financement des primes et appels de marge sont exclus.",
             "source":"Scénarios calculés avec l’arbre américain","actualise":d.date.isoformat(),"demo":d.mode=="demo"}}


site = RACINE / "web" / "out"
if site.is_dir():
    app.mount("/",StaticFiles(directory=site,html=True),name="interface")
