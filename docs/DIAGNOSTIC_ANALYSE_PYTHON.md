# Diagnostic de l'analyse Python (.py / .zip)

L'analyse de code est expérimentale : le code importé est lu et analysé avec Radon, mais il n'est jamais exécuté.

## Installation et lancement sous Windows PowerShell

Depuis le dossier `Bug_Predictor_V3` :

```powershell
..\..\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app\app.py
```

Adaptez le chemin d'activation si votre environnement virtuel est placé ailleurs. Vérifiez le Python réellement utilisé avec `python -c "import sys; print(sys.executable)"`.

## Si une erreur HTTP 500 apparaît

Le terminal qui exécute Flask contient le traceback complet. Pour afficher temporairement le type et le message de l'exception dans la réponse HTTP en développement local :

```powershell
$env:BUG_PREDICTOR_SHOW_ERRORS = "1"
python app\app.py
```

Désactivez cette option avant tout déploiement public (`Remove-Item Env:BUG_PREDICTOR_SHOW_ERRORS`). Ne partagez pas publiquement les messages de diagnostic s'ils contiennent des chemins locaux.

## Limites

- Fichiers acceptés : `.py` et `.zip` contenant des fichiers `.py`.
- Les dossiers `venv`, `.venv`, `env`, `.git`, `node_modules`, `__pycache__`, etc. sont ignorés.
- Le code n'est jamais exécuté.
- Les métriques Python Radon sont rapprochées d'un modèle entraîné sur NASA JM1 (C/C++) : les scores sont indicatifs et ne constituent pas une validation inter-langage.

## Correctif complémentaire — extraction des fonctions Radon

Les extraits de fonctions ne sont plus reconstruits à partir des seules bornes `lineno/endline` de Radon. Ces bornes peuvent, selon la version et certains fichiers, ne conserver que l'en-tête `def ...:`. Le code associe désormais chaque bloc de complexité à son nœud `FunctionDef`/`AsyncFunctionDef` de l'AST, récupère le segment source complet avec `ast.get_source_segment()` (et utilise `ast.unparse()` en secours), puis valide l'extrait avant `analyze()` et `h_visit()`.

Ce correctif évite qu'une fonction incomplète fasse échouer `/predict_code` ou `/predict_files` avec une erreur HTTP 500. Les erreurs de syntaxe Python du fichier complet restent signalées comme erreurs utilisateur.
