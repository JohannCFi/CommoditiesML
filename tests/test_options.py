import numpy as np
import pandas as pd
import pytest
from evolution.options import (prix_noir76,prix_arbre,volatilite_implicite,sensibilites,
                              bilan_chaine,strategie,_controle_courbe)


def test_reference_publiee_et_convergence_europeenne():
    # Hull, Options, Futures, and Other Derivatives, exemple 18.7 (put sur terme).
    # https://cpoli.github.io/financialkit/api/gallery/options/closed_form/plot_05_black76.html
    args=(20.,20.,4/12,.09,.25,"vente")
    assert prix_noir76(*args)==pytest.approx(1.12,abs=.005)
    ref=prix_noir76(*args)
    erreur=abs(prix_arbre(*args,pas=1000,americain=False)-ref)
    assert erreur<.001 and erreur<abs(prix_arbre(*args,pas=20,americain=False)-ref)
    assert prix_arbre(*args)>=prix_arbre(*args,americain=False)


def test_grecs_et_iv_prix_publies():
    # CME/CBOT bulletin final 186, 28 septembre 2026, sec. 56, pages 3 et 8.
    # Delta de la bourse arrondi à trois décimales ; son taux exact est inconnu.
    f,k,t,r=523.,520.,53/365,.04
    for sens,prime,delta in [("achat",19.625,.543),("vente",16.625,-.456)]:
        v=volatilite_implicite(prime,f,k,t,r,sens,401)
        assert prix_arbre(f,k,t,r,v,sens,401)==pytest.approx(prime,abs=1e-5)
        g=sensibilites(f,k,t,r,v,sens,401)
        assert g["delta"]==pytest.approx(delta,abs=.012)
        bump=.015*f
        hi,mid,lo=[prix_arbre(f+x,k,t,r,v,sens,1001) for x in (bump,0,-bump)]
        assert g["delta"]==pytest.approx((hi-lo)/(2*bump),abs=.01)
        assert g["gamma"]==pytest.approx((hi-2*mid+lo)/bump**2,abs=.0009)


def test_exception_exercice_anticipe_et_expiration():
    assert prix_arbre(5,100,.8,.2,.3,"vente")==pytest.approx(95)
    assert prix_arbre(100,105,0,.03,.2,"vente")==5
    with pytest.raises(ValueError): volatilite_implicite(4,100,105,.1,.03,"vente")
    with pytest.raises(ValueError): prix_arbre(100,105,1,.03,.2,"autre")


def _chaine(contrat="A",date="2025-03-15",jour=45):
    expir=pd.Timestamp("2025-01-01")+pd.Timedelta(days=jour)
    return [dict(date="2025-01-01",contrat=contrat,echeance_option=expir,echeance_terme=date,
                 terme=100,exercice=k,sens=s,prime=prix_arbre(100,k,jour/365,.02,.22,s,pas=51))
            for k in (82,88,94,100,106,112,118) for s in ("achat","vente")]


def test_svi_densite_et_calendrier_sur_meme_contrat_uniquement():
    c=_chaine()+_chaine("B",date="2025-04-15",jour=60)+_chaine(jour=61)
    b=bilan_chaine(c,.02,pas=51)
    assert len(b["calendriers"])==1 and b["calendriers"][0]["contrat"]=="A"
    assert b["calendriers"][0]["points_en_infraction"]==0
    for e in b["echeances"]:
        assert e["controle_svi"]["papillons_negatifs"]==0
        assert min(e["densite"]["densite"])>=-1e-7
        assert e["volatilite_a_la_monnaie"]==pytest.approx(.22,abs=.003)
    assert _controle_courbe(np.array([90,100,110]),np.array([12,10,2]))["papillons_negatifs"]==1


def test_refus_contrat_incoherent_et_strategie():
    q=_chaine()
    q[2]["terme"]=101
    with pytest.raises(ValueError): bilan_chaine(q,.02)
    js=[dict(contrat="A",echeance="2025-03-15",sens="achat",exercice=k,volatilite=.2,
             quantite=n,prime=p) for k,n,p in [(100,1,6),(110,-1,2)]]
    b=strategie(js,100,.25,.02,[0,.2],[0,.02],pas=41)
    assert [s["resultat_a_echeance"] for s in b["scenarios"]]==[-4,-4,6,6]
