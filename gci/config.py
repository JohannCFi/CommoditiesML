# PROTOTYPE (non utilisé par l'application actuelle).
# Il prévoit le rendement log à 5 jours à partir des prix, de la macro et de la
# météo. Ce fichier rassemble tous les réglages de l'expérience.
"""Configuration globale du prototype Global Commodity Intelligence."""

START = "2010-01-01"
HORIZON = 5            # horizon de prédiction (jours ouvrés) : rendement log P(t+h)/P(t)
MIN_TRAIN = 756        # ~3 ans avant la première prédiction out-of-sample
RETRAIN_STEP = 126     # ré-estimation tous les ~6 mois (walk-forward, fenêtre expansive)
WEATHER_LAG = 1        # décalage de sécurité (jours ouvrés) sur les features météo
COST_BPS = 2.0         # coût de transaction par unité de turnover (bps)
TARGET_VOL = 0.10      # volatilité annuelle cible de la stratégie

# Univers : ticker Yahoo (futures continus) + régions météo pertinentes
COMMODITIES = {
    "WTI Crude":        dict(ticker="CL=F", regions=["Gulf of Mexico"]),
    "Brent Crude":      dict(ticker="BZ=F", regions=["North Sea"]),
    "Natural Gas (HH)": dict(ticker="NG=F", regions=["US Northeast", "Texas"]),
    "Wheat":            dict(ticker="ZW=F", regions=["Kansas"]),
    "Corn":             dict(ticker="ZC=F", regions=["Iowa"]),
    "Soybeans":         dict(ticker="ZS=F", regions=["Iowa", "Mato Grosso"]),
    "Copper":           dict(ticker="HG=F", regions=["Chile Andes"]),
}

# Régions météo (lat, lon)
REGIONS = {
    "Gulf of Mexico": (27.0, -90.0),
    "North Sea":      (58.0, 1.5),
    "US Northeast":   (40.7, -74.0),
    "Texas":          (31.0, -97.0),
    "Kansas":         (38.5, -98.0),
    "Iowa":           (41.9, -93.6),
    "Mato Grosso":    (-12.6, -56.1),
    "Chile Andes":    (-32.8, -70.1),
}

# Macro / marché (Yahoo)
MACRO = {"DXY": "DX-Y.NYB", "US10Y": "^TNX", "SPX": "^GSPC", "VIX": "^VIX"}

WEATHER_VARS = ["temperature_2m_mean", "precipitation_sum", "wind_speed_10m_max"]
