@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  python -m venv .venv || exit /b 1
)
".venv\Scripts\python.exe" -c "import fastapi,statsmodels,arch,hmmlearn,pandas_market_calendars,pdfplumber" 2>nul || ".venv\Scripts\python.exe" -m pip install -r requirements-etude.txt || exit /b 1
if not exist "web\out\index.html" (
  pushd web
  call npm ci || exit /b 1
  call npm run build || exit /b 1
  popd
)
if not exist "resultats_locaux\version.json" (
  if exist "echantillons\reglements.csv" (
    ".venv\Scripts\python.exe" reconstruire_etude.py || exit /b 1
  ) else (
    ".venv\Scripts\python.exe" reconstruire_etude.py --collecte || exit /b 1
  )
)
echo Ouvrir http://127.0.0.1:8765 dans un navigateur.
".venv\Scripts\python.exe" lancer_etude.py
