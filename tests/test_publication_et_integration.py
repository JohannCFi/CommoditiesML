import json
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api.serveur import app, RACINE, version
from evolution.protocole import developpement, premieres_seances

reconstruction = pytest.mark.skipif(not (RACINE/"resultats_locaux"/"version.json").is_file(),
                                    reason="Aucune reconstruction : lancer reconstruire.cmd.")


def test_premiere_cloture_strictement_apres_la_publication():
    heures = pd.date_range("2024-09-11 13:20", periods=3, freq="D", tz="America/Chicago")
    p = pd.DataFrame({"publication":[heures[0], heures[1]-pd.Timedelta(minutes=1),pd.NaT,heures[0]],
                      "premiere_diffusion":[True,True,True,False]})
    resultat=premieres_seances(p,heures)
    assert resultat.premiere_cloture_utilisable.tolist()==[heures[1],heures[1]]


def test_reserve_verrouillee():
    d=pd.DataFrame({"date":["2026-12-08","2027-01-04"],"reglement":[100,999999]})
    assert developpement(d).reglement.tolist()==[100]
    with pytest.raises(ValueError): developpement(d,"2027-05-01")
    assert json.loads((RACINE/"docs"/"reserve-2027.json").read_text(encoding="utf-8"))["evaluations_effectuees"]==0


@reconstruction
@pytest.mark.parametrize("matiere",["mais","ble","soja"])
@pytest.mark.parametrize("mode",["reel","demo"])
def test_livraison_par_matiere(matiere,mode):
    with TestClient(app) as client:
        r=client.get(f"/api/etude/{mode}/{matiere}")
        assert r.status_code==200
        data=r.json()
    required={"synthese","terme","volatilite","risque","dependance","tests","apprendre"}
    assert required.issubset(data["pages"])
    assert ("options" in data["pages"])==(mode=="reel" and matiere=="mais")
    for fiche in data["pages"].values():
        assert fiche["conclusion"] and fiche["indicateurs"]
        for g in fiche.get("graphiques",[]):
            assert g["demo"]==(mode=="demo") and g["courbes"]
            assert all(len(s["x"])==len(s["y"]) for s in g["courbes"])
    assert not (pd.to_datetime(data["date"])>=pd.Timestamp("2027-01-01"))


@reconstruction
def test_calculateur_accepte_le_contrat_archive_uniquement():
    c=json.loads((version()/"contrats_options.json").read_text(encoding="utf-8"))[0]
    demande={k:c[k] for k in ("mode","date","contrat","terme")}
    demande.update(echeance=c["echeance_option"],taux=.03,volatilite=.22,choc_vol=.02,
                   jambes=[{"sens":"achat","exercice":c["exercices"][2],"quantite":1}])
    with TestClient(app) as client:
        r=client.post("/api/strategie",json=demande)
        assert r.status_code==200 and len(r.json()["graphique"]["courbes"])==2
        demande["contrat"]="AUTRE"
        assert client.post("/api/strategie",json=demande).status_code==422
