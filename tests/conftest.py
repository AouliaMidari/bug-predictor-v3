"""Fixtures communes : un petit modèle synthétique est entraîné dans un dossier temporaire,
donc les tests tournent partout (CI comprise) sans les données NASA ni le modèle réel."""

import importlib.util
import json
import os
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

ROOT = Path(__file__).resolve().parents[1]
APP_DIR = ROOT / "app"

FEATURES = [
    "loc",
    "v(g)",
    "ev(g)",
    "iv(g)",
    "n",
    "v",
    "l",
    "d",
    "i",
    "e",
    "b",
    "t",
    "lOCode",
    "lOComment",
    "lOBlank",
    "locCodeAndComment",
    "uniq_Op",
    "uniq_Opnd",
    "total_Op",
    "total_Opnd",
    "branchCount",
]


@pytest.fixture(scope="session")
def synthetic_data():
    rng = np.random.default_rng(0)
    n = 400
    base = rng.lognormal(mean=2.5, sigma=1.0, size=n)
    X = pd.DataFrame({f: base * rng.uniform(0.5, 1.5, n) for f in FEATURES})
    y = (np.log1p(X["loc"]) + rng.normal(0, 0.8, n) > np.log1p(X["loc"]).median()).astype(int)
    return X, y


@pytest.fixture(scope="session")
def model_dir(tmp_path_factory, synthetic_data):
    X, y = synthetic_data
    pipe = Pipeline(
        [
            ("log", FunctionTransformer(np.log1p)),
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(class_weight="balanced", max_iter=1000)),
        ]
    ).fit(X, y)
    d = tmp_path_factory.mktemp("models")
    joblib.dump(pipe, d / "bug_predictor.joblib")
    info = {
        "model": "Régression Logistique",
        "threshold": 0.5,
        "high_risk_threshold": 0.7,
        "features": FEATURES,
        "trained_on": "synthétique",
        "external_test": "synthétique",
        "n_train": len(X),
        "n_test": 0,
        "metrics_kc1": {},
        "top_features": [],
        "ranking_kc1": {},
    }
    (d / "model_info.json").write_text(json.dumps(info), encoding="utf-8")
    return d


@pytest.fixture(scope="session")
def appmod(model_dir):
    os.environ["BUG_PREDICTOR_MODELS_DIR"] = str(model_dir)
    sys.path.insert(0, str(APP_DIR))
    spec = importlib.util.spec_from_file_location("bug_predictor_app", APP_DIR / "app.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["bug_predictor_app"] = module  # Flask en déduit le dossier templates/
    spec.loader.exec_module(module)
    return module


@pytest.fixture()
def client(appmod):
    appmod.app.config["TESTING"] = True
    return appmod.app.test_client()


@pytest.fixture()
def valid_csv(synthetic_data):
    X, _ = synthetic_data
    return X.head(10).to_csv(index=False).encode("utf-8")
