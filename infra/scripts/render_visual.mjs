// Code-rendered, on-brand visuals (no image API): covers, flowcharts, comparison tables, stat cards, bar charts,
// or any hand-written SVG / HTML file. Renders PNG at 2x and runs layout checks (text overflow, overlaps, off-canvas).
// Usage: node infra/scripts/render_visual.mjs <spec.json | file.svg | file.html> <out.png> --client <slug>
// Spec shapes (all accept "title", "subtitle", "note" (source line), "width"):
//  {"type":"cover","kicker":"Guide","title":"...","highlight":"phrase","layout":"split|split-flip|center|hero|art","bg":"gradient|deep|glow",
//   "pattern":"grid|dots|arcs|none","motif":{"kind":"cards|flow|bars|compare|phone|coins|store|wallets|funnel|orbit","items":[...]},"variant":0}
//   (see cover.mjs; anything omitted is picked from a hash of the title, so covers vary across a series)
//  {"type":"flowchart","direction":"horizontal|vertical","steps":[{"title":"Player earns coins","text":"..."}],"highlight":2}
//  {"type":"table","columns":["", "A", "B"],"rows":[["Cost","...","..."]],"highlight_col":2}
//  {"type":"stats","items":[{"value":"4x","label":"...","source":"Unity, 2024"}]}
//  {"type":"bars","unit":"%","items":[{"label":"...","value":42}],"highlight":"label"}
// Chart data must also appear in the page text or a table (accessibility and AI extraction).
import fs from 'node:fs';
import path from 'node:path';
import { positional, arg, brand, brandCss, launch, esc, logoDataUri } from './lib.mjs';
import { cover as buildCover } from './cover.mjs';

const [input, outPng] = positional();
const slug = arg('client');
if (!input || !outPng) { console.error('usage: render_visual.mjs <spec.json|file.svg|file.html> <out.png> --client <slug>'); process.exit(2); }
const B = brand(slug);
const BASE = `*{box-sizing:border-box;margin:0}body{background:transparent;font-family:var(--fb);color:var(--ink);-webkit-font-smoothing:antialiased}
h1,h2,h3,.h{font-family:var(--fh);letter-spacing:-.01em}.frame{background:var(--bg);padding:40px;border-radius:0}
.title{font-size:28px;font-weight:700;margin-bottom:6px}.subtitle{font-size:16px;color:var(--muted);margin-bottom:26px}
.note{font-size:13px;color:var(--muted);margin-top:22px}`;

const ICON = {
  cards: i => `<div class="tile"><span class="dot" style="opacity:${1 - i * 0.18}"></span><span class="bar"></span><span class="bar s"></span></div>`,
};

function cover(s) {
  const built = buildCover(s, { logo: logoDataUri(B, slug), palette: B.colors?.palette || [] });
  console.error(`cover: layout=${built.picked.layout} bg=${built.picked.bg} pattern=${built.picked.pattern} motif=${built.picked.kind}`);
  return built;
}

function frame(s, inner, css, w = 1000) {
  return { w: s.width || w, html: `<style>${css}</style><div class="frame" style="width:${s.width || w}px">${s.title ? `<div class="title">${esc(s.title)}</div>` : ''}
${s.subtitle ? `<div class="subtitle">${esc(s.subtitle)}</div>` : ''}${inner}${s.note ? `<div class="note">${esc(s.note)}</div>` : ''}</div>` };
}

