"""
Bug Predictor - version renforcée de l'API Flask.
Conserve les endpoints existants pour rester compatible avec index.html.
À placer dans app/app.py (avec explain.py dans le même dossier).
"""

from __future__ import annotations

import ast
import codecs
import io
import json
import logging
import os
import stat
import subprocess
import tempfile
import zipfile
from pathlib import PurePosixPath
from urllib.parse import urlparse

import joblib
import numpy as np
import pandas as pd
from flask import Flask, Response, jsonify, render_template, request, send_file
from werkzeug.exceptions import HTTPException
from werkzeug.utils import secure_filename

try:
    from .explain import contributions, top_factors
except ImportError:  # exécution directe : python app/app.py
    from explain import contributions, top_factors

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.abspath(os.path.join(BASE_DIR, ".."))
MODELS_DIR = os.environ.get("BUG_PREDICTOR_MODELS_DIR") or os.path.join(PROJECT_DIR, "models")
SAMPLE_CSV = os.path.join(PROJECT_DIR, "data", "sample", "exemple_kc1.csv")

MAX_REQUEST_BYTES = 10 * 1024 * 1024
MAX_CSV_ROWS = 50_000
MAX_CODE_CHARS = 100_000
MAX_PY_FILES = 200
MAX_ZIP_UNCOMPRESSED = 5 * 1024 * 1024
MAX_FUNCTIONS = 500
MAX_ZIP_RATIO = 100
MAX_SINGLE_SOURCE_BYTES = 1 * 1024 * 1024
SKIP_DIRS = {
    "venv",
    ".venv",
    "env",
    ".env",
    "site-packages",
    "node_modules",
    ".git",
    "__pycache__",
    ".pytest_cache",
}

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger("bug_predictor")


class UserError(ValueError):
    """Erreur d'entrée utilisateur affichable dans l'interface."""


class TooManyFunctions(UserError):
    """Limite MAX_FUNCTIONS dépassée : doit interrompre toute l'analyse."""


def load_artifacts():
    """
    Charger uniquement des artefacts générés par votre propre pipeline.
    joblib/pickle peut exécuter du code au chargement : ne jamais charger
    un fichier joblib reçu d'un utilisateur ou provenant d'une source inconnue.
    """
    model_path = os.path.join(MODELS_DIR, "bug_predictor.joblib")
    info_path = os.path.join(MODELS_DIR, "model_info.json")

    if not os.path.isfile(model_path) or not os.path.isfile(info_path):
        raise RuntimeError(
            "Artefacts absents. Exécutez les notebooks d'entraînement "
            "et vérifiez models/bug_predictor.joblib et model_info.json."
        )

    with open(info_path, encoding="utf-8") as stream:
        info = json.load(stream)

    required = {"features", "threshold"}
    missing = required - set(info)
    if missing:
        raise RuntimeError(f"Clés absentes dans model_info.json : {sorted(missing)}")

    features = info["features"]
    if (
        not isinstance(features, list)
        or not features
        or not all(isinstance(col, str) and col.strip() for col in features)
    ):
        raise RuntimeError("La liste 'features' dans model_info.json est invalide.")
    if len(features) != len(set(features)):
        raise RuntimeError("La liste des features contient des doublons.")

    threshold = float(info["threshold"])
    high_risk = float(info.get("high_risk_threshold", 0.70))
    if not (0 <= threshold <= 1 and 0 <= high_risk <= 1):
        raise RuntimeError("Les seuils du modèle doivent être compris entre 0 et 1.")

    # IMPORTANT : le modèle doit être un artefact local de confiance.
    estimator = joblib.load(model_path)
    if not hasattr(estimator, "predict_proba"):
        raise RuntimeError("Le pipeline sauvegardé doit exposer predict_proba().")

    return estimator, info, features, threshold, max(high_risk, threshold)


model, INFO, FEATURES, THRESHOLD, HIGH_RISK = load_artifacts()
MODEL_NAME = INFO.get("model", type(model).__name__)

app = Flask(__name__)
app.config.update(
    MAX_CONTENT_LENGTH=MAX_REQUEST_BYTES,
    JSON_SORT_KEYS=False,
)
app.json.ensure_ascii = False


