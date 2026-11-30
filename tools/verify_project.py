"""Contrôles locaux sans démarrer Flask ni charger le modèle ML.

Usage: python tools/verify_project.py
"""
from __future__ import annotations

import json
import py_compile
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = [
    "app/app.py",
    "app/templates/index.html",
    "models/bug_predictor.joblib",
    "models/model_info.json",
    "models/scaler.joblib",
    "data/sample/exemple_kc1.csv",
    "requirements.txt",
    "requirements-dev.txt",
    "Dockerfile.production",
    "docker-compose.yml",
]

def main() -> int:
    errors: list[str] = []
    for relative in REQUIRED:
        if not (ROOT / relative).is_file():
            errors.append(f"Fichier requis absent : {relative}")

    info_path = ROOT / "models/model_info.json"
    if info_path.is_file():
        try:
            info = json.loads(info_path.read_text(encoding="utf-8"))
            if not isinstance(info.get("features"), list) or not info["features"]:
                errors.append("model_info.json : liste features absente ou vide")
            threshold = float(info["threshold"])
            if not 0 <= threshold <= 1:
                errors.append("model_info.json : threshold doit être entre 0 et 1")
        except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            errors.append(f"model_info.json invalide : {exc}")

    source_dirs = ["app", "src", "tests", "tools"]
    for folder in source_dirs:
        base = ROOT / folder
        if base.exists():
            for path in base.rglob("*.py"):
                try:
                    py_compile.compile(str(path), doraise=True)
                except py_compile.PyCompileError as exc:
                    errors.append(f"Erreur de compilation {path.relative_to(ROOT)} : {exc}")

    if errors:
        print("ÉCHEC — vérification du projet")
        for item in errors:
            print(f" - {item}")
        return 1

    print("OK — fichiers requis présents, model_info.json valide, compilation Python réussie.")
    print("Note : ce contrôle ne remplace pas pytest, les tests API, ni un test Docker.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
