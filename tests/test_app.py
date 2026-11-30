"""
Tests API : lancer depuis la racine du projet avec `pytest -q`.
Les tests supposent que models/bug_predictor.joblib et model_info.json existent.
"""

import io
import sys
from pathlib import Path

import pandas as pd
import pytest

# Le fichier Flask est situé dans app/app.py.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "app"))

# Import après la génération des artefacts du modèle.
import app as bug_app  # noqa: E402


@pytest.fixture()
def client():
    bug_app.app.config.update(TESTING=True)
    return bug_app.app.test_client()


def valid_dataframe():
    return pd.DataFrame([{feature: 0 for feature in bug_app.FEATURES}])


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json["status"] == "ok"


def test_info_has_features(client):
    response = client.get("/info")
    assert response.status_code == 200
    assert response.json["features"] == bug_app.FEATURES
    assert response.json["score_is_calibrated_probability"] is False


def test_prepare_matrix_rejects_missing_columns():
    with pytest.raises(bug_app.UserError, match="Colonnes manquantes"):
        bug_app.prepare_matrix(pd.DataFrame([{"loc": 10}]))


def test_prepare_matrix_rejects_negative_values():
    row = {feature: 0 for feature in bug_app.FEATURES}
    row[bug_app.FEATURES[0]] = -1
    with pytest.raises(bug_app.UserError, match="négatives|positives"):
        bug_app.prepare_matrix(pd.DataFrame([row]))


def test_prepare_matrix_rejects_infinite_values():
    row = {feature: 0 for feature in bug_app.FEATURES}
    row[bug_app.FEATURES[0]] = float("inf")
    with pytest.raises(bug_app.UserError, match="infinies|infinie|NaN"):
        bug_app.prepare_matrix(pd.DataFrame([row]))


def test_csv_endpoint_rejects_wrong_extension(client):
    response = client.post(
        "/predict",
        data={"file": (io.BytesIO(b"a,b\n1,2\n"), "data.txt")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 400
    assert "csv" in response.json["error"].lower()


def test_predict_one_requires_features_object(client):
    response = client.post("/predict_one", json={"wrong": {}})
    assert response.status_code == 400


def test_template_endpoint(client):
    response = client.get("/template")
    assert response.status_code == 200
    assert response.mimetype == "text/csv"


def test_zip_path_traversal_is_rejected():
    import zipfile

    archive_buffer = io.BytesIO()
    with zipfile.ZipFile(archive_buffer, "w") as archive:
        archive.writestr("../evil.py", "def evil():\n    return 1\n")
    archive_buffer.seek(0)

    class Upload:
        filename = "project.zip"

        def read(self):
            return archive_buffer.getvalue()

    with pytest.raises(bug_app.UserError, match="dangereux"):
        bug_app.extract_python_sources([Upload()])


def test_index_serves_structured_ui(client):
    response = client.get("/")
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "css/style.css" in html and "js/main.js" in html
    # CSP stricte : aucun style ou gestionnaire d'événement en ligne
    assert " style=" not in html and " onclick=" not in html


def test_static_assets_are_served(client):
    for path in ("/static/css/style.css", "/static/js/main.js", "/static/js/views/csv.js"):
        assert client.get(path).status_code == 200, path


def test_csp_forbids_inline_code(client):
    csp = client.get("/").headers["Content-Security-Policy"]
    assert "unsafe-inline" not in csp and "script-src 'self'" in csp