def error(message: str, status: int = 400):
    return jsonify({"error": message}), status


def risk_level(score_value: float) -> str:
    if score_value >= HIGH_RISK:
        return "Élevé"
    if score_value >= THRESHOLD:
        return "Moyen"
    return "Faible"


def read_csv_robust(raw: bytes) -> pd.DataFrame:
    """Lecture CSV avec détection encodage/séparateur et erreurs explicites."""
    if not raw:
        raise UserError("Le fichier CSV est vide.")

    if raw.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        encodings = ("utf-16",)
    else:
        encodings = ("utf-8-sig", "cp1252")

    decoded = None
    for encoding in encodings:
        try:
            decoded = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue

    if decoded is None or "\x00" in decoded:
        raise UserError("Encodage non reconnu. Réenregistrez le fichier en CSV UTF-8.")

    first_line = next((line for line in decoded.splitlines() if line.strip()), "")
    if not first_line:
        raise UserError("Le fichier CSV ne contient aucune donnée.")

    separators = [",", ";", "\t", "|"]
    separator = max(separators, key=first_line.count)
    if first_line.count(separator) == 0:
        raise UserError("Séparateur CSV introuvable. Utilisez le modèle téléchargeable depuis /template.")

    try:
        df = pd.read_csv(
            io.StringIO(decoded),
            sep=separator,
            on_bad_lines="error",
            low_memory=False,
        )
    except Exception as exc:
        raise UserError(f"Lecture CSV impossible : {type(exc).__name__}.") from exc

    if df.empty:
        raise UserError("Le CSV ne contient aucune ligne de données.")
    if len(df) > MAX_CSV_ROWS:
        raise UserError(f"Le CSV dépasse la limite de {MAX_CSV_ROWS} lignes.")
    if df.columns.duplicated().any():
        duplicates = df.columns[df.columns.duplicated()].astype(str).tolist()
        raise UserError(f"Colonnes dupliquées : {', '.join(duplicates)}")
    return df


def prepare_matrix(df: pd.DataFrame) -> pd.DataFrame:
    """Valide les métriques et restitue les colonnes dans l'ordre d'entraînement."""
    if not isinstance(df, pd.DataFrame) or df.empty:
        raise UserError("Aucune ligne à analyser.")

    clean = df.copy()
    clean.columns = [str(column).strip() for column in clean.columns]

    if clean.columns.duplicated().any():
        raise UserError("Le fichier contient des noms de colonnes dupliqués.")

    missing = [feature for feature in FEATURES if feature not in clean.columns]
    if missing:
        raise UserError(f"Colonnes manquantes : {', '.join(missing)}")

    X = clean.loc[:, FEATURES].apply(pd.to_numeric, errors="coerce")
    bad_rows = X.isna().any(axis=1)
    if bad_rows.any():
        raise UserError(f"{int(bad_rows.sum())} ligne(s) contiennent des valeurs manquantes ou non numériques.")

    values = X.to_numpy(dtype=float)
    if not np.isfinite(values).all():
        raise UserError("Les métriques contiennent NaN ou une valeur infinie.")
    if (values < 0).any():
        raise UserError("Les métriques doivent être positives ou nulles.")

    return X.astype(float)


def score(X: pd.DataFrame) -> np.ndarray:
    """Score du modèle. Il ne doit pas être interprété comme une probabilité calibrée."""
    scores = np.asarray(model.predict_proba(X)[:, 1], dtype=float)
    if not np.isfinite(scores).all():
        raise RuntimeError("Le modèle a produit un score non fini.")
    return np.clip(scores, 0.0, 1.0)


def explain_rows(X: pd.DataFrame) -> list[str]:
    matrix = contributions(model, X, FEATURES)
    if matrix is None:
        return ["Explication non disponible pour ce type de modèle."] * len(X)
    return top_factors(matrix, FEATURES)


