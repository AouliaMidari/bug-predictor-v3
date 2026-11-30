// Définitions communes aux vues Code Python et Dépôt Git.
import { columns } from '../results.js';
import { percent } from '../utils.js';

export function functionColumns({ withFile }) {
  const cols = [columns.rank];
  if (withFile) {
    cols.push({ label: 'Fichier', cls: 'mono', value: (r) => r.Fichier || '', render: (r) => r.Fichier || '—' });
  }
  cols.push(
    { label: 'Fonction', cls: 'mono', value: (r) => r.Fonction || '', render: (r) => r.Fonction || 'Inconnue' },
    { label: 'Ligne', align: 'num', value: (r) => Number(r.Ligne) || 0, render: (r) => r.Ligne ?? '—' },
    { label: 'LOC', align: 'num', value: (r) => Number(r.loc) || 0, render: (r) => r.loc ?? '—' },
    { label: 'v(g)', align: 'num', value: (r) => Number(r['v(g)']) || 0, render: (r) => r['v(g)'] ?? '—' },
    columns.prediction, columns.score, columns.risk, columns.factors,
  );
  return cols;
}

export function functionStats(data, label) {
  const rows = data.results;
  const total = data.total_fonctions || data.functions_scanned || rows.length;
  const bugs = data.total_bugs_predits ?? rows.filter((r) => r.Prediction === 'Bug').length;
  return [
    { value: total, label },
    { value: bugs, label: 'Prédits « Bug »' },
    { value: percent(bugs / Math.max(total, 1)), label: 'Part prédite « Bug »' },
  ];
}
