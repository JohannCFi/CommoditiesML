"""Options américaines sur terme, prime payée à l'achat ; taux composé en continu."""
from itertools import combinations
import math
import numpy as np
import pandas as pd
from scipy.optimize import brentq, least_squares
from scipy.special import ndtr


def _signe(sens):
    if sens not in {"achat", "vente"}:
        raise ValueError("Le sens doit être achat ou vente.")
    return 1 if sens == "achat" else -1


def _entrees(terme, exercice, duree, taux, volatilite):
    if not np.all(np.isfinite([terme, exercice, duree, taux, volatilite])):
        raise ValueError("Paramètre non fini.")
    if min(terme, exercice) <= 0 or min(duree, volatilite) < 0:
        raise ValueError("Prix strictement positifs, durée et volatilité positives ou nulles requis.")


# Black (1976) : formule européenne sur terme, utilisée comme référence.
def prix_noir76(terme, exercice, duree, taux, volatilite, sens="achat"):
    """Approximation européenne de Black (1976), en unités de cotation du terme."""
    _entrees(terme, exercice, duree, taux, volatilite)
    signe = _signe(sens)
    actualisation = math.exp(-taux * duree)
    ecart = volatilite * math.sqrt(duree)
    if ecart == 0:
        return actualisation * max(signe * (terme - exercice), 0.0)
    d1 = math.log(terme / exercice) / ecart + ecart / 2
    return float(actualisation * signe * (terme * ndtr(signe*d1) - exercice * ndtr(signe*(d1-ecart))))


# Arbre binomial recombinant avec exercice anticipé (option américaine).
# p = 1/(1+u) rend le cours à terme martingale sous la mesure risque-neutre.
def _arbre(terme, exercice, duree, taux, volatilite, sens, pas, americain):
    _entrees(terme, exercice, duree, taux, volatilite)
    signe = _signe(sens)
    if not isinstance(pas, (int, np.integer)) or not 2 <= pas <= 4000:
        raise ValueError("Le nombre de pas doit être entier, entre 2 et 4 000.")
    if duree == 0 or volatilite == 0:
        p = prix_noir76(terme, exercice, duree, taux, volatilite, sens)
        return max(p, signe*(terme-exercice)) if americain else p, None
    dt = duree/pas
    h = volatilite*math.sqrt(dt)
    u = math.exp(h)
    proba = 1/(1+u)  # E[F(t+dt) | F(t)] = F(t)
    facteur = math.exp(-taux*dt)
    niveaux = terme * np.exp(h * (2*np.arange(pas+1)-pas))
    valeurs = np.maximum(signe*(niveaux-exercice), 0)
    delta = gamma = None
    for n in range(pas-1,-1,-1):
        if n == 1:
            ds = np.diff(niveaux)
            gamma = np.diff(np.diff(valeurs)/ds)[0] / ((niveaux[-1]-niveaux[0])/2)
        if n == 0:
            delta = (valeurs[1]-valeurs[0])/(niveaux[1]-niveaux[0])
        valeurs = facteur*((1-proba)*valeurs[:-1] + proba*valeurs[1:])
        niveaux = niveaux[:-1]*u
        if americain:
            valeurs = np.maximum(valeurs, signe*(niveaux-exercice))
    return float(valeurs[0]), (float(delta),float(gamma))


def prix_arbre(terme, exercice, duree, taux, volatilite, sens="achat", pas=201, americain=True):
    return _arbre(terme,exercice,duree,taux,volatilite,sens,pas,americain)[0]


# Inverse l'arbre : cherche la volatilité qui redonne la prime observée (Brent).
def volatilite_implicite(prime, terme, exercice, duree, taux, sens="achat", pas=201):
    if not np.isfinite(prime) or prime < 0 or duree <= 0:
        raise ValueError("Prime ou durée inexploitable.")
    def ecart(v):
        return prix_arbre(terme,exercice,duree,taux,v,sens,pas)-prime
    if ecart(0) >= -1e-8:
        raise ValueError("Prime sous la borne ou égale à la valeur intrinsèque ; volatilité non identifiable.")
    if ecart(5) < 0:
        raise ValueError("Volatilité hors intervalle de calcul (0 à 500 %).")
    return float(brentq(ecart,1e-8,5,xtol=1e-7))


