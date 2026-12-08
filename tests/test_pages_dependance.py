import json
import pandas as pd
from api.pages_dependance import page_dependance,page_options


def test_dependance_conclusions_selon_les_diagnostics():
    cases=[([], "ne permettent pas"),([["ble","mais"]],"un autre marché"),
           ([["ble","mais"],["soja","mais"]],"2 autres marchés")]
    for noms,attendu in cases:
        p=page_dependance({"copules":[{"marches":n,"estimations":[{"famille":"Student","motif":"essai"}]} for n in noms]},
                          "mais",True,"2024-01-01")
        assert attendu in p["conclusion"]
        json.dumps(p,allow_nan=False)


def test_options_absentes_ou_volatilite_non_identifiable():
    assert "Aucune chaîne" in page_options({},[],False)["conclusion"]
    row={"contrat":"ZCZ26","date":"2026-09-28","echeance_option":"2026-11-20","exercice":520}
    b={"date":row["date"],"taux_hypothese":.04,"echeances":[
        {"contrat":row["contrat"],"echeance":row["echeance_option"],"terme":523,"jours":53}]}
    assert "trop peu" in page_options(b,pd.DataFrame([row]),False)["conclusion"]
    b["echeances"][0]["volatilite_a_la_monnaie"]=.23
    assert "23,0 %" in page_options(b,[row],False)["conclusion"]
