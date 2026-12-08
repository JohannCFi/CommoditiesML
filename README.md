# Étude du risque sur les matières premières

## Observatoire des grains

Dans le dossier du projet sous Windows, double-cliquer sur `ouvrir.cmd` (ou lancer `ouvrir_etude.cmd`). Le navigateur s’ouvre sur <http://127.0.0.1:8765>.
La nouvelle application française utilise une interface Next.js et une API FastAPI locale. La copie du Bureau contient l’interface compilée et les résultats enregistrés. Pour une installation neuve, utiliser Python 3.12 et Node.js avec npm ; le lanceur installe les versions Python figées et compile l’interface avec le verrou npm.

- `reconstruire.cmd` recalcule les résultats à partir des données locales. L’ancienne version reste servie jusqu’à la fin des calculs.
- `reconstruire.cmd --collecte` relit les rapports du manifeste USDA, les positions de la CFTC et la photographie d’options avant le calcul. Requiert les droits de consultation et une connexion. Les échantillons de cotations restent locaux.
- `.venv\Scripts\python.exe -m pytest -q tests` vérifie les calculs, les contrôles temporels, les pages et le calculateur. Les tests intégrés utilisent la dernière reconstruction.
- `ouvrir_prototype.cmd` ouvre l’ancien prototype Streamlit. Sa prévision de direction et ses intervalles ne sont pas utilisés par le nouvel observatoire.

Le dossier de soutenance se lit dans `docs/soutenance.html`. Le protocole, le journal de décisions et les méthodes détaillées sont dans `docs/`. Les observations réelles et les démonstrations ont des fichiers de résultats distincts. Aucune évaluation finale de 2027 n’a été effectuée.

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
