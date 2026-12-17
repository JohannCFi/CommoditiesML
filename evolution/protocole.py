"""Périmètre du développement et règles de disponibilité des publications."""
import pandas as pd

RESERVE_DEBUT = pd.Timestamp("2027-01-01")
RESERVE_FIN = pd.Timestamp("2027-12-31")
RELEVE = pd.Timestamp("2026-12-08")
GRAINE = 20261208


# Garde-fou central : toute l'année 2027 est réservée à UNE évaluation finale.
# Le code de développement refuse d'ouvrir des données de cette période.
def developpement(table, borne=RELEVE):
    borne = pd.Timestamp(borne)
    if borne >= RESERVE_DEBUT:
        raise ValueError("Le traitement de développement ne peut pas ouvrir la réserve 2027.")
    dates = pd.to_datetime(table["date"], errors="raise")
    return table.loc[dates <= borne].copy()


def premieres_seances(publications, reglements):
    """Horodatages avec fuseau ; première clôture strictement après la première diffusion."""
    horloge = pd.DatetimeIndex(reglements)
    if horloge.tz is None or not horloge.is_monotonic_increasing or not horloge.is_unique:
        raise ValueError("Fournir des clôtures horodatées, ordonnées et distinctes.")
    premiere = publications.loc[publications["premiere_diffusion"].eq(True)].copy()
    dates = premiere["publication"].dropna().map(pd.Timestamp)
    if any(v.tzinfo is None for v in dates):
        raise ValueError("Une publication doit préciser son fuseau.")
    premiere = premiere.loc[dates.index].copy()
    positions = horloge.searchsorted(pd.DatetimeIndex(pd.to_datetime(dates, utc=True)), side="right")
    valides = positions < len(horloge)
    premiere = premiere.loc[valides].copy()
    premiere["premiere_cloture_utilisable"] = horloge.take(positions[valides])
    return premiere
