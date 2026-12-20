// Shared helpers for the Node scripts (Playwright renders, design extraction, eval browser, reports).
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';

export const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
export const require = createRequire(import.meta.url);

export function arg(name, def = '') {
  const i = process.argv.indexOf(`--${name}`);
  return i > -1 && process.argv[i + 1] && !process.argv[i + 1].startsWith('--') ? process.argv[i + 1] : def;
}
export const flag = name => process.argv.includes(`--${name}`);
export const positional = () => process.argv.slice(2).filter((a, i, all) => !a.startsWith('--') && !(all[i - 1] || '').startsWith('--'));

export function clientDir(slug) {
  if (!/^[a-z0-9][a-z0-9-]{0,60}$/.test(slug || '')) throw new Error('Invalid client slug');
  const d = path.join(ROOT, 'clients', slug);
  if (fs.existsSync(d) && fs.lstatSync(d).isSymbolicLink()) throw new Error('Linked client roots are not allowed');
  if (fs.existsSync(d)) safePath(path.join(ROOT, 'clients'), d);
  if (!slug || !fs.existsSync(path.join(d, 'knowledge'))) {
    const known = fs.readdirSync(path.join(ROOT, 'clients')).filter(x => !x.startsWith('_') && !x.startsWith('.'));
    throw new Error(`Unknown client '${slug}'. Known: ${known.join(', ') || 'none'}`);
  }
  return d;
}
export function safePath(base, candidate) {
  const root = fs.realpathSync(base);
  const target = path.resolve(candidate);
  let existing = target;
  while (!fs.existsSync(existing)) existing = path.dirname(existing);
  const resolved = path.resolve(fs.realpathSync(existing), path.relative(existing, target));
  const rel = path.relative(root, resolved);
  if (!rel || rel.startsWith('..' + path.sep) || rel === '..' || path.isAbsolute(rel)) throw new Error('Path outside allowed directory');
  return resolved;
}
export const readJson = (p, def = null) => (fs.existsSync(p) ? JSON.parse(fs.readFileSync(p, 'utf8')) : def);
export const writeJson = (p, v) => { fs.mkdirSync(path.dirname(p), { recursive: true }); fs.writeFileSync(p, JSON.stringify(v, null, 2) + '\n'); };
export const today = () => new Date().toISOString().slice(0, 10);
export const esc = s => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

const NEUTRAL = {
  colors: { primary: '#2F5BEA', primary_contrast: '#FFFFFF', ink: '#14161F', muted: '#5B6070', background: '#FFFFFF',
    surface: '#F4F6FB', border: '#E3E6EE', accent: '#16B888', palette: [] },
  fonts: { heading: 'Inter', body: 'Inter', google_fonts_url: '' },
  radius: { button: '8px', card: '14px' }, logo: {},
};

// Brand tokens for a client (design-guideline.json), with neutral fallbacks so renders never break.
export function brand(slug) {
  if (!slug) return NEUTRAL;
  const g = readJson(path.join(clientDir(slug), 'knowledge', 'design-guideline.json'), {}) || {};
  return { colors: { ...NEUTRAL.colors, ...(g.colors || {}) }, fonts: { ...NEUTRAL.fonts, ...(g.fonts || {}) },
    radius: { ...NEUTRAL.radius, ...(g.radius || {}) }, logo: g.logo || {}, name: readJson(path.join(clientDir(slug), 'knowledge', 'config.json'), {})?.client?.name || slug };
}

export function brandCss(b) {
  const c = b.colors, f = b.fonts;
  const fontLink = f.google_fonts_url ? `<link rel="stylesheet" href="${esc(f.google_fonts_url)}">` :
    `<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=${encodeURIComponent(f.heading)}:wght@400;600;700;800&family=${encodeURIComponent(f.body)}:wght@400;500;600&display=swap">`;
  return `${fontLink}<style>:root{--primary:${c.primary};--on-primary:${c.primary_contrast};--ink:${c.ink};--muted:${c.muted};--bg:${c.background};
--surface:${c.surface};--border:${c.border};--accent:${c.accent};--r-btn:${b.radius.button};--r-card:${b.radius.card};
--fh:'${f.heading}',system-ui,-apple-system,'Segoe UI',sans-serif;--fb:'${f.body}',system-ui,-apple-system,'Segoe UI',sans-serif}</style>`;
}

export async function launch(opts = {}) {
  const { chromium } = require('playwright');
  try { return await chromium.launch({ headless: true, ...opts }); }
  catch (e) { return await chromium.launch({ headless: true, channel: 'chrome', ...opts }); }
}

export function logoDataUri(b, slug) {
  const f = b.logo?.file && path.join(clientDir(slug), 'knowledge', b.logo.file);
  if (!f || !fs.existsSync(f)) return '';
  const ext = path.extname(f).slice(1).replace('svg', 'svg+xml').replace('jpg', 'jpeg');
  return `data:image/${ext};base64,${fs.readFileSync(f).toString('base64')}`;
}
