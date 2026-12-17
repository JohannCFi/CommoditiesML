"""Comparaisons exploratoires sur la période de développement, jamais sur la réserve finale."""
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.signal import lfilter
from sklearn.linear_model import LinearRegression, QuantileRegressor
from lightgbm import LGBMRegressor

from .previsions_stats import NIVEAUX, controles, diebold_mariano, es_grille, holm, qlike


# Question 1 : quelle variance sur les 20 prochaines séances ?
#   Historique, GARCH(1,1), HAR, HAR saisonnier, LightGBM.
# Question 2 : quelle perte extrême à 5 séances (VaR, ES) ?
#   Simulation historique, historique filtrée, régression quantile.
VOL = ["Historique", "GARCH(1,1)", "HAR", "HAR saisonnier", "Boosting de gradient (LightGBM)"]
RISQUE = ["Simulation historique", "Simulation historique filtrée", "Régression quantile"]
X = ["j", "s", "m"]
XS = X + ["sin", "cos"]
POSITIONS = {"Acheteuse": -1., "Vendeuse": 1.}


# GARCH(1,1) : v_t = w + a r_{t-1}^2 + b v_{t-1}, avec a + b < 1 (stationnarité).
# Quasi-vraisemblance gaussienne ; la récursion repart à chaque rupture de série.
def _garch_parametres(r, coupures=None):
    """Vraisemblance gaussienne centrée, rendements en points de pourcentage."""
    x = 100*np.asarray(r, float)
    if len(x)<30 or np.var(x)<1e-10:
        return None
    debut = np.var(x)
    sequences=np.split(x,coupures if coupures is not None else [])
    def objectif(z):
        w, a, b = z
        if a+b >= .999:
            return 1e4+1e4*(a+b)
        total=0.
        for segment in sequences:
            variance = lfilter([1.], [1., -b], w+a*np.r_[0., segment[:-1]**2], zi=[debut-w])[0]
            variance = np.maximum(variance, 1e-10)
            total+=np.sum(np.log(variance) + segment*segment/variance)
        return total/len(x)
    essai = minimize(objectif,[max(1e-6,.05*debut),.08,.87], method="SLSQP",
                     bounds=[(1e-9,100*debut),(.00001,.998),(.00001,.998)],
                     constraints=[{"type":"ineq","fun":lambda z:.9989-z[1]-z[2]}],
                     options={"maxiter":100, "ftol":1e-8})
    return (*map(float,essai.x),float(debut)) if essai.success else None


# Cumul fermé des 20 variances attendues : retour géométrique (raison a + b)
# vers la variance de long terme w / (1 - a - b).
def _garch_previsions(r, param):
    """Filtrage causal indépendant pour chaque contrat et après chaque lacune."""
    w, a, b, depart = param
    res = np.full(len(r),np.nan)
    prev = depart
    for i, ret in enumerate(r):
        if np.isfinite(ret):
            prev = w+a*(100*ret)**2+b*prev
            stationnaire = w/(1-a-b)
            res[i]=(20*stationnaire+(prev-stationnaire)*(a+b)*(1-(a+b)**20)/(1-a-b))/10000
        else:
            prev=depart
    return res


