# Démarre le serveur local (api/serveur.py, port 8765) et ouvre le navigateur
# dès qu'une étude répond. Aucun calcul de modèle ici.
"""Ouvre le navigateur lorsque l’observatoire local est prêt."""
import json
import threading
import time
import urllib.request
import webbrowser

import uvicorn

URL = "http://127.0.0.1:8765"


def disponible():
    try:
        with urllib.request.urlopen(URL+"/api/etude/reel/mais",timeout=.8) as r:
            etude=json.load(r)
        return etude.get("matiere")=="mais" and "terme" in etude.get("pages",{})
    except (OSError,ValueError):
        return False


def ouvrir():
    for _ in range(60):
        if disponible():
            webbrowser.open(URL)
            return
        time.sleep(.25)


if __name__=="__main__":
    if disponible():
        webbrowser.open(URL)
    else:
        threading.Thread(target=ouvrir,daemon=True).start()
        uvicorn.run("api.serveur:app",host="127.0.0.1",port=8765)
