# Génère le dossier HTML imprimable à partir des résultats d'une version.
"""Générer le dossier français imprimable à partir d'une version de résultats hors ligne."""
import argparse
import json
from html import escape
from pathlib import Path

from .lecture import JURY

RACINE = Path(__file__).resolve().parents[1]
MATIERES = {"mais": "Maïs", "ble": "Blé tendre", "soja": "Soja"}

STYLE = """
:root{color-scheme:light;--encre:#172e30;--muted:#415b5c;--ligne:#bfd3c9;--fond:#f5f6ef;--vert:#135c4c;--jaune:#efce6e;--terre:#855125}
*{box-sizing:border-box}body{margin:0;background:#e6ebe7;color:var(--encre);font-family:Calibri,Arial,sans-serif;line-height:1.45}
main{max-width:940px;margin:28px auto}section{padding:42px 54px;margin-bottom:20px;background:#fff;border-top:5px solid var(--vert)}
h1,h2{font-family:Georgia,serif;letter-spacing:-.03em;line-height:1.05;font-weight:normal}h1{font-size:clamp(2.6rem,6vw,4.4rem);max-width:15ch;margin:18px 0 16px}
h2{font-size:2.62rem;margin:10px 0 18px}h3{font-size:1.06rem;margin:20px 0 6px}p{margin:7px 0}.sur{color:var(--vert);font-size:.77rem;letter-spacing:.13em;text-transform:uppercase;font-weight:bold}
.chapeau{font-size:1.22rem;color:#243b3a;max-width:75ch}.couverture{background:#f9f8ef}.encart{padding:11px 15px;border-left:4px solid var(--vert);background:var(--fond);margin:12px 0}
.demo{border-left-color:var(--terre);background:#faf1e1}.source{font-size:.84rem;color:var(--muted);margin:10px 0 0}.source a{color:var(--vert);text-decoration-thickness:1px}
table{border-collapse:collapse;width:100%;margin:7px 0 12px;font-size:.94rem}th,td{text-align:left;vertical-align:top;padding:7px 8px;border-bottom:1px solid var(--ligne)}th{background:#e5eee8;color:#164a3e}tbody tr:nth-child(even){background:#f7f9f6}
.grille{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin:20px 0}.mesure{padding:12px 13px;border-top:3px solid var(--vert);background:#fff}.mesure strong{display:block;font:normal 1.65rem Georgia,serif;color:#114b40}.mesure span{font-size:.9rem}
.jury{border-top:1px solid var(--ligne);margin-top:19px;padding-top:1px}.jury h3{margin-top:10px}.jury ol{padding-left:23px;margin:5px 0}.jury li{margin:2px 0}
a{color:var(--vert)}nav{display:flex;flex-wrap:wrap;gap:4px 14px;margin-top:12px}.aide{font-size:.92rem;color:var(--muted)}footer{margin-top:16px;border-top:1px solid var(--ligne);padding-top:8px;font-size:.79rem;color:var(--muted)}
@media(max-width:680px){main{margin:0}section{padding:24px 16px}h2{font-size:2rem}.grille{grid-template-columns:1fr}table{font-size:.8rem}td,th{padding:5px}.chapeau{font-size:1.08rem}}
@page{size:A4;margin:13mm 15mm}
@media print{body{background:white;font-size:10pt;line-height:1.32}main{max-width:none;margin:0}section{padding:5mm 1mm 0;margin:0;border-top:2pt solid #135c4c;break-before:page}section:first-child{break-before:auto}h1{font-size:37pt;margin:5mm 0}h2{font-size:27pt;margin:3mm 0 4mm}h3{font-size:11.2pt;margin:3.5mm 0 1.5mm}p{margin:1.5mm 0}.chapeau{font-size:12pt}.grille{margin:4mm 0}.encart{margin:2.5mm 0;padding:2mm 3mm}.sur{font-size:8pt}table{font-size:9pt;margin:1.5mm 0 2mm}th,td{padding:1.4mm 2mm}.jury{margin-top:3mm}.jury li{margin:.5mm 0}.source,.aide{font-size:8.5pt}footer{margin-top:2mm;font-size:8pt}section,table,tr,.jury,.encart{break-inside:avoid}a{text-decoration:none}nav{display:none}*{-webkit-print-color-adjust:exact;print-color-adjust:exact}}
"""