# Variables HAR : dernier carré (j), moyennes sur 5 (s) et 22 séances (m).
# Elles sont décalées : la décision en t n'utilise que l'information jusqu'à t-1.
def _base(df, seances, source):
    base = []
    for contrat, bloc in df.groupby("contrat"):
        d = bloc.set_index("date").reindex(seances)
        prix = pd.to_numeric(d.reglement, errors="coerce")
        prix = prix.where(np.isfinite(prix) & (prix>0))
        if "perime" in d:
            prix = prix.mask(d.perime.eq(True))
        r = np.log(prix).diff()
        # Au moment de décider à la clôture t, les variables utilisent au plus t−1.
        # Réel : une version publiée après minuit à Chicago reste exclue de la séance.
        if source == "reelle":
            publ = pd.to_datetime(d.publication,utc=True,errors="coerce")
            seuil = pd.Series(seances.tz_localize("America/Chicago").tz_convert("UTC"), index=seances)
            vue = r.shift().where(publ.shift().le(seuil) & publ.shift(2).le(seuil))
        else:
            vue = r.shift()
        rv = vue**2
        f = pd.DataFrame(dict(j=rv, s=rv.rolling(5).mean(), m=rv.rolling(22).mean(), r=vue,
                              date=seances, t=np.arange(len(seances)), contrat=str(contrat), prix=prix), index=seances)
        f["sin"]=np.sin(2*np.pi*seances.day_of_year/365.25)
        f["cos"]=np.cos(2*np.pi*seances.day_of_year/365.25)
        f["hist20"]=rv.rolling(20).mean()
        f["v20"]=r.pow(2).rolling(20).sum().shift(-20)
        f["r5"]=r.rolling(5).sum().shift(-5)
        # Disponibilité de tous les règlements intervenant dans les cibles d'apprentissage.
        if source == "reelle":
            ns = pd.Series([v.timestamp() if pd.notna(v) else np.nan for v in publ],index=seances)
            for h in (5,20):
                max_pub=ns.rolling(h+1,min_periods=h+1).max().shift(-h)
                f[f"pub{h}"]=max_pub
        f["observable"] = prix.notna()
        # Une échéance de livraison est exclue à partir du premier jour de son mois.
        livraison = pd.Period(str(contrat),freq="M")
        f["eligible"] = seances.to_period("M") < livraison
        base.append(f)
    ensemble=pd.concat(base).reset_index(drop=True).sort_values(["t","contrat"],ignore_index=True)
    # Calendrier des échéances connues au lieu de choisir rétroactivement une échéance
    # parce que le règlement du jour manque sur le contrat normalement actif.
    if source=="synthetique" and df.attrs.get("contrat_synthetique_fixe"):
        contrat=df.attrs["contrat_synthetique_fixe"]
        actifs=pd.Series([contrat if d.to_period("M")<pd.Period(contrat,"M") else None for d in seances])
    else:
        from .marches import echeance_active
        actifs=pd.Series([echeance_active(d,df.matiere.iloc[0]) for d in seances])
    ensemble["actif"] = ensemble.contrat.eq(ensemble.t.map(actifs))
    for h in (5,20):
        ensemble.loc[~ensemble.contrat.eq((ensemble.t+h).map(actifs)), "v20" if h==20 else "r5"] = np.nan
    return ensemble


def _modeles_vol(tr, graine):
    ajustements = {}
    for nom, variables in [("HAR",X), ("HAR saisonnier",XS), ("Boosting de gradient (LightGBM)",XS)]:
        reg=(LGBMRegressor(n_estimators=60,num_leaves=7,min_child_samples=30,learning_rate=.05,
                           random_state=graine,n_jobs=1,verbosity=-1,deterministic=True,force_col_wise=True)
             if nom==VOL[-1] else LinearRegression())
        ajustements[nom]=(reg.fit(tr[variables], tr.v20.to_numpy()*1e4),variables)
    return ajustements


# Position acheteuse : perte = -rendement ; vendeuse : perte = +rendement.
# L'historique filtré divise les pertes passées par leur volatilité puis les
# remet à l'échelle de la volatilité du jour.
def _risques(tr, te):
    tab={}
    sx = np.maximum(1e-8,np.sqrt(5*tr.m.to_numpy()))
    ex = np.maximum(1e-8,np.sqrt(5*te.m.to_numpy()))
    # Une régression linéaire de quantiles relie chaque seuil au niveau de volatilité.
    # Standardisation apprise sur ce bloc exclusivement. Les réponses sont en %.
    moyenne, ecart=sx.mean(),max(sx.std(),1e-8)
    x=((sx-moyenne)/ecart)[:,None]
    xf=((ex-moyenne)/ecart)[:,None]
    for cote, signe in POSITIONS.items():
        loss=signe*tr.r5.to_numpy()
        tab[cote,RISQUE[0]]=np.broadcast_to(np.quantile(loss,NIVEAUX), (len(te),len(NIVEAUX))).copy()
        tab[cote,RISQUE[1]]=ex[:,None]*np.quantile(loss/sx,NIVEAUX)
        estim=[]
        for q in NIVEAUX[:-1]:
            reg=QuantileRegressor(quantile=q,alpha=.001,solver="highs").fit(x,100*loss)
            estim.append(reg.predict(xf)/100)
        # Réarrangement croissant puis queue plate au-delà de 99,5 %, hypothèse exposée.
        ordonne=np.sort(np.array(estim).T,axis=1)
        tab[cote,RISQUE[2]]=np.column_stack([ordonne,ordonne[:,-1]])
    return tab


def _statut(source, texte):
    return {"statut":"indisponible","source":source,"reserve_evaluee":False,"volatilite":{},
            "risque":{}, "avertissements":[texte]}


