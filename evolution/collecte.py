"""Extraction locale des règlements nommés du rapport USDA AMS 2850."""
import argparse
import csv
import hashlib
import io
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from functools import partial
from html import unescape
from pathlib import Path
from urllib.parse import urlencode, urljoin
from urllib.request import Request, urlopen

from pypdf import PdfReader

ORIGINE = "https://esmis.nal.usda.gov"
INDEX = ORIGINE + "/publication/iowa-daily-grain-bids"
COLONNES = ["date", "date_rapport", "publication", "version", "matiere", "contrat",
            "reglement", "volume", "interet_ouvert", "source", "empreinte_sha256"]
MATIERES = {"Corn": "mais", "Wheat": "ble", "Soybeans": "soja"}
MOIS = {s: i for i, s in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), 1)}


def telecharger(url):
    for essai in range(3):
        try:
            with urlopen(Request(url, headers={"User-Agent": "CommoditiesML-recherche/1.0"}), timeout=20) as reponse:
                return reponse.read()
        except OSError:
            if essai == 2:
                raise
            time.sleep(1 + essai)


def recenser(page):
    contenu = telecharger(f"{INDEX}?page={page}").decode("utf-8")
    entrees = []
    for ligne in re.findall(r"<tr[^>]*>(.*?)</tr>", contenu, re.S):
        date = re.search(r'datetime="(\d{4}-\d{2}-\d{2})', ligne)
        document = re.search(r'href="([^"]+/AMS_2850\.PDF)"', ligne, re.I)
        if date and document:
            entrees.append((date[1], urljoin(ORIGINE, unescape(document[1]))))
    return entrees


# Lit la première page d'un rapport USDA AMS (PDF) et en extrait les règlements
# CBOT par échéance. L'empreinte SHA-256 permet de tracer chaque valeur.
def extraire(pdf, jour_rapport, url):
    if not pdf.startswith(b"%PDF"):
        raise ValueError("Le serveur a renvoyé un document qui n'est pas un PDF.")
    lecteur = PdfReader(io.BytesIO(pdf))
    contenu = lecteur.pages[0].extract_text() or ""
    def analyser(texte):
        date = re.search(r"Closing\s+Settlement\s+Prices[^\n]*?as of\s+(\d+/\d+/\d{4})", texte, re.I)
        if date is None:
            return []
        jour = datetime.strptime(date[1], "%m/%d/%Y").date().isoformat()
        if jour > jour_rapport:
            raise ValueError("Séance postérieure à la date du rapport.")
        valeurs = []
        empreinte = hashlib.sha256(pdf).hexdigest()
        version = "corrigé" if re.search(r"\bcorrect(ed|ion)\b", texte, re.I) else "finale" if re.search(r"\bfinal\b", texte, re.I) else "non précisée"
        for matiere, cellules in re.findall(r"^\s*CBOT\s+(Corn|Soybeans|Wheat)\s+([^\n]+)", texte, re.M):
            for prix, mois, annee in re.findall(r"([\d.,]+)\s*\(([A-Za-z]{3})\s+(\d{2})\)", cellules):
                valeurs.append({"date": jour, "date_rapport": jour_rapport, "publication": "",
                                "version": version, "matiere": MATIERES[matiere],
                                "contrat": f"20{annee}-{MOIS[mois.title()]:02d}", "reglement": float(prix.replace(",", "")),
                                "volume": "", "interet_ouvert": "", "source": url, "empreinte_sha256": empreinte})
        return valeurs
    lignes = analyser(contenu)
    if len(lignes) < 3:
        lignes = analyser(lecteur.pages[0].extract_text(extraction_mode="layout"))
    if not lignes:
        raise ValueError("Règlements CBOT datés absents ou mise en page inconnue.")
    return lignes


def ecrire(path, noms, lignes):
    temp = path.with_suffix(".tmp")
    with temp.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=noms)
        writer.writeheader()
        writer.writerows(lignes)
    os.replace(temp, path)


def relever(entree, cache):
    jour, url = entree
    cle = hashlib.sha256(url.encode()).hexdigest()[:16]
    chemin = cache / f"{jour}_{cle}.pdf"
    try:
        if not chemin.exists():
            corps = telecharger(url)
            if not corps.startswith(b"%PDF"):
                raise ValueError("Fichier reçu non PDF.")
            chemin.write_bytes(corps)
        return extraire(chemin.read_bytes(), jour, url), None
    except Exception as exc:
        return [], {"date_rapport": jour, "url": url, "motif": str(exc)}


