# Global Commodity Intelligence — prototype

Météo + macro + prix -> modèles ML (walk-forward) -> prévision de rendement à 5 jours -> dashboard.

## Lancer
    pip install -r requirements.txt
    python run_pipeline.py --source auto        # réel (yfinance + Open-Meteo) sinon fallback synthétique
    streamlit run dashboard.py

`--source real` échoue si le réseau est indisponible ; `--source synthetic` force la démo
(effets météo PLANTÉS : valide la plomberie, pas une conclusion économique).

## Structure
- gci/config.py    univers, régions météo, hyper-paramètres globaux
- gci/data.py      yfinance, Open-Meteo (ERA5), générateur synthétique
- gci/features.py  features par modalité (price / macro / calendar / weather), anti look-ahead
- gci/models.py    Ridge + LightGBM (+ quantiles), walk-forward avec embargo, backtest, bootstrap ΔIC
- gci/pipeline.py  orchestration -> outputs/results.pkl
- dashboard.py     point d'entrée Streamlit (navigation)
- views/synthese.py   page manager : fiabilité, fourchettes de prix, détail par matière
- views/technique.py  page analyste : métriques, tests, backtest, méthodologie

## Pistes d'extension (cf. cahier des charges)
AIS maritime, stocks EIA/USDA, COT, term structure (spreads calendaires), prévisions météo point-in-time
(à la place d'ERA5), tests de significativité avec correction de tests multiples, PostgreSQL.