# Orchestration : contrôles des données, puis ré-estimation tous les 63 jours sur
# les seules cibles terminées avant le bloc (purge). En données réelles, sans
# heure de publication attestée, aucune évaluation prédictive n'est produite.
def analyser(cours, *, source, fin_developpement, debut_reserve=None, min_apprentissage=252,
             reestimation=63, simulations=1999, graine=17):
    """Une matière par appel. Source = reelle/synthetique. Dates inclusives de développement.

    Colonnes : date, contrat ISO YYYY-MM sur deux chiffres, reglement, matiere ; réel :
    publication UTC, premiere_diffusion booléen et cours.attrs['seances'] (calendrier vérifié).
    Pour une série réelle, fournir aussi l'inventaire des échéances réellement listées
    via cours.attrs['echeances_verifiees']=True. « Synthétique » est toujours explicite.
    """
    if source not in ("reelle","synthetique"):
        raise ValueError("Préciser la provenance réelle ou synthétique.")
    if fin_developpement is None:
        return _statut(source,"Fixer d’abord une borne de développement.")
    if min_apprentissage<40 or reestimation<1 or simulations<99:
        raise ValueError("Il faut au moins 40 observations, un pas positif et 99 simulations.")
    fin=pd.Timestamp(fin_developpement).normalize()
    if fin >= pd.Timestamp("2027-01-01") or (debut_reserve is not None and fin>=pd.Timestamp(debut_reserve).normalize()):
        raise ValueError("La période de développement empiète sur la réserve.")
    exig={"date","contrat","reglement","matiere"}
    if not exig.issubset(cours):
        return _statut(source,"Le fichier doit contenir date, contrat, reglement et matiere.")
    # Filtrer avant d'examiner les règlements ou les autres données de la réserve.
    d=cours.loc[pd.to_datetime(cours.date).le(fin)].copy()
    if d.empty: return _statut(source,"Aucune observation dans la période de développement.")
    d["date"]=pd.to_datetime(d.date).dt.normalize()
    if d.matiere.nunique()!=1 or d.duplicated(["date","contrat"]).any():
        return _statut(source,"Fournir une seule matière et un règlement unique par date et échéance.")
    if not d.contrat.astype(str).str.fullmatch(r"\d{4}-(0[1-9]|1[0-2])").all():
        return _statut(source,"L’échéance doit être un mois de livraison au format année-mois.")
    if source=="reelle":
        if "source" in d and d.source.astype(str).str.lower().str.contains("synth").any():
            return _statut(source,"Le fichier contient des observations synthétiques.")
        if not {"publication","premiere_diffusion"}.issubset(d) or not d.premiere_diffusion.eq(True).any():
            return _statut(source,"Les premières versions et leurs heures de publication doivent être attestées.")
        # Une correction tardive ne supprime pas l'historique déjà publiable.
        d.loc[~d.premiere_diffusion.eq(True).fillna(False),["reglement","publication"]]=[np.nan,pd.NaT]
        if d.publication.isna().all():
            return _statut(source,"Les heures de publication des règlements sont indisponibles.")
        horodate=d.publication.dropna().map(pd.Timestamp)
        sans_fuseau=horodate.map(lambda t:t.tzinfo is None)
        if sans_fuseau.all():
            return _statut(source,"Les heures de publication doivent inclure leur fuseau.")
        d.loc[sans_fuseau.index[sans_fuseau],["reglement","publication"]]=[np.nan,pd.NaT]
        d["publication"]=pd.to_datetime(d.publication,utc=True,format="mixed",errors="coerce")
        # Les valeurs inconnues à la fin de la fenêtre de développement ne servent même
        # pas au calcul rétrospectif des pertes affichées pour cette date d'arrêt.
        arret=(fin+pd.Timedelta(days=1)).tz_localize("America/Chicago").tz_convert("UTC")
        d.loc[d.publication.isna() | d.publication.ge(arret), "reglement"]=np.nan
        if not cours.attrs.get("echeances_verifiees") or cours.attrs.get("seances") is None:
            return _statut(source,"Fournir le calendrier des séances et attester l’inventaire des échéances avant tout test.")
    dates=cours.attrs.get("seances")
    seances=pd.DatetimeIndex(pd.to_datetime(dates)).normalize().unique().sort_values() if dates is not None else pd.bdate_range(d.date.min(), d.date.max())
    seances=seances[(seances>=d.date.min()) & (seances<=d.date.max())]
    if not set(d.date).issubset(seances):
        return _statut(source,"Certaines observations ne figurent pas dans le calendrier des séances.")
    if len(seances)<min_apprentissage+50:
        return _statut(source,"Historique insuffisant pour les fenêtres, la purge et les observations d’essai.")
    donnees=_base(d,seances,source)
    actif=donnees[donnees.actif].dropna(subset=XS)
    vol,risque=[],[]
    for debut in range(min_apprentissage+25,len(seances),reestimation):
        bloc=actif[(actif.t>=debut)&(actif.t<debut+reestimation)]
        if bloc.empty: continue
        # L'étiquette du dernier exemple doit finir strictement AVANT la séance de prévision.
        vtr=actif[(actif.t+20<debut)&actif.v20.notna()]
        rtr=actif[(actif.t+5<debut)&actif.r5.notna()]
        if source=="reelle":
            limite=seances[debut].tz_localize("America/Chicago").timestamp()
            vtr=vtr[vtr.pub20<limite]; rtr=rtr[rtr.pub5<limite]
        if len(vtr)>=min_apprentissage:
            regs=_modeles_vol(vtr,graine)
            estimates={VOL[0]:20*bloc.hist20.to_numpy()}
            for nom,(reg,cols) in regs.items():
                estimates[nom]=np.maximum(1e-12,reg.predict(bloc[cols])/1e4)
            # Estimer sur les rendements intra-contrat connus du contrat actif. La récursion
            # sur chaque contrat d'évaluation ne se propage jamais au contrat suivant.
            rtrain=actif.loc[actif.t<debut,["r","t","contrat"]].dropna(subset="r")
            rupture=(rtrain.t.diff().ne(1) | rtrain.contrat.ne(rtrain.contrat.shift())).to_numpy()
            param=_garch_parametres(rtrain.r,np.flatnonzero(rupture)[1:])
            gpred=pd.Series(np.nan,index=bloc.index)
            if param is not None:
                for contrat, groupe in bloc.groupby("contrat"):
                    hist=donnees[(donnees.contrat==contrat)&(donnees.t<=groupe.t.max())]
                    dic=dict(zip(hist.t,_garch_previsions(hist.r.to_numpy(),param)))
                    gpred.loc[groupe.index]=groupe.t.map(dic)
            estimates[VOL[1]]=gpred.to_numpy()
            for j, ligne in enumerate(bloc.itertuples()):
                if pd.notna(ligne.v20):
                    vol.append(dict(t=ligne.t,date=ligne.date,observe=ligne.v20,**{k:float(v[j]) for k,v in estimates.items()}))
        if len(rtr)>=min_apprentissage:
            rq=_risques(rtr,bloc)
            for j,ligne in enumerate(bloc.itertuples()):
                if pd.notna(ligne.r5):
                    for (cote,nom),grille in rq.items():
                        risque.append(dict(t=ligne.t,date=ligne.date,cote=cote,modele=nom,
                                           perte=POSITIONS[cote]*ligne.r5,q=grille[j]))
    if not vol and not risque:
        return _statut(source,"Aucun bloc d’essai ne dispose d’un entraînement suffisant après la purge.")
    vrapport=_rapport_vol(vol)
    rrapport=_rapport_risque(risque,simulations,graine)
    limites=["La variance réalisée future est une somme de carrés de rendements, une approximation bruitée de la variance latente.",
             "Les résultats portent sur le développement. Les cinq décalages se recouvrent entre eux et leurs effectifs ne se cumulent pas.",
             "Le modèle quantile réordonne les seuils et prolonge le quantile à 99,5 % jusqu’à 100 %. Cette hypothèse peut sous-estimer les pertes extrêmes.",
             "Les probabilités simulées supposent des observations indépendantes à l’intérieur de chaque décalage. Un petit nombre de dépassements réduit la puissance."]
    if any(l["previsions_au_plancher"] for l in vrapport.get("comparaison",[])):
        limites.append("Certaines régressions ont produit une variance nulle ou négative ; le plancher numérique accroît fortement leur perte QLIKE. Consulter le nombre de cas par modèle.")
    if source=="synthetique": limites.insert(0,"DONNÉES SYNTHÉTIQUES. Démonstration du calcul, sans conclusion de marché.")
    return dict(statut="calcule" if vol and risque else "partiel",source=source, reserve_evaluee=False,
                fin_developpement=str(fin.date()), matiere=str(d.matiere.iloc[0]), volatilite=vrapport,
                risque=rrapport, avertissements=limites)


