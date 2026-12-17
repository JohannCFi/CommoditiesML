"""Reproduit l'extrait local du bulletin final CME du 28 septembre 2026."""
import argparse
import csv
import hashlib
import io
from pathlib import Path
import re
import urllib.request

BULLETIN_DATE="2026-09-28"
BULLETIN_NUMERO=186
URL_BASE="https://webdoc.agsci.colostate.edu/koontz/Meeting-CLA/"
PIECES={
    "options":("Section56_Corn_Oat_RoughRice_Options.pdf","ddd07a638ab49922ac509a85528d526ccfc3603bb6c5164b825a0208c605bdbc"),
    "termes":("Section03_Agricultural_Futures.pdf","ce92c9134fd76bf53a97daa7a93dcca635f599af402bcaa436b746a022bec729"),
}


# Relit le bulletin CME vérifié par son empreinte ; refuse toute autre édition.
def extraire(pdf_options,pdf_termes):
    import pdfplumber
    for data,key in [(pdf_options,"options"),(pdf_termes,"termes")]:
        if hashlib.sha256(data).hexdigest()!=PIECES[key][1]:
            raise ValueError("Édition ou disposition différente du bulletin vérifié.")
    lignes=[]
    # Le terme ZCZ26 à 523'0, sa dernière séance et l'expiration de l'option
    # sont transcrits des tableaux du bulletin final, contrôlé par son empreinte.
    with pdfplumber.open(io.BytesIO(pdf_options)) as doc:
        for numero,sens in [(2,"achat"),(7,"vente")]:
            mots=doc.pages[numero].extract_words(x_tolerance=1,y_tolerance=1)
            debut=next(m["top"] for m in mots if m["text"]=="DEC26" and m["x0"]<32)
            fin=next((m["top"] for m in mots if m["top"]>debut and m["text"]=="TOTAL" and m["x0"]<32),1000)
            strikes=[m for m in mots if debut<m["top"]<fin and m["x0"]<32 and m["text"].isdigit()]
            for m in strikes:
                exercice=int(m["text"])
                if not 460<=exercice<=590 or exercice%5: continue
                ligne=[w for w in mots if abs(w["top"]-m["top"])<1.6]
                def valeur(zone):
                    return next(w["text"] for w in ligne if zone[0]<=w["x0"]<zone[1])
                reg=valeur((305,335))
                if not re.fullmatch(r"\d*[0-7]",reg):
                    raise ValueError("Convention de prime non reconnue.")
                prime=int(reg)//10+(int(reg)%10)/8
                lignes.append(dict(date=BULLETIN_DATE,contrat="ZCZ26",echeance_terme="2026-12-14",
                    echeance_option="2026-11-20",terme=523.0,exercice=exercice,sens=sens,prime=prime,
                    delta_absolu_bulletin=float(valeur((378,398)))))
    points={(l["sens"],l["exercice"]):l["prime"] for l in lignes}
    if len(points)!=54 or points["achat",520]!=19.625 or points["vente",520]!=16.625:
        raise ValueError("Échec du rapprochement des lignes de prix.")
    return lignes


def reconstruire(sortie,pdf_options=None,pdf_termes=None):
    pieces=[]
    for local,key in [(pdf_options,"options"),(pdf_termes,"termes")]:
        if local:
            pieces.append(Path(local).read_bytes())
        else:
            with urllib.request.urlopen(URL_BASE+PIECES[key][0],timeout=30) as rep:
                pieces.append(rep.read())
    lignes=extraire(*pieces)
    sortie=Path(sortie);sortie.parent.mkdir(parents=True,exist_ok=True)
    with sortie.open("w",encoding="utf-8",newline="") as fh:
        out=csv.DictWriter(fh,fieldnames=lignes[0]);out.writeheader();out.writerows(lignes)
    return len(lignes)


if __name__=="__main__":
    pars=argparse.ArgumentParser(description=__doc__)
    pars.add_argument("--sortie",default="donnees_locales/options_mais.csv")
    pars.add_argument("--pdf-options");pars.add_argument("--pdf-termes")
    args=pars.parse_args()
    print(reconstruire(args.sortie,args.pdf_options,args.pdf_termes),"cotations contrôlées.")
