
"""Évaluation du classement des modules selon leur risque de contenir des bugs.

L'objectif du projet est de prédire OÙ se trouvent les bugs et de prioriser
les modules à inspecter.

Fonctions pures basées sur NumPy et Pandas.
"""

import numpy as np
import pandas as pd


def _validate_y_scores(y_true, scores):
    """Valide les labels et les scores avant le calcul des métriques."""
    try:
        y = np.asarray(y_true, dtype=float)
        s = np.asarray(scores, dtype=float)
    except (TypeError, ValueError) as exc:
        raise ValueError("Les labels et les scores doivent être numériques.") from exc

    if y.ndim != 1 or s.ndim != 1:
        raise ValueError("Les labels et les scores doivent être des tableaux 1D.")

    if len(y) == 0:
        raise ValueError("Les tableaux ne doivent pas être vides.")

    if len(y) != len(s):
        raise ValueError("Les labels et les scores doivent avoir la même longueur.")

    if not np.all(np.isfinite(y)) or not np.all(np.isfinite(s)):
        raise ValueError("Les labels et les scores doivent contenir des valeurs finies.")

    if not np.all(np.isin(y, [0, 1])):
        raise ValueError("Les labels doivent être binaires (0 ou 1).")

    return y, s


def _k(n, k):
    """Convertit k en nombre de modules : fraction ou nombre entier."""
    if isinstance(k, (bool, np.bool_)) or not isinstance(k, (int, float, np.integer, np.floating)):
        raise ValueError("k doit être un nombre positif.")

    if not np.isfinite(k) or k <= 0:
        raise ValueError("k doit être strictement positif et fini.")

    if isinstance(k, (float, np.floating)) and k <= 1:
        return max(1, int(np.ceil(k * n)))

    return max(1, min(int(k), n))


def _top_idx(scores, n_top):
    """Retourne les indices des modules les plus risqués.

    Le tri stable conserve l'ordre initial en cas d'égalité.
    """
    return np.argsort(-np.asarray(scores, dtype=float), kind="stable")[:n_top]


def precision_at_k(y_true, scores, k):
    """Proportion de modules contenant des bugs dans le top-k."""
    y, s = _validate_y_scores(y_true, scores)
    n_top = _k(len(y), k)
    return float(y[_top_idx(s, n_top)].mean())


def recall_at_k(y_true, scores, k):
    """Proportion des modules défectueux retrouvés dans le top-k."""
    y, s = _validate_y_scores(y_true, scores)
    n_top = _k(len(y), k)
    total_bugs = y.sum()

    if total_bugs == 0:
        return 0.0

    return float(y[_top_idx(s, n_top)].sum() / total_bugs)


def lift_at_k(y_true, scores, k):
    """Précision dans le top-k divisée par le taux global de bugs."""
    y, s = _validate_y_scores(y_true, scores)
    prevalence = y.mean()

    if prevalence == 0:
        raise ValueError("Le Lift est indéfini lorsqu'aucun bug n'est présent.")

    n_top = _k(len(y), k)
    precision = y[_top_idx(s, n_top)].mean()

    return float(precision / prevalence)


def gain_curve(y_true, scores):
    """Calcule la courbe de gain cumulé.

    Retourne :
        x : proportion de modules inspectés.
        gain : proportion de bugs découverts.
    """
    y, s = _validate_y_scores(y_true, scores)

    order = np.argsort(-s, kind="stable")
    sorted_y = y[order]

    n = len(y)
    total_bugs = y.sum()

    x = np.arange(n + 1) / n

    if total_bugs == 0:
        gain = np.zeros(n + 1)
    else:
        gain = np.concatenate([[0], np.cumsum(sorted_y)]) / total_bugs

    return x, gain


def ranking_table(y_true, score_dict, ks=(0.05, 0.10, 0.20, 0.30)):
    """Construit un tableau comparatif des métriques de classement."""
    rows = []

    for name, scores in score_dict.items():
        row = {"Modèle": name}

        for k in ks:
            p = int(round(k * 100))
            row[f"P@{p}%"] = round(precision_at_k(y_true, scores, k), 3)
            row[f"R@{p}%"] = round(recall_at_k(y_true, scores, k), 3)
            row[f"Lift@{p}%"] = round(lift_at_k(y_true, scores, k), 2)

        rows.append(row)

    return pd.DataFrame(rows)


