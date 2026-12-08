# Dépendance des céréales et options sur maïs

## Lire l’analyse de dépendance

Les règlements USDA sont des observations historiques. Les rapports n’établissent pas l’heure effective de publication ni l’historique des corrections. L’analyse décrit cet échantillon et ne constitue pas un essai de prévision réalisé en temps réel.

La première composante principale mesure la fraction de variation commune extraite des séries standardisées. Les échéances à 30, 60, 90 et 180 jours sont obtenues par interpolation entre deux contrats observés ce jour-là ; aucune valeur n’est prolongée hors de la courbe. Pour le maïs, le blé tendre de Chicago et le soja, la dernière séance est celle qui précède le 15 du mois du contrat selon le calendrier des grains. L’analyse porte sur les différences logarithmiques des prix ainsi interpolés. Les coefficients, les corrélations et les échelles sont ajustés sur les 75 % de séances les plus anciennes. [Caractéristiques des contrats CBOT](https://www.cmegroup.com/trading/agricultural/files/grain-and-oilseed-futures-options-fact-card.pdf)

Les rendements sont des logarithmes de prix consécutifs du même contrat. Pour les marges, le modèle ARMA(1,1) traite la moyenne et GARCH(1,1) traite la variance. Afin de préserver la signification d’un retard d’une séance, chaque marché utilise son plus long segment d’apprentissage ininterrompu. Les deux tests de Ljung-Box à dix retards portent sur les résidus standardisés et leurs carrés. Rejeter l’un d’eux au seuil de 2,5 % suspend les copules de ce marché. Passer ces contrôles ne prouve pas l’indépendance.

Les rangs empiriques des résidus fournissent les marges uniformes des copules. Le tau de Kendall détermine les paramètres d’association. Pour la copule de Student, on choisit les degrés de liberté sur une petite grille (3, 5, 8, 15, 30) par vraisemblance d’apprentissage. La probabilité affichée est celle que les deux **innovations standardisées** soient simultanément sous leurs quantiles respectifs à 5 %. Une copule gaussienne n’a pas de dépendance asymptotique de queue ; Student en a dans les deux queues ; Clayton et Gumbel de survie dans la queue basse, Gumbel dans la haute. Les intervalles à 95 % reposent sur 49 rééchantillonnages exploratoires de blocs appariés, avec réestimation des copules. Ils sont conditionnels aux marges déjà estimées et restent peu précis dans les queues. Aucun classement de modèle n’est revendiqué.

Le modèle de Markov caché ajuste deux états gaussiens. Après la coupure interne, seule la distribution filtrée utilise les rendements connus au jour considéré. Pendant une séance manquante, seul l’état latent est propagé. À chaque ajustement, l’état de variance supérieure est appelé « agité », ce qui rend ses libellés comparables. Sur l’échantillon d’ajustement, les courbes filtrées restent descriptives car les paramètres ont été estimés sur toute cette période. La réserve finale de 2027 ne participe à aucun calcul.

**Dérivation à compléter par l’étudiant.** Montrer comment passer des probabilités filtrées de la veille à celles du jour, puis expliquer pourquoi cette relation ne requiert aucune observation future.

## Lire une chaîne d’options

Le bulletin final du 28 septembre 2026 réunit ici 54 lignes du contrat standard de décembre (achat et vente, 27 prix d’exercice de 460 à 590 cents par boisseau). Les deux documents sources sont identifiés par empreinte. Les rangées sont rapprochées par coordonnées sur les pages 3 et 8 ; une extraction de texte ordinaire peut associer le prix au mauvais exercice. Au prix d’exercice 520, les primes d’achat et de vente publiées sont respectivement de 19,625 et 16,625 cents/boisseau. Les deltas publiés sont des valeurs absolues. Pour le sens économique, le delta de la vente est négatif. Les cours d’options ne doivent pas être diffusés à des tiers avant vérification des droits. [Bulletin des options](https://webdoc.agsci.colostate.edu/koontz/Meeting-CLA/Section56_Corn_Oat_RoughRice_Options.pdf) · [Bulletin des termes](https://webdoc.agsci.colostate.edu/koontz/Meeting-CLA/Section03_Agricultural_Futures.pdf) · [Règlement CBOT, chapitre 10A](https://www.cmegroup.com/rulebook/CBOT/I/10A.pdf)

La photo associe l’option expirant le 20 novembre 2026 au terme ZCZ26, dont la dernière séance est le 14 décembre 2026. Le taux de 3 % composé en continu est une hypothèse illustrative, pas un taux observé. La durée suit la convention jours réels/365. La prime est payée d’avance. Le modèle autorise l’exercice à chaque nœud d’un arbre recombiné de 121 pas pour la photo. Une recherche de zéro inverse ce même arbre pour obtenir la volatilité implicite. Si la prime est égale à la borne d’exercice immédiat, la volatilité n’est pas identifiée. Black-76 sert de référence européenne et de contrôle de convergence ; il ne remplace pas l’exercice anticipé dans le calcul des volatilités.

La courbe SVI ajuste la variance totale par échéance sur les exercices hors de la monnaie. Le contrôle de convexité porte sur les primes brutes de chaque type puis sur les valeurs européennes équivalentes de l’ajustement. Le contrôle calendaire compare seulement des expirations différentes sur le **même terme** et uniquement sur leurs exercices relatifs communs. Une seule échéance ne permet pas cette comparaison. La dérivée seconde des prix européens fournit une densité risque-neutre à l’intérieur des exercices observés. Elle n’est pas une prévision de fréquence réelle, ses queues ne sont pas reconstituées et un diagnostic sur grille n’est pas une preuve globale d’absence d’arbitrage. Le mouvement implicite affiché est une approximation à un écart-type ; les scénarios ignorent frais, marges et évolution de la courbe de volatilité hors choc paramétré.

**Dérivation à compléter par l’étudiant.** Établir la probabilité de hausse d’un arbre dont le prix à terme est une martingale, puis en déduire la relation de récurrence avec exercice anticipé.

Une date ne permet pas de calculer les composantes des changements de surface, d’évaluer la volatilité implicite face à la volatilité future observée, ni de détecter statistiquement des anomalies. Il faudra des instantanés horodatés, des droits couvrant la période, le rattachement au terme livré et un traitement des contrats sortants.

## Questions de soutenance

**Phase 4**

1. Pourquoi une courbe à maturité constante et un contrat détenu jusqu’au roulement ne représentent-ils pas le même objet ?
2. Si les carrés des résidus restent autocorrélés, comment interpréter une forte dépendance de queue ?
3. Pourquoi deux copules ayant le même tau de Kendall peuvent-elles donner des probabilités de chute très différentes ?
4. Quelle part d’incertitude manque à un intervalle conditionnel aux marges déjà ajustées ?
5. Comment empêcher les données futures ou une permutation des états de modifier la signification d’un régime ?

**Phase 5**

1. Pourquoi le prix d’une option américaine sur terme ne s’obtient-il pas toujours par Black-76 ?
2. Comment vérifier que l’option et le terme employés dans l’inversion correspondent ?
3. Que devient l’identification de la volatilité lorsque la prime égale la valeur d’exercice immédiat ?
4. Quelles informations perd-on en dérivant une densité sur une plage incomplète d’exercices ?
5. Pourquoi deux échéances sur des termes différents ne permettent-elles pas le contrôle calendaire ordinaire ?
