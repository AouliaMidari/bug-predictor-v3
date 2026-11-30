# État de validation technique — archive examinée

Date de l'examen : 20 novembre 2026.

## Périmètre observé

L'archive contient une application Flask, une interface HTML, un pipeline scikit-learn sérialisé, les données NASA JM1/KC1, quatre notebooks, des rapports CSV/figures, des tests pytest, un workflow GitHub Actions et des fichiers Docker.

## Vérifications effectuées dans l'environnement d'examen

| Vérification | Résultat | Interprétation |
|---|---|---|
| Inventaire de l'archive | OK | 83 entrées recensées. |
| Compilation syntaxique `python -m compileall -q app src tests tools` | OK | Les modules Python ciblés compilent. |
| Collecte pytest | BLOQUÉE | L'environnement d'examen ne possède pas Flask (`ModuleNotFoundError: No module named 'flask'`). Les tests applicatifs n'ont donc pas été exécutés. |
| Ruff | NON EXÉCUTÉ | L'outil et les dépendances de développement ne sont pas installés dans l'environnement d'examen. |
| Exécution complète des notebooks | NON EXÉCUTÉE | Nécessite l'environnement scientifique du projet et peut réécrire les artefacts. |
| Démarrage Flask / Docker | NON EXÉCUTÉ | Nécessite installation des dépendances et exécution de l'application. |

**Important :** ne pas présenter les tests comme « tous réussis ». Sur la machine de développement, installer `requirements-dev.txt`, puis exécuter les commandes du README et conserver les sorties dans le rapport de rendu.

## Cohérence des données et résultats

Les fichiers `jm1_clean.csv` et `kc1_clean.csv` contiennent respectivement 8 756 et 1 191 lignes, avec 22 colonnes (21 métriques + cible `defects`). Les taux de défaut observés sont de 22,65 % et 26,45 %.

Le tableau `reports/resultats_cv_jm1.csv` indique une PR-AUC moyenne de 0,436 pour KNN et de 0,428 pour la régression logistique. Le PDF de référence indiquait 0,436 comme valeur de KNN et n'explicitait pas la PR-AUC CV de la régression logistique. Pour la version examinée, le tableau CSV et `model_info.json` sont retenus comme sources de vérité : KNN 0,436 ; régression logistique 0,428.

Les métriques externes de la régression logistique sur KC1 sont cohérentes avec `model_info.json` : précision 0,398 ; rappel 0,365 ; F1 0,381 ; ROC-AUC 0,627 ; PR-AUC 0,385. La baseline `loc` reste supérieure en PR-AUC (0,415 selon le rapport de référence) ; la valeur du modèle doit donc être présentée avec prudence.

## Actions avant remise

1. Exécuter `pip install -r requirements-dev.txt` dans un environnement Python 3.12 propre.
2. Exécuter `python -m compileall -q app src tests tools`.
3. Exécuter `pytest -q` et corriger tout échec réel.
4. Exécuter `ruff check app src tests tools`.
5. Exécuter le pipeline de notebooks dans l'ordre via `python tools/run_pipeline.py` uniquement si les dépendances et les ressources sont disponibles.
6. Vérifier que les notebooks, `model_info.json`, tableaux et figures correspondent à la même exécution.
7. Tester manuellement les parcours Web, CSV, saisie individuelle et ZIP.
8. Compléter les noms, contributions, université, encadrant et captures réelles dans le rapport.
