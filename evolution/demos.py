"""Marchés fictifs destinés exclusivement à la démonstration et aux tests."""
import numpy as np
import pandas as pd

from .marches import MOIS_LIVRAISON, calendrier
from .protocole import GRAINE


# Marché FICTIF (volatilité de type GARCH, choc commun) : permet de tester les
# modèles quand les données réelles ne le permettent pas. Graine fixe.
def construire(graine=GRAINE):
    rng = np.random.default_rng(graine)
    seances = calendrier("2018-01-02", "2022-12-30")
    commun = rng.normal(size=len(seances))
    lignes = []
    for rang, (matiere, mois) in enumerate(MOIS_LIVRAISON.items()):
        choc = .45 * commun + np.sqrt(1 - .45**2) * rng.normal(size=len(seances))
        saison = 1 + .18 * np.sin(2 * np.pi * seances.dayofyear.to_numpy() / 365.25)
        variance, rendements = .00016, []
        for alea, coef in zip(choc, saison):
            r = np.sqrt(variance) * coef * alea
            rendements.append(r)
            variance = .000008 + .08 * r*r + .87 * variance
        niveau = [470, 560, 1050][rang] * np.exp(np.cumsum(rendements))
        for contrat in pd.period_range("2018-01", "2024-06", freq="M"):
            if contrat.month not in mois:
                continue
            jours = (contrat.start_time - seances).days.to_numpy()
            valide = (jours > 0) & (jours <= 460)
            if not valide.any():
                continue
            cout = .025 * jours[valide] / 365 + .013 * np.sin(contrat.month * np.pi / 6)
            p = niveau[valide] * np.exp(cout + np.cumsum(rng.normal(0,.0007,valide.sum())))
            lignes.append(pd.DataFrame({"date":seances[valide], "matiere":matiere, "contrat":str(contrat),
                "reglement":p, "volume":rng.poisson(3000, valide.sum()), "interet_ouvert":rng.poisson(40000, valide.sum()),
                "source":"Générateur pédagogique", "publication":pd.NaT}))
    return pd.concat(lignes, ignore_index=True)
