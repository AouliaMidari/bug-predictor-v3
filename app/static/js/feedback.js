// Zone d'état d'une vue : chargement, erreur, avertissement.
import { h, icon } from './utils.js';

export function createFeedback(container) {
  container.setAttribute('aria-live', 'polite');
  return {
    clear() { container.replaceChildren(); },
    loading(message = 'Analyse en cours…') {
      container.replaceChildren(h('div', { class: 'loader', role: 'status' }, h('span', { class: 'spinner' }), message));
    },
    error(message) {
      container.replaceChildren(
        h('div', { class: 'notice notice-error', role: 'alert' }, icon('alert'), h('div', {}, message || 'Une erreur est survenue.')),
      );
    },
    info(message) {
      container.replaceChildren(h('div', { class: 'notice notice-info' }, icon('info'), h('div', {}, message)));
    },
  };
}
