// Navigation par ancre (#csv, #git…) et menu mobile.
import { $, $$ } from './utils.js';

const TITLES = {
  dashboard: 'Tableau de bord',
  csv: 'Fichier CSV',
  single: 'Module individuel',
  code: 'Code Python',
  git: 'Dépôt Git',
};
const DEFAULT_VIEW = 'dashboard';

export function initNav() {
  const sidebar = $('#sidebar');
  const scrim = $('#scrim');
  const menuBtn = $('#menuBtn');

  const setMenu = (open) => {
    sidebar.classList.toggle('is-open', open);
    scrim.classList.toggle('is-open', open);
    menuBtn.setAttribute('aria-expanded', String(open));
  };
  menuBtn.addEventListener('click', () => setMenu(!sidebar.classList.contains('is-open')));
  scrim.addEventListener('click', () => setMenu(false));
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') setMenu(false); });

  function show(name, { focus = true } = {}) {
    const view = name in TITLES ? name : DEFAULT_VIEW;
    $$('.view').forEach((el) => el.classList.toggle('is-active', el.id === `view-${view}`));
    $$('.nav-link').forEach((link) => {
      if (link.dataset.view === view) link.setAttribute('aria-current', 'page');
      else link.removeAttribute('aria-current');
    });
    $('#crumb').textContent = TITLES[view];
    document.title = `${TITLES[view]} · Bug Predictor`;
    setMenu(false);
    window.scrollTo({ top: 0 });
    if (focus) {
      const heading = $(`#view-${view} h2`);
      heading?.setAttribute('tabindex', '-1');
      heading?.focus({ preventScroll: true });
    }
  }

  const fromHash = () => show(location.hash.slice(1), { focus: true });
  window.addEventListener('hashchange', fromHash);
  show(location.hash.slice(1), { focus: false });
}
