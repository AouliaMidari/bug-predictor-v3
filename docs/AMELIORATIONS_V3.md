# Bug Predictor V3 — améliorations et état réel

Cette édition est une consolidation nettoyée de `Bug_Predictor_V2_Finalise`.
Elle conserve les modèles, données, notebooks, résultats expérimentaux, API Flask,
interface, tests et rapport académique d'origine. Elle n'affirme pas que les
évolutions expérimentales non exécutées ont déjà été réalisées.

## Changements inclus dans cette archive

- Suppression des caches Python, pytest et Ruff ainsi que des fichiers `.pyc`.
- Correction du lien README vers le document d'interface inexistant.
- Ajout de `tools/verify_project.py` pour contrôler les fichiers requis,
  la structure de `model_info.json` et la compilation syntaxique.
- Alignement de la commande Gunicorn sur le commentaire du Dockerfile :
  un worker, adapté au choix documenté pour ce modèle léger.
- Conservation des contrôles d'upload et de sécurité déjà présents dans l'API.
- Conservation des tests, notebooks et livrables académiques.

## Contrôles à exécuter sur la machine de développement

```bash
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
python tools/verify_project.py
pytest -q
ruff check app src tests tools
python app/app.py
```

Lancement Docker :

```bash
docker compose -f docker-compose.yml up --build
```

## État de validation de cette livraison

- Les caches et fichiers temporaires ont été retirés de l'archive.
- La compilation syntaxique est contrôlée par le script de vérification.
- La suite pytest n'a pas pu être exécutée dans l'environnement de préparation,
  car Flask n'y était pas installé. Elle doit être exécutée après installation
  de `requirements-dev.txt`.
- Le démarrage Docker et les parcours de l'interface doivent être vérifiés
  sur une machine disposant de Docker.

## Améliorations recommandées pour une prochaine itération

### Priorité 1 — qualité scientifique
- Refaire une validation imbriquée ou une validation croisée adaptée au contexte.
- Comparer les modèles dans un protocole identique et sans fuite de données.
- Comparer explicitement PR-AUC, ROC-AUC, Recall@K, Precision@K, Lift@K
  et effort-aware recall aux baselines.
- Sélectionner les seuils uniquement sur validation.
- Calibrer les probabilités sur un jeu distinct et publier le Brier score.
- Documenter la généralisation JM1 vers KC1 et ses limites.

### Priorité 2 — code et API
- Extraire progressivement les routes, services, validateurs et configuration
  de `app/app.py`, en gardant les endpoints existants compatibles.
- Ajouter des tests de contrat et d'intégration pour chaque endpoint.
- Ajouter OpenAPI et versionner les nouvelles routes sous `/api/v1`.
- Introduire une factory Flask seulement avec tests de non-régression.

### Priorité 3 — interface et analyse
- Ajouter un historique persistant avec politique de rétention et suppression.
- Ajouter des graphiques et exports sur les résultats réels.
- Améliorer l'explication locale et distinguer score de risque et probabilité calibrée.
- Pour l'analyse Python, entraîner et évaluer un modèle sur un corpus Python étiqueté :
  les métriques NASA JM1/KC1 ne valident pas directement les prédictions de bugs Python.

### Priorité 4 — sécurité et production
- Ajouter des tests spécifiques Zip Slip, ZIP bombs, limites de taille et encodages.
- Ajouter limitation de débit si l'application est exposée publiquement.
- Exécuter l'image en CI, tester son healthcheck et scanner les dépendances.
- Verrouiller les versions des dépendances dans un fichier de lock reproductible.

## Limite scientifique à garder visible

Les résultats enregistrés sur KC1 indiquent une PR-AUC de 0,385, tandis que la
baseline `loc` indiquée dans les résultats atteint 0,415 pour cette métrique.
Il ne faut donc pas présenter le modèle comme supérieur sur tous les critères.
Le classement peut toutefois être intéressant sur certaines mesures top-k :
les résultats correspondants doivent être interprétés avec leur protocole et
leurs intervalles de confiance.

## Sécurité des artefacts

Les fichiers `.joblib` reposent sur le mécanisme pickle : ne jamais charger un
modèle fourni par un utilisateur ou une source non fiable. Les artefacts livrés
doivent provenir du pipeline de confiance du projet.


## Amélioration de l'interface — tableau de bord analytique

L'interface `app/templates/index.html` présente désormais une synthèse visuelle des métriques enregistrées dans `models/model_info.json`, servies par l'endpoint `/metrics` : précision, rappel, F1-score, ROC-AUC et PR-AUC sur KC1, ainsi que les six variables les plus importantes. Les barres sont construites en JavaScript natif et CSS, sans dépendance de visualisation externe. Les valeurs ne sont pas codées en dur : elles sont récupérées depuis l'API.

L'interface conserve les parcours existants (CSV, module individuel, code Python et archive ZIP), le classement des résultats et l'export CSV. Les scores restent des indicateurs de priorisation et ne doivent pas être présentés comme des probabilités calibrées.


## Extension de l'interface — analyse Git par URL

- Ajout d'un onglet « Dépôt Git » pour les dépôts publics GitHub/GitLab en HTTPS.
- Le serveur effectue un clonage superficiel temporaire, sans exécuter le code téléchargé.
- Limites appliquées : 60 secondes de clonage, 200 fichiers Python et 5 Mo de sources.
- Les résultats listent les fichiers et fonctions Python triés par score de risque.
- Limite scientifique : les métriques Radon Python sont rapprochées du modèle NASA JM1/KC1 ; les scores sont expérimentaux et doivent être interprétés comme une aide à la priorisation.
