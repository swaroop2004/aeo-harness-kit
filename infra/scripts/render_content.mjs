// Render a content folder as an on-brand web page preview (preview.html), and optionally a PDF deliverable.
// Usage: node infra/scripts/render_content.mjs <content dir> --client <slug> [--pdf] [--out file.pdf] [--no-sources]
// 2026-11-01: 'published' prints only when it is a date (drafts carry "set by the CMS on publish", which leaked into a PDF byline); type label is human-cased.
// --no-sources: the PDF (not preview.html) drops the Sources/References section and [n] markers (for clients who want no sources in PDFs).
// The preview looks like the page on the client's site: short-answer box, byline, body, FAQ, sources.
// PDFs are only made when asked (--pdf); they go to clients/<slug>/output/deliverables/.
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { positional, arg, flag, brand, brandCss, launch, esc, require, clientDir, today, logoDataUri, readJson as readFileJson } from './lib.mjs';
const hdate = s => { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(s || ''); return m ? `${+m[3]} ${['January','February','March','April','May','June','July','August','September','October','November','December'][+m[2]-1]} ${m[1]}` : s; };

const { marked } = require('marked');
const dir = path.resolve(positional()[0] || '.');
const slug = arg('client');
const B = brand(slug);
const raw = fs.readFileSync(path.join(dir, 'content.md'), 'utf8');
const m = raw.match(/^---\r?\n([\s\S]*?)\r?\n---\r?\n/);
const fm = {};
if (m) for (const l of m[1].split(/\r?\n/)) { const k = l.match(/^([\w-]+):\s*(.*)$/); if (k) fm[k[1]] = k[2].replace(/^["']|["']$/g, ''); }
let body = m ? raw.slice(m[0].length) : raw;
const h1 = (body.match(/^# (.+)$/m) || [, fm.title || ''])[1];
// A client structure may put a text breadcrumb before the H1 ("Blog / Buying guides / ...");
// use it as the page crumb instead of printing it twice, and find the short answer anywhere before the first H2
// (some structures put key insights first), not only at the very top of the body.
let crumbText = '';
const pre = body.split(/^# .+$/m)[0];
const crumbLine = pre.split('\n').map(l => l.trim()).find(l => /\S \/ \S/.test(l) && !/^[>#-]/.test(l));
if (crumbLine) { crumbText = crumbLine; body = body.replace(crumbLine, ''); }
body = body.replace(/^# .+$/m, '');
const beforeH2 = body.split(/^## /m)[0];
const shortM = beforeH2.match(/^((?:>.*\n?)+)/m);
let short = '';
if (shortM) {
  short = shortM[1].replace(/^> ?/gm, '').trim();
  // Older drafts may already label the block in Markdown.
  short = short.replace(/^(?:\*\*Short answer[.:]?\*\*|__Short answer[.:]?__|Short answer(?=[.:]))[.:]?\s*/i, '');
  body = body.replace(shortM[1], '');
}
// The preview builds its byline from front matter. Remove the matching Markdown version.
if (fm.author && fm.published && fm.last_updated) {
  const byline = `*By ${fm.author}. Published ${hdate(fm.published)}. Last updated ${hdate(fm.last_updated)}.*`;
  const lines = body.split(/\r?\n/);
  const bylineIndex = lines.indexOf(byline);
  if (bylineIndex !== -1) {
    lines.splice(bylineIndex, 1);
    body = lines.join('\n');
  }
}
marked.setOptions({ gfm: true });
const stripSources = t => t.replace(/^##\s+(Sources|References)\b[\s\S]*?(?=^##\s|(?![\s\S]))/gim, '').replace(/\s?\[\d+(?:[,\u2013-]\s?\d+)*\](?!\()/g, '');
const toHtml = t => absLinks(marked.parse(t)).replace(/<table>/g, '<div class="tw"><table>').replace(/<\/table>/g, '</table></div>');
// 2026-10-30: site-relative links (/help/...) became file:///help/... in the PDF; resolve them against the page's own origin
const website = slug ? readFileJson(path.join(clientDir(slug), 'knowledge', 'config.json'))?.client?.website : '';
const origin = ((fm.url || '').match(/^https?:\/\/[^/]+/i) || (website || '').match(/^https?:\/\/[^/]+/i) || [''])[0];
const absLinks = h => origin ? h.replace(/href="\/(?!\/)/g, `href="${origin}/`) : h;
const html = absLinks(marked.parse(body)).replace(/<table>/g, '<div class="tw"><table>').replace(/<\/table>/g, '</table></div>');
const logo = logoDataUri(B, slug);
const cover = fs.existsSync(path.join(dir, 'images')) ? fs.readdirSync(path.join(dir, 'images')).find(f => /cover.*\.png$/i.test(f)) : '';

// JSON-LD from content.json (assembled) or research.json; "<" escaped so the script block cannot be closed early.
const readJson = f => { try { return JSON.parse(fs.readFileSync(path.join(dir, f), 'utf8')); } catch { return {}; } };
const jsonld = readJson('content.json').schema_jsonld || readJson('research.json').schema_jsonld;
const ldTag = jsonld && Object.keys(jsonld).length ? `<script type="application/ld+json">${JSON.stringify(jsonld).replace(/</g, '\\u003c')}</script>` : '';
const pageFor = (html, short) => `<!doctype html><html lang="en"><head><meta charset="utf-8"><title>${esc(fm.title || h1)}</title>
<meta name="description" content="${esc(fm.meta_description || '')}">${ldTag}${brandCss(B)}<style>
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.65 var(--fb);-webkit-font-smoothing:antialiased}
a{color:var(--primary)}.top{display:flex;align-items:center;justify-content:space-between;padding:18px 48px;border-bottom:1px solid var(--border)}
.top img{height:30px}.top span{font-weight:700;font-family:var(--fh)}.wrap{max-width:780px;margin:0 auto;padding:36px 24px 80px}
.crumb{font-size:13px;color:var(--muted);margin-bottom:12px;text-transform:capitalize}h1{font:800 42px/1.12 var(--fh);letter-spacing:-.02em;margin:0 0 16px}
.by{font-size:14px;color:var(--muted);margin-bottom:24px}.cover{width:100%;border-radius:var(--r-card);margin:0 0 28px;display:block}
.short{background:color-mix(in srgb,var(--primary) 7%,#fff);border:1.5px solid color-mix(in srgb,var(--primary) 30%,#fff);border-radius:var(--r-card);padding:18px 22px;margin:0 0 32px}
.short b{display:block;font-size:12px;letter-spacing:.14em;color:var(--primary);margin-bottom:6px}.short p{margin:0}
h2{font:700 28px/1.25 var(--fh);margin:44px 0 12px;letter-spacing:-.01em}h3{font:700 20px/1.3 var(--fh);margin:28px 0 8px}
img{max-width:100%;border-radius:10px}p img{display:block;margin:10px 0 4px}em{color:var(--muted);font-size:14px}
.tw{overflow-x:auto;margin:18px 0}table{border-collapse:collapse;width:100%;font-size:15px}th{background:var(--surface);text-align:left}
th,td{padding:10px 12px;border-bottom:1px solid var(--border);vertical-align:top}blockquote{border-left:4px solid var(--accent);margin:18px 0;padding:4px 18px;color:var(--ink)}
@media print{.top{padding:12px 0}.wrap{padding-top:16px}h2{break-after:avoid}img,table{break-inside:avoid}}
</style></head><body><div class="top">${logo ? `<img src="${logo}" alt="">` : `<span>${esc(B.name)}</span>`}<span style="font-size:13px;color:var(--muted)">${esc(({faq:'FAQ',method:'Method',guide:'Guide','how-to':'How-to','case-study':'Case study',comparison:'Comparison',report:'Report',glossary:'Glossary'})[fm.content_type] || fm.content_type || '')}</span></div>
<div class="wrap"><div class="crumb">${crumbText ? esc(crumbText) : esc((fm.url || '').replace(/^[a-z]+:\/\/[^/]+/i, '').split('/').filter(Boolean).slice(0, -1).join(' / ').replace(/-/g, ' '))}</div><h1>${esc(h1)}</h1>
<div class="by">${[fm.author ? `By ${esc(fm.author)}` : '', /^\d{4}-\d{2}-\d{2}/.test(fm.published || '') ? `Published ${esc(hdate(fm.published))}` : '', fm.last_updated ? `Updated ${esc(hdate(fm.last_updated))}` : ''].filter(Boolean).join(' · ')}</div>
${cover ? `<img class="cover" src="images/${esc(cover)}" alt="${esc(fm.cover_alt || '')}">` : ''}
${short ? `<div class="short"><b>SHORT ANSWER</b>${marked.parse(short)}</div>` : ''}${html}</div></body></html>`;
let page = pageFor(html, short);
fs.writeFileSync(path.join(dir, 'preview.html'), page);
console.log('preview:', path.join(dir, 'preview.html'));

if (flag('pdf')) {
  const out = arg('out') || path.join(clientDir(slug), 'output', 'deliverables', `${today()}_${path.basename(dir).slice(11) || 'content'}.pdf`);
  fs.mkdirSync(path.dirname(out), { recursive: true });
  const b = await launch();
  const p = await b.newPage();
  let src = path.join(dir, 'preview.html');
  if (flag('no-sources')) {
    page = pageFor(toHtml(stripSources(body)), stripSources(short));
    src = path.join(dir, 'preview-pdf.html');
    fs.writeFileSync(src, page);
  }
  await p.goto(pathToFileURL(src).href, { waitUntil: 'networkidle' });
  // A CITATION column is dropped from --no-sources PDFs: header is a citation word AND every body cell is only a link
  // (qa r2 2026-10-30: a header-only rule deleted SolarSquare's "Source" = Solar/Coal/Wind column and kept the "Data" links).
  if (flag('no-sources')) await p.evaluate(() => {
    for (const t of document.querySelectorAll('table')) {
      const head = t.querySelector('thead tr') || t.querySelector('tr');
      const ths = [...head.children];
      const body = [...t.querySelectorAll('tbody tr')].filter(tr => tr !== head);
      const linkOnly = td => { const a = td.querySelectorAll('a'); return a.length > 0 && td.textContent.trim() === [...a].map(x => x.textContent).join('').trim().replace(/\s+/g, ' ') || !td.textContent.trim(); };
      const drop = ths.map((th, i) => /^\s*(sources?|data|references?|citations?)\s*$/i.test(th.textContent) && body.length > 0 &&
        body.every(tr => !tr.children[i] || linkOnly(tr.children[i])) && body.some(tr => tr.children[i] && tr.children[i].querySelector('a')));
      for (let i = ths.length - 1; i >= 0; i--) if (drop[i]) for (const tr of t.querySelectorAll('tr')) { const c = tr.children[i]; if (c) c.remove(); }
    }
    // Links otherwise survive as clickable PDF annotations (source URLs + dead file:/// site links).
    // A --no-sources PDF keeps the words and drops every link (name a page in words, never link it).
    for (const a of [...document.querySelectorAll('a')]) a.replaceWith(...a.childNodes);
  });
  await p.evaluate(() => document.fonts.ready);
  await p.pdf({ path: out, format: 'A4', printBackground: true, margin: { top: '14mm', bottom: '14mm', left: '12mm', right: '12mm' } });
  await b.close();
  const txt = page.replace(/<[^>]+>/g, ' ');
  if (/\b(written|generated|drafted) (by|with|using) (AI|ChatGPT|Claude)\b/i.test(txt)) { console.error('PDF text mentions AI drafting; fix the content first'); process.exit(1); }
  console.log('pdf:', out);
}