def effort_aware_recall(y_true, scores, size, effort_share=0.2):
    """Calcule le recall en priorisant les modules selon leur risque par LOC.

    Les modules sont triés par score / taille.
    Le budget d'inspection correspond à effort_share de la taille totale.
    """
    y, s = _validate_y_scores(y_true, scores)

    try:
        size = np.asarray(size, dtype=float)
    except (TypeError, ValueError) as exc:
        raise ValueError("Les tailles doivent être numériques.") from exc

    if size.ndim != 1 or len(size) != len(y):
        raise ValueError("Les tailles doivent avoir la même longueur que les labels.")

    if not np.all(np.isfinite(size)):
        raise ValueError("Les tailles doivent être finies.")

    if np.any(size < 0):
        raise ValueError("Les tailles ne peuvent pas être négatives.")

    if size.sum() <= 0:
        raise ValueError("La taille totale des modules doit être positive.")

    if not np.isfinite(effort_share) or not 0 <= effort_share <= 1:
        raise ValueError("effort_share doit être compris entre 0 et 1.")

    total_bugs = y.sum()

    if total_bugs == 0 or effort_share == 0:
        return 0.0

    # Un score élevé pour une petite taille indique une priorité élevée.
    risk_per_loc = s / np.maximum(size, 1)
    

    order = np.argsort(-risk_per_loc, kind="stable")
    cumulative_size = np.cumsum(size[order])
    budget = effort_share * size.sum()

    n_selected = int(np.searchsorted(cumulative_size, budget, side="right"))

    return float(y[order][:n_selected].sum() / total_bugs)


def expected_calibration_error(y_true, proba, n_bins=10):
    """Mesure l'écart entre probabilités annoncées et fréquences observées."""
    try:
        y = np.asarray(y_true, dtype=float)
        p = np.asarray(proba, dtype=float)
    except (TypeError, ValueError) as exc:
        raise ValueError("Les labels et probabilités doivent être numériques.") from exc

    if y.ndim != 1 or p.ndim != 1:
        raise ValueError("Les labels et probabilités doivent être des tableaux 1D.")

    if len(y) == 0 or len(y) != len(p):
        raise ValueError("Les tableaux doivent être non vides et de même longueur.")

    if not np.all(np.isfinite(y)) or not np.all(np.isfinite(p)):
        raise ValueError("Les valeurs doivent être finies.")

    if not np.all(np.isin(y, [0, 1])):
        raise ValueError("Les labels doivent être binaires (0 ou 1).")

    if np.any((p < 0) | (p > 1)):
        raise ValueError("Les probabilités doivent être comprises entre 0 et 1.")

    if isinstance(n_bins, (bool, np.bool_)) or not isinstance(n_bins, (int, np.integer)) or n_bins < 1:
        raise ValueError("n_bins doit être un entier strictement positif.")

    bins = np.minimum((p * n_bins).astype(int), n_bins - 1)

    ece = 0.0

    for b in range(n_bins):
        mask = bins == b

        if mask.any():
            confidence = p[mask].mean()
            accuracy = y[mask].mean()
            ece += mask.mean() * abs(confidence - accuracy)

    return float(ece)


def drop_correlated(X, threshold=0.95):
    """Supprime progressivement les variables trop corrélées.

    Pour chaque paire dépassant le seuil, retire la variable la plus
    redondante, c'est-à-dire celle qui est la plus corrélée en moyenne
    avec les autres variables.

    Retourne :
        kept : colonnes conservées.
        dropped : colonnes supprimées.
    """
    if not isinstance(X, pd.DataFrame):
        raise ValueError("X doit être un DataFrame Pandas.")

    if not 0 <= threshold <= 1 or not np.isfinite(threshold):
        raise ValueError("threshold doit être compris entre 0 et 1.")

    if not X.columns.is_unique:
        raise ValueError("Les noms des colonnes doivent être uniques.")

    if not all(pd.api.types.is_numeric_dtype(dtype) for dtype in X.dtypes):
        raise ValueError("Toutes les colonnes doivent être numériques.")

    kept = list(X.columns)

    if len(kept) <= 1:
        return kept, []

    corr = X.corr(method="spearman").abs().fillna(0)

    while len(kept) > 1:
        sub = corr.loc[kept, kept].to_numpy(copy=True)
        np.fill_diagonal(sub, 0)

        if sub.max() <= threshold:
            break

        i, j = np.unravel_index(np.argmax(sub), sub.shape)

        # Retirer la variable la plus redondante.
        remove_idx = i if sub[i].mean() >= sub[j].mean() else j
        kept.pop(remove_idx)

    dropped = [column for column in X.columns if column not in kept]

    return kept, dropped
