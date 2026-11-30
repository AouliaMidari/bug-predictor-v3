"""Tests des métriques de classement (src/ranking.py)."""

import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from src.ranking import (  # noqa: E402
    drop_correlated,
    effort_aware_recall,
    expected_calibration_error,
    gain_curve,
    lift_at_k,
    precision_at_k,
    ranking_table,
    recall_at_k,
)

Y = np.array([1, 0, 1, 0, 0])
S = np.array([0.9, 0.8, 0.7, 0.2, 0.1])


def test_precision_recall_lift():
    assert precision_at_k(Y, S, 2) == 0.5
    assert recall_at_k(Y, S, 2) == 0.5
    assert abs(precision_at_k(Y, S, 3) - 2 / 3) < 1e-9 and recall_at_k(Y, S, 3) == 1.0
    assert abs(lift_at_k(Y, S, 2) - 1.25) < 1e-9


def test_fraction_k():
    assert precision_at_k(Y, S, 0.4) == precision_at_k(Y, S, 2)  # 40 % de 5 modules = 2 modules


def test_perfect_and_reversed_ranking():
    assert recall_at_k(Y, Y.astype(float), 2) == 1.0
    assert recall_at_k(Y, 1 - Y.astype(float), 2) == 0.0


def test_gain_curve_bounds():
    x, g = gain_curve(Y, S)
    assert x[0] == 0 and g[0] == 0 and x[-1] == 1 and g[-1] == 1 and np.all(np.diff(g) >= 0)


def test_ranking_table_shape():
    t = ranking_table(Y, {"a": S, "b": -S}, ks=(0.4,))
    assert list(t["Modèle"]) == ["a", "b"] and "Lift@40%" in t.columns


def test_effort_aware_recall_prefers_small_risky_modules():
    y = np.array([1, 1, 0, 0])
    s = np.array([0.9, 0.8, 0.5, 0.4])
    size = np.array([10, 10, 100, 100])
    assert effort_aware_recall(y, s, size, 0.1) == 1.0


def test_calibration_error():
    p = np.array([0.0, 0.0, 1.0, 1.0])
    assert expected_calibration_error(np.array([0, 0, 1, 1]), p) == 0.0
    assert expected_calibration_error(np.array([1, 1, 0, 0]), p) == 1.0


def test_drop_correlated():
    rng = np.random.default_rng(0)
    X = pd.DataFrame({"a": rng.random(200), "c": rng.random(200)})
    X["b"] = 2 * X["a"] + rng.normal(0, 1e-3, 200)
    kept, dropped = drop_correlated(X, 0.95)
    assert len(dropped) == 1 and dropped[0] in ("a", "b") and "c" in kept
