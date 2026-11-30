"""
Explications locales pour un pipeline sklearn :
FunctionTransformer(log1p) -> StandardScaler -> LogisticRegression.

Une contribution positive augmente les log-odds du modèle par rapport au
profil moyen d'entraînement. Elle ne démontre pas une causalité.
"""
import numpy as np


def contributions(model, X, features):
    """Retourne (n_samples, n_features), ou None si le pipeline n'est pas linéaire."""
    steps = getattr(model, "named_steps", None)
    if not steps:
        return None

    required_steps = {"log", "scaler", "clf"}
    if not required_steps.issubset(steps):
        return None

    classifier = steps["clf"]
    if not hasattr(classifier, "coef_"):
        return None

    try:
        transformed = steps["log"].transform(X.loc[:, features].astype(float))
        standardized = steps["scaler"].transform(transformed)
        coefficients = np.asarray(classifier.coef_, dtype=float)

        if coefficients.shape[0] != 1:
            return None
        if standardized.shape[1] != coefficients.shape[1]:
            return None

        return standardized * coefficients[0]
    except (AttributeError, KeyError, TypeError, ValueError):
        return None


def top_factors(matrix, features, n=3, min_contribution=0.05):
    """Renvoie les facteurs qui poussent le plus le score vers le haut."""
    if matrix is None:
        return ["Explication non disponible"] * 0

    matrix = np.asarray(matrix, dtype=float)
    if matrix.ndim != 2 or matrix.shape[1] != len(features):
        raise ValueError("Dimensions incompatibles entre contributions et features.")

    explanations = []
    for row in matrix:
        indices = np.argsort(row)[::-1]
        selected = [
            idx for idx in indices
            if np.isfinite(row[idx]) and row[idx] > min_contribution
        ][:n]
        if selected:
            explanations.append(
                ", ".join(f"{features[idx]} (+{row[idx]:.2f})" for idx in selected)
            )
        else:
            explanations.append("Aucun facteur positif dominant")
    return explanations
