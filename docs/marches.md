# Données de marché et règles de calcul

L’échantillon local contient **16 989 règlements**, soit sept échéances de chacune des trois matières sur 809 séances distinctes du 2 mai 2022 au 25 août 2025. Les contrats sont ceux du CBOT. Pour le blé, seules les lignes « CBOT Wheat » sont retenues, afin de suivre le blé tendre rouge d’hiver de Chicago. Les prix de Kansas City et Minneapolis relèvent d’autres marchés.

## Reconstituer les données localement

Depuis la racine du projet, avec l’environnement virtuel actif :

```powershell
python -m evolution.collecte
```

Le manifeste `echantillons/sources_reglements.csv` fixe les adresses exactes des 823 éditions du [rapport 2850 de l’USDA AMS](https://esmis.nal.usda.gov/publication/iowa-daily-grain-bids). La commande les télécharge dans `donnees_locales/rapports_ams`, lit les contrats nommés sur la première page et enregistre la date de séance indiquée dans la table, la date d’édition, le statut annoncé, l’adresse et l’empreinte SHA-256 du PDF. La première observation archivée par clé est retenue. Un même bulletin peut reprendre les règlements d’une séance antérieure. La liste des six documents indisponibles ou sans table exploitable figure dans `echantillons/rapports_non_exploites.csv`. Les sources restant en ligne peuvent évoluer ; conserver les PDF et leurs empreintes pour reproduire exactement une édition.

L’archive présente 24 lacunes par rapport au calendrier **CMEGlobex_Grains** sur la période. Dix séances ont une édition signalée comme corrigée. La date de publication effective en UTC reste vide : ni l’horodatage générique du catalogue ni la date de création du PDF ne prouvent le moment de diffusion initial. Les séries établissent les prix historiques connus après coup ; elles ne certifient pas les informations dont disposait un opérateur à une clôture donnée. Les volumes, l’intérêt ouvert et les seuils de variation réglementaires restent manquants dans ces bulletins.

La même commande télécharge depuis la [CFTC](https://publicreporting.cftc.gov/resource/72hh-3qpy) les positions désagrégées sur contrats à terme. Les codes sont 002602 pour le maïs, 001602 pour le blé tendre de Chicago, 005602 pour le soja. L’échantillon comprend 519 observations (173 semaines par produit) sur la période d’étude. Il distingue la date de référence, les positions longues et courtes des gérants et l’intérêt ouvert global. La date effective de publication et les premières versions ne sont pas certifiées. Ces positions servent à décrire le marché et sont exclues des modèles.

Les autres tableaux ponctuels sont transcrits à partir d’éditions identifiées : deux rapports sur le maïs publiés par l’USDA le 12 septembre 2024, et quatre échéances maïs vérifiées dans la [section 03 du bulletin final CME, 28 septembre 2026](https://webdoc.agsci.colostate.edu/koontz/Meeting-CLA/Section03_Agricultural_Futures.pdf). Ce dernier distingue volume électronique, volume au parquet et intérêt ouvert. Il est présenté séparément de l’historique USDA et ne le prolonge pas. L’USDA et la CFTC rendent leurs rapports accessibles gratuitement. Les prix proviennent de la bourse ; l’accès public à une publication ou à son miroir universitaire ne confère pas d’autorisation de redistribution des données CME. L’échantillon est destiné à l’étude sur le poste local. Avant toute diffusion de données boursières, vérifier les droits et, au besoin, utiliser une licence d’établissement ou une démonstration synthétique.

## Trois changements d’échéance vérifiés

La règle de recherche retient le prochain mois de livraison strictement postérieur au mois de la séance. On change d’échéance à la dernière clôture précédant son mois de livraison. C’est une règle calendaire reproductible ; elle ne vise pas à éviter tous les risques de livraison d’une position physique. Lorsque l’échéance prévue est manquante, sa valorisation reste absente.

Les six éditions du rapport Iowa ont été relues pour les trois exemples maïs ci-dessous. L’ancien et le nouveau règlement à la veille permettent de distinguer le changement de contrat et la variation économique du lendemain.

| Séance de changement | Ancien / nouveau | Ancien la veille | Nouveau la veille | Nouveau le jour | Variation ln du nouveau | Raccord naïf |
|---|---|---:|---:|---:|---:|---:|
| 01/07/2022 | Juil. → sept. | 743,75 | 628,75 | 619,75 | −1,442 % | −18,239 % |
| 01/09/2022 | Sept. → déc. | 673,75 | 670,50 | 658,00 | −1,882 % | −2,365 % |
| 01/12/2022 | Déc. → mars 2023 | 662,00 | 667,00 | 660,50 | −0,979 % | −0,227 % |

Prix en cents US par boisseau. Les tests comparent les trois prix de chaque ligne aux valeurs relues. La cible de variance à horizon h est la somme non annualisée des h rendements logarithmiques quotidiens au carré ; toutes les observations doivent suivre le même contrat sur des séances consécutives. Les fenêtres du contrat actif se terminent avant son changement d’échéance. Le portage relatif indicatif est le rapport entre le prix proche et le prix suivant, moins un. Cette mesure instantanée ne réalise aucun gain au seul moment de la permutation.

Un règlement inchangé trois séances de suite déclenche un contrôle, sans prouver que le prix est périmé. Les journées de limite restent indéterminées en l’absence des seuils historiques par produit, des exceptions à l’approche de la livraison et des extrêmes de séance. Les séries ne comblent aucune lacune.
