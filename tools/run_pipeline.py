"""Exécute les notebooks dans le bon ordre (01 -> 02 -> 03 -> 04) depuis la racine du projet.

Usage :
    python tools/run_pipeline.py            # tous les notebooks
    python tools/run_pipeline.py 03 04      # seulement certains notebooks

Pourquoi : le notebook 03 complète models/model_info.json ; relancer le 02 efface ses clés.
Ce script garantit donc que l'ordre est toujours respecté. Les notebooks sont exécutés
sur place (les sorties sont enregistrées dans les .ipynb).
"""
from __future__ import annotations

import sys
from pathlib import Path

import nbformat
from nbconvert.preprocessors import CellExecutionError, ExecutePreprocessor

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOKS = ROOT / "notebooks"
ORDER = [
    "01_exploration_preprocessing.ipynb",
    "02_model_training.ipynb",
    "03_ranking_evaluation.ipynb",
    "04_improvements.ipynb",
]


def run(path: Path) -> None:
    print(f"==> {path.name}", flush=True)
    nb = nbformat.read(path, as_version=4)
    executor = ExecutePreprocessor(timeout=3600, kernel_name="python3")
    try:
        executor.preprocess(nb, {"metadata": {"path": str(NOTEBOOKS)}})
    except CellExecutionError:
        nbformat.write(nb, path)  # garde la trace de l'erreur pour le débogage
        raise
    nbformat.write(nb, path)


def main(argv: list[str]) -> int:
    wanted = [n for n in ORDER if not argv or any(n.startswith(a) for a in argv)]
    missing = [n for n in wanted if not (NOTEBOOKS / n).exists()]
    if missing:
        print("Notebooks introuvables :", ", ".join(missing))
        return 1
    for name in wanted:
        run(NOTEBOOKS / name)
    print("Pipeline terminé.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
