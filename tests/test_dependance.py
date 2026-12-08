import numpy as np
import pandas as pd
import pytest
from evolution.dependance import (maturites_constantes,analyser_dependance,copules,
                                 regimes_filtres,_marge)


def test_interpolation_sans_extrapolation():
    df=pd.DataFrame({"date":["2024-01-01"]*2,"echeance":["2024-01-21","2024-02-10"],"prix":[50,60]})
    a=maturites_constantes(df,[10,30,50]).iloc[0]
    assert np.isnan(a[10]) and a[30]==55 and np.isnan(a[50])


def test_marges_et_cinq_familles_avec_risque_de_queue():
    rng=np.random.default_rng(42)
    e=rng.multivariate_normal([0,0],[[1,.64],[.64,1]],size=500)
    diag,z=_marge(pd.Series(e[:,0]*.01))
    assert len(z)==495 and 0<=diag["p_residus"]<=1 and 0<=diag["p_carres"]<=1
    out={x["famille"]:x for x in copules(e,repetitions=0)}
    assert set(out)=={"gaussienne","Student","Clayton","Gumbel","Gumbel de survie"}
    assert out["Gumbel de survie"]["risque_conjoint"]>out["Gumbel"]["risque_conjoint"]
    assert all(0<=v["risque_conjoint"]<=.05 and v["ic_95"] is None for v in out.values())


def test_modification_future_ne_change_pas_les_estimations_ni_le_filtrage():
    rng=np.random.default_rng(91)
    a=pd.DataFrame(rng.normal(0,.01,(300,2)),columns=["maïs","blé"],index=pd.bdate_range("2020-01-01",periods=300))
    a.iloc[110:230,0]*=3
    fin=a.index[249]; cible=a.index[270]
    b=a.copy();b.loc[b.index>cible]*=30
    r1=analyser_dependance(a,fin,repetitions=0)
    r2=analyser_dependance(b,fin,repetitions=0)
    for k in ["acp_marches","marges","copules"]: assert r1[k]==r2[k]
    for col in a:
        reg=r1["regimes"][col]
        assert reg["ecarts_types_pct"][0]<reg["ecarts_types_pct"][1]
        assert reg["probabilites"][:271]==r2["regimes"][col]["probabilites"][:271]


def test_dependance_non_positive():
    x=np.arange(100)
    rows={r["famille"]:r for r in copules(np.c_[x,-x])}
    assert "motif" in rows["Clayton"]
    with pytest.raises(ValueError): copules(np.c_[x,x],q=.9)


def test_filtre_propage_une_transition_par_seance_manquante(monkeypatch):
    from hmmlearn import hmm
    from scipy.stats import norm
    from types import SimpleNamespace
    trans=np.array([[.9,.1],[.3,.7]])
    class ModeleConnu:
        def __init__(self,**kwargs): pass
        def fit(self,X,lengths):
            assert lengths==[55,54]
            self.startprob_=np.array([.5,.5]);self.transmat_=trans
            self.means_=np.array([[0.],[0.]]);self.covars_=np.array([[.25],[4.]])
            self.monitor_=SimpleNamespace(converged=True)
            return self
    monkeypatch.setattr(hmm,"GaussianHMM",ModeleConnu)
    d=pd.bdate_range("2023-01-02",periods=115)
    s=pd.Series(np.resize([.001,-.002],len(d)),index=d)
    s.iloc[[55,110,111,112]]=np.nan
    res=regimes_filtres(s,d[109])
    probs={x["date"]:x["probabilite_agitee"] for x in res["probabilites"]}
    p=probs[d[109].date().isoformat()]
    # Trois clôtures non observées, puis transition vers la clôture observée.
    attendu=np.array([1-p,p])@np.linalg.matrix_power(trans,4)
    attendu*=norm.pdf(s.iloc[113]*100,[0,0],[.5,2])
    assert probs[d[113].date().isoformat()]==pytest.approx(attendu[1]/attendu.sum())