def results_frame(X: pd.DataFrame) -> pd.DataFrame:
    scores = score(X)
    return pd.DataFrame(
        {
            "Ligne": np.arange(1, len(X) + 1),
            "Prediction": np.where(scores >= THRESHOLD, "Bug", "Pas de bug"),
            # Nom conservé pour compatibilité avec l'interface existante.
            "Probabilite_Bug": np.round(scores, 3),
            "Score_Risque": np.round(scores, 3),
            "Risque": [risk_level(value) for value in scores],
            "Facteurs": explain_rows(X),
        }
    ).sort_values("Score_Risque", ascending=False, kind="stable")


def csv_from_request() -> pd.DataFrame:
    uploaded = request.files.get("file")
    if uploaded is None or not uploaded.filename:
        raise UserError("Aucun fichier CSV envoyé.")
    safe_name = secure_filename(uploaded.filename)
    if not safe_name.lower().endswith(".csv"):
        raise UserError("Le fichier doit être au format .csv.")
    return prepare_matrix(read_csv_robust(uploaded.read()))


def _flatten_blocks(blocks):
    """Aplatit les blocs radon : fonctions, méthodes de classes et fonctions imbriquées.

    cc_visit() ne renvoie au premier niveau que les fonctions et les classes ;
    les méthodes sont dans Class.methods et les fonctions internes dans .closures.
    """
    for block in blocks:
        kind = type(block).__name__
        if kind == "Function":
            yield block
            yield from _flatten_blocks(getattr(block, "closures", []))
        elif kind == "Class":
            yield from _flatten_blocks(getattr(block, "methods", []))


