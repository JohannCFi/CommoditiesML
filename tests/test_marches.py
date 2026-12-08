import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from api.pages_marche import _interpretation, page_terme
from evolution.marches import actifs, cibles, courbe, rendements, roulements


def petit_marche():
    dates = pd.to_datetime(["2024-02-27", "2024-02-28", "2024-02-29", "2024-03-01", "2024-03-04"])
    return pd.concat([pd.DataFrame({"date": dates, "matiere": "mais", "contrat": terme, "reglement": couts})
                      for terme, couts in [("2024-03", [101, 100, 100, 99, 99]),
                                           ("2024-05", [109, 108, 110, 111, 113])]], ignore_index=True)


def test_aucun_saut_au_roulement_et_cibles_sur_un_seul_contrat():
    x = petit_marche()
    actif = actifs(cibles(x, 2)).set_index("date")
    assert actif.loc["2024-03-01", "rendement"] == pytest.approx(math.log(111 / 110))
    assert not actif.loc["2024-02-29", "cible_active"]
    attendu = math.log(100/101)**2 + math.log(100/100)**2
    assert actif.loc["2024-02-27", "variance_future"] == pytest.approx(attendu)
    assert actif.loc["2024-02-27", "cible_active"]
    details = roulements(x).iloc[0]
    assert details.ecart_changement == 10
    assert details.rendement_naif == pytest.approx(math.log(111 / 100))


def test_une_seance_absente_coupe_rendement_et_horizon():
    x = petit_marche()
    x = x[x.date != pd.Timestamp("2024-02-28")]
    a = actifs(cibles(x, 2)).set_index("date")
    assert np.isnan(a.loc["2024-02-28", "reglement"])
    assert np.isnan(a.loc["2024-02-29", "rendement"])
    assert np.isnan(a.loc["2024-02-27", "variance_future"])


def test_les_rendements_precedents_ne_dependent_pas_des_prix_futurs():
    x = petit_marche()
    coupe = pd.Timestamp("2024-03-01")
    y = x.copy()
    y.loc[y.date > coupe, "reglement"] *= 12
    avant = rendements(x).query("date <= @coupe").reset_index(drop=True)
    apres = rendements(y).query("date <= @coupe").reset_index(drop=True)
    pd.testing.assert_frame_equal(avant, apres)


def test_un_contrat_manquant_ne_change_pas_la_regle_de_selection():
    x = petit_marche()
    x = x[~((x.date == pd.Timestamp("2024-03-01")) & x.contrat.eq("2024-05"))]
    ligne = actifs(x).set_index("date").loc[pd.Timestamp("2024-03-01")]
    assert ligne.contrat == "2024-05" and np.isnan(ligne.reglement)


@pytest.mark.parametrize(("pente", "attendu"), [(1.0, "plus cher"), (-1.0, "moins cher"),
                                               (0.0, "même prix"), (np.nan, "Une seule")])
def test_lecture_courbe(pente, attendu):
    assert attendu in _interpretation(pente)


def test_portage_indicatif_ne_confond_pas_les_unites():
    c = courbe(petit_marche(), "2024-02-29", "mais")
    assert c.iloc[0].forme == "report"
    assert c.iloc[0].portage_indicatif == pytest.approx(100 / 110 - 1)


def test_demonstration_signalee_et_aucune_donnee_reelle_injectee():
    p = page_terme(petit_marche(), "mais", demo=True)
    assert all(g["demo"] for g in p["graphiques"])
    assert all("CFTC" not in g["source"] for g in p["graphiques"])
    assert not any("septembre 2026" in t["titre"] for t in p["tableaux"])


def test_trois_roulements_contre_six_bulletins_usda():
    path = Path(__file__).resolve().parents[1] / "echantillons/reglements.csv"
    if not path.exists():
        pytest.skip("Archive locale à construire avec evolution.collecte.")
    x = pd.read_csv(path)
    r = roulements(x[x.matiere.eq("mais")]).set_index("date")
    # Trois triplets relus dans les PDF USDA des paires 30/06–01/07, 31/08–01/09, 30/11–01/12.
    for date, attendu in {"2022-07-01": (743.75, 628.75, 619.75),
                          "2022-09-01": (673.75, 670.50, 658.00),
                          "2022-12-01": (662.00, 667.00, 660.50)}.items():
        row = r.loc[date]
        assert (row.ancien_veille, row.nouveau_veille, row.reglement) == attendu
        assert row.rendement == pytest.approx(math.log(attendu[2] / attendu[1]))
