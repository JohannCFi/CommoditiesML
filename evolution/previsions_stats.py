"""Statistiques de comparaison chronologique et de contrôle des pertes extrêmes."""
import numpy as np
from scipy.special import xlogy
from scipy.stats import t as student


# Perte log(v) + y/v : compare la variance prévue v à la variance observée y.
def qlike(y, v):
    """QLIKE à une constante dépendante de l'observation près, définie même si y=0."""
    v = np.maximum(1e-12, v)
    return np.log(v) + y / v


# Deux modèles diffèrent-ils vraiment ? Les fenêtres se chevauchent, donc les
# pertes sont autocorrélées : variance HAC (Bartlett) et correction de Harvey,
# Leybourne et Newbold.
def diebold_mariano(dates, pertes, horizon=20):
    """Différence de pertes ; chaque retard HAC est mesuré en vraies séances."""
    d = np.asarray(pertes, float)
    t = np.asarray(dates, int)
    n = len(d)
    if n < max(3 * horizon, 30):
        return None
    centrees = dict(zip(t, d - d.mean()))
    somme = sum(x*x for x in centrees.values())
    for k in range(1, horizon):
        poids = 1 - k / horizon
        somme += 2 * poids * sum(x * centrees.get(i-k, 0.) for i, x in centrees.items())
    if somme <= 1e-20:
        return None
    correction = np.sqrt((n + 1 - 2*horizon + horizon*(horizon-1)/n) / n)
    statistique = correction * d.mean() * n / np.sqrt(somme)
    return float(2 * student.sf(abs(statistique), n-1))


# Correction des tests multiples (contrôle du risque de faux positif global).
def holm(valeurs, nombre_prevu=None):
    """Correction de Holm ; les comparaisons non calculables comptent dans la famille."""
    valides = sorted((p, i) for i, p in enumerate(valeurs) if p is not None)
    m = nombre_prevu or len(valeurs)
    sorties = [None] * len(valeurs)
    maximum = 0.
    for j, (p, i) in enumerate(valides):
        maximum = max(maximum, (m-j)*p)
        sorties[i] = min(1., maximum)
    return sorties


def _ll(succes, n, probabilite):
    return xlogy(succes, probabilite) + xlogy(n-succes, 1-probabilite)


def _frequence(k, n):
    return np.divide(k, n, out=np.zeros_like(np.asarray(k), dtype=float), where=np.asarray(n)>0)


def _couverture(indic, proba, suite):
    """Les transitions sans observations contiguës sont exclues."""
    n = indic.shape[1]
    k = indic.sum(axis=1)
    kupiec = 2 * (_ll(k, n, k/n) - _ll(k, n, proba))
    a = indic[:, :-1][:, suite]
    b = indic[:, 1:][:, suite]
    n1, n0 = a.sum(axis=1), a.shape[1]-a.sum(axis=1)
    n01, n11 = ((~a)&b).sum(axis=1), (a&b).sum(axis=1)
    li = _ll(n01+n11, n0+n1, _frequence(n01+n11, n0+n1))
    lc = _ll(n01, n0, _frequence(n01,n0))+_ll(n11,n1,_frequence(n11,n1))
    indep = np.maximum(0.,2*(lc-li))
    return kupiec, indep, (n1>0)&(n0>0)


NIVEAUX = np.array([.95, .975, .98, .985, .99, .995, 1.])
QUEUE = NIVEAUX[1:]


def es_grille(quantiles):
    """Intégrale trapézoïdale de la fonction quantile linéaire par morceaux."""
    return np.sum((quantiles[..., 1:] + quantiles[..., :-1]) * np.diff(QUEUE) / 2, axis=-1) / .025


# Contrôles de la VaR (Kupiec : fréquence ; Christoffersen : indépendance) et de
# l'ES (Z2 d'Acerbi-Székely), avec p-valeurs obtenues par simulation.
def controles(pertes, quantiles, seances, repetitions, rng):
    """Test AS inconditionnel Z2. Sous H0, U uniforme iid ; la queue est celle prévue."""
    pertes = np.asarray(pertes)
    q = np.asarray(quantiles)
    n = len(pertes)
    if n == 0:
        return []
    suite = np.diff(seances) == 5
    lignes = []
    for niveau, colonne in ((.95, 0), (.99, 4)):
        dep = pertes > q[:, colonne]
        obs = _couverture(dep[None, :], 1-niveau, suite)
        # Simulation par blocs pour limiter la mémoire sur les longs historiques.
        comparaisons = np.zeros(3, dtype=int)
        for i in range(0, repetitions, 200):
            tirage = rng.random((min(200,repetitions-i), n)) < 1-niveau
            k, ind, _ = _couverture(tirage, 1-niveau, suite)
            for j, (valeur, sims) in enumerate(zip((obs[0][0], obs[1][0], obs[0][0]+obs[1][0]), (k, ind, k+ind))):
                comparaisons[j] += (sims >= valeur-1e-12).sum()
        p = (1+comparaisons)/(1+repetitions)
        identifiable = bool(obs[2][0])
        lignes.append(dict(test="Valeur en risque", niveau=niveau, observations=n, attendus=float(n*(1-niveau)),
                           observes=int(dep.sum()), p_kupiec=float(p[0]),
                           p_christoffersen_independance=float(p[1]) if identifiable else None,
                           p_christoffersen_conditionnelle=float(p[2]) if identifiable else None,
                           puissance_faible=bool(n*(1-niveau)<10)))
    queue = q[:,1:]
    es = es_grille(queue)
    dep = pertes > queue[:,0]
    p_as = score = None
    if np.isfinite(es).all() and (es>0).all() and np.all(queue[:,-1] > queue[:,0]):
        score = float(1-np.mean(pertes*dep/es)/.025)
        extremes = 0
        for start in range(0,repetitions,200):
            u = rng.random((min(200,repetitions-start),n))
            position = np.clip(np.searchsorted(QUEUE,u)-1,0,len(QUEUE)-2)
            fraction = np.maximum(0,u-QUEUE[position])/np.diff(QUEUE)[position]
            jours = np.arange(n)
            simulees = queue[jours,position] + fraction*(queue[jours,position+1]-queue[jours,position])
            z = 1-np.mean(np.where(u>.975, simulees/es, 0.),axis=1)/.025
            extremes += (z <= score+1e-12).sum()
        p_as = float((1+extremes)/(1+repetitions))
    lignes.append(dict(test="Déficit moyen en queue", niveau=.975, observations=n, attendus=n*.025,
                       observes=int(dep.sum()), statistique_as=score, p_acerbi_szekely=p_as,
                       puissance_faible=bool(n*.025<10)))
    return lignes