def python_function_metrics(code: str) -> list[dict]:
    """Extrait les métriques Radon d'un code Python sans jamais exécuter le code."""
    import textwrap

    try:
        from radon.complexity import cc_visit
        from radon.metrics import h_visit
        from radon.raw import analyze
    except ImportError as exc:
        raise ImportError("La bibliothèque radon est absente. Installez-la avec : python -m pip install radon") from exc

    if not isinstance(code, str) or not code.strip():
        raise UserError("Le fichier est vide ou ne contient pas de code Python.")
    if len(code) > MAX_CODE_CHARS:
        raise UserError(f"Code trop long (maximum : {MAX_CODE_CHARS} caractères).")

    # Parser le fichier complet une seule fois. Les bornes endline de Radon
    # peuvent être imprécises selon les versions et produire un extrait limité
    # à la ligne "def ...:", sans le corps de la fonction.
    try:
        syntax_tree = ast.parse(code)
        blocks = list(_flatten_blocks(cc_visit(code)))
    except SyntaxError as exc:
        location = f"ligne {exc.lineno}" if exc.lineno else "ligne inconnue"
        raise UserError(f"Syntaxe Python invalide ({location}) : {exc.msg or 'erreur de syntaxe'}.") from exc
    except Exception as exc:
        logger.exception("Échec Radon pendant l'analyse syntaxique")
        raise UserError(f"Radon n'a pas pu analyser ce code ({type(exc).__name__}). Vérifiez la syntaxe et la version Python utilisée.") from exc

    if not blocks:
        raise UserError("Aucune fonction Python détectée. Ajoutez au moins une fonction avec def.")
    if len(blocks) > MAX_FUNCTIONS:
        raise TooManyFunctions(f"Le code contient trop de fonctions (maximum : {MAX_FUNCTIONS}).")

    # Associer chaque bloc Radon à son nœud AST réel : on ne découpe plus le
    # source avec block.endline, qui peut exclure le corps de certaines fonctions.
    function_nodes = {}
    for node in ast.walk(syntax_tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            function_nodes[node.lineno] = node

    results = []
    for block in blocks:
        try:
            node = function_nodes.get(int(block.lineno))
            if node is None:
                raise ValueError("Nœud AST introuvable pour cette fonction")

            snippet = ast.get_source_segment(code, node)
            if not snippet or not snippet.strip():
                snippet = ast.unparse(node)
            snippet = textwrap.dedent(snippet).strip() + "\n"
            ast.parse(snippet)  # garde-fou avant les appels Radon
            raw = analyze(snippet)
            report = h_visit(snippet)
            halstead = report.total
            # Les fonctions sans opérande/opérateur peuvent produire un rapport vide
            # selon la version de Radon : des zéros sont plus sûrs qu'un HTTP 500.
            if halstead is None:
                h1 = h2 = n1 = n2 = volume = difficulty = effort = bugs = duration = 0.0
                length = 0.0
            else:
                h1, h2 = float(halstead.h1), float(halstead.h2)
                n1, n2 = float(halstead.N1), float(halstead.N2)
                length = float(halstead.length)
                volume = float(halstead.volume)
                difficulty = float(halstead.difficulty)
                effort = float(halstead.effort)
                bugs = float(halstead.bugs)
                duration = float(halstead.time)

            vg = float(block.complexity)
            metrics = {
                "loc": float(raw.loc),
                "v(g)": vg,
                "ev(g)": 1.0,
                "iv(g)": vg,
                "n": length,
                "v": volume,
                "l": 1.0 / difficulty if difficulty > 0 else 1.0,
                "d": difficulty,
                "i": volume / difficulty if difficulty > 0 else volume,
                "e": effort,
                "b": bugs,
                "t": duration,
                "lOCode": float(raw.sloc),
                "lOComment": float(raw.single_comments + raw.multi),
                "lOBlank": float(raw.blank),
                "locCodeAndComment": float(max(raw.comments - raw.single_comments, 0)),
                "uniq_Op": h1,
                "uniq_Opnd": h2,
                "total_Op": n1,
                "total_Opnd": n2,
                "branchCount": max(0.0, 2.0 * (vg - 1.0)),
            }
            if set(metrics) != set(FEATURES):
                raise RuntimeError("Le schéma des métriques Python ne correspond pas aux features du modèle.")
            if not np.isfinite(np.asarray(list(metrics.values()), dtype=float)).all():
                raise UserError("Radon a produit une métrique non numérique ou infinie.")
        except UserError:
            raise
        except Exception as exc:
            logger.exception("Échec extraction métriques pour la fonction %s", getattr(block, "name", "inconnue"))
            raise UserError(
                f"Impossible d'extraire les métriques de la fonction '{getattr(block, 'name', 'inconnue')}' "
                f"(Radon : {type(exc).__name__}). Essayez de simplifier cette fonction."
            ) from exc

        results.append({
            "name": f"{block.classname}.{block.name}" if getattr(block, "classname", None) else block.name,
            "line": int(block.lineno),
            "metrics": metrics,
        })
    return results


def analyze_functions(functions: list[dict]) -> list[dict]:
    if not functions:
        raise UserError("Aucune fonction à analyser.")
    try:
        X = prepare_matrix(pd.DataFrame([item["metrics"] for item in functions]))
        scores = score(X)
        explanations = explain_rows(X)
    except UserError:
        raise
    except Exception as exc:
        logger.exception("Échec de prédiction des fonctions Python")
        raise RuntimeError(f"Le modèle n'a pas pu traiter les métriques Python ({type(exc).__name__}).") from exc

    rows = []
    for function, value, explanation in zip(functions, scores, explanations, strict=False):
        rows.append({
            "Fonction": function["name"],
            "Ligne": function["line"],
            "loc": int(function["metrics"]["loc"]),
            "v(g)": float(function["metrics"]["v(g)"]),
            "Probabilite_Bug": round(float(value), 3),
            "Score_Risque": round(float(value), 3),
            "Prediction": "Bug" if value >= THRESHOLD else "Pas de bug",
            "Risque": risk_level(float(value)),
            "Facteurs": explanation,
        })
    return sorted(rows, key=lambda row: row["Score_Risque"], reverse=True)


def extract_python_sources(uploads) -> tuple[dict[str, str], list[str]]:
    """Lit les .py et les ZIP sans extraction sur disque et vérifie les membres ZIP."""
    sources: dict[str, str] = {}
    ignored: list[str] = []
    total_uncompressed = 0

    for upload in uploads:
        if not upload or not upload.filename:
            continue

        display_name = secure_filename(upload.filename)
        raw = upload.read()
        if len(raw) > MAX_REQUEST_BYTES:
            raise UserError(f"Fichier trop volumineux : {display_name}.")

        if display_name.lower().endswith(".py"):
            if len(raw) > MAX_SINGLE_SOURCE_BYTES:
                raise UserError(f"Fichier Python trop volumineux : {display_name}.")
            try:
                sources[display_name] = raw.decode("utf-8-sig")
            except UnicodeDecodeError as exc:
                raise UserError(f"Encodage UTF-8 invalide : {display_name}.") from exc

        elif display_name.lower().endswith(".zip"):
            try:
                archive = zipfile.ZipFile(io.BytesIO(raw))
            except zipfile.BadZipFile as exc:
                raise UserError(f"Archive ZIP invalide : {display_name}.") from exc

            with archive:
                members = []
                for info in archive.infolist():
                    if info.is_dir():
                        continue

                    normalized = info.filename.replace("\\", "/")
                    path = PurePosixPath(normalized)

                    # Bloque les chemins absolus, traversées ../ et liens symboliques.
                    mode = info.external_attr >> 16
                    if path.is_absolute() or ".." in path.parts or stat.S_ISLNK(mode):
                        raise UserError(f"Chemin dangereux détecté dans le ZIP : {info.filename}")

                    if any(part.casefold() in {name.casefold() for name in SKIP_DIRS} for part in path.parts):
                        continue
                    if path.suffix.lower() != ".py":
                        continue

                    if info.file_size > MAX_SINGLE_SOURCE_BYTES:
                        raise UserError(f"Fichier trop volumineux dans le ZIP : {info.filename}")
                    if info.compress_size == 0 and info.file_size > 0:
                        raise UserError(f"Archive suspecte : {info.filename}")
                    if info.compress_size > 0 and info.file_size / info.compress_size > MAX_ZIP_RATIO:
                        raise UserError(f"Taux de compression suspect : {info.filename}")

                    total_uncompressed += info.file_size
                    if total_uncompressed > MAX_ZIP_UNCOMPRESSED:
                        raise UserError("Le contenu décompressé dépasse 5 Mo.")

                    members.append((path.as_posix(), info))

                for relative_name, info in members:
                    try:
                        content = archive.read(info)
                    except (RuntimeError, zipfile.BadZipFile, OSError) as exc:
                        raise UserError(f"Impossible de lire {relative_name} dans le ZIP (archive corrompue ou fichier chiffré).") from exc
                    try:
                        text = content.decode("utf-8-sig")
                    except UnicodeDecodeError:
                        ignored.append(f"{relative_name} : encodage UTF-8 invalide")
                        continue

                    key = f"{display_name}/{relative_name}"
                    if key in sources:
                        raise UserError(f"Entrée ZIP dupliquée : {relative_name}")
                    sources[key] = text
        else:
            raise UserError(f"Format non pris en charge : {display_name} (.py ou .zip attendu).")

        if len(sources) > MAX_PY_FILES:
            raise UserError(f"Trop de fichiers Python (maximum : {MAX_PY_FILES}).")

    if not sources:
        raise UserError("Aucun fichier Python analysable n'a été fourni.")
    return sources, ignored


@app.get("/")
def home():
    return render_template("index.html")


@app.get("/health")
def health():
    return jsonify({"status": "ok", "model_loaded": model is not None})


@app.get("/info")
def info():
    return jsonify(
        {
            "model": MODEL_NAME,
            "threshold": round(THRESHOLD, 3),
            "high_risk_threshold": round(HIGH_RISK, 3),
            "features": FEATURES,
            "score_name": "score_risque",
            "score_is_calibrated_probability": False,
        }
    )


@app.get("/metrics")
def metrics():
    return jsonify(
        {
            "model": MODEL_NAME,
            "trained_on": INFO.get("trained_on"),
            "external_test": INFO.get("external_test"),
            "n_train": INFO.get("n_train"),
            "n_test": INFO.get("n_test"),
            "threshold": round(THRESHOLD, 3),
            "high_risk_threshold": round(HIGH_RISK, 3),
            "metrics_kc1": INFO.get("metrics_kc1", {}),
            "top_features": INFO.get("top_features", []),
            "ranking_kc1": INFO.get("ranking_kc1", {}),
            "note": (
                "Le score est un indicateur de risque destiné au classement. "
                "Il ne représente pas une probabilité calibrée de défaut."
            ),
        }
    )


@app.get("/template")
def template_csv():
    if os.path.isfile(SAMPLE_CSV):
        return send_file(
            SAMPLE_CSV,
            mimetype="text/csv",
            as_attachment=True,
            download_name="exemple_metriques.csv",
        )
    return Response(
        ",".join(FEATURES) + "\n",
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=exemple_metriques.csv"},
    )


@app.post("/predict")
def predict():
    try:
        frame = results_frame(csv_from_request())
        total = len(frame)
        predicted_bugs = int((frame["Prediction"] == "Bug").sum())
        counts = frame["Risque"].value_counts()
        return jsonify(
            {
                "total_files": total,
                "total_bugs_predits": predicted_bugs,
                "pourcentage_bugs": round(100 * predicted_bugs / total, 1),
                "repartition_risque": {level: int(counts.get(level, 0)) for level in ("Élevé", "Moyen", "Faible")},
                "seuil": round(THRESHOLD, 3),
                "modele": MODEL_NAME,
                "results": frame.head(50).to_dict(orient="records"),
            }
        )
    except UserError as exc:
        return error(str(exc))
    except HTTPException:
        raise
    except Exception:
        logger.exception("Erreur endpoint /predict")
        return error("Erreur interne pendant la prédiction.", 500)


@app.post("/predict_csv")
def predict_csv():
    try:
        frame = results_frame(csv_from_request())
        return Response(
            frame.to_csv(index=False),
            mimetype="text/csv; charset=utf-8",
            headers={"Content-Disposition": "attachment; filename=resultats_bug_predictor.csv"},
        )
    except UserError as exc:
        return error(str(exc))
    except HTTPException:
        raise
    except Exception:
        logger.exception("Erreur endpoint /predict_csv")
        return error("Erreur interne pendant l'export CSV.", 500)


@app.post("/predict_one")
def predict_one():
    try:
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict) or not isinstance(payload.get("features"), dict):
            raise UserError("Le JSON doit contenir un objet 'features'.")

        values = payload["features"]
        missing = [feature for feature in FEATURES if feature not in values]
        if missing:
            raise UserError(f"Métriques manquantes : {', '.join(missing)}")

        X = prepare_matrix(pd.DataFrame([{feature: values[feature] for feature in FEATURES}]))
        value = float(score(X)[0])
        matrix = contributions(model, X, FEATURES)
        factors = []
        if matrix is not None:
            indices = np.argsort(-matrix[0])[:3]
            factors = [
                {"metrique": FEATURES[i], "contribution": round(float(matrix[0][i]), 3)}
                for i in indices
                if matrix[0][i] > 0.05
            ]

        return jsonify(
            {
                "Prediction": "Bug" if value >= THRESHOLD else "Pas de bug",
                "Probabilite_Bug": round(value, 3),  # conservé pour index.html
                "Score_Risque": round(value, 3),
                "Risque": risk_level(value),
                "seuil": round(THRESHOLD, 3),
                "facteurs": factors,
                "note": "Score de risque non calibré, pas une probabilité exacte.",
            }
        )
    except UserError as exc:
        return error(str(exc))
    except HTTPException:
        raise
    except Exception:
        logger.exception("Erreur endpoint /predict_one")
        return error("Erreur interne pendant la prédiction du module.", 500)


