// Vue « Fichier CSV » : import par glisser-déposer, prédiction, export.
import { $, api, downloadBlob, percent } from '../utils.js';
import { createFeedback } from '../feedback.js';
import { createResults, columns } from '../results.js';

export function initCsv() {
  const view = $('#view-csv');
  const feedback = createFeedback($('[data-feedback]', view));
  const results = createResults($('[data-results]', view));
  const input = $('#csvFile');
  const runBtn = $('#csvRun');
  const zone = $('#dropZone');
  let file = null;

  const pick = (f) => {
    if (!f) return;
    file = f;
    $('#csvPicked').textContent = `Fichier sélectionné : ${f.name}`;
    runBtn.disabled = false;
    results.clear();
    feedback.clear();
  };

  $('#csvChoose').addEventListener('click', () => input.click());
  input.addEventListener('change', () => pick(input.files[0]));
  ['dragenter', 'dragover'].forEach((t) => zone.addEventListener(t, (e) => { e.preventDefault(); zone.classList.add('is-over'); }));
  ['dragleave', 'drop'].forEach((t) => zone.addEventListener(t, (e) => { e.preventDefault(); zone.classList.remove('is-over'); }));
  zone.addEventListener('drop', (e) => pick(e.dataTransfer.files[0]));

  api('/info').then((info) => { $('#csvFeatureCount').textContent = info.features.length; }).catch(() => {});

  const form = () => { const fd = new FormData(); fd.append('file', file); return fd; };

  runBtn.addEventListener('click', async () => {
    if (!file) return;
    runBtn.disabled = true;
    results.clear();
    feedback.loading('Analyse du fichier en cours…');
    try {
      const data = await api('/predict', { method: 'POST', body: form() });
      feedback.clear();
      const shown = data.results.length;
      results.show({
        stats: [
          { value: data.total_files, label: 'Modules analysés' },
          { value: data.total_bugs_predits, label: 'Prédits « Bug »' },
          { value: percent(data.total_bugs_predits / Math.max(data.total_files, 1)), label: 'Part prédite « Bug »' },
        ],
        risk: data.repartition_risque,
        columns: [
          columns.rank,
          { label: 'Ligne CSV', align: 'num', value: (r) => r.Ligne, render: (r) => r.Ligne },
          columns.prediction, columns.score, columns.risk, columns.factors,
        ],
        rows: data.results,
        note: data.total_files > shown
          ? `Affichage des ${shown} modules les plus à risque sur ${data.total_files}. Exportez en CSV pour obtenir la liste complète.`
          : `${data.total_files} modules analysés.`,
        onExport: async () => {
          try {
            const response = await fetch('/predict_csv', { method: 'POST', body: form() });
            if (!response.ok) throw new Error((await response.json()).error || 'Export impossible.');
            downloadBlob(await response.blob(), 'resultats_bug_predictor.csv');
          } catch (error) { feedback.error(error.message); }
        },
      });
    } catch (error) {
      feedback.error(error.message);
    } finally {
      runBtn.disabled = false;
    }
  });
}
