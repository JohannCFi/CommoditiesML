import json

import numpy as np
import pandas as pd
import pytest

from evolution.demonstration_previsions import observations_synthetiques
from evolution.previsions import POSITIONS, RISQUE, VOL, _base, _garch_previsions, analyser
from evolution.previsions_stats import QUEUE, controles, diebold_mariano, es_grille, holm


def calcul(cours, **kw):
    return analyser(cours,source="synthetique",fin_developpement=cours.date.max(),
                    min_apprentissage=65,reestimation=40,simulations=99,**kw)


def test_garde_reelle_et_reserve():
    d=observations_synthetiques(180)
    reponse=analyser(d,source="reelle",fin_developpement=d.date.max())
    assert reponse["statut"]=="indisponible" and not reponse["reserve_evaluee"]
    with pytest.raises(ValueError,match="réserve"):
        analyser(d,source="synthetique",fin_developpement="2027-01-01")
    assert analyser(d,source="reelle",fin_developpement=None)["statut"]=="indisponible"


def test_somme_carres_et_absence_de_cibles_sur_roulement_et_lacunes():
    d=observations_synthetiques(150)
    a=d.assign(contrat="2017-03");b=d.assign(contrat="2017-05",reglement=3*d.reglement)
    a.attrs.clear();b.attrs.clear()
    calendrier=pd.DatetimeIndex(d.date)
    base=_base(pd.concat([a,b]),calendrier,"synthetique")
    actif=base[base.actif].set_index("date")
    t=d.date.iloc[15]
    attendu=np.log(a.reglement).diff().iloc[16:36].pow(2).sum()
    assert actif.at[t,"v20"]==pytest.approx(attendu)
    assert np.isnan(actif.at[pd.Timestamp("2017-02-27"),"r5"])
    trou=d.drop(index=19)
    invalide=_base(trou,calendrier,"synthetique").set_index("date")
    assert pd.isna(invalide.at[t,"r5"]) and pd.isna(invalide.at[t,"v20"])


def test_modeles_calcules_json_et_invariance_aux_observations_futures():
    d=observations_synthetiques(205)
    a=calcul(d)
    assert a["statut"]=="calcule" and a["source"]=="synthetique"
    assert {l["modele"] for l in a["volatilite"]["comparaison"]}==set(VOL)
    assert set(l["modele"] for l in a["risque"]["controles"])==set(RISQUE)
    assert set(l["position"] for l in a["risque"]["controles"])==set(POSITIONS)
    assert set(l["decalage"] for l in a["risque"]["controles"])=={1,2,3,4,5}
    for l in a["risque"]["derniere_evaluation"]:
        assert l["var99"]>=l["var95"]
    json.dumps(a,allow_nan=False)
    t=d.date.iloc[151];apres=d.copy();apres.loc[apres.date>t,"reglement"]*=3.7
    c=calcul(apres)
    av={l["date"]:l for l in a["volatilite"]["serie"]}
    nv={l["date"]:l for l in c["volatilite"]["serie"]}
    assert str(t.date()) in av
    for date in av:
        if date<=str(t.date()):
            for modele in VOL: assert av[date][modele]==pytest.approx(nv[date][modele],abs=1e-12)
    date_risque=pd.Timestamp(a["risque"]["derniere_evaluation"][0]["date"])
    modifie=d.copy()
    modifie.loc[modifie.date>date_risque,"reglement"]*=1.8
    r=calcul(modifie)["risque"]["derniere_evaluation"]
    for origine,autre in zip(a["risque"]["derniere_evaluation"],r):
        assert origine["date"]==autre["date"] and origine["perte"]!=pytest.approx(autre["perte"])
        for mesure in ("var95","var99","es975"):
            assert origine[mesure]==pytest.approx(autre[mesure],abs=1e-12)
    # Troncature avant le calcul des cibles : aucune étiquette ne dépasse la borne.
    borne=d.date.iloc[180]
    semi=analyser(d,source="synthetique",fin_developpement=borne,min_apprentissage=65,reestimation=40,simulations=99)
    assert pd.Timestamp(semi["volatilite"]["serie"][-1]["date"])<=d.date.iloc[160]


