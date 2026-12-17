# Point d'entrée de l'application actuelle. Chaîne hors ligne :
#   1. (option --collecte) rapports USDA AMS, positions CFTC, options CME
#   2. evolution/recherche.py : calculs scientifiques -> JSON
#   3. api/assembler.py : mise en forme des pages ; api/soutenance.py : dossier
# Chaque exécution écrit dans un dossier neuf : l'ancienne version reste servie
# tant que la nouvelle n'est pas complète.
"""Une reconstruction complète des analyses ; la collecte en ligne est facultative."""
import argparse
from pathlib import Path
from uuid import uuid4

from api.assembler import assembler
from api.soutenance import generer
from evolution.collecte import reconstruire, collecter_positions
from evolution.importer_options import reconstruire as importer_options
from evolution.recherche import calculer

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--collecte",action="store_true",help="Relire les rapports du manifeste auprès de leurs archives publiques.")
    args=p.parse_args()
    racine=Path(__file__).resolve().parent
    if args.collecte:
        e=racine/"echantillons"
        reconstruire(e,racine/"donnees_locales"/"rapports_ams")
        collecter_positions(e)
        try:
            importer_options(racine/"donnees_locales"/"options_mais.csv")
        except (OSError, ValueError) as exc:
            print(f"Chaîne d’options non mise à jour ({exc}). La page options utilisera la copie locale si elle existe.",flush=True)
    dossier=racine/"resultats_locaux"/uuid4().hex
    calculer(racine,dossier)
    assembler(dossier)
    generer(dossier)
    print("Les résultats de développement sont prêts. Réserve 2027 fermée.")
