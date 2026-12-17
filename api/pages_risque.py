# Mise en forme des pages volatilité et risque (ou message d'indisponibilité).
"""Mise en forme française des résultats déjà calculés des phases volatilité et risque."""
import math


def _n(valeur, decimales=3):
    if valeur is None or not math.isfinite(valeur):
        return "—"
    return f"{valeur:,.{decimales}f}".replace(",", " ").replace(".", ",")


def _pct(valeur, decimales=2):
    return _n(100*valeur,decimales)+" %" if valeur is not None else "—"


def _date(iso):
    return "/".join(iso[:10].split("-")[::-1]) if iso else "inconnue"


def _fiche(titre, conclusion, indicateurs, *, graphiques=None, tableaux=None, paragraphes=None, notes=None):
    return dict(titre=titre,conclusion=conclusion,indicateurs=indicateurs,graphiques=graphiques or [],
                tableaux=tableaux or [],paragraphes=paragraphes or [],notes=notes or [])


def _table(titre,colonnes,lignes,note=""):
    return dict(titre=titre,colonnes=colonnes,lignes=lignes,note=note)


def _courbe(titre,courbes,unite,lecture,formule,limite,source,actualise,demo):
    return dict(titre=titre,unite=unite,axe="Fin de fenêtre" if not demo else "Date de prévision",
                date=True,courbes=courbes,lecture=lecture,formule=formule,limite=limite,
                source=source,actualise=actualise,demo=demo)


def _indisponibles(resultat,descriptif):
    raison=" ".join(resultat.get("avertissements",[])) or "Les premières versions datées des règlements sont indisponibles."
    commun={"Évaluation finale 2027":"Fermée","Modèles vérifiés sur le marché":"0"}
    tests=_fiche("Évaluations historiques",
                 "Aucun modèle prédictif n’a été évalué sur ces observations avec une disponibilité historique vérifiée.",
                 commun,notes=[raison,"Les règlements publiés après la séance peuvent servir à décrire des mouvements passés. La première version et sa date de publication doivent être établies pour valider des prévisions."])
    if not descriptif or not descriptif.get("volatilite"):
        return {"tests":tests,**{cle:_fiche(titre,"L’historique admissible est insuffisant pour produire ce résultat.",commun,notes=[raison])
                                 for cle,titre in [("volatilite","Volatilité"),("risque","Risque de marché")]}}
    v=descriptif["volatilite"]
    dernier=v[-1]
    source=descriptif["source"]
    graphique=_courbe("Comment la volatilité observée sur vingt séances a-t-elle évolué ?",
                     [dict(nom="Volatilité réalisée",x=[r["fin"] for r in v],y=[100*r["volatilite"] for r in v])],
                     "% sur vingt séances","Chaque point se place à la fin de vingt séances sur le même contrat. Une valeur élevée traduit des mouvements plus amples dans cette fenêtre.",
                     r"\sqrt{\sum_{j=1}^{20}\ln^2(P_j/P_{j-1})}",
                     "La somme de carrés est un indicateur bruité. Deux fenêtres voisines partagent jusqu’à dix-neuf rendements. Les fenêtres avec une séance manquante ou un roulement sont exclues.",
                     source,descriptif["derniere_date"],False)
    vol=_fiche("Volatilité",f"Sur la dernière fenêtre complète, la volatilité réalisée atteint {_pct(dernier['volatilite'])} sur vingt séances.",
               {"Fin de fenêtre":_date(dernier["fin"]),"Échéance":dernier["contrat"],"Fenêtres complètes":str(len(v)),
                "Volatilité observée":_pct(dernier["volatilite"])},graphiques=[graphique],
               notes=["Calcul descriptif effectué après observation des règlements. "+raison])
    q=descriptif["risque"]
    a=next(l for l in q if l["position"]=="Acheteuse")
    vd=next(l for l in q if l["position"]=="Vendeuse")
    t=_table("Comment les pertes historiques diffèrent-elles selon la position ?",
             ["Position","Seuil de perte à 95 %","Seuil de perte à 99 %","Perte moyenne dans les pires 2,5 %","Fenêtres"],
             [[l["position"],_pct(l["var95"]),_pct(l["var99"]),_pct(l["es975"]),str(l["observations"])] for l in q],
             "Pertes logarithmiques sur cinq séances, mesurées a posteriori. Le seuil empirique utilise le premier quantile atteignant le niveau indiqué.")
    risque=_fiche("Risque de marché",f"Sur les pires 2,5 % des fenêtres de cinq séances, la perte moyenne observée atteint {_pct(a['es975'])} en position acheteuse et {_pct(vd['es975'])} en position vendeuse.",
                  {"Période observée":_date(descriptif["debut_risque"])+" – "+_date(descriptif["fin_risque"]),
                   "Fenêtres de cinq séances":str(a["observations"]),"Seuil à 99 % · achat":_pct(a["var99"])},
                  tableaux=[t],notes=["Les fenêtres se recouvrent. Aucune valeur p et aucun taux de réussite prédictive ne peuvent être déduits de ces chiffres.",
                                       "Source : "+source+". "+raison])
    return {"volatilite":vol,"risque":risque,"tests":tests}


