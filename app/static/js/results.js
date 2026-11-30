// Composant « résultats » : statistiques, répartition des risques, tableau triable/filtrable.
import { $, h, riskBadge, predictionBadge, percent, clamp01, countRisk, RISK } from './utils.js';

/** Colonnes standard réutilisées par les vues. */
export const columns = {
  rank: { label: '#', align: 'num', value: (r) => r.__rank, render: (r) => r.__rank },
  prediction: { label: 'Prédiction', value: (r) => r.Prediction, render: (r) => predictionBadge(r.Prediction) },
  score: {
    label: 'Score de risque',
    value: (r) => Number(r.Score_Risque),
    render: (r) => {
      const fill = h('i');
      fill.style.width = `${clamp01(r.Score_Risque) * 100}%`;
      fill.style.background = RISK[r.Risque]?.color || '#2f5fd7';
      return h('div', { class: 'score-cell' }, h('div', { class: 'bar' }, fill), h('span', {}, percent(r.Score_Risque, 1)));
    },
  },
  risk: { label: 'Niveau', value: (r) => Number(r.Score_Risque), render: (r) => riskBadge(r.Risque) },
  factors: { label: 'Facteurs principaux', sortable: false, cls: 'factors', value: (r) => r.Facteurs || '', render: (r) => r.Facteurs || '—' },
};

export function createResults(container) {
  const template = document.getElementById('tpl-results');
  let root = null;
  let state = null;

  function visibleRows() {
    const query = $('[data-search]', root).value.trim().toLowerCase();
    const level = $('[data-filter]', root).value;
    let rows = state.rows.filter((row) => (!level || row.Risque === level));
    if (query) {
      rows = rows.filter((row) => state.columns.some((c) => String(c.value(row) ?? '').toLowerCase().includes(query)));
    }
    if (state.sortIndex != null) {
      const col = state.columns[state.sortIndex];
      const dir = state.sortDir === 'asc' ? 1 : -1;
      rows = [...rows].sort((a, b) => {
        const x = col.value(a); const y = col.value(b);
        return (typeof x === 'number' && typeof y === 'number' ? x - y : String(x).localeCompare(String(y), 'fr', { numeric: true })) * dir;
      });
    }
    return rows;
  }

  function renderHead() {
    const tr = h('tr');
    state.columns.forEach((col, index) => {
      const th = h('th', { scope: 'col', class: col.align === 'num' ? 'num' : '' });
      if (col.sortable === false) {
        th.append(col.label);
      } else {
        const active = state.sortIndex === index;
        th.setAttribute('aria-sort', active ? (state.sortDir === 'asc' ? 'ascending' : 'descending') : 'none');
        th.append(h('button', { type: 'button', onclick: () => {
          state.sortDir = state.sortIndex === index && state.sortDir === 'desc' ? 'asc' : 'desc';
          state.sortIndex = index;
          renderHead();
          renderBody();
        } }, col.label));
      }
      tr.append(th);
    });
    $('thead', root).replaceChildren(tr);
  }

  function renderBody() {
    const rows = visibleRows();
    const body = $('tbody', root);
    if (!rows.length) {
      body.replaceChildren(h('tr', {}, h('td', { class: 'empty', colspan: state.columns.length }, 'Aucun résultat ne correspond au filtre.')));
      return;
    }
    body.replaceChildren(...rows.map((row) => h('tr', {}, ...state.columns.map((col) => {
      const cls = [col.align === 'num' ? 'num' : '', col.cls || ''].join(' ').trim();
      return h('td', { class: cls }, col.render(row));
    }))));
  }

  function renderRisk(counts) {
    const total = Object.values(counts).reduce((a, b) => a + b, 0);
    const bar = $('[data-riskbar]', root);
    const legend = $('[data-legend]', root);
    bar.replaceChildren(); legend.replaceChildren();
    Object.entries(counts).forEach(([level, n]) => {
      const seg = h('div');
      seg.style.width = `${total ? (100 * n) / total : 0}%`;
      seg.style.background = RISK[level].color;
      bar.append(seg);
      const dot = h('i'); dot.style.background = RISK[level].color;
      legend.append(h('span', {}, dot, `${level} : ${n}`));
    });
  }

  return {
    clear() { container.replaceChildren(); root = null; },
    /**
     * @param {object} cfg
     * @param {Array<{value:string|number,label:string}>} cfg.stats  3 indicateurs
     * @param {object} [cfg.risk]   répartition {Élevé, Moyen, Faible} ; sinon calculée sur les lignes
     * @param {Array} cfg.columns   colonnes (voir `columns`)
     * @param {Array} cfg.rows      lignes déjà classées
     * @param {string} [cfg.note]
     * @param {Function} [cfg.onExport]
     */
    show(cfg) {
      root = template.content.firstElementChild.cloneNode(true);
      state = {
        rows: cfg.rows.map((row, i) => ({ ...row, __rank: i + 1 })),
        columns: cfg.columns, sortIndex: null, sortDir: 'desc',
      };
      $('.stats', root).replaceChildren(...cfg.stats.map((s) =>
        h('div', { class: 'stat' }, h('strong', {}, s.value), h('span', {}, s.label))));
      renderRisk(cfg.risk || countRisk(cfg.rows));
      $('[data-note]', root).textContent = cfg.note || '';
      const exportBtn = $('[data-export]', root);
      if (cfg.onExport) {
        exportBtn.hidden = false;
        exportBtn.addEventListener('click', async () => {
          exportBtn.disabled = true;
          try { await cfg.onExport(); } finally { exportBtn.disabled = false; }
        });
      }
      $('[data-search]', root).addEventListener('input', renderBody);
      $('[data-filter]', root).addEventListener('change', renderBody);
      renderHead();
      renderBody();
      container.replaceChildren(root);
    },
  };
}
