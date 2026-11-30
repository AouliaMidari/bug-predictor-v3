// Point d'entrée : initialise la navigation puis chaque vue.
import { initNav } from './nav.js';
import { initDashboard, initServiceStatus } from './views/dashboard.js';
import { initCsv } from './views/csv.js';
import { initSingle } from './views/single.js';
import { initCode } from './views/code.js';
import { initGit } from './views/git.js';

initNav();
initServiceStatus();
initDashboard();
initCsv();
initSingle();
initCode();
initGit();