def _rapport_vol(lignes):
    if not lignes:
        return {"statut":"indisponible","comparaison":[]}
    df=pd.DataFrame(lignes).set_index("t").sort_index()
    commun=df.replace([np.inf,-np.inf],np.nan).dropna(subset=VOL)
    if commun.empty:
        return {"statut":"indisponible","comparaison":[], "raison":"Aucune séance commune aux cinq modèles."}
    scores=pd.DataFrame({k:qlike(commun.observe,commun[k]) for k in VOL},index=commun.index)
    base="HAR saisonnier"
    comp, p=[],[]
    for k in VOL:
        ecart=scores[k]-scores[base]
        valeur=None if k==base else diebold_mariano(commun.index,ecart)
        p.append(valeur)
        comp.append(dict(modele=k, qlike=float(scores[k].mean()), ecart_reference=float(ecart.mean()),
                         observations=int(len(commun)), p_brute=valeur,
                         previsions_disponibles=int(df[k].notna().sum()),
                         previsions_au_plancher=int((commun[k]<=1e-12).sum())))
    for lig, valeur in zip(comp,holm(p,len(VOL)-1)):
        lig["p_ajustee"]=valeur
    noms_saisons=["Hiver","Printemps","Été","Automne"]
    saison=commun.date.dt.month.map(lambda m:noms_saisons[(m%12)//3])
    periodes=[]
    for type_, valeurs in [("Année",commun.date.dt.year),("Saison",saison)]:
        for periode,sous in scores.groupby(valeurs):
            periodes.extend(dict(type=type_,periode=str(periode),modele=k,qlike=float(sous[k].mean()),
                                 observations=len(sous)) for k in VOL)
    minimum=min(comp,key=lambda l:l["qlike"])
    classement=sorted(comp,key=lambda l:l["qlike"])
    meilleur,deuxieme=classement[0]["modele"],classement[1]["modele"]
    paires=[]
    for i,nom1 in enumerate(VOL):
        for nom2 in VOL[i+1:]:
            delta=scores[nom1]-scores[nom2]
            paires.append(dict(premier=nom1,second=nom2,ecart=float(delta.mean()),p_brute=diebold_mariano(commun.index,delta)))
    for paire,p_corr in zip(paires,holm([l["p_brute"] for l in paires])):
        paire["p_ajustee"]=p_corr
    resultat=next(p for p in paires if {p["premier"],p["second"]}=={meilleur,deuxieme})
    dernier=commun.iloc[-1]
    return dict(statut="calcule",reference=base,comparaison=comp,periodes=periodes,
                comparaisons_par_paires=paires, deuxieme=deuxieme,
                gain_sur_deuxieme=classement[1]["qlike"]-classement[0]["qlike"],
                p_ajustee_contre_deuxieme=resultat["p_ajustee"],
                meilleur=minimum["modele"], avantage_significatif=bool(
                    minimum["p_ajustee"] is not None and minimum["p_ajustee"]<.05 and minimum["ecart_reference"]<0),
                derniere_evaluation={"date":str(dernier.date.date()),"variance_observee":float(dernier.observe),
                    "variances_prevues":{k:float(dernier[k]) for k in VOL}},
                observations_communes=len(commun),serie=[{"date":str(r["date"].date()),"observe":float(r["observe"]),
                    **{k:float(r[k]) for k in VOL}} for r in commun.to_dict("records")])


def _rapport_risque(lignes,simulations,graine):
    if not lignes:
        return {"statut":"indisponible","controles":[]}
    df=pd.DataFrame(lignes)
    checks,derniers=[],[]
    for i,((cote,modele),grp) in enumerate(df.groupby(["cote","modele"],sort=True)):
        last=grp.iloc[-1]
        derniers.append(dict(position=cote,modele=modele,date=str(last.date.date()),var95=float(last.q[0]),
                             var99=float(last.q[4]),es975=float(es_grille(last.q[1:])),perte=float(last.perte)))
        for offset in range(5):
            g=grp[grp.t%5==offset].sort_values("t")
            if g.empty: continue
            lignes=controles(g.perte.to_numpy(),np.stack(g.q),g.t.to_numpy(),simulations,
                             np.random.default_rng(graine+5*i+offset))
            for l in lignes:
                checks.append(dict(position=cote,modele=modele,decalage=offset+1,**l))
    # Correction sur les combinaisons prévues modèle × côté × décalage, par famille de tests
    # et niveau. Aucun décalage n'est sélectionné après observation des résultats.
    for niveau in (.95,.975,.99):
        bloc=[l for l in checks if l["niveau"]==niveau]
        for champ in ("p_kupiec","p_christoffersen_independance","p_christoffersen_conditionnelle","p_acerbi_szekely"):
            if not any(champ in l for l in bloc): continue
            for lig,valeur in zip(bloc,holm([l.get(champ) for l in bloc],30)):
                lig[champ+"_ajustee"]=valeur
    return {"statut":"calcule","controles":checks,"derniere_evaluation":derniers,"simulations":simulations,
            "unite":"Perte en rendement logarithmique par unité de position. Une perte porte un signe positif."}