def h(valeur):
    return escape(str(valeur), quote=True)


def tableau(titres, lignes):
    entete = "".join(f"<th scope='col'>{h(t)}</th>" for t in titres)
    corps = "".join("<tr>" + "".join(f"<td>{h(v)}</td>" for v in ligne) + "</tr>" for ligne in lignes)
    return f"<table><thead><tr>{entete}</tr></thead><tbody>{corps}</tbody></table>"


def blocs(titre, contenu):
    return f"<h3>{h(titre)}</h3>{contenu}"


def texte(s):
    return f"<p>{h(s)}</p>"


def choix(methode, hypothese, alternative):
    return "<div class='encart'>" + texte("Choix de travail — " + methode) + texte("Hypothèse — " + hypothese) + texte("Alternative — " + alternative) + "</div>"


def sources(paires):
    return "<p class='source'>Sources : " + " · ".join(f'<a href="{h(u)}">{h(t)}</a>' for t, u in paires) + "</p>"


def phase(numero, titre, intro, contenu):
    questions = next(v for k, v in JURY.items() if k.split(" ", 1)[0] == str(numero))
    if len(questions) != 5:
        raise ValueError(f"Cinq questions attendues pour la phase {numero}.")
    jury = "<div class='jury'><h3>Questions du jury</h3><ol>" + "".join(f"<li>{h(q)}</li>" for q in questions) + "</ol></div>"
    return f"<section id='phase-{numero}'><div class='sur'>Phase {numero} · Soutenance</div><h2>{h(titre)}</h2><p class='chapeau'>{h(intro)}</p>{contenu}{jury}</section>"


def chantier(dossier):
    if (dossier / "version.json").is_file():
        version = json.loads((dossier / "version.json").read_text("utf-8"))["version"]
        dossier = dossier / version
    resultats = {}
    for mode in ("reel", "demo"):
        resultats[mode] = {}
        for mat in MATIERES:
            path = dossier / f"{mode}-{mat}.json"
            doc = json.loads(path.read_text("utf-8"))
            if doc["matiere"] != mat or doc["mode"] != mode:
                raise ValueError(f"Identité de l’édition incohérente dans {path}.")
            resultats[mode][mat] = doc["pages"]
    return resultats


def indic(page, cle):
    return page.get("indicateurs", {}).get(cle, "Indisponible")


def table(page, mot):
    return next((t for t in page.get("tableaux", []) if mot in t["titre"].casefold()), {"colonnes":[],"lignes":[]})


def donner(page, mot, colonnes=None, limite=None):
    t = table(page, mot)
    if not t["lignes"]:
        return texte("Données insuffisantes pour cette comparaison.")
    idx = colonnes or list(range(len(t["colonnes"])))
    return tableau([t["colonnes"][i] for i in idx], ([v[i] for i in idx] for v in t["lignes"][:limite]))


