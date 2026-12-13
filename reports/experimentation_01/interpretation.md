# Comment interpréter cette première expérience

## Pourquoi le volume diminue fortement

L'audit initial trouvait 5 195 répétitions à partir des 83 variables originales et de l'étiquette. La préparation retire maintenant les deux ports réseau : ils peuvent offrir des raccourcis propres à la capture et à l'appareil, en particulier le port source. Plusieurs connexions qui différaient seulement par leurs ports deviennent donc identiques avec les 81 variables retenues.

La préparation isole d'abord 503 lignes dans sept groupes dont les entrées identiques sont étiquetées à la fois normal et attaque. Elle retire ensuite 104 349 répétitions parmi les lignes restantes. Il reste 18 265 observations distinctes. Il s'agit de deux définitions différentes de l'identité d'une observation, ce qui explique la différence avec le premier audit.

Cette décision limite la mémorisation d'exemples identiques entre train et test. Elle modifie toutefois fortement la distribution : le jeu nettoyé contient 11 952 observations normales et 6 313 observations d'attaque. Les résultats ne doivent pas être appliqués directement à la distribution du fichier brut ni à un réseau réel. La mise en quarantaine retire les cas ambigus de l'évaluation ; les scores décrivent uniquement les cas conservés.

## Couverture des familles rares

Le découpage est stratifié sur la cible binaire normal/attaque, pas sur chaque famille. La famille `NMAP_FIN_SCAN` n'a plus que cinq observations distinctes conservées : quatre dans train, une en validation et aucune dans test. Nous ne disposons donc d'aucun résultat final de détection pour cette famille. Son absence dans le tableau d'erreurs ne signifie pas qu'elle a été parfaitement détectée.

Trois groupes possèdent plusieurs noms de familles d'attaque pour les mêmes entrées, tout en ayant une cible binaire cohérente. Ils sont conservés et annotés `MULTIPLE_ATTACK_FAMILIES` : un dans train, deux en validation et aucun dans test.

## Choix du modèle et contrôle du surapprentissage

Le candidat `random_forest_None` est sélectionné sur validation : rappel de 99,208 % avec un taux de fausses alertes de 0,962 %. Son Average Precision passe de 0,99999 sur train à 0,99943 sur validation. Cet écart faible sur ce découpage n'exclut pas des dépendances propres à l'appareil ou à la capture.

La meilleure régression logistique (`C=1.0`) atteint un rappel de 92,795 % au même taux de fausses alertes. La forêt est donc retenue pour ce premier compromis de détection.

Le test final du candidat retenu comporte 3 653 observations : 1 258 attaques détectées, quatre attaques manquées, 23 fausses alertes et 2 368 connexions normales correctement reconnues. Le score de sortie est un score d'attaque ; aucune calibration des probabilités n'a encore été réalisée.

## État de la traçabilité

Les résultats, paramètres, partitions et versions sont enregistrés localement. Il ne s'agit pas encore de MLflow Tracking ou d'un Model Registry : leur intégration est la prochaine étape. Les tests actuels utilisent unittest ; l'exécution avec couverture et l'intégration CI/CD restent à ajouter.

Le code d'entraînement ayant produit ces résultats est conservé dans `training_source.py.txt`. Son SHA-256 doit correspondre à `training_code_sha256` dans `results.json`. L'environnement complet est figé dans `requirements-lock.txt` à la racine du projet.