# La première observation rencontrée pour (date, matière, échéance) est gardée :
# une correction publiée plus tard ne doit pas réécrire le passé.
def reconstruire(sortie, cache, pages=83, debut="2022-05-01"):
    sortie.mkdir(parents=True, exist_ok=True)
    cache.mkdir(parents=True, exist_ok=True)
    manifeste = sortie / "sources_reglements.csv"
    if manifeste.exists():
        with manifeste.open(encoding="utf-8") as f:
            entrees = [(e["date_rapport"], e["url"]) for e in csv.DictReader(f)]
    else:
        with ThreadPoolExecutor(4) as pool:
            entrees = sorted({e for page in pool.map(recenser, range(pages)) for e in page if e[0] >= debut})
        ecrire(manifeste, ["date_rapport", "url"], (dict(date_rapport=d, url=u) for d, u in entrees))
    lignes = {}
    erreurs = []
    # Les observations corrigées ultérieurement ne doivent pas remplacer la première version disponible.
    # Le premier PDF archivé peut déjà être révisé : aucune heure de publication n'est inventée.
    with ThreadPoolExecutor(6) as pool:
        for i, (resultats, erreur) in enumerate(pool.map(partial(relever, cache=cache), entrees), 1):
            for row in resultats:
                identite = row["date"], row["matiere"], row["contrat"]
                lignes.setdefault(identite, row)
            if erreur:
                erreurs.append(erreur)
            if i % 50 == 0:
                print(f"{i}/{len(entrees)} rapports ; {len(lignes)} règlements ; {len(erreurs)} non exploités.", flush=True)
    if not lignes:
        raise ValueError("Aucun règlement extrait. Voir les sources et les droits d'accès.")
    ecrire(sortie / "reglements.csv", COLONNES, [lignes[k] for k in sorted(lignes)])
    ecrire(sortie / "rapports_non_exploites.csv", ["date_rapport", "url", "motif"], erreurs)
    return len(lignes), len(erreurs)


def collecter_positions(sortie):
    """Positions hebdomadaires désagrégées sur contrats à terme, tous mois agrégés."""
    url = "https://publicreporting.cftc.gov/resource/72hh-3qpy.csv"
    codes = {"002602": "mais", "001602": "ble", "005602": "soja"}
    champs = ["cftc_contract_market_code", "market_and_exchange_names", "report_date_as_yyyy_mm_dd",
              "open_interest_all", "m_money_positions_long_all", "m_money_positions_short_all"]
    params = {"$select": ",".join(champs), "$limit": 5000,
              "$where": "cftc_contract_market_code IN ('002602','001602','005602') "
                        "AND report_date_as_yyyy_mm_dd BETWEEN '2022-05-01T00:00:00' AND '2025-08-25T00:00:00'",
              "$order": "report_date_as_yyyy_mm_dd,cftc_contract_market_code"}
    lien = url + "?" + urlencode(params)
    lignes = list(csv.DictReader(io.StringIO(telecharger(lien).decode("utf-8-sig"))))
    if not lignes or len(lignes) >= params["$limit"]:
        raise ValueError("Échantillon CFTC vide ou potentiellement tronqué.")
    enregistrements = []
    for r in lignes:
        code = r[champs[0]]
        enregistrements.append({"reference": r[champs[2]][:10], "publication": "", "matiere": codes[code],
                                "marche": r[champs[1]], "code": code, "interet_ouvert": int(r[champs[3]]),
                                "longues": int(r[champs[4]]), "courtes": int(r[champs[5]])})
    ecrire(sortie / "positions.csv", list(enregistrements[0]), enregistrements)
    (sortie / "source_positions.txt").write_text(lien + "\n", encoding="utf-8")
    return len(enregistrements)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sortie", type=Path, default=Path("echantillons"))
    p.add_argument("--cache", type=Path, default=Path("donnees_locales/rapports_ams"))
    p.add_argument("--pages", type=int, default=83)
    p.add_argument("--debut", default="2022-05-01")
    args = p.parse_args()
    print(reconstruire(args.sortie, args.cache, args.pages, args.debut))
    print(f"{collecter_positions(args.sortie)} observations hebdomadaires de positions.")
