import sys

import numpy as np
from conftest import APP_DIR, FEATURES

sys.path.insert(0, str(APP_DIR))
from explain import contributions, top_factors


def test_contributions_sum_to_logit(model_dir, synthetic_data):
    """intercept + somme des contributions == log-odds du modèle (propriété exacte)."""
    import joblib

    X, _ = synthetic_data
    model = joblib.load(model_dir / "bug_predictor.joblib")
    contrib = contributions(model, X.head(20), FEATURES)
    logit = contrib.sum(axis=1) + model.named_steps["clf"].intercept_[0]
    expected = model.decision_function(X.head(20))
    assert np.allclose(logit, expected)


def test_non_linear_model_returns_none(synthetic_data):
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.pipeline import Pipeline

    X, y = synthetic_data
    rf = Pipeline([("clf", RandomForestClassifier(n_estimators=5, random_state=0))]).fit(X, y)
    assert contributions(rf, X.head(3), FEATURES) is None


def test_top_factors_format():
    contrib = np.array([[0.9, 0.01, -0.5], [0.0, 0.0, 0.0]])
    out = top_factors(contrib, ["a", "b", "c"], n=2)
    assert out[0] == "a (+0.90)" and out[1] == "—"