def construire_pages(resultat, *, demo, descriptif=None):
    """Transforme la sortie d'analyser() ; descriptif est decrire(...)[matiere]."""
    resultat=resultat or {}
    if resultat.get("source")=="synthetique" and not demo:
        raise ValueError("Des résultats synthétiques doivent être affichés en démonstration.")
    v=resultat.get("volatilite",{});r=resultat.get("risque",{})
    pages=_indisponibles(resultat,descriptif)
    marque="DONNÉES SYNTHÉTIQUES · " if demo else ""
    source="Générateur pédagogique de rendements saisonniers" if demo else "Règlements par contrat et versions datées"
    if v.get("comparaison"):
        n=v["observations_communes"];meilleur=v["meilleur"];autre=v["deuxieme"];p=v["p_ajustee_contre_deuxieme"]
        jugement=("l’effectif ou la variabilité ne permet pas de tester cet écart" if p is None else
                  "l’écart est significatif après correction des dix comparaisons" if p<.05 else
                  "l’écart avec le deuxième modèle reste non significatif après correction")
        resume=f"{marque}« {meilleur} » obtient la plus petite perte moyenne, devant « {autre} » ; {jugement}."
        perf=_table("Quel modèle minimise l’erreur de prévision de la variance ?",
                    ["Modèle","Perte QLIKE","Écart au HAR saisonnier","Valeur p ajustée","Prévisions au plancher","Séances comparées"],
                    [[l["modele"],_n(l["qlike"]),_n(l["ecart_reference"]),_n(l["p_ajustee"]),
                      str(l["previsions_au_plancher"]),str(l["observations"])] for l in v["comparaison"]],
                    "Une perte plus petite est préférable. L’écart et la valeur p de cette table comparent le modèle au HAR saisonnier ; quatre comparaisons corrigées par Holm.")
        hor=v["serie"];dates=[l["date"] for l in hor]
        courbes=[dict(nom=nom,x=dates,y=[100*math.sqrt(l[k]) for l in hor]) for nom,k in [("Réalisée","observe"),(meilleur,meilleur)]]
        note="Le classement utilise la variance. Pour rendre l’axe lisible, le graphique en montre la racine carrée, exprimée en pourcentage sur vingt séances."
        graphique=_courbe("Les amplitudes prévues suivent-elles les mouvements réalisés ?",courbes,"% sur vingt séances",
                           note,r"V_{t,20}=\sum_{j=1}^{20}r_{t+j}^2", "La cible est une approximation bruitée de la variance latente. La courbe observée n’est connue que vingt séances après sa date de prévision.",
                           source,resultat["fin_developpement"],demo)
        saison=_table("Comment la perte varie-t-elle selon les années et les saisons ?",["Découpage","Période","Modèle","Perte QLIKE","Séances"],
                     [[l["type"],l["periode"],l["modele"],_n(l["qlike"]),str(l["observations"])] for l in v["periodes"]],
                     "Hiver = décembre à février. Ce découpage utilise la date de prévision. Il décrit l’hétérogénéité sans nouveau test d’hypothèse.")
        pages["volatilite"]=_fiche("Volatilité",resume,{"Modèle en tête":meilleur,"Gain sur le deuxième":_n(v["gain_sur_deuxieme"]),
                                   "Valeur p ajustée contre le deuxième":_n(p),"Séances communes":str(n)},
                                   graphiques=[graphique],tableaux=[perf,saison],notes=resultat["avertissements"])
    if not r.get("controles"):
        return pages
    fin=r["derniere_evaluation"];checks=r["controles"]
    lignes=[[l["position"],l["modele"],_pct(l["var95"]),_pct(l["var99"]),_pct(l["es975"]),_pct(l["perte"])] for l in fin]
    t=_table("Quels seuils de perte les modèles estimaient-ils lors de la dernière évaluation ?",
             ["Position","Modèle","Seuil à 95 %","Seuil à 99 %","Perte moyenne au-delà de 97,5 %","Perte constatée"],lignes,
             "Chaque ligne porte sur un horizon de cinq séances et une unité de position. Une perte porte un signe positif.")
    a=[l for l in fin if l["position"]=="Acheteuse"]
    pages["risque"]=_fiche("Risque de marché",f"{marque}Les trois méthodes estiment, pour la position acheteuse, un seuil de perte à 99 % compris entre {_pct(min(l['var99'] for l in a))} et {_pct(max(l['var99'] for l in a))}.",
                            {"Date de la prévision":_date(a[0]["date"]),"Horizon":"5 séances","Positions étudiées":"2",
                             "Méthodes comparées":"3"},tableaux=[t],notes=resultat["avertissements"])
    n99=[l for l in checks if l["niveau"]==.99]
    plus=min(l["attendus"] for l in n99);moins=max(l["attendus"] for l in n99)
    texte=(f"Chaque décalage n’attend que {_n(plus,1)} à {_n(moins,1)} dépassements à 99 % ; la puissance est faible."
           if moins<10 else f"Le nombre de dépassements à 99 % attendu par décalage va de {_n(plus,1)} à {_n(moins,1)}.")
    tableaux=[]
    for cote in ("Acheteuse","Vendeuse"):
        for niveau in (.95,.99,.975):
            selection=[l for l in checks if l["position"]==cote and l["niveau"]==niveau]
            colonnes=["Méthode","Départ","Fenêtres","Attendus","Observés"]
            if niveau==.975:
                colonnes+=["Statistique Z₂","Valeur p simulée","Valeur p ajustée"]
                colonnes_ligne=lambda l:[_n(l["statistique_as"]),_n(l["p_acerbi_szekely"]),_n(l["p_acerbi_szekely_ajustee"])]
            else:
                colonnes+=["Kupiec · p","Indépendance · p","Couverture conditionnelle · p","Couverture conditionnelle · p ajustée"]
                colonnes_ligne=lambda l:[_n(l["p_kupiec"]),_n(l["p_christoffersen_independance"]),
                                         _n(l["p_christoffersen_conditionnelle"]),_n(l["p_christoffersen_conditionnelle_ajustee"])]
            lignes=[[l["modele"],str(l["decalage"]),str(l["observations"]),_n(l["attendus"],2),str(l["observes"]),
                     *colonnes_ligne(l)] for l in selection]
            tableaux.append(_table(f"Position {cote.lower()} · niveau {_pct(niveau,1)}",colonnes,lignes,
                                   "Les cinq départs décalent la première séance. Un tiret indique un test non identifiable. Les valeurs p sont simulées, puis ajustées par famille de 30 comparaisons lorsqu’indiqué."))
    if v.get("comparaisons_par_paires"):
        tableaux.append(_table("Les écarts de perte entre les modèles de variance sont-ils significatifs ?",
                                ["Premier modèle","Second modèle","Écart premier moins second","Valeur p brute","Valeur p ajustée"],
                                [[l["premier"],l["second"],_n(l["ecart"]),_n(l["p_brute"]),_n(l["p_ajustee"])] for l in v["comparaisons_par_paires"]],
                                "Comparaison de Diebold–Mariano, covariance avec dix-neuf retards pondérés, correction de petit échantillon et correction de Holm pour dix paires."))
    pages["tests"]=_fiche("Évaluations historiques",marque+texte,{"Décalages non chevauchants":"5",
                          "Tirages par test":str(r["simulations"]),"Réserve finale 2027":"Fermée"},
                          tableaux=tableaux,notes=["Le test de Kupiec évalue la fréquence ; les tests de Christoffersen l’indépendance puis sa combinaison avec la fréquence. Le test d’Acerbi–Székely compare aussi la gravité moyenne des dépassements.",
                          "Le test de déficit moyen simule les réalisations extrêmes à partir de la courbe de quantiles annoncée, interpolée dans la queue. Les périodes d’un même décalage sont disjointes."])
    return pages
