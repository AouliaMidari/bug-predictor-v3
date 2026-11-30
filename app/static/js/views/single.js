// Vue « Module individuel » : formulaire généré depuis /info, verdict visuel.
import { $, h, api, postJson, percent, clamp01, riskBadge, predictionBadge, RISK } from '../utils.js';
import { createFeedback } from '../feedback.js';

const GROUPS = [
  ['Taille et lignes de code', ['loc', 'lOCode', 'lOComment', 'lOBlank', 'locCodeAndComment']],
  ['Complexité de McCabe', ['v(g)', 'ev(g)', 'iv(g)', 'branchCount']],
  ['Métriques de Halstead', ['n', 'v', 'l', 'd', 'i', 'e', 'b', 't', 'uniq_Op', 'uniq_Opnd', 'total_Op', 'total_Opnd']],
];

function renderVerdict(data, info) {
  const score = clamp01(data.Score_Risque);
  const color = RISK[data.Risque]?.color || '#2f5fd7';
  const fill = h('i'); fill.style.width = `${score * 100}%`; fill.style.background = color;
  const gauge = h('div', { class: 'gauge', role: 'img', 'aria-label': `Score de risque ${percent(score)}` }, fill);
  const marks = [[data.seuil ?? info?.threshold, 'Seuil de décision'], [info?.high_risk_threshold, 'Risque élevé']];
  marks.forEach(([value]) => {
    if (!Number.isFinite(Number(value))) return;
    const mark = h('span', { class: 'mark' }); mark.style.left = `${clamp01(value) * 100}%`; gauge.append(mark);
  });
  const legend = marks.filter(([v]) => Number.isFinite(Number(v)))
    .map(([v, label]) => h('span', {}, `${label} : ${percent(v)}`));

  const score_el = h('div', { class: 'verdict-score' }, percent(score), h('small', {}, 'Score de risque'));
  score_el.style.color = color;

  const parts = [
    h('div', { class: 'verdict' }, score_el,
      h('div', {}, gauge, h('div', { class: 'gauge-legend' }, ...legend),
        h('div', { class: 'verdict-meta' }, predictionBadge(data.Prediction), riskBadge(data.Risque)))),
  ];
  if (data.facteurs?.length) {
    parts.push(
      h('h3', { class: 'card-title' }, 'Facteurs principaux'),
      h('ul', { class: 'factor-list' }, ...data.facteurs.map((f) =>
        h('li', {}, h('code', {}, f.metrique), h('span', {}, `+${f.contribution}`)))),
    );
  }
  parts.push(h('p', { class: 'table-note' }, data.note || 'Score non calibré : à utiliser pour classer, pas comme probabilité.'));
  return parts;
}

export async function initSingle() {
  const view = $('#view-single');
  const feedback = createFeedback($('[data-feedback]', view));
  const container = $('#singleFields');
  const resultBox = $('#singleResult');
  let info = null;

  try {
    info = await api('/info');
  } catch (error) {
    container.replaceChildren(h('p', { class: 'hint' }, 'Impossible de charger les variables du modèle.'));
    feedback.error(error.message);
    return;
  }

  const known = new Set(GROUPS.flatMap(([, keys]) => keys));
  const groups = GROUPS.map(([title, keys]) => [title, keys.filter((k) => info.features.includes(k))]);
  const others = info.features.filter((f) => !known.has(f));
  if (others.length) groups.push(['Autres métriques', others]);

  container.replaceChildren(...groups.filter(([, keys]) => keys.length).map(([title, keys]) =>
    h('div', { class: 'field-group' }, h('h3', {}, title),
      h('div', { class: 'field-grid' }, ...keys.map((key) => h('div', { class: 'field' },
        h('label', { for: `f-${key}` }, key),
        h('input', { class: 'input', id: `f-${key}`, type: 'number', step: 'any', min: '0', value: '0', 'data-feature': key })))))));

  const inputs = () => [...container.querySelectorAll('input[data-feature]')];

  $('#singleReset').addEventListener('click', () => {
    inputs().forEach((i) => { i.value = '0'; });
    resultBox.hidden = true; feedback.clear();
  });

  $('#singleRun').addEventListener('click', async () => {
    const features = {};
    for (const input of inputs()) {
      const value = Number(input.value);
      if (input.value.trim() === '' || !Number.isFinite(value) || value < 0) {
        feedback.error(`La valeur de « ${input.dataset.feature} » doit être un nombre positif ou nul.`);
        input.focus();
        return;
      }
      features[input.dataset.feature] = value;
    }
    const button = $('#singleRun');
    button.disabled = true;
    feedback.loading('Calcul du score…');
    try {
      const data = await postJson('/predict_one', { features });
      feedback.clear();
      resultBox.replaceChildren(...renderVerdict(data, info));
      resultBox.hidden = false;
    } catch (error) {
      resultBox.hidden = true;
      feedback.error(error.message);
    } finally {
      button.disabled = false;
    }
  });
}
