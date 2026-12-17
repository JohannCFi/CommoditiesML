# Mise en forme des pages dépendance (ACP, copules, régimes) et options.
"""Mise en forme de résultats enregistrés, sans ajustement de modèle."""
import pandas as pd

from evolution.importer_options import BULLETIN_NUMERO


NOMS={"mais":"maïs","ble":"blé","soja":"soja"}


def _n(val,dec=1):
    return format(float(val),f",.{dec}f").replace(","," ").replace(".",",") if val is not None else "indisponible"


def _pc(val):
    return _n(val*100)+" %" if val is not None else "indisponible"


def _table(titre,colonnes,lignes,note=""):
    return {"titre":titre,"colonnes":colonnes,"lignes":lignes,"note":note}


def _graphe(titre,unite,axe,courbes,lecture,formule,limite,source,actualise,demo,date=False):
    return dict(titre=titre,unite=unite,axe=axe,courbes=courbes,lecture=lecture,formule=formule,
                limite=limite,source=source,actualise=str(actualise),demo=bool(demo),date=date)


def page_dependance(resultat,matiere,demo,date):
    result=resultat or {}
    source="Démonstration synthétique" if demo else result.get("origine","Rapports historiques USDA AMS")
    mat=NOMS.get(matiere,str(matiere))
    acp=result.get("acp_marches",{})
    courbe=result.get("courbes_par_matiere",{}).get(matiere,result.get("acp_courbe",{}))
    r=result.get("regimes",{}).get(matiere,{})
    ps=r.get("probabilites",[])
    paire=[p for p in result.get("copules",[]) if matiere in p["marches"]]
    estimees=[p for p in paire if p.get("estimations")]
    nombre=len(estimees)
    autres="un autre marché" if nombre==1 else f"{nombre} autres marchés"
    conclusion=(f"Les diagnostics autorisent la comparaison des risques de baisse du {mat} avec "
                f"{autres} sur la période étudiée." if estimees else
                f"Les données et les diagnostics disponibles ne permettent pas de chiffrer une baisse conjointe fiable pour le {mat}.")
    fiche={"titre":"Dépendance et régimes","conclusion":conclusion,
           "indicateurs":{"Séances communes de l’analyse en composantes principales":str(acp.get("n",0)),
               "Variance de la première composante":_pc(acp.get("variance_expliquee",[None])[0]),
               "Paires exploitables":str(len(estimees)),"Fin de l’ajustement":result.get("fin_apprentissage","indisponible")},
           "graphiques":[],"tableaux":[],"paragraphes":[],
           "notes":["Analyse rétrospective. Les heures de première publication des rapports n’ont pas été établies. La période finale de 2027 est réservée.",
                    "Les marges ARMA-GARCH utilisent leur plus long segment de séances consécutives. Les deux tests d’autocorrélation (résidus et carrés) ont chacun un seuil de 2,5 %."]}
    if "variance_expliquee" in acp:
        rows=[]
        for label,p in [("Marchés",acp),("Courbe du "+mat,courbe)]:
            for i,v in enumerate(p.get("variance_expliquee",[])):
                rows.append([label,str(i+1),_pc(v),str(p["n"])])
        fiche["tableaux"].append(_table("Quelle part de la variation chaque composante explique-t-elle ?",
                     ["Analyse","Composante","Part expliquée","Séances"],rows,
                     "Courbe interpolée à 30, 60, 90 et 180 jours, sans extrapolation. Analyse des variations logarithmiques standardisées sur la partie d’apprentissage."))
    if ps:
        fiche["graphiques"].append(_graphe("Quelle est la probabilité filtrée d’un régime agité ?","%","Séance",
              [{"nom":"Régime agité","x":[i["date"] for i in ps],"y":[round(i["probabilite_agitee"]*100,3) for i in ps]}],
              "Une valeur proche de 100 % signifie que le modèle à deux états privilégie le régime de variance élevée à cette date.",
              r"p_t(j)\propto f_j(r_t)\sum_i p_{t-1}(i)P_{ij}",
              "Les observations après la date d’ajustement ne servent qu’au filtrage ; avant cette date, la courbe est descriptive.",source,date,demo,True))
    marges=[]
    for nom,m in result.get("marges",{}).items():
        marges.append([NOMS.get(nom,nom),str(m.get("n","—")),_n(m.get("p_residus"),3),
                       _n(m.get("p_carres"),3),m.get("motif","—")])
    if marges:
        fiche["tableaux"].append(_table("Les marges laissent-elles une dépendance temporelle ?",
                          ["Marché","Séances","Probabilité, résidus","Probabilité, carrés","Diagnostic"],marges))
    rs=[]
    for p in paire:
        lib=" / ".join(NOMS.get(x,x) for x in p["marches"])
        if not p.get("estimations"):
            rs.append([lib,"—","—","—",p.get("motif","Données insuffisantes.")])
        for e in p.get("estimations",[]):
            ic=e.get("ic_95")
            rs.append([lib,e["famille"],_pc(e.get("risque_conjoint")),
                       " à ".join(_pc(a) for a in ic) if ic else "indisponible",e.get("queue",e.get("motif"))])
    if rs:
        fiche["tableaux"].append(_table("Quelle est la probabilité que deux innovations passent sous leur seuil de 5 % ?",
                     ["Marchés","Copule","Baisse conjointe","Intervalle à 95 %","Queue captée ou motif"],rs,
                     "Rééchantillonnage par blocs, conditionnel aux marges déjà estimées. Une copule de Gumbel ordinaire a une dépendance extrême dans la queue haute."))
    return fiche