def test_tests_et_effectifs_non_chevauchants():
    # Quantile Q(u)=u : ES 97,5 % = 0,9875.
    assert es_grille(QUEUE)==pytest.approx(.9875)
    assert holm([.01,.04,None],3)==[.03,.08,None]
    assert diebold_mariano(range(25),np.ones(25)) is None
    q=np.tile([.95,.975,.98,.985,.99,.995,1.],(50,1))
    l=controles(np.r_[np.zeros(49),1.1],q,np.arange(50)*5,199,np.random.default_rng(42))
    for row in l:
        assert row["observes"]==1 and row["puissance_faible"]
        assert row["attendus"]==pytest.approx(50*(1-row["niveau"]))
    assert 0<l[-1]["p_acerbi_szekely"]<=1
    # 20 variances journalières identiques ; conversion points de %² vers rendement².
    assert _garch_previsions(np.zeros(50),(.1,0.,.9,1.))[-1]==pytest.approx(.002)


def test_un_contrat_apparu_plus_tard_ne_change_pas_le_passe():
    d=observations_synthetiques(80)
    d.attrs.clear()  # maïs standard, calendrier CBOT prédéfini
    seances=pd.DatetimeIndex(d.date)
    d2=pd.concat([d,d.iloc[20:35].assign(contrat="2017-03")])
    avant=_base(d,seances,"synthetique");apres=_base(d2,seances,"synthetique")
    for tab in (avant,apres):
        assert not (tab.actif & tab.observable & (tab.t<20)).any()  # aucune cotation du contrat attendu
        assert not tab.loc[tab.contrat.eq("2022-12") & (tab.t<20),"actif"].any()


def test_hac_conserve_les_trous_de_calendrier():
    from scipy.stats import t as loi
    jours=np.r_[np.arange(39),np.arange(60,102)]
    d=.1+np.sin(np.arange(len(jours))*.17)
    n=len(d);h=20;z=d-d.mean()
    cov=0.
    for i,ti in enumerate(jours):
        for j,tj in enumerate(jours):
            if abs(tj-ti)<h:
                cov+=(1-abs(tj-ti)/h)*z[i]*z[j]
    hln=np.sqrt((n+1-2*h+h*(h-1)/n)/n)
    p=2*loi.sf(abs(hln*d.mean()*n/np.sqrt(cov)),n-1)
    assert diebold_mariano(jours,d)==pytest.approx(p)
    assert diebold_mariano(np.arange(n),d)!=pytest.approx(p)


def test_publication_tardive_invisible_aux_ajustements_et_aux_previsions():
    from evolution.marches import echeance_active
    exemple=observations_synthetiques(375)
    calendrier=pd.DatetimeIndex(exemple.date)
    contrats=sorted({echeance_active(date,"mais") for date in calendrier})
    # Jeu artificiel exclusivement destiné à exercer la branche des publications.
    d=pd.concat([exemple.assign(contrat=k,reglement=exemple.reglement*(1+i*.02))
                 for i,k in enumerate(contrats)],ignore_index=True)
    d.attrs={"echeances_verifiees":True,"seances":tuple(calendrier)}
    d["source"]="essai unitaire des horodatages"
    d["premiere_diffusion"]=True
    d["publication"]=d.date.dt.tz_localize("America/Chicago")+pd.Timedelta(hours=17)
    fin=calendrier[-1]
    verrou=calendrier[320].tz_localize("America/Chicago")
    retards=d.date.isin([calendrier[100],calendrier[216]])
    d.loc[retards,"publication"]=verrou
    change=d.copy();change.loc[retards,"reglement"]*=3.1
    def essai(table,borne):
        return analyser(table,source="reelle",fin_developpement=borne,min_apprentissage=40,
                        reestimation=35,simulations=99)
    a,b=essai(d,fin),essai(change,fin)
    avant=verrou.date().isoformat()
    av={l["date"]:l for l in a["volatilite"]["serie"] if l["date"]<avant}
    nv={l["date"]:l for l in b["volatilite"]["serie"] if l["date"]<avant}
    assert len(av)>30 and av.keys()==nv.keys()
    for date in av:
        for modele in VOL:
            assert av[date][modele]==pytest.approx(nv[date][modele],abs=1e-12)
    # Arrêt antérieur à la diffusion : même la statistique réalisée ne peut pas
    # intégrer ces chiffres, et les six ensembles de seuils restent identiques.
    ap,bp=essai(d,calendrier[300]),essai(change,calendrier[300])
    assert ap["volatilite"]["serie"]==bp["volatilite"]["serie"]
    assert ap["risque"]["derniere_evaluation"]==bp["risque"]["derniere_evaluation"]
