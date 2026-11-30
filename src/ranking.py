"""Évaluation « classement » : l'objectif du projet est de prédire OÙ seront les bugs,
donc de bien ordonner les modules. Fonctions pures (numpy/pandas/scipy), testées dans tests/test_ranking.py."""
import numpy as np
import pandas as pd


def _k(n, k):
    """k peut être une fraction (0.1 = 10 % des modules) ou un entier (nombre de modules)."""
    if isinstance(k, float) and k <= 1:
        return max(1, int(np.ceil(k * n)))
    return int(min(k, n))


def _top_idx(scores, n_top):
    return np.argsort(-np.asarray(scores, dtype=float), kind='stable')[:n_top]


def precision_at_k(y_true, scores, k):
    y = np.asarray(y_true)
    return float(y[_top_idx(scores, _k(len(y), k))].mean())


def recall_at_k(y_true, scores, k):
    y = np.asarray(y_true)
    return float(y[_top_idx(scores, _k(len(y), k))].sum() / max(y.sum(), 1))


def lift_at_k(y_true, scores, k):
    """Précision dans le top-k divisée par le taux de bugs global (1 = hasard)."""
    return precision_at_k(y_true, scores, k) / float(np.mean(y_true))


def gain_curve(y_true, scores):
    """Courbe de gain cumulé : (part de modules inspectés, part de bugs trouvés), du plus au moins risqué."""
    y = np.asarray(y_true)[np.argsort(-np.asarray(scores, dtype=float), kind='stable')]
    n = len(y)
    return np.arange(0, n + 1) / n, np.concatenate([[0], np.cumsum(y)]) / max(y.sum(), 1)


def ranking_table(y_true, score_dict, ks=(0.05, 0.10, 0.20, 0.30)):
    """Une ligne par modèle / baseline : Precision@k, Recall@k et lift@k."""
    rows = []
    for name, s in score_dict.items():
        row = {'Modèle': name}
        for k in ks:
            p = int(round(k * 100))
            row[f'P@{p}%'] = round(precision_at_k(y_true, s, k), 3)
            row[f'R@{p}%'] = round(recall_at_k(y_true, s, k), 3)
            row[f'Lift@{p}%'] = round(lift_at_k(y_true, s, k), 2)
        rows.append(row)
    return pd.DataFrame(rows)


def effort_aware_recall(y_true, scores, size, effort_share=0.2):
    """Recall obtenu en n'inspectant que `effort_share` des lignes de code, en commençant par les modules au
    meilleur rapport risque / taille (mesure « effort-aware », Recall@20%LOC)."""
    y, s, size = (np.asarray(a, dtype=float) for a in (y_true, scores, size))
    order = np.argsort(-(s / np.maximum(size, 1)), kind='stable')
    cum = np.cumsum(size[order])
    n_ok = int(np.searchsorted(cum, effort_share * size.sum(), side='right'))
    return float(y[order][:n_ok].sum() / max(y.sum(), 1))


def expected_calibration_error(y_true, proba, n_bins=10):
    """ECE : écart moyen (pondéré) entre probabilité annoncée et fréquence observée de bugs."""
    y, p = np.asarray(y_true, dtype=float), np.asarray(proba, dtype=float)
    bins = np.minimum((p * n_bins).astype(int), n_bins - 1)
    return float(sum((bins == b).mean() * abs(p[bins == b].mean() - y[bins == b].mean())
                     for b in range(n_bins) if (bins == b).any()))


def drop_correlated(X, threshold=0.95):
    """Tant qu'il reste une paire de métriques avec |rho de Spearman| > seuil, retire de cette paire la colonne
    la plus corrélée en moyenne aux autres. Renvoie (colonnes conservées, colonnes retirées)."""
    corr = X.corr(method='spearman').abs().fillna(0)
    kept = list(X.columns)
    while len(kept) > 1:
        sub = corr.loc[kept, kept].to_numpy(copy=True)
        np.fill_diagonal(sub, 0)
        if sub.max() <= threshold:
            break
        i, j = np.unravel_index(np.argmax(sub), sub.shape)       # paire la plus corrélée
        kept.pop(i if sub[i].mean() >= sub[j].mean() else j)       # on retire la plus « redondante »
    return kept, [c for c in X.columns if c not in kept]
