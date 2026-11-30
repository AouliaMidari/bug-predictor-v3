"""Prototype « historique Git » : classe les fichiers Python d'un dépôt par risque, à partir de l'historique.

Pour chaque fichier .py actuellement suivi :
  - commits   : nombre de commits qui le modifient
  - auteurs   : nombre d'auteurs distincts
  - churn     : lignes ajoutées + supprimées (cumul)
  - fix_commits : commits dont le message évoque une correction (fix, bug, hotfix, patch, defect, issue...)
Le score « risque_historique » (0-100) est la moyenne des rangs percentiles de ces 4 indicateurs.

Principe (approche SZZ simplifiée) : un fichier souvent corrigé dans le passé est plus susceptible de l'être encore.
Limites : heuristique sur les messages de commit ; les renommages sont vus comme suppression + création ;
les gros commits « mécaniques » (reformatage) gonflent le churn.

Option --model : ajoute le score du modèle de métriques (pire fonction du fichier) et un score combiné
(nécessite radon : pip install radon).

Usage :
    python tools/git_risk.py CHEMIN_DU_DEPOT [--since "12 months ago"] [--top 20] [--out resultats_git.csv] [--model]
"""
import argparse
import os
import re
import subprocess
import sys
from collections import defaultdict

import pandas as pd

FIX_RE = re.compile(r'\b(fix(e[sd])?|bug(fix)?|hotfix|patch|defect|issue|crash|error|regression)\b', re.I)


def git(repo, *args):
    res = subprocess.run(['git', '-C', repo, *args], capture_output=True, text=True, encoding='utf-8', errors='replace')
    if res.returncode != 0:
        raise SystemExit(f"Erreur git : {res.stderr.strip() or 'dépôt invalide ?'}")
    return res.stdout


def collect(repo, since=None):
    """Renvoie un DataFrame : une ligne par fichier .py existant, avec ses indicateurs d'historique."""
    tracked = {f for f in git(repo, 'ls-files', '*.py').splitlines() if f}
    cmd = ['log', '--no-merges', '--no-renames', '--numstat', '--pretty=format:@@@%H\t%an\t%s']
    if since:
        cmd.append(f'--since={since}')
    stats = defaultdict(lambda: {'commits': 0, 'authors': set(), 'churn': 0, 'fix_commits': 0})
    author, is_fix = None, False
    for line in git(repo, *cmd).splitlines():
        if line.startswith('@@@'):
            _, author, subject = (line[3:].split('\t', 2) + ['', ''])[:3]
            is_fix = bool(FIX_RE.search(subject))
        elif line.strip():
            parts = line.split('\t')
            if len(parts) != 3 or parts[2] not in tracked:
                continue
            add, dele, path = parts
            s = stats[path]
            s['commits'] += 1
            s['authors'].add(author)
            s['churn'] += (int(add) if add.isdigit() else 0) + (int(dele) if dele.isdigit() else 0)
            s['fix_commits'] += int(is_fix)
    rows = [{'fichier': f, 'commits': s['commits'], 'auteurs': len(s['authors']), 'churn': s['churn'],
             'fix_commits': s['fix_commits']} for f, s in stats.items()]
    df = pd.DataFrame(rows, columns=['fichier', 'commits', 'auteurs', 'churn', 'fix_commits'])
    if df.empty:
        return df
    df['part_fix'] = (df['fix_commits'] / df['commits']).round(2)
    def pct(c):
        return df[c].rank(pct=True)
    df['risque_historique'] = (100 * (pct('commits') + pct('auteurs') + pct('churn') + pct('fix_commits')) / 4).round(1)
    return df.sort_values('risque_historique', ascending=False, kind='stable').reset_index(drop=True)


def add_model_score(df, repo):
    """Ajoute le score du modèle (probabilité max sur les fonctions du fichier) et un score combiné."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'app'))
    import app as bp  # charge le modèle ; nécessite radon
    scores = []
    for f in df['fichier']:
        try:
            with open(os.path.join(repo, f), encoding='utf-8', errors='replace') as fh:
                funcs = bp.python_function_metrics(fh.read())
            X = bp.prepare_matrix(pd.DataFrame([x['metrics'] for x in funcs]))
            scores.append(round(float(bp.score(X).max()), 3))
        except Exception:                  # fichier sans fonction, syntaxe invalide, etc.
            scores.append(float('nan'))
    df['score_modele_max'] = scores
    rank_model = df['score_modele_max'].rank(pct=True) * 100
    df['risque_combine'] = ((df['risque_historique'] + rank_model.fillna(df['risque_historique'])) / 2).round(1)
    return df.sort_values('risque_combine', ascending=False, kind='stable').reset_index(drop=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('repo', help='chemin du dépôt Git local (cloner avant : git clone URL)')
    ap.add_argument('--since', help='limite l\'historique, ex. "12 months ago"')
    ap.add_argument('--top', type=int, default=20)
    ap.add_argument('--out', help='fichier CSV de sortie (tous les fichiers)')
    ap.add_argument('--model', action='store_true', help='ajoute le score du modèle de métriques (radon requis)')
    a = ap.parse_args()

    df = collect(a.repo, a.since)
    if df.empty:
        raise SystemExit('Aucun fichier .py avec historique trouvé.')
    if a.model:
        df = add_model_score(df, a.repo)
    if a.out:
        df.to_csv(a.out, index=False)
        print(f'{len(df)} fichiers écrits dans {a.out}')
    print(df.head(a.top).to_string(index=False))


if __name__ == '__main__':
    main()
