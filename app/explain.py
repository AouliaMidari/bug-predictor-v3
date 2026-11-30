"""Explication locale d'une prédiction pour un pipeline  log -> StandardScaler -> LogisticRegression.

Contribution de la métrique j au score (log-odds) d'un module : coef_j * z_j, où z_j est la valeur transformée
puis standardisée. z_j = 0 correspond à un module « moyen » du jeu d'entraînement : une contribution positive
signifie « pousse le risque au-dessus de la moyenne ». Pour un modèle non linéaire, renvoie None."""

import numpy as np


def contributions(model, X, features):
    """Matrice (n_modules, n_features) des contributions, ou None si le modèle n'est pas linéaire."""
    steps = getattr(model, "named_steps", None)
    if not steps or not hasattr(steps.get("clf"), "coef_"):
        return None
    Z = steps["scaler"].transform(steps["log"].transform(X[features].astype(float)))
    return Z * steps["clf"].coef_[0]


def top_factors(contrib, features, n=3):
    """Par ligne : les n métriques qui tirent le plus le risque vers le haut (texte lisible)."""
    out = []
    for row in contrib:
        idx = [i for i in np.argsort(-row)[:n] if row[i] > 0.05]
        out.append(", ".join(f"{features[i]} (+{row[i]:.2f})" for i in idx) or "—")
    return out
