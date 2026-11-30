"""Tests de validation de l'endpoint de dépôt Git."""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))

try:
    import app as bug_app
except Exception as exc:  # dépendances/artefacts requis pour l'application
    pytest.skip(f"Application indisponible : {exc}", allow_module_level=True)


def test_git_endpoint_rejects_non_https_or_untrusted_host():
    client = bug_app.app.test_client()
    for url in (
        "http://github.com/user/repo",
        "https://example.com/user/repo",
        "file:///etc/passwd",
        "https://github.com/",
    ):
        response = client.post("/predict_git", json={"url": url})
        assert response.status_code == 400
        assert "error" in response.get_json()


def test_git_endpoint_requires_url():
    response = bug_app.app.test_client().post("/predict_git", json={})
    assert response.status_code == 400