@app.post("/predict_code")
def predict_code():
    try:
        payload = request.get_json(silent=True)
        code = payload.get("code") if isinstance(payload, dict) else None
        if not isinstance(code, str) or not code.strip():
            raise UserError("Collez du code Python dans la zone de texte.")
        if len(code) > MAX_CODE_CHARS:
            raise UserError(f"Code trop long (maximum : {MAX_CODE_CHARS} caractères).")

        functions = python_function_metrics(code)
        rows = analyze_functions(functions)
        return jsonify(
            {
                "results": rows,
                "seuil": round(THRESHOLD, 3),
                "avertissement": (
                    "Analyse expérimentale : modèle entraîné sur des métriques NASA de projets "
                    "C/C++. Les métriques Python ne sont pas directement équivalentes ; "
                    "ev(g) et iv(g) sont approximés."
                ),
            }
        )
    except UserError as exc:
        return error(str(exc))
    except ImportError:
        return error("Installez la dépendance radon : pip install radon.", 501)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Erreur endpoint /predict_code")
        message = "Erreur interne pendant l'analyse du code. Consultez le terminal Flask pour le détail."
        if os.getenv("BUG_PREDICTOR_SHOW_ERRORS", "0").lower() in {"1", "true", "yes"}:
            message += f" ({type(exc).__name__}: {str(exc)[:300]})"
        return error(message, 500)


