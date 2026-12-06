# 🐞 Bug Predictor — prédiction et classement des modules à risque

Application de prédiction des défauts logiciels à partir de métriques statiques de code (McCabe, Halstead et lignes de code). Le projet utilise les jeux NASA MDP **JM1** pour l'entraînement et **KC1** comme test externe.

> \*\*Interprétation importante :\*\* le modèle fournit un score destiné à classer les modules par niveau de risque. Ce score n'est pas une probabilité calibrée et ne remplace ni les tests, ni la revue de code.

## 1\. Fonctionnalités

* Exploration, nettoyage et préparation des jeux JM1/KC1.
* Entraînement et comparaison de modèles supervisés avec validation croisée.
* Évaluation de classification et de classement : PR-AUC, ROC-AUC, Precision@k, Recall@k, lift et effort-aware recall.
* API REST Flask pour prédire à partir d'un CSV ou d'un jeu de métriques individuel.
* Interface web professionnelle : tableau de bord (performances KC1 avec intervalles de confiance, variables influentes, configuration du modèle) et quatre vues d'analyse dédiées (CSV, module individuel, code Python, dépôt Git) avec navigation par ancres, tableaux triables, filtrables et recherchables, export CSV et affichage responsive.
* Analyse expérimentale de fonctions Python, de dépôts ZIP contenant des fichiers `.py` et de dépôts Git publics GitHub/GitLab via une URL HTTPS.
* Explications locales des prédictions pour le pipeline linéaire.
* Déploiement Docker et tests automatisés.

## 2\. Architecture

```text
bug\_predictor/
├── app/                 # API Flask, explications et interface
│   ├── templates/       # index.html (structure uniquement)
│   └── static/
│       ├── css/style.css   # feuille de style unique (tokens, composants)
│       └── js/             # modules ES : main, nav, utils, results, feedback
│           └── views/      # dashboard, csv, single, code, git, shared
├── data/
│   ├── raw/             # jeux de données sources
│   ├── processed/       # données nettoyées/préparées
│   └── sample/          # CSV d'exemple pour tester l'application
├── models/              # pipeline entraîné et métadonnées
├── notebooks/           # exploration, entraînement, évaluation, améliorations
├── reports/             # tableaux CSV et figures générés
├── src/                 # fonctions d'évaluation du classement
├── tests/               # tests unitaires et API
├── tools/               # scripts utilitaires et pipeline de notebooks
├── docs/                # documentation et checklist de rendu
├── Dockerfile.production
└── docker-compose.yml
```

## 3\. Prérequis