def sensibilites(terme, exercice, duree, taux, volatilite, sens="achat", pas=201):
    p, dg = _arbre(terme,exercice,duree,taux,volatilite,sens,pas,True)
    if dg is None:
        raise ValueError("Sensibilités non définies à durée ou volatilité nulle.")
    def prix(t,r,v):
        return prix_arbre(terme,exercice,t,r,v,sens,pas)
    dv = min(.001,volatilite/2)
    jour = min(duree,1/365)
    return {"prime":p, "delta":dg[0], "gamma":dg[1],
            "vega_par_point":.01*(prix(duree,taux,volatilite+dv)-prix(duree,taux,volatilite-dv))/(2*dv),
            "theta_par_jour":(prix(duree-jour,taux,volatilite)-p)/(jour*365),
            "rho_par_point":.01*(prix(duree,taux+.0001,volatilite)-prix(duree,taux-.0001,volatilite))/.0002}


# SVI : variance totale w(k) = a + b (rho (k-m) + sqrt((k-m)^2 + s^2)),
# avec k = log(K/F).
def variance_svi(k, params):
    a,b,rho,m,s = params
    x=np.asarray(k)-m
    return a+b*(rho*x+np.sqrt(x*x+s*s))


def _ajuster_svi(k,variance):
    def resid(p):
        return variance_svi(k,p)-variance
    res=least_squares(resid,[max(np.min(variance)/2,1e-6),.02,0,0,.1],
                      bounds=([0,1e-8,-.999,-2,.001],[10,10,.999,2,5]),max_nfev=1000)
    return res.x if res.success else None


def _controle_courbe(exercices,prix,tolerance=1e-8):
    """Prix d'achats européens sur strikes croissants, y compris grille non régulière."""
    pentes=np.diff(prix)/np.diff(exercices)
    return {"croissances_indues":int(np.sum(pentes>tolerance)),
            "papillons_negatifs":int(np.sum(np.diff(pentes)<-tolerance))}