def page_options(bilan,chaine,demo):
    b=bilan or {}; df=pd.DataFrame(chaine); expirations=b.get("echeances",[])
    vide={"titre":"Options sur maïs","conclusion":"Aucune chaîne vérifiée n’est disponible pour cette séance.",
          "indicateurs":{},"graphiques":[],"tableaux":[]}
    if not expirations or df.empty:return vide
    e=expirations[0]; con=e["contrat"]; expiration=e["echeance"]; jour=b["date"]
    df=df.loc[(df.contrat==con)&(df.echeance_option.astype(str).str[:10]==expiration)]
    if df.empty:return vide
    ratio=e.get("volatilite_a_la_monnaie")
    src="Démonstration synthétique" if demo else f"CME, bulletin final nº {BULLETIN_NUMERO}, sections 03 et 56"
    phrase=(f"Le {jour}, les primes de {con} correspondent à une volatilité annuelle de {_pc(ratio)} à la monnaie."
            if ratio is not None else "La chaîne observée permet de lire les primes ; trop peu d’exercices permettent d’estimer une courbe fiable.")
    f={"titre":"Options sur maïs","conclusion":phrase,"indicateurs":{
           "Prix du terme":_n(e["terme"],2)+" ¢/boisseau","Jours jusqu’à l’expiration":str(e["jours"]),
           "Volatilité à la monnaie":_pc(ratio),"Variation implicite indicative":_n(e.get("mouvement_implicite_approx"),2)+(" ¢/boisseau" if e.get("mouvement_implicite_approx") is not None else "")},
       "contrat":{"date":jour,"contrat":con,"echeance_option":expiration,"terme":e["terme"],
                  "exercices":sorted(float(i) for i in df.exercice.unique()),"volatilite":ratio,
                  "primes":[{"sens":str(r.sens),"exercice":float(r.exercice),"prime":float(r.prime)} for r in df.itertuples()]
                            if {"sens","prime"}<=set(df) else []},
       "graphiques":[],"tableaux":[],"paragraphes":[],
       "notes":[f"Taux annuel composé en continu de {_pc(b['taux_hypothese'])}, hypothèse de calcul. Arbre américain sur le terme correspondant, base 365 jours. Black-76 approxime le prix européen.",
                "Un seul instantané vérifié. Évolution de la surface, comparaison de volatilité implicite et réalisée, détection d’anomalies : historique insuffisant.",
                "Règlements de bourse sans fourchettes acheteur/vendeur simultanées. Les calculs sont pédagogiques. Droits de diffusion des cotations à vérifier."]}
    if e.get("volatilites"):
        f["graphiques"].append(_graphe("Comment la volatilité implicite varie-t-elle selon le prix d’exercice ?","% par an","Prix d’exercice (¢/boisseau)",
              [{"nom":"Volatilité implicite","x":e["exercices"],"y":[v*100 for v in e["volatilites"]]}],
              "Chaque point provient de la prime d’une option hors de la monnaie. L’inversion utilise l’arbre avec exercice anticipé.",
              r"V_{\mathrm{arbre}}(F,K,T,r,\sigma)=V_{\mathrm{observé}}",
              "Les primes de règlement ne sont pas toutes négociables au cours indiqué.",src,jour,demo))
    if e.get("densite"):
        dens=e["densite"]
        f["graphiques"].append(_graphe("Quels prix à l’échéance pèsent le plus dans la valorisation ?","Densité par cent","Prix terminal (¢/boisseau)",
             [{"nom":"Densité risque-neutre","x":dens["exercices"],"y":dens["densite"]}],
             "Une bosse donne davantage de poids à ces prix dans le calcul des primes. Cette distribution n’est pas une prévision réelle.",
             r"f_Q(K)=e^{rT}\,\frac{\partial^2 C_{\mathrm{européen}}}{\partial K^2}",
             "Prix européens équivalents reconstruits via la variance SVI ; seules les zones couvertes par les exercices sont affichées, sans normaliser les queues manquantes.",src,jour,demo))
    lignes=[]
    for x in b.get("cotations",[]):
        if x["contrat"]!=con or x["echeance"]!=expiration:continue
        s=x.get("sensibilites",{})
        lignes.append([x["sens"].capitalize(),_n(x["exercice"],0),_n(x["prime"],3),_pc(x.get("volatilite")),
                       _n(s.get("delta"),3),_n(s.get("gamma"),4),_n(s.get("vega_par_point"),3)])
    if lignes:
        f["tableaux"].append(_table("Que valent les options et leurs sensibilités ?",
             ["Droit","Exercice","Prime (¢)","Volatilité","Delta","Gamma","Véga / point"],lignes,
             "Le delta mesure la sensibilité au prix du terme ; le véga indique la variation de prime pour un point de volatilité. Prix par boisseau."))
    checks=e.get("controle_svi",{})
    raw=e.get("controles_primes",{})
    rows=[[key.capitalize(),str(v["papillons_negatifs"]),str(v["monotonies_incorrectes"])] for key,v in raw.items()]
    if checks:rows.append(["Courbe européenne ajustée",str(checks["papillons_negatifs"]),str(checks["croissances_indues"])])
    if rows:f["tableaux"].append(_table("Les prix respectent-ils la convexité et la monotonie ?",
              ["Prix contrôlés","Défauts de convexité","Défauts de monotonie"],rows,
              "Le contrôle calendaire exige plusieurs expirations sur le même contrat à terme. Un contrôle sur grille ne certifie pas les ailes extrapolées."))
    if e.get("pente_volatilite") is not None:
        f["paragraphes"].append(f"Pente locale de volatilité à la monnaie : {_n(e['pente_volatilite'],3)} par unité de logarithme du rapport exercice/terme.")
    return f
