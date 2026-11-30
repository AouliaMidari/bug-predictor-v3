// Vue « Code Python » : code collé, fichiers .py ou archive .zip.
import { $, postJson, api } from '../utils.js';
import { createFeedback } from '../feedback.js';
import { createResults } from '../results.js';
import { functionColumns, functionStats } from './shared.js';

export function initCode() {
  const view = $('#view-code');
  const feedback = createFeedback($('[data-feedback]', view));
  const results = createResults($('[data-results]', view));
  const buttons = [$('#codeRun'), $('#pyChoose')];

  async function run(request, label) {
    buttons.forEach((b) => { b.disabled = true; });
    results.clear();
    feedback.loading('Analyse du code en cours…');
    try {
      const data = await request();
      if (!Array.isArray(data.results) || !data.results.length) throw new Error('Aucune fonction Python détectée.');
      feedback.clear();
      const rows = data.results;
      const withFile = rows.some((r) => r.Fichier);
      results.show({
        stats: functionStats(data, label),
        columns: functionColumns({ withFile }),
        rows,
        note: data.avertissement || 'Analyse Python terminée.',
      });
    } catch (error) {
      feedback.error(error.message);
    } finally {
      buttons.forEach((b) => { b.disabled = false; });
    }
  }

  $('#codeRun').addEventListener('click', () => {
    const code = $('#codeInput').value.trim();
    if (!code) { feedback.error('Collez du code Python dans la zone de texte.'); return; }
    run(() => postJson('/predict_code', { code }), 'Fonctions analysées');
  });

  $('#pyChoose').addEventListener('click', () => $('#pyFiles').click());
  $('#pyFiles').addEventListener('change', function onChange() {
    const files = [...this.files];
    if (!files.length) return;
    $('#pyNames').textContent = files.map((f) => f.name).join(', ');
    const fd = new FormData();
    files.forEach((f) => fd.append('files', f));
    run(() => api('/predict_files', { method: 'POST', body: fd }), 'Fonctions analysées');
    this.value = '';
  });
}