function flowchart(s) {
  const v = s.direction === 'vertical';
  const steps = s.steps || [];
  const inner = `<div class="fc ${v ? 'v' : 'h'}">${steps.map((st, i) => `<div class="st ${s.highlight === i + 1 ? 'hl' : ''}"><div class="n">${i + 1}</div>
<div><div class="h">${esc(st.title)}</div>${st.text ? `<p>${esc(st.text)}</p>` : ''}</div></div>${i < steps.length - 1 ? '<div class="ar"></div>' : ''}`).join('')}</div>`;
  return frame(s, inner, `.fc{display:flex;align-items:stretch}.fc.v{flex-direction:column}.st{flex:1;background:var(--surface);border:1.5px solid var(--border);border-radius:var(--r-card);padding:18px;display:flex;gap:12px;${v ? '' : 'flex-direction:column'}}
.st .n{width:32px;height:32px;flex:none;border-radius:50%;background:var(--primary);color:var(--on-primary);font-weight:700;display:flex;align-items:center;justify-content:center;font-size:15px}
.st .h{font-weight:700;font-size:17px;line-height:1.25;margin-bottom:6px}.st p{font-size:14px;line-height:1.45;color:var(--muted)}
.st.hl{border-color:var(--accent);background:color-mix(in srgb,var(--accent) 10%,#fff)}.st.hl .n{background:var(--accent)}
.ar{flex:none;position:relative;${v ? 'height:26px;width:100%' : 'width:30px'}}.ar:after{content:"";position:absolute;${v ? 'left:50%;top:4px;margin-left:-8px;border:8px solid transparent;border-top:10px solid var(--primary)' : 'top:50%;left:8px;margin-top:-8px;border:8px solid transparent;border-left:12px solid var(--primary)'}}`,
    v ? 720 : Math.max(900, steps.length * 230));
}

function table(s) {
  const hc = s.highlight_col;
  const inner = `<table><thead><tr>${(s.columns || []).map((c, i) => `<th class="${i === hc ? 'hl' : ''}">${esc(c)}</th>`).join('')}</tr></thead>
<tbody>${(s.rows || []).map(r => `<tr>${r.map((c, i) => `<${i === 0 ? 'th scope="row"' : 'td'} class="${i === hc ? 'hl' : ''}">${esc(c)}</${i === 0 ? 'th' : 'td'}>`).join('')}</tr>`).join('')}</tbody></table>`;
  return frame(s, inner, `table{width:100%;border-collapse:separate;border-spacing:0;font-size:15px;line-height:1.45;border:1.5px solid var(--border);border-radius:var(--r-card);overflow:hidden}
thead th{background:var(--primary);color:var(--on-primary);text-align:left;padding:13px 16px;font-family:var(--fh);font-size:16px}
tbody th{text-align:left;padding:12px 16px;background:var(--surface);font-weight:600;border-top:1px solid var(--border);width:22%}
td{padding:12px 16px;border-top:1px solid var(--border);vertical-align:top}thead th.hl{background:var(--accent)}td.hl{background:color-mix(in srgb,var(--accent) 8%,#fff)}`,
    Math.max(760, (s.columns || []).length * 220));
}

function stats(s) {
  const inner = `<div class="sg">${(s.items || []).map(it => `<div class="sc"><div class="v">${esc(it.value)}</div><div class="l">${esc(it.label)}</div>${it.source ? `<div class="s">${esc(it.source)}</div>` : ''}</div>`).join('')}</div>`;
  return frame(s, inner, `.sg{display:grid;grid-template-columns:repeat(${Math.min(4, (s.items || []).length || 1)},1fr);gap:18px}
.sc{background:var(--surface);border-radius:var(--r-card);padding:24px;border-top:5px solid var(--primary)}.sc:nth-child(2){border-top-color:var(--accent)}
.v{font-family:var(--fh);font-size:44px;font-weight:800;color:var(--primary);letter-spacing:-.02em;line-height:1}.l{font-size:15px;margin-top:10px;line-height:1.4}
.s{font-size:12.5px;color:var(--muted);margin-top:10px}`, Math.max(760, (s.items || []).length * 250));
}

function bars(s) {
  const items = s.items || [];
  const max = Math.max(...items.map(i => +i.value || 0), 1);
  const inner = `<div class="bc">${items.map(it => `<div class="row ${it.label === s.highlight ? 'hl' : ''}"><div class="lb">${esc(it.label)}</div>
<div class="tr"><div class="fl" style="width:${(100 * (+it.value || 0)) / max}%"></div></div><div class="vl">${esc(it.display ?? (it.value + (s.unit || '')))}</div></div>`).join('')}</div>`;
  return frame(s, inner, `.bc{display:flex;flex-direction:column;gap:14px}.row{display:grid;grid-template-columns:240px 1fr 90px;align-items:center;gap:16px}
.lb{font-size:15px;font-weight:600;line-height:1.3}.tr{height:26px;background:var(--surface);border-radius:6px;overflow:hidden}.fl{height:100%;background:var(--primary);border-radius:6px}
.row.hl .fl{background:var(--accent)}.vl{font-family:var(--fh);font-weight:700;font-size:16px;text-align:right}`, 900);
}

