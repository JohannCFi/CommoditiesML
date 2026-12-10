# Protocole d’étude

## Période réservée

Le 8 décembre 2026, l’étudiant a réservé toutes les séances du 1er janvier au 31 décembre 2027 pour une seule évaluation après la clôture de la période. Aucune séance de cette année n’entre dans les scripts de développement. Les anciens modèles ont déjà été examinés jusqu’en décembre 2026 d’après le dossier initial. Les comparaisons antérieures sont exploratoires. Le journal de suivi est dans `docs/reserve-2027.json`.

Avant le test final, figer le modèle, la référence saisonnière, les paramètres, les droits des données et les empreintes des fichiers. Pour chaque horizon, exclure toute cible qui finit après le dernier règlement retenu et toute cible traversant une échéance ou un changement de contrat. Ne consulter la réserve qu’une fois, à la fin, et consigner date, empreintes, critères, pertes et décision. Le présent logiciel ne lance pas cette opération.

## Critères et conventions du prototype

Les méthodes et horizons viennent du cahier des charges. La recommandation de référence est le modèle HAR avec saisonnalité pour les pertes QLIKE. La variance historique, GARCH(1,1), HAR sans saison et le boosting de gradient (LightGBM) constituent les autres candidats déclarés. Le test de Diebold–Mariano tient compte du chevauchement et de la taille de l’échantillon ; la correction de Holm s’applique aux comparaisons de la famille déclarée. Un classement seul n’établit pas de supériorité. Une comparaison reste descriptive si ses dates de validation ou ses premières versions sont inconnues. Le score synthétique sert à vérifier l’expérience.

Les changements de contrat suivent une convention de recherche vérifiable sans regarder le volume du lendemain : sélectionner chaque séance la livraison planifiée la plus proche après le mois en cours. Les mois de livraison sont propres à chaque céréale. L’autre possibilité est un croisement de volumes déjà publiés, ou une bascule avant le premier avis de livraison si le calendrier de livraison est certifié. Aucun choix de roulement n’est attribué à l’étudiant. Les contrôles montrent le calcul sur l’ancien contrat, le nouveau et la veille du passage.

La dépendance compare trois céréales. La première fraction chronologique de 75 % sert à l’ajustement, les autres observations disponibles servent au filtrage descriptif. Les cotations finales historiques ne prouvent pas leur disponibilité originelle. Les intervalles des copules reposent sur 49 rééchantillonnages par blocs pour l’exploration : les bornes extrêmes sont imprécises, et l’incertitude d’estimation des marges n’y est pas incluse. Une analyse finale exigerait davantage de répétitions et un protocole figé. Les dates de fin des contrats sont dérivées de la règle de la dernière séance avant le 15 du mois de livraison ; le détail se vérifie dans les fiches du [maïs](https://www.cmegroup.com/markets/agriculture/grains/corn/specs), du [blé](https://www.cmegroup.com/markets/agriculture/grains/wheat/specs) et du [soja](https://www.cmegroup.com/markets/agriculture/oilseeds/soybean/specs).

La chaîne d’options sur maïs est étudiée au taux annuel hypothétique de 3 %, sans prétendre reconstituer la courbe de taux du jour. Le formulaire de stratégie permet de modifier le taux et la volatilité. L’alternative pour une valorisation de marché est un taux documenté par maturité. Une seule photographie est disponible ; les changements de surface, les comparaisons temporelles de volatilité et la détection d’anomalies restent conditionnés à une véritable archive de chaînes.

## Provenance et limites d’utilisation

Les observations du 2 mai 2022 au 25 août 2025 correspondent à des rapports USDA AMS identifiés par empreinte. Les métadonnées distinguent séance, date du rapport, version observée et heure de diffusion. La valeur absente pour l’heure réelle reste inconnue. La réanalyse météo et les séries de positions sans premières versions certifiées sont exclues des modèles prédictifs. Le contrôle `premieres_seances` n’admet que les premières diffusions explicitement attestées et retient la première clôture strictement postérieure à la publication.

Les séries d’options et de marché sont destinées à l’étude sur le poste local. Avant toute diffusion de données de bourse, vérifier le droit d’affichage ou de redistribution. Une archive de l’établissement ou une licence de données par contrat constituent des solutions pour lever ce blocage. Aucune souscription n’a été effectuée.
