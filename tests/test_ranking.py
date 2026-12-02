
"""Tests des métriques de classement et de leur robustesse."""

import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.ranking import (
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


# Tests des métriques principales

def test_precision_recall_lift():
    assert precision_at_k(Y, S, 2) == 0.5
    assert recall_at_k(Y, S, 2) == 0.5
    assert abs(precision_at_k(Y, S, 3) - 2 / 3) < 1e-9
    assert recall_at_k(Y, S, 3) == 1.0
    assert abs(lift_at_k(Y, S, 2) - 1.25) < 1e-9


def test_fraction_k():
    assert precision_at_k(Y, S, 0.4) == precision_at_k(Y, S, 2)


def test_perfect_and_reversed_ranking():
    assert recall_at_k(Y, Y.astype(float), 2) == 1.0
    assert recall_at_k(Y, 1 - Y.astype(float), 2) == 0.0


def test_gain_curve_bounds():
    x, g = gain_curve(Y, S)

    assert x[0] == 0
    assert g[0] == 0
    assert x[-1] == 1
    assert g[-1] == 1
    assert np.all(np.diff(g) >= 0)


def test_ranking_table_shape():
    table = ranking_table(Y, {"a": S, "b": -S}, ks=(0.4,))

    assert list(table["Modèle"]) == ["a", "b"]
    assert "Lift@40%" in table.columns


# Tests effort-aware

def test_effort_aware_recall_prefers_small_risky_modules():
    y = np.array([1, 1, 0, 0])
    scores = np.array([0.9, 0.8, 0.5, 0.4])
    size = np.array([10, 10, 100, 100])

    assert effort_aware_recall(y, scores, size, 0.1) == 1.0


# Tests calibration

def test_calibration_error():
    p = np.array([0.0, 0.0, 1.0, 1.0])

    assert expected_calibration_error(np.array([0, 0, 1, 1]), p) == 0.0
    assert expected_calibration_error(np.array([1, 1, 0, 0]), p) == 1.0


# Tests suppression des variables corrélées

def test_drop_correlated():
    rng = np.random.default_rng(0)

    X = pd.DataFrame({
        "a": rng.random(200),
        "c": rng.random(200),
    })

    X["b"] = 2 * X["a"] + rng.normal(0, 1e-3, 200)

    kept, dropped = drop_correlated(X, 0.95)

    assert len(dropped) == 1
    assert dropped[0] in ("a", "b")
    assert "c" in kept


# Nouveaux tests de robustesse

def test_empty_input_is_rejected():
    with pytest.raises(ValueError):
        precision_at_k([], [], 1)


def test_incompatible_lengths_are_rejected():
    with pytest.raises(ValueError):
        precision_at_k([1, 0], [0.9], 1)


def test_non_binary_labels_are_rejected():
    with pytest.raises(ValueError):
        precision_at_k([0, 2, 1], [0.9, 0.8, 0.7], 2)


@pytest.mark.parametrize("bad_score", [np.nan, np.inf, -np.inf])
def test_non_finite_scores_are_rejected(bad_score):
    with pytest.raises(ValueError):
        precision_at_k([1, 0], [bad_score, 0.5], 1)


@pytest.mark.parametrize("invalid_k", [0, -1, np.nan, np.inf])
def test_invalid_k_is_rejected(invalid_k):
    with pytest.raises(ValueError):
        precision_at_k(Y, S, invalid_k)


def test_no_bug_recall_and_gain_curve():
    y = np.zeros(4)
    scores = np.array([0.9, 0.8, 0.7, 0.6])

    assert recall_at_k(y, scores, 2) == 0.0

    _, gain = gain_curve(y, scores)

    assert np.all(gain == 0)


def test_lift_without_bugs_is_rejected():
    with pytest.raises(ValueError):
        lift_at_k(np.zeros(3), [0.9, 0.8, 0.7], 2)


def test_invalid_probabilities_are_rejected():
    with pytest.raises(ValueError):
        expected_calibration_error([0, 1], [0.2, 1.5])


def test_calibration_rejects_non_finite_values():
    with pytest.raises(ValueError):
        expected_calibration_error([0, 1], [0.2, np.nan])


def test_effort_aware_recall_rejects_negative_sizes():
    with pytest.raises(ValueError):
        effort_aware_recall([1, 0], [0.9, 0.5], [10, -5])


def test_effort_aware_recall_rejects_zero_total_size():
    with pytest.raises(ValueError):
        effort_aware_recall([1, 0], [0.9, 0.5], [0, 0])


def test_effort_aware_recall_rejects_invalid_effort_share():
    with pytest.raises(ValueError):
        effort_aware_recall([1, 0], [0.9, 0.5], [10, 20], 1.5)


def test_drop_correlated_rejects_invalid_threshold():
    X = pd.DataFrame({"a": [1, 2, 3], "b": [3, 2, 1]})

    with pytest.raises(ValueError):
        drop_correlated(X, 1.5)


def test_drop_correlated_rejects_non_numeric_columns():
    X = pd.DataFrame({"a": [1, 2, 3], "b": ["x", "y", "z"]})

    with pytest.raises(ValueError):
        drop_correlated(X)


def test_drop_correlated_keeps_single_column():
    X = pd.DataFrame({"a": [1, 2, 3]})

    kept, dropped = drop_correlated(X)

    assert kept == ["a"]
    assert dropped == []


def test_stable_sort_preserves_order_on_ties():
    y = np.array([1, 0, 1])
    scores = np.array([0.8, 0.8, 0.2])

    assert precision_at_k(y, scores, 1) == 1.0
