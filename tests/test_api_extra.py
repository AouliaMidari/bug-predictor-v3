"""Tests complémentaires de l'API : explications, cohérence du modèle, limites, envoi de fichiers."""

import io
import os
import sys
import zipfile

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
import app as bp  # noqa: E402


@pytest.fixture()
def client():
    bp.app.config["TESTING"] = True
    return bp.app.test_client()


def post_files(client, route, files):
    return client.post(route, data={"files": files}, content_type="multipart/form-data")


def csv_bytes(n=10):
    rng = np.random.default_rng(0)
    return pd.DataFrame(rng.integers(1, 300, (n, len(bp.FEATURES))), columns=bp.FEATURES).to_csv(index=False).encode()


def test_model_info_consistency():
    assert len(bp.FEATURES) == bp.model.named_steps["clf"].coef_.shape[1]
    assert 0 < bp.THRESHOLD <= bp.HIGH_RISK <= 1


def test_predict_returns_factors(client):
    r = client.post("/predict", data={"file": (io.BytesIO(csv_bytes()), "t.csv")}, content_type="multipart/form-data")
    rows = r.get_json()["results"]
    assert r.status_code == 200 and all("Facteurs" in x for x in rows)


def test_explanation_is_exact():
    """somme des contributions + intercept = log-odds du modèle (l'explication est fidèle)."""
    from explain import contributions

    X = pd.read_csv(io.BytesIO(csv_bytes()))[bp.FEATURES].astype(float)
    c = contributions(bp.model, X, bp.FEATURES)
    logit = c.sum(axis=1) + bp.model.named_steps["clf"].intercept_[0]
    assert np.allclose(1 / (1 + np.exp(-logit)), bp.model.predict_proba(X)[:, 1])


def test_predict_one_has_factors(client):
    r = client.post("/predict_one", json={"features": {c: 50 for c in bp.FEATURES}})
    assert r.status_code == 200 and isinstance(r.get_json()["facteurs"], list)


def test_too_large_file_returns_413(client):
    big = b"a,b\n" + b"1,2\n" * (3 * 1024 * 1024)  # > 10 Mo
    r = client.post("/predict", data={"file": (io.BytesIO(big), "big.csv")}, content_type="multipart/form-data")
    assert r.status_code == 413


def test_predict_files_validation(client):
    assert client.post("/predict_files").status_code == 400
    assert post_files(client, "/predict_files", [(io.BytesIO(b"x"), "a.txt")]).status_code == 400
    assert post_files(client, "/predict_files", [(io.BytesIO(b"pas un zip"), "a.zip")]).status_code == 400


def test_predict_files_zip_skips_venv(client):
    pytest.importorskip("radon")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("p/a.py", "def f(x):\n    if x:\n        return 1\n    return 2\n")
        z.writestr("p/venv/lib.py", "def zzz():\n    return 1\n")
        z.writestr("p/vide.py", "x = 1\n")
    buf.seek(0)
    r = post_files(client, "/predict_files", [(buf, "p.zip")])
    data = r.get_json()
    assert r.status_code == 200 and data["total_fonctions"] == 1
    assert all("venv" not in x["Fonction"] for x in data["results"]) and data["fichiers_ignores"]


def test_predict_files_zip_with_only_invalid_python_returns_actionable_error(client):
    pytest.importorskip("radon")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        archive.writestr("broken.py", "def broken(:\\n    pass\\n")
    buf.seek(0)
    response = post_files(client, "/predict_files", [(buf, "broken-project.zip")])
    assert response.status_code == 400
    assert "Aucune fonction analysable" in response.get_json()["error"]