@app.post("/predict_files")
def predict_files():
    try:
        uploads = request.files.getlist("files")
        sources, ignored = extract_python_sources(uploads)

        functions = []
        for filename, source in sources.items():
            try:
                for function in python_function_metrics(source):
                    function["name"] = f"{filename} :: {function['name']}"
                    functions.append(function)
                    if len(functions) > MAX_FUNCTIONS:
                        raise TooManyFunctions(
                            f"Trop de fonctions (maximum : {MAX_FUNCTIONS}). Divisez le projet en plusieurs analyses."
                        )
            except TooManyFunctions:
                raise
            except UserError as exc:
                ignored.append(f"{filename} : {exc}")

        if not functions:
            details = " | ".join(ignored[:5])
            raise UserError("Aucune fonction analysable dans les fichiers fournis. Vérifiez que les fichiers contiennent des fonctions Python (def ...). " + details)

        rows = analyze_functions(functions)
        return jsonify(
            {
                "results": rows[:200],
                "total_fonctions": len(rows),
                "total_bugs_predits": sum(row["Prediction"] == "Bug" for row in rows),
                "fichiers_analyses": len(sources),
                "fichiers_ignores": ignored[:20],
                "seuil": round(THRESHOLD, 3),
                "avertissement": (
                    "Analyse expérimentale : le modèle a été entraîné sur NASA C/C++; "
                    "les métriques extraites de Python sont des approximations."
                ),
            }
        )
    except UserError as exc:
        return error(str(exc))
    except ImportError:
        return error("Installez la dépendance radon : pip install radon.", 501)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Erreur endpoint /predict_files")
        message = "Erreur interne pendant l'analyse des fichiers. Consultez le terminal Flask pour le détail."
        if os.getenv("BUG_PREDICTOR_SHOW_ERRORS", "0").lower() in {"1", "true", "yes"}:
            message += f" ({type(exc).__name__}: {str(exc)[:300]})"
        return error(message, 500)


