"""Analyses de dépendance. Chaque estimation est bornée à la période d'apprentissage."""
from itertools import combinations
import math
import numpy as np
import pandas as pd
from scipy import stats
from scipy.integrate import quad
from scipy.optimize import minimize
from scipy.signal import lfilter
from scipy.special import logsumexp
from sklearn.decomposition import PCA


# Interpole la courbe à 30, 60, 90 et 180 jours, sans jamais extrapoler.
def maturites_constantes(cotations, jours=(30,60,90,180)):
    """Interpolation linéaire par séance, sans prolongement des extrémités."""
    df=pd.DataFrame(cotations).copy()
    df["date"]=pd.to_datetime(df.date)
    df["echeance"]=pd.to_datetime(df.echeance)
    df["jours"]=(df.echeance-df.date).dt.days
    observees=[]
    for date,g in df.loc[(df.jours>0)&(df.prix>0)].groupby("date"):
        g=g.dropna(subset=["prix"]).sort_values("jours")
        if g.jours.duplicated().any():
            raise ValueError("Échéances dupliquées pour une même courbe.")
        if len(g)>=2:
            observees.append(pd.Series(np.interp(jours,g.jours,g.prix,left=np.nan,right=np.nan),index=jours,name=date))
    return pd.DataFrame(observees).sort_index()


def _acp(df):
    a=df.dropna()
    if len(a)<20 or a.shape[1]<2: return {"motif":"Moins de vingt dates complètes ou de deux séries."}
    e=a.std(ddof=0)
    if (e<=0).any(): return {"motif":"Une série ne varie pas sur la période."}
    p=PCA().fit((a-a.mean())/e)
    return {"series":list(map(str,a.columns)),"n":len(a),"variance_expliquee":p.explained_variance_ratio_.tolist(),
            "coefficients":p.components_.tolist()}


def _residus(params,x):
    mu,phi,theta,omega,alpha,beta=params
    y=x-mu
    eps=lfilter([1,-phi],[1,theta],y)
    v=lfilter([1],[1,-beta],np.r_[omega/(1-alpha-beta),omega+alpha*eps[:-1]**2])
    return eps,v


def _portemanteau(x,retards=10,degres_perdus=0):
    x=np.asarray(x)-np.mean(x); n=len(x); denom=np.dot(x,x)
    if denom<=0: return 0.0
    cors=np.array([np.dot(x[k:],x[:-k])/denom for k in range(1,retards+1)])
    q=n*(n+2)*np.sum(cors*cors/(n-np.arange(1,retards+1)))
    return float(stats.chi2.sf(q,retards-degres_perdus))


# Filtre ARMA(1,1)-GARCH(1,1) : les copules exigent des résidus proches de l'iid.
# Si le test de Ljung-Box est rejeté, le marché est écarté des copules.
def _marge(serie):
    # La série d'entrée inclut les séances manquantes : ne pas souder deux
    # séquences de part et d'autre d'une lacune dans une récurrence temporelle.
    if serie.isna().any():
        blocs=[s.dropna() for _,s in serie.groupby(serie.isna().cumsum())]
        serie=max(blocs,key=len,default=serie.iloc[:0])
    x=serie.dropna().to_numpy()*100
    if len(x)<100 or np.std(x)<1e-8: return {"valide":False,"motif":"Au moins 100 rendements variables requis."},None
    variance=np.var(x)
    def perte(p):
        if p[4]+p[5]>=.9999: return 1e15
        e,v=_residus(p,x)
        if not np.all(np.isfinite(v)) or np.min(v)<=0: return 1e15
        return .5*np.mean(np.log(v[5:])+e[5:]**2/v[5:])
    opt=minimize(perte,[np.mean(x),.03,.03,.08*variance,.08,.82],method="SLSQP",
        bounds=[(None,None),(-.95,.95),(-.95,.95),(1e-9,max(100*variance,1)),(0,.98),(0,.998)],
        constraints=[{"type":"ineq","fun":lambda p:.999-p[4]-p[5]}], options={"maxiter":180,"ftol":1e-9})
    if not opt.success:
        return {"valide":False,"motif":"Estimation ARMA(1,1)-GARCH(1,1) non convergée."},None
    e,v=_residus(opt.x,x)
    z=pd.Series(e[5:]/np.sqrt(v[5:]),index=serie.dropna().index[5:])
    p1=_portemanteau(z,10,2); p2=_portemanteau(z*z,10)
    ok=min(p1,p2)>=.025
    return {"valide":bool(ok),"n":len(x),"parametres":dict(zip(["moyenne_pct","ar","ma","omega_pct2","alpha","beta"],map(float,opt.x))),
            "p_residus":p1,"p_carres":p2,"motif":"Diagnostics acceptés." if ok else "Autocorrélation résiduelle des niveaux ou des carrés."},z


