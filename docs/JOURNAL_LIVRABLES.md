# Journal des livrables — préparation finale

## Ajouts pour la remise académique

- `Rapport_Bug_Predictor.tex` : rapport académique complet (architecture, besoins, UML, données, ML, résultats, qualité, Agile, annexes et bibliographie).
- `Rapport_Bug_Predictor.pdf` : PDF compilé à partir du source LaTeX.
- `docs/PLAN_AGILE_SCRUM.md` : Product Goal, rôles Scrum, backlog, MoSCoW, T-shirt sizing, sprints, DoR/DoD, risques et indicateurs.
- `docs/ETAT_VALIDATION.md` : état factuel des contrôles exécutés pendant la préparation.
- `README.md` : liens vers les nouveaux livrables et rappel des actions restantes.

## Corrections / précautions scientifiques de rédaction

- Le rapport utilise les résultats de l'archive V2 : PR-AUC CV KNN = 0,436 et régression logistique = 0,428.
- Les performances externes KC1 sont rapportées comme des résultats modestes.
- La baseline `loc` supérieure en PR-AUC est signalée explicitement.
- Le score est présenté comme un indicateur de classement, pas comme une probabilité calibrée.
- L'analyse Python/Radon est présentée comme expérimentale.

## Vérifications de l'environnement de préparation

- Compilation syntaxique Python (`compileall`) : réussie.
- Collecte pytest : bloquée par l'absence de Flask dans l'environnement utilisé pour l'examen.
- Ruff, Docker et exécution des notebooks : non exécutés.
