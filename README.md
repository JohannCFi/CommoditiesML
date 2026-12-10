# Étude du risque sur les matières premières

## Observatoire des grains

Dans le dossier du projet sous Windows, double-cliquer sur `ouvrir.cmd` (ou lancer `ouvrir_etude.cmd`). Le navigateur s’ouvre sur <http://127.0.0.1:8765>.
La nouvelle application française utilise une interface Next.js et une API FastAPI locale. La copie du Bureau contient l’interface compilée et les résultats enregistrés. Pour une installation neuve, utiliser Python 3.12 ou 3.13 et Node.js avec npm ; le lanceur installe les versions Python figées et compile l’interface avec le verrou npm.

- `reconstruire.cmd` recalcule les résultats à partir des données locales. L’ancienne version reste servie jusqu’à la fin des calculs.
- `reconstruire.cmd --collecte` relit les rapports du manifeste USDA, les positions de la CFTC et la photographie d’options avant le calcul. Requiert les droits de consultation et une connexion. Les échantillons de cotations restent locaux.
- `.venv\Scripts\python.exe -m pytest -q tests` vérifie les calculs, les contrôles temporels, les pages et le calculateur. Les tests intégrés utilisent la dernière reconstruction et sont ignorés tant qu’aucune reconstruction n’existe. Si `.venv` a été créé pour l’ancien prototype, installer d’abord `requirements-etude.txt` (ou lancer `ouvrir_etude.cmd`).
- `ouvrir_prototype.cmd` ouvre l’ancien prototype Streamlit. Sa prévision de direction et ses intervalles ne sont pas utilisés par le nouvel observatoire.

Le dossier de soutenance se lit dans `docs/soutenance.html`. Le protocole, le journal de décisions et les méthodes détaillées sont dans `docs/`. Les observations réelles et les démonstrations ont des fichiers de résultats distincts. Aucune évaluation finale de 2027 n’a été effectuée.

## Limites connues

- L’archive publique des rapports USDA AMS 2850 (ESMIS) s’arrête au 25 août 2025. Les règlements réels couvrent donc le 2 mai 2022 au 25 août 2025, et non toute la période de développement close le 8 décembre 2026. La photographie d’options du 28 septembre 2026 est postérieure à cette série.
- Les heures de première diffusion des règlements ne sont pas attestées : les comparaisons prédictives (volatilité, risque) ne sont calculées que sur la démonstration synthétique. Les pages réelles sont descriptives.
- `reglements.csv` n’est pas versionné (droits de diffusion des cotations). Sur une copie neuve, la reconstruction exige `--collecte` et une connexion.

## Structure

Observatoire (application actuelle)
- evolution/collecte.py, importer_options.py  collecte USDA AMS, CFTC et bulletin d’options CME
- evolution/marches.py     contrat actif, rendements intra-contrat, roulements, courbe
- evolution/previsions.py  volatilité (historique, GARCH, HAR, boosting de gradient LightGBM) et risque (VaR, ES), tests
- evolution/dependance.py  ACP, marges ARMA-GARCH, copules, régimes
- evolution/options.py     arbre américain, volatilité implicite, SVI, stratégies
- evolution/recherche.py   reconstruction hors ligne des résultats -> resultats_locaux/
- api/                     mise en forme des pages, serveur FastAPI, dossier de soutenance
- web/                     interface Next.js

Ancien prototype Streamlit (non utilisé par l’observatoire)
- gci/                     données Yahoo et ERA5, features, Ridge + LightGBM, walk-forward -> outputs/results.pkl
- dashboard.py, views/     pages Streamlit