def _cdf_t(q,rho,nu):
    z=stats.t.ppf(q,nu)
    def integrand(x):
        s=math.sqrt((nu+x*x)*(1-rho*rho)/(nu+1))
        return stats.t.pdf(x,nu)*stats.t.cdf((z-rho*x)/s,nu+1)
    return float(quad(integrand,-np.inf,z,epsabs=1e-7)[0])


def _parametres(u,v):
    tau=float(stats.kendalltau(u,v).statistic)
    if not np.isfinite(tau): raise ValueError("Dépendance non identifiable.")
    rho=float(np.clip(math.sin(math.pi*tau/2),-.985,.985))
    choix=[3.,5.,8.,15.,30.]
    def score(nu):
        xy=stats.t.ppf(np.stack([u,v],axis=1),nu)
        logdens=stats.multivariate_t.logpdf(xy,shape=[[1,rho],[rho,1]],df=nu)
        return float(np.sum(logdens-np.sum(stats.t.logpdf(xy,nu),axis=1)))
    nu=max(choix,key=score)
    return rho,nu,tau


def _probabilites(xy,q):
    u,v=(stats.rankdata(s)/(len(s)+1) for s in xy.T)
    r,nu,tau=_parametres(u,v)
    normal=float(quad(lambda x:stats.norm.pdf(x)*stats.norm.cdf((stats.norm.ppf(q)-r*x)/math.sqrt(1-r*r)),
                      -np.inf,stats.norm.ppf(q),epsabs=1e-7)[0])
    p={"gaussienne":(normal,{"correlation":r},"Aucune asymptotique"),
       "Student":(_cdf_t(q,r,nu),{"correlation":r,"degres":nu},"Deux queues")}
    if tau>0:
        tau=min(tau,.985); c=2*tau/(1-tau); g=1/(1-tau)
        clay=math.exp(-np.logaddexp(np.log(np.expm1(-c*math.log(q))),-c*math.log(q))/c)
        p.update({"Clayton":(clay,{"theta":c},"Basse"),
                  "Gumbel":(q**(2**(1/g)),{"theta":g},"Haute"),
                  "Gumbel de survie":(2*q-1+(1-q)**(2**(1/g)),{"theta":g},"Basse")})
    return p


# Sépare la dépendance des lois marginales (rangs des résidus). Compare les
# familles sur la probabilité de chute conjointe, surtout la dépendance de queue.
def copules(residus,q=.05,repetitions=49,graine=41):
    x=pd.DataFrame(residus).dropna().to_numpy()
    if x.shape[1]!=2 or len(x)<60 or not 0<q<.5 or not 0<=repetitions<=2000:
        raise ValueError("Deux marges, au moins 60 couples et un quantile inférieur à 0,5 requis.")
    init=_probabilites(x,q); simul={nom:[] for nom in init}
    rng=np.random.default_rng(graine); n=len(x); bloc=max(2,round(n**(1/3)))
    for _ in range(repetitions):
        deb=rng.integers(0,n,size=math.ceil(n/bloc))
        ix=((deb[:,None]+np.arange(bloc))%n).ravel()[:n]
        for nom,(val,*_) in _probabilites(x[ix],q).items():
            if nom in simul: simul[nom].append(val)
    rows=[]
    for nom,(p,pars,queue) in init.items():
        s=simul[nom]
        rows.append({"famille":nom,"quantile_marginal":q,"risque_conjoint":p,"parametres":pars,"queue":queue,
                     "ic_95":np.quantile(s,[.025,.975]).tolist() if len(s)>=20 else None,
                     "reechantillonnages_valides":len(s),"longueur_bloc":bloc})
    for nom in ("Clayton","Gumbel","Gumbel de survie"):
        if nom not in init: rows.append({"famille":nom,"motif":"Association non positive ; famille positive non ajustée."})
    return rows