# Une séance de cotations : volatilités implicites, ajustement SVI, contrôles
# d'arbitrage puis densité risque-neutre (dérivée seconde du prix en K).
def bilan_chaine(chaine, taux, pas=121):
    """Une seule date. Les options sont explicitement associées au contrat livré."""
    df=pd.DataFrame(chaine).copy()
    obligatoires={"date","contrat","echeance_terme","echeance_option","terme","exercice","sens","prime"}
    if df.empty or not obligatoires <= set(df):
        raise ValueError("Date, contrat, échéances, cours du terme, exercice, sens et prime obligatoires.")
    for cle in ["date","echeance_terme","echeance_option"]:
        df[cle]=pd.to_datetime(df[cle])
    if df.date.nunique()!=1 or df[list(obligatoires)].isna().any().any():
        raise ValueError("Une chaîne complète d'une seule séance est requise.")
    if df.duplicated(["contrat","echeance_option","exercice","sens"]).any():
        raise ValueError("Cotations dupliquées pour un même contrat d'option.")
    if (df.echeance_terme<df.echeance_option).any() or (df.echeance_option<=df.date).any():
        raise ValueError("Échéances incompatibles à la date d'observation.")
    if df.groupby("contrat")[["terme","echeance_terme"]].nunique().gt(1).any().any():
        raise ValueError("Cours ou échéances du sous-jacent incompatibles.")
    photo={"date":df.date.iloc[0].date().isoformat(),"taux_hypothese":float(taux),
           "unite":"cent américain par boisseau","cotations":[],"echeances":[],
           "calendriers":[],"limites":"Règlements de fin de séance. Densité risque-neutre sous modèle européen équivalent, limitée aux exercices observés ; ce n’est pas une prévision réelle."}
    for (contrat,expiration),g in df.groupby(["contrat","echeance_option"]):
        f=float(g.terme.iloc[0]); t=(expiration-g.date.iloc[0]).days/365
        date=expiration.date().isoformat()
        valides=[]
        for ligne in g.itertuples():
            obs={"contrat":str(contrat),"echeance":date,"exercice":float(ligne.exercice),
                 "sens":ligne.sens,"prime":float(ligne.prime)}
            try:
                v=volatilite_implicite(obs["prime"],f,obs["exercice"],t,taux,ligne.sens,pas)
                obs["volatilite"]=v
                obs["sensibilites"]=sensibilites(f,obs["exercice"],t,taux,v,ligne.sens,pas)
                if (ligne.sens=="vente" and ligne.exercice<f) or (ligne.sens=="achat" and ligne.exercice>=f):
                    valides.append((float(ligne.exercice),v))
            except ValueError as exc:
                obs["motif"]=str(exc)
            photo["cotations"].append(obs)
        smile={"contrat":str(contrat),"echeance":date,"jours":round(t*365),"terme":f,"controles_primes":{}}
        for typ,sous in g.groupby("sens"):
            sous=sous.sort_values("exercice")
            pp=sous.prime.to_numpy()
            slopes=np.diff(pp)/np.diff(sous.exercice.to_numpy())
            smile["controles_primes"][typ]={"papillons_negatifs":int(np.sum(np.diff(slopes)<-1e-7)),
                                            "monotonies_incorrectes":int(np.sum(_signe(typ)*slopes>1e-7))}
        photo["echeances"].append(smile)
        if len(valides)<6:
            smile["motif"]="Moins de six exercices hors de la monnaie exploitables."
            continue
        exercices,vols=np.array(sorted(valides)).T
        k=np.log(exercices/f)
        params=_ajuster_svi(k,vols**2*t)
        if params is None:
            smile["motif"]="Ajustement SVI non convergé."
            continue
        smile["parametres_svi"]=params.tolist()
        smile["bornes_k"]=[float(k.min()),float(k.max())]
        smile["exercices"]=exercices.tolist()
        smile["volatilites"]=vols.tolist()
        if k.min()<=0<=k.max():
            vatm=float(math.sqrt(variance_svi(0,params)/t))
            smile["volatilite_a_la_monnaie"]=vatm
            smile["mouvement_implicite_approx"]=f*vatm*math.sqrt(t)
            smile["pente_volatilite"]=float((math.sqrt(variance_svi(.0001,params)/t)-math.sqrt(variance_svi(-.0001,params)/t))/.0002)
        ks=np.linspace(exercices.min(),exercices.max(),121)
        vs=np.sqrt(variance_svi(np.log(ks/f),params)/t)
        euro=np.array([prix_noir76(f,K,t,taux,v) for K,v in zip(ks,vs)])
        smile["controle_svi"]=_controle_courbe(ks,euro)
        if not any(smile["controle_svi"].values()):
            dens=np.diff(euro,2)/((ks[1]-ks[0])**2)*math.exp(taux*t)
            smile["densite"]={"exercices":ks[1:-1].tolist(),"densite":dens.tolist()}
    for g,d in combinations(photo["echeances"],2):
        if g["contrat"]!=d["contrat"] or "bornes_k" not in g or "bornes_k" not in d:
            continue
        lo=max(g["bornes_k"][0],d["bornes_k"][0]); hi=min(g["bornes_k"][1],d["bornes_k"][1])
        if hi<=lo: continue
        k=np.linspace(lo,hi,101)
        photo["calendriers"].append({"contrat":g["contrat"],"echeances":[g["echeance"],d["echeance"]],
            "points_en_infraction":int(np.sum(variance_svi(k,g["parametres_svi"])>variance_svi(k,d["parametres_svi"])+1e-8))})
    return photo


def strategie(jambes, terme, duree, taux, chocs_prix, chocs_volatilite, pas=121):
    """Jambes d'un même sous-jacent et d'une même échéance ; positions signées par boisseau."""
    if len({(j["contrat"],j["echeance"]) for j in jambes})!=1:
        raise ValueError("Une stratégie requiert un même terme et une même échéance.")
    def prix(j,f,v):
        return prix_arbre(f,j["exercice"],duree,taux,v,j["sens"],pas)
    grecs={}
    for j in jambes:
        for nom,val in sensibilites(terme,j["exercice"],duree,taux,j["volatilite"],j["sens"],pas).items():
            grecs[nom]=grecs.get(nom,0.0)+j["quantite"]*val
    scenarios=[]
    for dp in chocs_prix:
        f=terme*(1+dp)
        expiration=sum(j["quantite"]*(max(_signe(j["sens"])*(f-j["exercice"]),0)-j["prime"]) for j in jambes)
        for dv in chocs_volatilite:
            pnl=sum(j["quantite"]*(prix(j,f,j["volatilite"]+dv)-j["prime"]) for j in jambes)
            scenarios.append({"terme":f,"choc_volatilite":dv,"resultat_modele":pnl,"resultat_a_echeance":expiration})
    return {"sensibilites":grecs,"scenarios":scenarios}
