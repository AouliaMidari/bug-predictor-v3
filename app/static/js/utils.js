// Utilitaires partagés : DOM, formatage, appels API.

export const $ = (selector, root = document) => root.querySelector(selector);
export const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

/** Crée un élément. Les chaînes sont insérées en texte (jamais en HTML). */
export function h(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (value == null || value === false) continue;
    if (key === 'class') node.className = value;
    else if (key.startsWith('on')) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value === true ? '' : value);
  }
  for (const child of children.flat()) {
    if (child == null || child === false) continue;
    node.append(child instanceof Node ? child : String(child));
  }
  return node;
}

export function icon(name) {
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('class', 'i');
  const use = document.createElementNS(ns, 'use');
  use.setAttribute('href', `#i-${name}`);
  svg.append(use);
  return svg;
}

export const percent = (value, digits = 1) => `${(Number(value) * 100).toFixed(digits)} %`;
export const clamp01 = (value) => Math.max(0, Math.min(1, Number(value) || 0));

export const RISK = {
  'Élevé': { badge: 'badge-high', color: '#c8374a' },
  Moyen: { badge: 'badge-mid', color: '#e0902b' },
  Faible: { badge: 'badge-low', color: '#1f9d76' },
};
export const riskBadge = (level) => h('span', { class: `badge ${RISK[level]?.badge || 'badge-neutral'}` }, level ?? '—');
export const predictionBadge = (label) =>
  h('span', { class: `badge ${label === 'Bug' ? 'badge-high' : 'badge-low'}` }, label ?? '—');

export function countRisk(rows) {
  const counts = { 'Élevé': 0, Moyen: 0, Faible: 0 };
  rows.forEach((row) => { if (row.Risque in counts) counts[row.Risque] += 1; });
  return counts;
}

/** Appel JSON avec gestion homogène des erreurs (réseau, JSON invalide, HTTP). */
export async function api(url, options) {
  if (window.location.protocol === 'file:') {
    throw new Error('Ouvrez l’application depuis http://127.0.0.1:5000/ et non depuis le fichier.');
  }
  let response;
  try {
    response = await fetch(url, options);
  } catch {
    throw new Error('Serveur injoignable. Vérifiez que l’application est démarrée.');
  }
  const text = await response.text();
  let data = null;
  try { data = JSON.parse(text); } catch { /* réponse non JSON */ }
  if (!response.ok || data?.error) {
    throw new Error(data?.error || data?.message || `Erreur HTTP ${response.status}`);
  }
  if (data === null) throw new Error('Réponse invalide du serveur.');
  return data;
}

export const postJson = (url, body) =>
  api(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });

export function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const link = h('a', { href: url, download: filename });
  document.body.append(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}