* Python **3.10 ou supérieur** (l'image Docker utilise Python 3.12).
* `pip` et `venv`.
* Pour réentraîner le modèle : les dépendances de notebooks et les jeux de données présents dans `data/raw/`.
* Pour le déploiement Docker : Docker Engine et Docker Compose.

## 4\. Installation locale

### Windows (PowerShell)

```powershell
py -3.12 -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
```

### Linux / macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
```

## 5\. Démarrage de l'application

Depuis la racine du projet :

```bash
python app/app.py
```

Ouvrir ensuite [http://127.0.0.1:5000](http://127.0.0.1:5000).

Le dépôt contient déjà les artefacts nécessaires au démarrage : `models/bug\_predictor.joblib`, `models/model\_info.json` et `data/sample/exemple\_kc1.csv`. Si ces fichiers sont absents ou remplacés, il faut régénérer un modèle de confiance avant de lancer l'API.

### Avec Docker

```bash
docker compose up --build
```

L'application est alors accessible sur [http://localhost:5000](http://localhost:5000). Pour arrêter :

```bash
docker compose down
```

## 6\. Utilisation de l'interface

1. Démarrer l'application.
2. Ouvrir l'adresse locale dans un navigateur.
3. Télécharger le fichier modèle via l'interface ou `GET /template`.
4. Compléter le CSV en conservant les noms des 21 métriques et téléverser le fichier.
5. Consulter le classement, les scores et les facteurs explicatifs ; exporter les résultats si nécessaire.

Un fichier de démonstration est disponible dans `data/sample/exemple\_kc1.csv`.

L'interface actuelle est documentée dans `app/templates/index.html`. Les routes Flask et les fonctionnalités de prédiction existantes sont conservées. Les améliorations et limites connues de cette édition sont détaillées dans [`docs/AMELIORATIONS\_V3.md`](docs/AMELIORATIONS_V3.md).

## 7\. API REST

|Méthode|Route|Description|
|-|-|-|
|`GET`|`/`|Interface web|
|`GET`|`/health`|Vérification de disponibilité|
|`GET`|`/info`|Informations et variables du modèle|
|`GET`|`/metrics`|Métriques enregistrées du modèle|
|`GET`|`/template`|Téléchargement du CSV modèle|
|`POST`|`/predict`|Prédiction à partir d'un CSV, réponse JSON|
|`POST`|`/predict\_csv`|Prédiction et export CSV|
|`POST`|`/predict\_one`|Prédiction d'un module envoyé en JSON|
|`POST`|`/predict\_code`|Analyse expérimentale de fonctions Python|
|`POST`|`/predict\_files`|Analyse expérimentale de fichiers Python/ZIP|

### Exemple : prédiction CSV

```bash
curl -X POST http://127.0.0.1:5000/predict \\
  -F "file=@data/sample/exemple\_kc1.csv"
```

### Exemple : prédiction individuelle

Le dictionnaire `features` doit contenir les 21 métriques listées par `GET /info`.

```bash
curl -X POST http://127.0.0.1:5000/predict\_one \\
  -H "Content-Type: application/json" \\
  -d '{"features":{"loc":120,"v(g)":15,"ev(g)":1,"iv(g)":15,"n":50,"v":200,"l":0.1,"d":10,"i":20,"e":2000,"b":0.07,"t":111,"lOCode":100,"lOComment":5,"lOBlank":15,"locCodeAndComment":2,"uniq\_Op":10,"uniq\_Opnd":20,"total\_Op":25,"total\_Opnd":25,"branchCount":28}}'
```

Les noms de métriques et les valeurs doivent correspondre au schéma d'entraînement. L'API renvoie des erreurs HTTP explicites lorsque le fichier ou les données ne sont pas valides.

## 8\. Réentraînement et reproduction des expériences

Les notebooks doivent être exécutés dans l'ordre. Depuis la racine :

```bash
python tools/run\_pipeline.py
```

Ordre : `01\_exploration\_preprocessing.ipynb` → `02\_model\_training.ipynb` → `03\_ranking\_evaluation.ipynb` → `04\_improvements.ipynb`.

**Attention :** le notebook 03 enrichit les métadonnées du modèle. Une nouvelle exécution du notebook 02 peut réécrire `models/model\_info.json` ; il faut donc exécuter le pipeline complet dans l'ordre pour obtenir des résultats cohérents.

## 9\. Résultats disponibles

Les valeurs ci-dessous sont celles enregistrées dans `models/model\_info.json` fourni avec cette version. JM1 est le jeu d'entraînement et KC1 le test externe.

|Mesure sur KC1|Valeur|Intervalle de confiance 95 %|
|-|-:|-:|
|Précision|0,398|\[0,345 ; 0,451]|
|Rappel|0,365|\[0,310 ; 0,419]|
|F1|0,381|\[0,330 ; 0,429]|
|ROC-AUC|0,627|\[0,592 ; 0,663]|
|PR-AUC|0,385|\[0,338 ; 0,444]|

**Évaluation du classement sur KC1 :** Precision@10 % = 0,467 ; Recall@10 % = 0,178 ; lift@10 % = 1,76. Pour les 20 % des modules les plus risqués : Precision@20 % = 0,402 ; Recall@20 % = 0,305 ; lift@20 % = 1,52. Le rappel baseline basé sur `loc` à 20 % est 0,337 ; le rappel avec budget de 20 % des lignes de code est 0,397.

Les résultats sont modestes et doivent être interprétés dans le contexte du transfert JM1 → KC1. Les tableaux détaillés et figures sont dans `reports/`.

## 10\. Tests et qualité

```bash
pytest -q
pytest --cov=app --cov-report=term-missing
ruff check app src tests tools
python -m compileall -q app src tests tools
```

Le fichier `test\_bug\_predictor.py` à la racine est un **test d'intégration manuel** : il suppose que le serveur Flask tourne déjà sur `http://127.0.0.1:5000` et nécessite `requests` (inclus dans les dépendances de développement).

## 11\. Limites et précautions

* Le test KC1 est externe au jeu JM1 ; les distributions ne sont pas identiques.
* Les jeux NASA MDP peuvent contenir du bruit, des déséquilibres de classes et des problèmes de qualité d'étiquetage.
* L'analyse Python est expérimentale : le modèle a été entraîné sur des métriques NASA de projets C/C++. Certaines métriques, notamment `ev(g)` et `iv(g)`, sont approximées pour Python. Ne pas interpréter ce résultat comme une validation scientifique de la prédiction de défauts Python.
* Un score de risque n'est pas une probabilité exacte.
* `joblib` peut exécuter du code lors du chargement. Ne chargez jamais un artefact fourni par un utilisateur ou provenant d'une source non fiable. Utilisez uniquement les artefacts issus de votre propre entraînement.
* Les limites de taille et de nombre de fichiers de l'API ne remplacent pas une revue de sécurité avant une exposition publique.

## 12\. Informations à compléter avant remise

* Remplacer les noms des membres et préciser leurs contributions dans le rapport final.
* Ajouter le nom de l'encadrant et les informations institutionnelles demandées.
* Vérifier les consignes de citation et les droits de redistribution des jeux NASA MDP.
* Ajouter des captures réelles de l'interface et le rapport PDF final si celui-ci est demandé séparément.

## Équipe

À compléter par l'équipe du projet.



## 13\. Livrables académiques et pilotage Agile

* Rapport complet : [`Rapport\_Bug\_Predictor.pdf`](Rapport_Bug_Predictor.pdf)
* Source modifiable LaTeX : [`Rapport\_Bug\_Predictor.tex`](Rapport_Bug_Predictor.tex)
* Organisation Scrum, Product Backlog, MoSCoW, estimation T-shirt, sprints, DoR/DoD : [`docs/PLAN\_AGILE\_SCRUM.md`](docs/PLAN_AGILE_SCRUM.md)
* État réel des vérifications exécutées pendant la préparation de l'archive : [`docs/ETAT\_VALIDATION.md`](docs/ETAT_VALIDATION.md)

**À compléter avant remise :** identité de l'université, département, noms des étudiants, encadrant, contributions individuelles et captures d'écran réelles. Le rapport ne prétend pas que pytest a réussi : la collecte des tests a été bloquée dans l'environnement d'examen par l'absence de Flask. Réexécuter la suite avec `requirements-dev.txt` sur la machine de développement.



## Équipe

|Membre|GitHub|Responsabilités|
|-|-|-|
|Aoulia MIDARI|@AouliaMidari|Interface utilisateur (HTML, CSS, JavaScript), conception, documentation, plan Agile Scrum|
|Noura Rifafi|@nourarifafi-sys|API Flask, sécurité des fichiers importés, analyse Git, tests, Docker et CI|
|Lamiae CHAOUAY|@lamiae-chaouay|Données JM1/KC1, notebooks, entraînement et évaluation des modèles, classement des risques|

## Aperçu de l'interface

!\[Tableau de bord](docs/captures/dashboard.png)

!\[Import d'un fichier CSV](docs/captures/csv\_1.png)

!\[Résultat de l'analyse CSV](docs/captures/csv\_result.png)

!\[Analyse de code Python](docs/captures/analyse\_code.png)