# Modèle de Markov caché à deux états (calme / agité, ordonnés par variance).
# Le filtrage n'utilise que le passé après la coupure d'apprentissage.
def regimes_filtres(serie,fin_apprentissage,graine=41):
    """HMM normal à deux états, ordonnés par variance, apprentissage et filtrage séparés."""
    from hmmlearn.hmm import GaussianHMM
    serie=serie.sort_index()
    prefixe=serie.loc[:fin_apprentissage]*100
    longueurs=prefixe.notna().groupby(prefixe.isna().cumsum()).sum()
    train=prefixe.dropna()
    if len(train)<100 or train.std()<1e-8:
        return {"motif":"Moins de cent rendements valides ou variance nulle."}
    modele=GaussianHMM(n_components=2,covariance_type="diag",n_iter=150,tol=1e-4,min_covar=1e-6,
                       random_state=graine).fit(train.to_numpy()[:,None],lengths=longueurs[longueurs>0].tolist())
    var=modele.covars_.reshape(-1); mu=modele.means_.ravel()
    if not modele.monitor_.converged or np.any(~np.isfinite(var)) or np.min(var)<=0 or np.isclose(*var):
        return {"motif":"Régimes non identifiables ou estimation non convergée."}
    ordre=np.argsort(var); log_t=np.log(np.maximum(modele.transmat_,1e-300))
    logp=np.log(np.maximum(modele.startprob_,1e-300)); rows=[]
    for n,(date,x) in enumerate(serie.items()):
        if n: logp=logsumexp(logp[:,None]+log_t,axis=0)
        if pd.isna(x): continue  # Propager sans transformer une lacune en observation.
        logp+=stats.norm.logpdf(x*100,mu,np.sqrt(var))
        logp-=logsumexp(logp)
        rows.append({"date":pd.Timestamp(date).date().isoformat(),"probabilite_agitee":float(np.exp(logp[ordre[-1]])),
                     "echantillon":"apprentissage" if pd.Timestamp(date)<=pd.Timestamp(fin_apprentissage) else "après apprentissage"})
    return {"ecarts_types_pct":np.sqrt(var[ordre]).tolist(),"probabilites":rows}


def analyser_dependance(rendements,fin_apprentissage,courbes=None,repetitions=49,graine=41):
    """Rendements décimaux indexés par séance. Courbes : date, échéance, prix, un seul marché."""
    data=pd.DataFrame(rendements).copy()
    data.index=pd.to_datetime(data.index);data=data.sort_index()
    if data.index.has_duplicates or data.columns.has_duplicates:
        raise ValueError("Dates et noms de marchés doivent être uniques.")
    fin=pd.Timestamp(fin_apprentissage); train=data.loc[:fin]
    out={"fin_apprentissage":fin.date().isoformat(),"acp_marches":_acp(train),"marges":{},"copules":[],
         "acp_courbe":{"motif":"Courbes par échéance non fournies."},"regimes":{},
         "limites":"Probabilités de chutes conjointes des innovations sous chaque quantile marginal de 5 %. Intervalles par blocs conditionnels aux marges déjà estimées, sans correction simultanée. Les probabilités de régime avant la coupure sont descriptives."}
    if courbes is not None:
        inp=pd.DataFrame(courbes)
        mat=maturites_constantes(inp[pd.to_datetime(inp.date)<=fin])
        out["acp_courbe"]=_acp(np.log(mat.reindex(train.index)).diff())
    z={}
    for col in train:
        diag,serie=_marge(train[col])
        out["marges"][str(col)]=diag
        if diag["valide"]: z[col]=serie
        out["regimes"][str(col)]=regimes_filtres(data[col],fin,graine)
    for a,b in combinations(train.columns,2):
        if a not in z or b not in z:
            out["copules"].append({"marches":[str(a),str(b)],"motif":"Diagnostic marginal insuffisant."})
            continue
        paire=pd.concat([z[a],z[b]],axis=1).dropna()
        if len(paire)<60:
            out["copules"].append({"marches":[str(a),str(b)],"motif":"Moins de 60 séances communes."})
            continue
        out["copules"].append({"marches":[str(a),str(b)],"n":len(paire),"estimations":copules(paire,repetitions=repetitions,graine=graine)})
    return out
