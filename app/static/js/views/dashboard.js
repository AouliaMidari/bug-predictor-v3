// Tableau de bord : indicateurs du modèle, performances, variables, configuration.
import { $, h, api, percent, clamp01 } from '../utils.js';

const METRICS = [
  ['Precision', 'Précision'],
  ['Recall', 'Rappel'],
  ['F1', 'F1-score'],
  ['ROC-AUC', 'ROC-AUC'],
  ['PR-AUC', 'PR-AUC'],
];

function renderPerformance(metrics) {
  const list = $('#perfList');
  list.replaceChildren();
  let any = false;
  METRICS.forEach(([key, label]) => {
    const m = metrics[key];
    if (!m || !Number.isFinite(Number(m.value))) return;
    any = true;
    const fill = h('i'); fill.style.width = `${clamp01(m.value) * 100}%`;
    const bar = h('div', { class: 'bar' }, fill);
    if (Number.isFinite(m.ci_low) && Number.isFinite(m.ci_high)) {
      const ci = h('span', { class: 'ci', title: `Intervalle de confiance : ${percent(m.ci_low)} – ${percent(m.ci_high)}` });
      ci.style.left = `${clamp01(m.ci_low) * 100}%`;
      ci.style.width = `${(clamp01(m.ci_high) - clamp01(m.ci_low)) * 100}%`;
      bar.append(ci);
    }
    list.append(h('div', { class: 'metric-row' }, h('span', {}, label), bar, h('strong', {}, percent(m.value))));
  });
  if (!any) list.append(h('p', { class: 'hint' }, 'Aucune métrique d’évaluation disponible.'));
}

function renderFeatures(features) {
  const list = $('#featureList');
  list.replaceChildren();
  const top = (Array.isArray(features) ? features : []).slice(0, 6);
  if (!top.length) { list.append(h('p', { class: 'hint' }, 'Aucune importance de variable disponible.')); return; }
  const max = Math.max(...top.map((f) => Math.abs(Number(f.importance) || 0)), 1e-6);
  top.forEach((f) => {
    const fill = h('i'); fill.style.width = `${(Math.abs(Number(f.importance) || 0) / max) * 100}%`;
    list.append(h('div', { class: 'feature-row' },
      h('span', { class: 'name' }, f.name), h('div', { class: 'bar' }, fill), h('strong', {}, (Number(f.importance) || 0).toFixed(3))));
  });
}

function renderFacts(m) {
  const fmt = (n) => (n == null ? '—' : Number(n).toLocaleString('fr-FR'));
  const rows = [
    ['Algorithme', m.model], ['Jeu d’entraînement', m.trained_on], ['Test externe', m.external_test],
    ['Modules d’entraînement', fmt(m.n_train)], ['Modules de test', fmt(m.n_test)],
    ['Seuil de décision', percent(m.threshold)], ['Seuil de risque élevé', percent(m.high_risk_threshold)],
  ];
  const dl = $('#modelFacts');
  dl.replaceChildren(...rows.flatMap(([k, v]) => [h('dt', {}, k), h('dd', {}, v ?? '—')]));
  if (m.note) dl.append(h('dt', {}, 'À savoir'), h('dd', {}, m.note));
}

export async function initDashboard() {
  try {
    const m = await api('/metrics');
    const kc1 = m.metrics_kc1 || {};
    $('#kpiModel').textContent = m.model || '—';
    $('#kpiF1').textContent = kc1.F1 ? percent(kc1.F1.value) : '—';
    $('#kpiAuc').textContent = kc1['ROC-AUC'] ? Number(kc1['ROC-AUC'].value).toFixed(3) : '—';
    $('#kpiThreshold').textContent = Number.isFinite(Number(m.threshold)) ? percent(m.threshold) : '—';
    renderPerformance(kc1);
    renderFeatures(m.top_features);
    renderFacts(m);
  } catch (error) {
    const msg = h('p', { class: 'hint' }, 'Indicateurs du modèle indisponibles.');
    $('#perfList').replaceChildren(msg.cloneNode(true));
    $('#featureList').replaceChildren(msg.cloneNode(true));
    $('#modelFacts').replaceChildren(h('dt', {}, 'Erreur'), h('dd', {}, error.message));
  }
}

/** Pastille d'état du service, alimentée par /health. */
export async function initServiceStatus() {
  const pill = $('#serviceStatus');
  const set = (state, text) => { pill.dataset.state = state; pill.replaceChildren(h('span', {}, text)); };
  try {
    const health = await api('/health');
    health.model_loaded ? set('ok', 'Service disponible') : set('down', 'Modèle non chargé');
  } catch {
    set('down', 'Service indisponible');
  }
}