@app.after_request
def security_headers(response):
    """En-têtes de sécurité de base (l'interface n'utilise aucune ressource externe ni script/style en ligne)."""
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
        "base-uri 'self'; form-action 'self'; frame-ancestors 'none'",
    )
    return response


@app.errorhandler(413)
def request_too_large(_exc):
    return error("Requête trop volumineuse (limite : 10 Mo).", 413)


@app.errorhandler(404)
def not_found(_exc):
    return error("Endpoint introuvable.", 404)


@app.errorhandler(405)
def method_not_allowed(exc):
    response, status = error("Méthode non autorisée pour cet endpoint.", 405)
    if getattr(exc, "valid_methods", None):
        response.headers["Allow"] = ", ".join(sorted(exc.valid_methods))
    return response, status


@app.post("/predict_git")
def predict_git():
    """Clone un dépôt public HTTPS GitHub/GitLab et analyse ses fichiers Python."""
    try:
        payload = request.get_json(silent=True)
        if payload is None:
            payload = {}
        if not isinstance(payload, dict):
            raise UserError("Le JSON doit être un objet contenant 'url'.")
        repo_url = payload.get("url", "")
        if not isinstance(repo_url, str) or len(repo_url) > 500:
            raise UserError("URL du dépôt invalide.")
        try:
            parsed = urlparse(repo_url.strip())
            explicit_port = parsed.port  # lève ValueError si le port est invalide
        except ValueError as exc:
            raise UserError("URL du dépôt invalide.") from exc
        allowed_hosts = {"github.com", "www.github.com", "gitlab.com", "www.gitlab.com"}
        if parsed.scheme != "https" or parsed.hostname not in allowed_hosts or not parsed.path.strip("/"):
            raise UserError("Utilisez un lien HTTPS public GitHub ou GitLab.")
        if parsed.username or parsed.password or parsed.query or parsed.fragment or explicit_port is not None:
            raise UserError("Cette URL de dépôt n'est pas acceptée.")
        if len([part for part in parsed.path.split("/") if part]) < 2:
            raise UserError("Le lien doit désigner un dépôt (propriétaire/dépôt), pas seulement un compte.")
        with tempfile.TemporaryDirectory(prefix="bug-predictor-") as tmp:
            target = os.path.join(tmp, "repo")
            try:
                subprocess.run(
                    ["git", "clone", "--depth", "1", "--single-branch", "--no-tags",
                     "--filter=blob:limit=1m", "--", repo_url.strip(), target],
                    check=True, capture_output=True, text=True, timeout=60,
                    env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
                )
            except FileNotFoundError as exc:
                raise UserError("Git n'est pas installé sur le serveur.") from exc
            except subprocess.TimeoutExpired as exc:
                raise UserError("Le clonage a dépassé 60 secondes. Essayez un dépôt plus petit.") from exc
            except subprocess.CalledProcessError as exc:
                raise UserError("Impossible de cloner ce dépôt. Vérifiez qu'il est public et que le lien est correct.") from exc

            skip = SKIP_DIRS | {".github", ".idea", ".vscode"}
            paths = []
            total_bytes = 0
            for root, dirs, files in os.walk(target):
                dirs[:] = [d for d in dirs if d not in skip]
                for filename in files:
                    if filename.lower().endswith(".py"):
                        full = os.path.join(root, filename)
                        if os.path.islink(full):  # ne jamais suivre un lien vers un fichier du serveur
                            continue
                        size = os.path.getsize(full)
                        total_bytes += size
                        paths.append(full)
                        if len(paths) > MAX_PY_FILES or total_bytes > MAX_ZIP_UNCOMPRESSED:
                            raise UserError("Le dépôt dépasse les limites d'analyse (200 fichiers Python ou 5 Mo).")
            if not paths:
                raise UserError("Aucun fichier Python détecté dans ce dépôt.")
            all_rows = []
            for path in paths:
                try:
                    with open(path, encoding="utf-8-sig") as stream:
                        code = stream.read(MAX_SINGLE_SOURCE_BYTES + 1)
                    if len(code.encode("utf-8")) > MAX_SINGLE_SOURCE_BYTES:
                        continue
                    functions = python_function_metrics(code)
                    rows = analyze_functions(functions)
                    relative = os.path.relpath(path, target).replace(os.sep, "/")
                    for row in rows:
                        row["Fichier"] = relative
                    all_rows.extend(rows)
                except (UserError, UnicodeDecodeError, OSError):
                    continue
            if not all_rows:
                raise UserError("Aucune fonction Python exploitable n'a été trouvée dans ce dépôt.")
            all_rows.sort(key=lambda row: row["Score_Risque"], reverse=True)
            return jsonify({
                "repository": parsed.netloc + parsed.path,
                "files_scanned": len(paths),
                "functions_scanned": len(all_rows),
                "results": all_rows[:100],
                "seuil": round(THRESHOLD, 3),
                "avertissement": "Analyse expérimentale : les métriques Radon extraites de Python sont rapprochées d'un modèle entraîné sur NASA JM1/KC1. Les scores servent à prioriser une revue humaine et ne prouvent pas la présence d'un bug."
            })
    except UserError as exc:
        return error(str(exc))
    except HTTPException:
        raise
    except Exception:
        logger.exception("Erreur endpoint /predict_git")
        return error("Erreur interne pendant l'analyse du dépôt Git.", 500)



if __name__ == "__main__":
    # debug uniquement en local ; jamais en production.
    debug = os.getenv("FLASK_DEBUG", "0").lower() in {"1", "true", "yes"}
    app.run(host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "5000")), debug=debug)
