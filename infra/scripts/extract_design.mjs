// Extract a client's design guideline from their live website: colours, fonts, radius, logo, screenshots.
// Usage: node infra/scripts/extract_design.mjs <slug> [--url https://site] [--pages /,/blog]
// Writes clients/<slug>/knowledge/design-guideline.json and knowledge/design/ (homepage.png, logo.png).
// Used for every generated cover, diagram, preview and PDF so they match the client's site.
import fs from 'node:fs';
import path from 'node:path';
import { arg, positional, clientDir, readJson, writeJson, launch, today } from './lib.mjs';

const slug = positional()[0];
const dir = clientDir(slug);
const cfg = readJson(path.join(dir, 'knowledge', 'config.json'), {});
const site = (arg('url') || cfg.client?.website || '').replace(/\/$/, '');
if (!site) { console.error('No website in config and no --url'); process.exit(1); }
const pages = arg('pages', '/').split(',');
const out = path.join(dir, 'knowledge', 'design');
fs.mkdirSync(out, { recursive: true });

const probe = () => {
  const rgb = s => { const m = (s || '').match(/rgba?\(([\d.]+),\s*([\d.]+),\s*([\d.]+)(?:,\s*([\d.]+))?/); return m && (m[4] === undefined || +m[4] > 0.5) ? [+m[1], +m[2], +m[3]] : null; };
  const hex = c => '#' + c.map(x => Math.round(x).toString(16).padStart(2, '0')).join('').toUpperCase();
  const sat = ([r, g, b]) => { const mx = Math.max(r, g, b) / 255, mn = Math.min(r, g, b) / 255; const l = (mx + mn) / 2; return mx === mn ? 0 : (l > 0.5 ? (mx - mn) / (2 - mx - mn) : (mx - mn) / (mx + mn)); };
  const lum = ([r, g, b]) => (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255;
  const tally = {}, add = (c, w, role) => { if (!c) return; const k = hex(c); (tally[k] = tally[k] || { hex: k, w: 0, roles: {}, sat: sat(c), lum: lum(c) }).w += w; tally[k].roles[role] = (tally[k].roles[role] || 0) + w; };
  const vis = e => { const r = e.getBoundingClientRect(); return r.width > 2 && r.height > 2 && r.top < 4000; };
  const els = [...document.querySelectorAll('body *')].filter(vis).slice(0, 4000);
  for (const e of els) {
    const s = getComputedStyle(e), r = e.getBoundingClientRect(), area = Math.min(r.width * r.height, 400000) / 1000;
    add(rgb(s.backgroundColor), area, 'background');
    if (e.childNodes.length && [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) add(rgb(s.color), 3, 'text');
  }
  const buttons = [...document.querySelectorAll('a[class*="btn"],a[class*="button"],button,[role="button"],a[class*="cta"]')].filter(vis);
  for (const b of buttons) { const s = getComputedStyle(b); add(rgb(s.backgroundColor), 60, 'button'); }
  for (const a of [...document.querySelectorAll('a')].filter(vis).slice(0, 300)) add(rgb(getComputedStyle(a).color), 4, 'link');
  const font = sel => { const e = document.querySelector(sel); return e ? getComputedStyle(e).fontFamily.split(',')[0].replace(/["']/g, '').trim() : ''; };
  const radius = sel => { const e = [...document.querySelectorAll(sel)].find(vis); return e ? getComputedStyle(e).borderRadius : ''; };
  const gf = [...document.querySelectorAll('link[href*="fonts.googleapis.com"]')].map(l => l.href)[0] || '';
  const logoEl = [...document.querySelectorAll('header img, header svg, nav img, nav svg, a[href="/"] img, a[href="/"] svg, [class*="logo"] img, [class*="logo"] svg, img[alt*="logo" i]')].find(vis);
  const lr = logoEl?.getBoundingClientRect();
  return {
    colors: Object.values(tally).sort((a, b) => b.w - a.w).slice(0, 40),
    body_bg: (rgb(getComputedStyle(document.body).backgroundColor) && hex(rgb(getComputedStyle(document.body).backgroundColor))) || '#FFFFFF',
    fonts: { heading: font('h1') || font('h2'), body: font('p') || font('body'), google_fonts_url: gf },
    radius: { button: radius('a[class*="btn"],button,a[class*="button"]'), card: radius('[class*="card"]') },
    logo: logoEl ? { src: logoEl.currentSrc || logoEl.getAttribute?.('src') || '', box: lr && { x: lr.x, y: lr.y, w: lr.width, h: lr.height }, alt: logoEl.getAttribute?.('alt') || '' } : null,
    title: document.title, meta_theme: document.querySelector('meta[name="theme-color"]')?.content || '',
  };
};

const b = await launch();
const ctx = await b.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
const p = await ctx.newPage();
const results = [];
for (const pg of pages) {
  try {
    await p.goto(site + pg, { waitUntil: 'networkidle', timeout: 45000 }).catch(() => p.goto(site + pg, { waitUntil: 'load', timeout: 45000 }));
    await p.waitForTimeout(1500);
    const r = await p.evaluate(probe);
    const shot = `page-${pg.replace(/[^a-z0-9]+/gi, '-').replace(/^-|-$/g, '') || 'home'}.png`;
    await p.screenshot({ path: path.join(out, shot) });
    if (r.logo?.box && r.logo.box.w > 10) {
      const bx = r.logo.box;
      await p.screenshot({ path: path.join(out, 'logo.png'), clip: { x: Math.max(0, bx.x - 4), y: Math.max(0, bx.y - 4), width: bx.w + 8, height: bx.h + 8 } }).catch(() => {});
    }
    results.push({ page: pg, shot, ...r });
  } catch (e) { results.push({ page: pg, error: String(e).slice(0, 200) }); }
}
await b.close();
const ok = results.filter(r => !r.error);
if (!ok.length) { console.error('Could not load any page:', results.map(r => r.error).join(' | ')); process.exit(1); }

const merged = {};
for (const r of ok) for (const c of r.colors) { const m = merged[c.hex] = merged[c.hex] || { ...c, w: 0, roles: {} }; m.w += c.w; for (const [k, v] of Object.entries(c.roles)) m.roles[k] = (m.roles[k] || 0) + v; }
const cols = Object.values(merged).sort((a, b) => b.w - a.w);
const chroma = cols.filter(c => c.sat > 0.35 && c.lum > 0.08 && c.lum < 0.92);
const by = role => chroma.filter(c => c.roles[role]).sort((a, b) => (b.roles[role] || 0) - (a.roles[role] || 0));
const primary = (by('button')[0] || by('link')[0] || chroma[0] || { hex: '#2F5BEA' }).hex;
const accent = (chroma.find(c => c.hex !== primary && Math.abs(c.lum - (merged[primary]?.lum || 0.5)) > 0.1) || { hex: '#16B888' }).hex;
const texts = cols.filter(c => c.roles.text).sort((a, b) => (b.roles.text || 0) - (a.roles.text || 0));
const ink = (texts.find(c => c.lum < 0.3) || { hex: '#14161F' }).hex;
const muted = (texts.find(c => c.lum >= 0.3 && c.lum < 0.65 && c.sat < 0.35) || { hex: '#5B6070' }).hex;
const bgs = cols.filter(c => c.roles.background && c.lum > 0.85).map(c => c.hex);
const background = ok[0].body_bg || bgs[0] || '#FFFFFF';
const surface = bgs.find(h => h !== background) || '#F4F6FB';
const lumOf = h => { const n = parseInt(h.slice(1), 16); return (0.2126 * (n >> 16) + 0.7152 * ((n >> 8) & 255) + 0.0722 * (n & 255)) / 255; };
const first = ok[0];
const guide = {
  source: site, extracted: today(), pages: ok.map(r => r.page),
  colors: { primary, primary_contrast: lumOf(primary) > 0.6 ? '#111111' : '#FFFFFF', ink, muted, background, surface,
    border: (cols.find(c => c.lum > 0.8 && c.lum < 0.95 && c.sat < 0.3) || { hex: '#E3E6EE' }).hex, accent,
    palette: cols.slice(0, 12).map(c => ({ hex: c.hex, roles: Object.keys(c.roles) })) },
  fonts: { heading: first.fonts.heading || 'Inter', body: first.fonts.body || 'Inter', google_fonts_url: first.fonts.google_fonts_url },
  radius: { button: first.radius.button || '8px', card: first.radius.card || '14px' },
  logo: { src: first.logo?.src || '', alt: first.logo?.alt || '', file: fs.existsSync(path.join(out, 'logo.png')) ? 'design/logo.png' : '' },
  screenshots: ok.map(r => 'design/' + r.shot),
  usage: {
    covers: 'Brand-gradient or solid primary background, one central motif, ink or white text only, accent used once.',
    diagrams: 'White or surface background, ink text, primary for the main path, accent for the single highlight, muted for notes.',
    pdf: 'Heading font for titles, body font for text, primary for rules and KPI highlights.',
  },
  notes: 'Auto-extracted. Check the colours against the screenshots and correct any wrong pick by hand; hand edits are kept.',
};
const file = path.join(dir, 'knowledge', 'design-guideline.json');
const prev = readJson(file);
if (prev?.locked) { console.log('design-guideline.json is locked (hand-curated); wrote proposal to design/proposed.json'); writeJson(path.join(out, 'proposed.json'), guide); }
else writeJson(file, guide);
console.log(JSON.stringify({ primary, accent, ink, muted, background, surface, fonts: guide.fonts, logo: guide.logo.file || guide.logo.src }, null, 1));
