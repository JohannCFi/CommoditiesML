# Glossaire et questions de compréhension affichés dans la page « apprendre ».
JURY = {
    "0 · Faisabilité": ["Un document final prouve-t-il ce qui était public à la clôture ?", "Comment reconnaître une cotation par échéance ?", "Quelle licence autorise la diffusion des données brutes ?", "Une seule chaîne suffit-elle à mesurer les changements de volatilité ?", "Pourquoi 2026 ne constitue-t-elle plus une période vierge ?"],
    "1 · Contrats": ["Comment contrôler un changement de contrat avec trois règlements ?", "Que mesure la pente de la courbe pour un acheteur ?", "Quel coût exclut l’indicateur de portage ?", "Comment distinguer un prix stable d’une cotation périmée ?", "Que devient le rendement après une séance manquante ?"],
    "2 · Volatilité": ["Pourquoi la variance réalisée quotidienne est-elle un substitut bruité ?", "Comment cumuler vingt variances conditionnelles ?", "Comment la saisonnalité peut-elle imiter un gain de prévision ?", "Quel effet le chevauchement a-t-il sur le test ?", "Comment interpréter un écart de perte non significatif ?"],
    "3 · Risque": ["Quelle est la différence entre le seuil de perte et la moyenne au-delà du seuil ?", "Pourquoi tester les cinq départs ?", "Comment l’intégration des quantiles estime-t-elle la perte extrême ?", "Pourquoi cinq dépassements attendus donnent-ils un test peu puissant ?", "Que testerait l’indépendance des dépassements ?"],
    "4 · Dépendance": ["Comment passer de contrats datés à des maturités constantes ?", "À quoi sert le diagnostic des marges ?", "Quelle copule représente une dépendance dans la queue basse ?", "Quelle incertitude reste en dehors de l’intervalle estimé ?", "Que saurait une probabilité lissée qu’une probabilité filtrée ignore ?"],
    "5 · Options": ["Quand l’exercice anticipé modifie-t-il la prime ?", "Comment vérifier que l’arbre converge ?", "Quand peut-on comparer deux échéances pour l’arbitrage calendaire ?", "Que signifie une densité négative estimée ?", "Pourquoi une probabilité risque-neutre n’est-elle pas une prévision ?"],
}
GLOSSAIRE = {
    "Règlement":"Prix de référence d’un contrat pour une séance donnée.",
    "Report et déport":"Une échéance éloignée plus chère que l’échéance proche est en report. Dans le cas inverse, il y a déport.",
    "Perte QLIKE":"Score comparant la variance réalisée et la variance prévue. Plus il est faible, meilleur est le score.",
    "Valeur en risque":"Seuil de perte pour un horizon et une probabilité donnés.",
    "Perte extrême moyenne":"Moyenne des pertes dans la queue au-delà du quantile choisi.",
    "Copule":"Fonction décrivant la dépendance de variables une fois leurs distributions individuelles séparées.",
    "Volatilité implicite":"Volatilité qui permet à un modèle de retrouver une prime observée.",
    "Delta et gamma":"Variation de la prime lorsque le sous-jacent varie, puis variation du delta.",
    "Réserve finale":"Période exclue de tous les réglages, évaluée une seule fois après sa clôture.",
}

def page_apprendre():
    return {"titre":"Défendre les méthodes", "conclusion":"Les trente questions ci-dessous couvrent les décisions à justifier devant le jury.",
            "indicateurs":{"Phases":"6","Questions du jury":"30","Période réservée":"2027"},
            "notes":[{"titre":titre,"texte":"   ".join(f"{i}. {item}" for i,item in enumerate(liste,1))} for titre,liste in JURY.items()]
                    + [{"titre":terme,"texte":definition} for terme,definition in GLOSSAIRE.items()]}