def rediger(resultats):
    reel, demo = resultats["reel"], resultats["demo"]
    m, d = reel["mais"], demo["mais"]
    ed = indic(m["volatilite"], "Fin de fenêtre")
    titres = ["Faisabilité", "Contrats à terme", "Volatilité", "Risque de marché", "Dépendance et régimes", "Options sur maïs"]
    nav = "<nav aria-label='Sommaire'>" + "".join(f"<a href='#phase-{i}'>{h(t)}</a>" for i,t in enumerate(titres)) + "</nav>"
    cartes = "".join(f"<div class='mesure'><strong>{h(v)}</strong><span>{h(lib)}</span></div>" for v, lib in
                     [(indic(m["synthese"], "Séances observées"), "séances observées pour le maïs"),
                      (indic(m["volatilite"], "Volatilité observée"), "volatilité réalisée sur vingt séances, fenêtre terminée le " + ed),
                      (indic(m["tests"], "Modèles vérifiés sur le marché"), "modèles dont la prévision a été évaluée avec une disponibilité des données vérifiée")])
    cover = ("<section class='couverture'><div class='sur'>Dossier de soutenance · Recherche appliquée</div>"
             "<h1>Mesurer le risque des céréales</h1><p class='chapeau'>Les règlements par contrat permettent de décrire les fluctuations du maïs, du blé et du soja. L’archive seule ne permet pas de démontrer qu’un modèle aurait prévu ces variations en temps réel.</p>"
             f"<div class='grille'>{cartes}</div>" + blocs("Ce que montrent les trois marchés", tableau(
                 ["Matière", "Dernière fenêtre de 20 séances", "Volatilité réalisée", "Fenêtres complètes"],
                 [[nom, indic(reel[k]["volatilite"],"Fin de fenêtre"), indic(reel[k]["volatilite"],"Volatilité observée"), indic(reel[k]["volatilite"],"Fenêtres complètes")] for k,nom in MATIERES.items()]))
             + texte("Les fenêtres se terminent parfois à des dates différentes. La racine de la somme des vingt rendements au carré mesure une dispersion réalisée sur l’horizon, sans annualisation.")
             + blocs("La décision pour le projet", texte("Conserver les analyses descriptives et l’instantané d’options daté. Avant toute affirmation prédictive sur le marché, documenter les premières versions, leur diffusion effective et les règlements qui leur succèdent. La démonstration sur données synthétiques sert à examiner les calculs et leurs échecs."))
             + nav + "<footer>Outil pédagogique de recherche. Les exemples n’ont pas vocation à guider une transaction.</footer></section>")

    p0 = phase(0, titres[0], "La question passe du sens de variation des prix à l’amplitude des fluctuations et aux pertes possibles.",
        tableau(["Source", "Usage démontré", "Limite à défendre"], [
            ["USDA AMS", "Règlements étiquetés par échéance", "Heure de première publication et versions initiales non attestées."],
            ["CFTC", "Positions hebdomadaires des gérants, tous mois agrégés", "Date de référence antérieure à la publication."],
            ["USDA, rapports de production et de bilan", "Éditions datées sur le maïs", "Reprises et corrections à distinguer du premier chiffre annoncé."],
            ["Météorologie ERA5", "Description historique des conditions de culture", "Réanalyses différées et révisées, exclues des tests de prévision."],
            ["Bulletin CME", "Contrats à terme et options de la même séance", "Un instantané ne mesure aucune évolution de la surface."]])
        + blocs("Les choix hérités", texte("Retenir la séparation entre acquisition, calcul et affichage. Retirer des conclusions de recherche les raccords de contrats Yahoo, la météo datée trop tôt et les bandes de prix insuffisamment couvertes. Une démonstration synthétique est explicitement sélectionnée."))
        + choix("Réserver l’année 2027 pour une seule évaluation après sa clôture.", "Les anciennes analyses ont déjà consulté des données jusqu’en décembre 2026 ; celles-ci sont disponibles pour le développement.", "Collecter prospectivement une nouvelle période datée si 2027 se révèle contaminée ou incomplète.")
        + sources([("Archives USDA", "https://esmis.nal.usda.gov/publication/iowa-daily-grain-bids"), ("Système de rapports CFTC", "https://publicreporting.cftc.gov/"), ("Réanalyse ERA5", "https://confluence.ecmwf.int/pages/viewpage.action?pageId=85402030")]))

    roule = table(m["terme"],"changements d’échéance")
    trois = tableau(["Séance", "Changement", "Rendement logarithmique du nouveau contrat"], [[row[0],row[1],row[-1]+" %"] for row in roule["lignes"][:3]])
    p1 = phase(1, titres[1], m["terme"]["conclusion"],
        blocs("Trois changements contrôlés dans six éditions quotidiennes", trois)
        + texte("Comparer le règlement du nouveau contrat au règlement de ce même contrat la veille. Le saut de prix entre les deux échéances reflète leur différence de livraison. L’inclure dans un rendement gonflerait ou réduirait artificiellement le risque.")
        + choix("Suivre la première échéance dont le mois de livraison est postérieur au mois courant.", "Le calendrier des mois cotés est connu à l’avance. Chaque règlement doit exister sur deux séances consécutives.", "Basculer selon le volume de la veille le jour où l’activité du contrat suivant devient supérieure. Cette règle exige une archive fiable de volumes par échéance.")
        + blocs("Qualité des observations", donner(m["terme"],"contrôles de qualité"))
        + sources([("Rapport Iowa 2850", "https://mymarketnews.ams.usda.gov/viewReport/2850"), ("Caractéristiques des grains au CBOT", "https://www.cmegroup.com/trading/agricultural/files/grain-and-oilseed-futures-options-fact-card.pdf")]))

    classements = tableau(["Matière", "Premier sur données synthétiques", "Gain sur le deuxième", "Valeur p ajustée", "Séances"], [
        [nom, indic(demo[k]["volatilite"],"Modèle en tête"), indic(demo[k]["volatilite"],"Gain sur le deuxième"), indic(demo[k]["volatilite"],"Valeur p ajustée contre le deuxième"), indic(demo[k]["volatilite"],"Séances communes")] for k,nom in MATIERES.items()])
    p2 = phase(2, titres[2], m["volatilite"]["conclusion"] + " Cette mesure historique ne valide pas un modèle de prévision.",
        texte("La cible additionne les carrés des vingt prochains rendements logarithmiques du même contrat. C’est une approximation bruitée de la variance latente. La référence historique, GARCH(1,1), HAR, HAR saisonnier et le boosting de gradient (LightGBM) sont ajustés sur le passé et comparés aux mêmes dates.")
        + blocs("Données synthétiques · comparaison des pertes QLIKE", classements)
        + texte(d["volatilite"]["conclusion"])
        + choix("Prendre le HAR saisonnier comme référence principale et comparer toutes les méthodes au même horizon.", "Les moyennes de rendements au carré à un, cinq et vingt-deux jours et le cycle annuel résument une partie de la dynamique.", "Commencer par la somme historique des derniers carrés, facile à dériver. GARCH ajoute une persistance paramétrique ; le boosting de gradient, de la même famille que XGBoost, enchaîne des arbres qui corrigent les erreurs des précédents et autorise des effets non linéaires.")
        + texte("QLIKE vaut log(v) + y/v pour la variance prévue v et la variance observée y. Des prévisions proches de zéro peuvent fortement dégrader la moyenne. La comparaison de Diebold–Mariano corrige le chevauchement sur 19 retards, puis tient compte de la petite taille de l’échantillon et de la multiplicité avec Holm.")
        + sources([("Comparaison de prévisions et correction en petit échantillon", "https://doi.org/10.1016/S0169-2070(96)00719-4")]))

    t99 = table(d["tests"], "acheteuse · niveau 99")
    cinq = t99["lignes"][:5]
    risques = [[nom, *table(reel[k]["risque"], "pertes historiques")["lignes"][0][2:5]] for k,nom in MATIERES.items() if table(reel[k]["risque"],"pertes historiques")["lignes"]]
    p3 = phase(3, titres[3], m["risque"]["conclusion"],
        blocs("Pertes observées sur cinq séances · position acheteuse", tableau(["Marché","Seuil à 99 %","Perte moyenne dans les pires 2,5 %","Fenêtres"], risques))
        + texte("La valeur en risque est un quantile de la distribution des pertes. La perte extrême moyenne décrit leur gravité au-delà du niveau choisi. Les seuils de la table proviennent de fenêtres historiques qui se chevauchent.")
        + blocs("Données synthétiques · première méthode, cinq départs à 99 %", tableau(
            ["Méthode", "Départ", "Fenêtres", "Attendus", "Observés"], [row[:5] for row in cinq]))
        + choix("Comparer simulations historique et historique filtrée, puis régression quantile.", "La méthode filtrée suppose que les innovations standardisées restent représentatives. La régression ordonne les quantiles et intègre la queue pour estimer la perte extrême.", "La simulation historique brute est plus facile à expliquer mais réagit plus lentement aux changements de volatilité.")
        + texte("Kupiec teste la fréquence des dépassements, Christoffersen leur indépendance et Acerbi–Székely leur gravité. À 99 %, dix années n’apportent qu’environ cinq dépassements attendus par décalage. Un test non significatif a donc peu de force probante.")
        + sources([("Contrôle de la perte extrême moyenne", "https://www.msci.com/research-and-insights/paper/research-insight-backtesting-expected-shortfall-december-2014")]))

    dp = m["dependance"]
    proba = table(dp, "probabilité que deux innovations")
    pair = next((row[0] for row in proba["lignes"] if len(row)>3),None)
    por = [[v[1],v[2],v[3]] for v in proba["lignes"] if v[0]==pair and len(v)>3]
    p4 = phase(4, titres[4], dp["conclusion"] + " Les résultats décrivent les données archivées.",
        texte(f"La première composante des marchés explique {indic(dp,'Variance de la première composante')} de la variance sur {indic(dp,'Séances communes de l’analyse en composantes principales')} séances communes. Les courbes à 30, 60, 90 et 180 jours sont interpolées uniquement entre échéances disponibles.")
        + blocs("Une baisse conjointe sous le quantile de 5 % de chaque innovation" + (f" · {pair}" if pair else ""),tableau(["Copule", "Probabilité estimée", "Intervalle à 95 %"], por) if por else texte("Aucune estimation éligible sur cette paire."))
        + choix("Ajuster des marges ARMA(1,1)–GARCH(1,1), puis cinq copules sur les résidus standardisés après diagnostic.", "Les résidus et leurs carrés ne doivent plus présenter d’autocorrélation marquée. L’intervalle dépend des marges choisies.", "Comparer à la fréquence conjointe empirique et à la copule gaussienne, qui ne crée pas de dépendance de queue asymptotique.")
        + texte("La copule de Student peut relier les deux queues. Clayton et Gumbel de survie représentent une queue basse ; Gumbel ordinaire privilégie la queue haute. Les probabilités de régime sont filtrées à la date considérée. Une probabilité lissée utiliserait les observations suivantes.")
        + sources([("Données et conditions de marché", "https://esmis.nal.usda.gov/publication/iowa-daily-grain-bids")]))

    opt = m.get("options",{})
    p5 = phase(5,titres[5],opt.get("conclusion","Aucune chaîne d’options validée dans cette édition."),
        tableau(["Mesure calculée","Résultat sur la photographie du marché"],[(k,v) for k,v in opt.get("indicateurs",{}).items() if k!="Prix du terme"])
        + blocs("Lecture des contrôles de forme", donner(opt,"prix respectent"))
        + choix("Inverser le prix d’un arbre américain sur le terme livré et ajuster une courbe SVI par échéance.", "Chaque option est associée à son propre sous-jacent. Le taux de 3 % est illustratif ; le modèle de la photographie utilise 121 pas et une durée en jours réels sur 365.", "Black-76 fournit une référence européenne en l’absence d’exercice anticipé. Conserver les volatilités par exercice si l’ajustement du sourire est instable.")
        + texte("La convexité se contrôle pour une échéance. Le test calendaire exige plusieurs échéances sur un même terme. La densité extraite d’une courbe de prix européens représente une mesure risque-neutre, conditionnelle au modèle. Une seule photographie ne permet pas d’étudier les variations de surface ni une fréquence réelle de chute.")
        + sources([("Bulletin des options, section 56", "https://webdoc.agsci.colostate.edu/koontz/Meeting-CLA/Section56_Corn_Oat_RoughRice_Options.pdf"),("Règlement CBOT, chapitre 10A", "https://www.cmegroup.com/rulebook/CBOT/I/10A.pdf")]))
    return ("<!doctype html><html lang='fr'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width, initial-scale=1'>"
            "<title>Mesurer le risque des céréales · Dossier de soutenance</title><style>" + STYLE + "</style></head><body><main>"
            + "".join([cover,p0,p1,p2,p3,p4,p5]) + "</main></body></html>")


def generer(dossier):
    sortie = RACINE / "docs" / "soutenance.html"
    sortie.parent.mkdir(exist_ok=True, parents=True)
    sortie.write_text(rediger(chantier(Path(dossier))), encoding="utf-8")
    return sortie


if __name__ == "__main__":
    parseur = argparse.ArgumentParser(description=__doc__)
    parseur.add_argument("dossier_resultats", type=Path, help="Dossier contenant version.json ou les six fiches calculées.")
    print(generer(parseur.parse_args().dossier_resultats))