const svgCheck = () => {
  const svg = document.querySelector('svg'); if (!svg) return { problems: ['no <svg> root'] };
  const vb = svg.viewBox.baseVal; const W = vb?.width || svg.width.baseVal.value, H = vb?.height || svg.height.baseVal.value;
  const t = [...svg.querySelectorAll('text')].map(e => { const b = e.getBBox(); return { s: e.textContent.trim(), x: b.x, y: b.y, r: b.x + b.width, b: b.y + b.height }; });
  const problems = [];
  t.forEach(a => { if (a.x < 2 || a.r > W - 2 || a.y < 0 || a.b > H) problems.push(`TEXT OUTSIDE CANVAS: "${a.s}"`); });
  for (let i = 0; i < t.length; i++) for (let j = i + 1; j < t.length; j++) { const a = t[i], b = t[j];
    if (a.x < b.r - 0.5 && b.x < a.r - 0.5 && a.y < b.b - 0.5 && b.y < a.b - 0.5) problems.push(`TEXT OVERLAP: "${a.s}" / "${b.s}"`); }
  return { W, H, problems };
};
const htmlCheck = () => {
  const problems = [];
  for (const e of document.querySelectorAll('th,td,p,div,b,span,h1,.h')) {
    if (e.children.length === 0 && (e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1) && getComputedStyle(e).overflow !== 'visible')
      problems.push(`TEXT CLIPPED: "${e.textContent.trim().slice(0, 50)}"`);
  }
  const minFont = Math.min(...[...document.querySelectorAll('th,td,p,span,b,.l,.s,.lb')].map(e => parseFloat(getComputedStyle(e).fontSize)).filter(Boolean));
  if (minFont < 12) problems.push(`FONT TOO SMALL: ${minFont}px (min 12 at 1x)`);
  return { problems };
};

const b = await launch();
let report;
if (/\.svg$/i.test(input)) {
  const svgText = fs.readFileSync(input, 'utf8');
  const m = svgText.match(/viewBox="[\d.\s-]*?\s([\d.]+)\s([\d.]+)"/);
  const [w, h] = m ? [Math.ceil(+m[1]), Math.ceil(+m[2])] : [1000, 600];
  const p = await b.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 2 });
  await p.setContent(`<!doctype html><html><head>${brandCss(B)}<style>body{margin:0}</style></head><body>${svgText}</body></html>`, { waitUntil: 'networkidle' });
  await p.evaluate(() => document.fonts.ready);
  report = await p.evaluate(svgCheck);
  await p.screenshot({ path: outPng, clip: { x: 0, y: 0, width: w, height: h }, omitBackground: false });
} else {
  let spec, built;
  if (/\.html?$/i.test(input)) built = { w: +arg('width', '1000'), html: fs.readFileSync(input, 'utf8') };
  else { spec = JSON.parse(fs.readFileSync(input, 'utf8')); built = ({ cover, flowchart, table, stats, bars })[spec.type]?.(spec); }
  if (!built) { console.error(`unknown spec type '${spec?.type}' (cover|flowchart|table|stats|bars)`); process.exit(2); }
  const p = await b.newPage({ viewport: { width: built.w, height: built.h || 400 }, deviceScaleFactor: 2 });
  await p.setContent(`<!doctype html><html><head><meta charset="utf-8">${brandCss(B)}<style>${BASE}</style></head><body>${built.html}</body></html>`, { waitUntil: 'networkidle' });
  await p.evaluate(() => document.fonts.ready); await p.waitForTimeout(200);
  report = await p.evaluate(htmlCheck);
  const root = await p.$('body > *:not(style):not(link)');
  if (built.h) await p.screenshot({ path: outPng, clip: { x: 0, y: 0, width: built.w, height: built.h } });
  else await root.screenshot({ path: outPng });
}
await b.close();
fs.mkdirSync(path.dirname(path.resolve(outPng)), { recursive: true });
console.log(`${report.problems.length ? 'CHECK' : 'OK'} ${outPng}${report.problems.length ? '\n  ' + report.problems.slice(0, 12).join('\n  ') : ''}`);
process.exit(report.problems.length ? 1 : 0);
