// Vue « Dépôt Git » : analyse d'un dépôt public par URL HTTPS.
import { $, postJson, percent } from '../utils.js';
import { createFeedback } from '../feedback.js';
import { createResults } from '../results.js';
import { functionColumns } from './shared.js';

export function initGit() {
  const view = $('#view-git');
  const feedback = createFeedback($('[data-feedback]', view));
  const results = createResults($('[data-results]', view));
  const button = $('#gitRun');
  const field = $('#gitUrl');

  async function run() {
    const url = field.value.trim();
    if (!url) { feedback.error('Veuillez saisir le lien du dépôt.'); field.focus(); return; }
    button.disabled = true;
    results.clear();
    feedback.loading('Clonage et analyse du dépôt… cela peut prendre quelques instants.');
    try {
      const data = await postJson('/predict_git', { url });
      feedback.clear();
      const top = data.results.length ? Math.max(...data.results.map((r) => Number(r.Score_Risque))) : null;
      results.show({
        stats: [
          { value: data.files_scanned, label: 'Fichiers Python détectés' },
          { value: data.functions_scanned, label: 'Fonctions analysées' },
          { value: top == null ? '—' : percent(top), label: 'Score de risque maximal' },
        ],
        columns: functionColumns({ withFile: true }),
        rows: data.results,
        note: `${data.repository} — ${data.results.length} fonctions les plus à risque affichées. ${data.avertissement || ''}`.trim(),
      });
    } catch (error) {
      feedback.error(error.message);
    } finally {
      button.disabled = false;
    }
  }

  button.addEventListener('click', run);
  field.addEventListener('keydown', (e) => { if (e.key === 'Enter') run(); });
}
