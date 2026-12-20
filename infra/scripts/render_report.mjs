// Weekly (or any period) performance report as an on-brand PDF.
// Usage: node infra/scripts/render_report.mjs <report-data.json> --client <slug> [--out file.pdf] [--html-only]
// report-data.json is written by /report from GSC + GA4 (+ Clarity and eval runs) and the content folders. Shape:
// { "period": {"from","to"}, "compare": {"from","to"}, "title": "Weekly report",
//   "gsc":  {"totals": {"clicks","impressions","ctr","position"}, "prev": {...}, "daily": [{"date","clicks","impressions"}],
//            "top_queries": [{"query","clicks","prev_clicks","impressions","prev_impressions","position"}], "top_pages": [{"page","clicks","prev_clicks","impressions","prev_impressions"}],
//            "movers_up"/"movers_down": [{"query"|"page","metric":"Clicks|Impressions","prev","cur"}] },
//   "ga4":  {"totals": {"sessions","engaged_sessions","conversions","users"}, "prev": {...},
//            "channels": [{"channel","sessions","prev"}], "ai_referrals": [{"source","sessions","prev"}], "landing_pages": [{"page","sessions","prev","conversions"}]},
//   "content": {"published": [{"title","url","date","type"}], "refreshed": [...], "drafted": 0, "in_review": 0, "planned": 0},
//   "evals": scorecard v2 with optional kpis v2, measured_at, planned_engines, unavailable_engines [{engine,reason}] (optional),
//   "source_coverage": [{source,status,collected_at,latest_observed_date,timezone,note}] (optional; always disclosed),
//   "highlights": ["..."], "next_steps": ["..."], "notes": "...",
//   "sections": [{"title","intro","tiles":[{"label","value","prev","suffix","invert"}],"tables":[{"title","columns":["..."],"rows":[["..."]]}],"bullets":["..."],"note"}] (optional; client-specific sections rendered after the brief)
//   local (ff43aec) section shape also accepted: "table"/"tables" items with "cols", "num":[colIdx...], "status":colIdx; tiles with "f":"pct" }
// Missing sections are left out of the PDF (never shown as N/A). Every comparison table reads Previous | Current | Change, in that order;
// numeric columns (numbers, %, +/-) are right-aligned with their headers automatically.
import fs from 'node:fs';
import path from 'node:path';
import { positional, arg, flag, brand, brandCss, launch, esc, clientDir, readJson, logoDataUri } from './lib.mjs';

const dataPath = positional()[0];
const slug = arg('client');
const D = readJson(dataPath);
if (!D || typeof D !== 'object' || Array.isArray(D)) throw new Error('Report input must be a JSON object');
const B = brand(slug);
const fmt = n => (n === undefined || n === null || n === '' ? '' : typeof n === 'number' ? (Math.abs(n) >= 1000 ? n.toLocaleString('en-US', { maximumFractionDigits: 0 }) : +n.toFixed(2) + '') : n);
const pct = (a, b) => (a == null || b == null || b === 0 ? null : ((a - b) / b) * 100);
const delta = (a, b, invert = false) => {
  const p = pct(a, b); if (p === null) return '';
  const good = invert ? p < 0 : p > 0;
  return `<span class="d ${Math.abs(p) < 0.5 ? '' : good ? 'up' : 'down'}">${p > 0 ? '+' : ''}${p.toFixed(1)}%</span>`;
};
const tile = (label, v, prev, opts = {}) => (v === undefined || v === null ? '' :
  `<div class="tile"><div class="tl">${esc(label)}</div><div class="tv">${esc(opts.f ? opts.f(v) : fmt(v))}</div><div class="tp">${prev != null ? `Previous ${esc(opts.f ? opts.f(prev) : fmt(prev))} ${delta(v, prev, opts.invert)}` : ''}</div></div>`);
const table = (title, cols, rows) => (!rows?.length ? '' : `<h3>${esc(title)}</h3><table><thead><tr>${cols.map(c => `<th class="${c[2] || ''}">${esc(c[0])}</th>`).join('')}</tr></thead>
<tbody>${rows.map(r => `<tr>${cols.map(c => `<td class="${c[2] || ''}">${c[1](r)}</td>`).join('')}</tr>`).join('')}</tbody></table>`);

const sgn = n => (n == null || n === '' ? '' : typeof n === 'number' ? (n > 0 ? '+' : '') + fmt(n) : esc(n));
const pv = (r, k) => r['prev_' + k] ?? (r[k] != null && r['delta_' + k] != null ? r[k] - r['delta_' + k] : null);
function line(daily) {
  if (!daily?.length) return '';
  daily = daily.filter(d => typeof d.clicks === 'number' && Number.isFinite(d.clicks));
  if (!daily.length) return '';
  const W = 720, H = 180, P = 30, max = Math.max(...daily.map(d => d.clicks || 0), 1);
  const x = i => P + (i * (W - 2 * P)) / Math.max(1, daily.length - 1), y = v => H - P - ((v || 0) / max) * (H - 2 * P);
  const pts = daily.map((d, i) => `${x(i)},${y(d.clicks)}`).join(' ');
  return `<svg viewBox="0 0 ${W} ${H}" width="100%"><polyline fill="none" stroke="var(--primary)" stroke-width="3" points="${pts}"/>
${daily.map((d, i) => `<circle cx="${x(i)}" cy="${y(d.clicks)}" r="3.5" fill="var(--primary)"/><text x="${x(i)}" y="${H - 8}" font-size="11" text-anchor="middle" fill="var(--muted)">${esc((d.date || '').slice(5))}</text>`).join('')}
<text x="${P}" y="16" font-size="12" fill="var(--muted)">Daily clicks (max ${fmt(max)})</text></svg>`;
}

const statusCls = v => { const t = String(v).toLowerCase(); return /^(done|met|on track|above target|delivered|live)/.test(t) ? 'ok' : /^(missed|behind|not run|not live|broken)/.test(t) ? 'bad' : /^(not tracked|not measured|partly|to fix|in review)/.test(t) ? 'warn' : ''; };
const isNum = v => typeof v === 'number' || /^([+\-−]?[\d,.]+ ?(%|pts|x)?|\d+ of \d+)$/.test(String(v ?? '').trim());
const numCols = t => t.columns.map((_, i) => t.rows.every(r => r[i] === '' || r[i] == null || isNum(r[i])) && t.rows.some(r => r[i] !== '' && r[i] != null));
const cell = (v, st, num) => { const cls = num ? 'n' : st ? statusCls(v) : ''; return `<td class="${cls}">${typeof v === 'number' ? fmt(v) : esc(v ?? '')}</td>`; };
const ctable = t => { const nc = numCols(t); return `<div class="tb">${t.title ? `<h3>${esc(t.title)}</h3>` : ''}<table><thead><tr>${t.columns.map((c, i) => `<th class="${nc[i] ? 'n' : ''}">${esc(c)}</th>`).join('')}</tr></thead><tbody>${t.rows.map(r => `<tr>${r.map((v, i) => cell(v, /^status$/i.test(t.columns[i] || ''), nc[i])).join('')}</tr>`).join('')}</tbody></table></div>`; };
// local (ff43aec, 31 Oct revised weekly report): {"cols","num","status"} tables kept alongside upstream's {"columns"} tables
const status = s => { const k = /^(missed|not met|not run|not delivered)/i.test(s) ? 'down' : /^(met|on track|ahead|delivered|live|done)/i.test(s) ? 'up' : ''; return k ? `<span class="d ${k}">${esc(s)}</span>` : esc(s); };
const gtable = t => (!t?.rows?.length ? '' : `<div class="tb${t.rows.length <= 12 && !t.status ? ' keep' : ''}">${t.title ? `<h3>${esc(t.title)}</h3>` : ''}<table><thead><tr>${t.cols.map((c, i) => `<th class="${(t.num || []).includes(i) ? 'n' : ''}">${esc(c)}</th>`).join('')}</tr></thead>
<tbody>${t.rows.map(r => `<tr>${r.map((v, i) => `<td class="${(t.num || []).includes(i) ? 'n' : ''}">${i === t.status ? status(String(v ?? '')) : esc(fmt(v))}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`);
const custom = s => `<div class="sec flow gs"><h2>${esc(s.title)}</h2>${s.intro ? `<p>${esc(s.intro)}</p>` : ''}
${s.tiles?.length ? `<div class="tiles">${s.tiles.map(t => tile(t.label, t.value, t.prev, { invert: t.invert, f: t.suffix ? v => fmt(v) + t.suffix : t.f === 'pct' ? v => (+v).toFixed(1) + '%' : undefined })).join('')}</div>` : ''}
${[s.table, ...(s.tables || [])].filter(Boolean).map(t => t.columns ? ctable(t) : t.cols ? gtable(t) : '').join('')}
${s.bullets?.length ? `<ul>${s.bullets.map(b => `<li>${esc(b)}</li>`).join('')}</ul>` : ''}${s.note ? `<p class="note">${esc(s.note)}</p>` : ''}</div>`;
const g = D.gsc || {}, a = D.ga4 || {}, c = D.content || {}, e = D.evals;
const rate = v => v == null ? '' : `${(v * 100).toFixed(1)}%`;
const ev = e?.totals || e || {};
const coverage = rows => table('Measurement coverage', [
  ['Source', r => esc(r.source)], ['Status', r => esc(r.status)], ['Collected', r => esc(r.collected_at)],
  ['Latest data', r => esc(r.latest_observed_date)], ['Timezone', r => esc(r.timezone)], ['Notes', r => esc(r.note)]
], rows);
function evalSection() {
  if (!e) return '';
  const rows = Object.entries(e.by_engine || {}).map(([engine, values]) => ({engine, ...values}));
  const comparison = e.vs_previous;
  const comparable = comparison?.comparable === true && comparison.matched_answers > 0;
  const change = value => value == null ? '' : `${value > 0 ? '+' : ''}${(value * 100).toFixed(1)} percentage points`;
  const sourceRows = e.kpis?.schema_version === 2 ? Object.entries(e.kpis.by_engine || {}).flatMap(([engine, groups]) => Object.entries(groups).filter(([, v]) => v.answers > 0).map(([cohort, v]) => ({engine, cohort, ...v}))) : [];
  return `<div class="sec flow"><h2>AI answer visibility</h2><div class="tiles">${tile('Mentioned in AI answers', ev.mention_rate != null ? rate(ev.mention_rate) : null)}${tile('Cited as a source', ev.citation_rate != null ? rate(ev.citation_rate) : null)}${tile('Valid observations', ev.answers)}${tile('Failed observations', ev.failed)}</div>
${table('By engine', [['Engine', r => esc(r.engine)], ['Valid samples', r => fmt(r.answers), 'n'], ['Failures', r => fmt(r.failed), 'n'], ['Mention rate', r => rate(r.mention_rate), 'n'], ['Citation rate', r => rate(r.citation_rate), 'n'], ['First mention order', r => fmt(r.avg_first_mention_order ?? r.avg_rank_when_mentioned), 'n']], rows)}
${sourceRows.length ? table('Captured citations by cohort', [['Engine', r => esc(r.engine)], ['Cohort', r => esc(r.cohort)], ['Valid samples', r => fmt(r.answers), 'n'], ['Answers citing owned sites', r => fmt(r.cited_own_site), 'n'], ['Owned citation URLs', r => fmt(r.own_sources), 'n'], ['All citation URLs', r => fmt(r.sources), 'n']], sourceRows) : ''}
${comparable ? `<p class="note">Change versus ${esc(comparison.run)} on ${fmt(comparison.matched_answers)} matched observations: mention rate ${esc(change(comparison.mention_rate))}; citation rate ${esc(change(comparison.citation_rate))}.</p>` : comparison ? `<p class="note">No comparable change: ${esc(comparison.reason || 'matching prompt and surface configuration is unavailable')}.</p>` : ''}
<p class="note">Measured ${esc(e.measured_at || e.scored || 'date not supplied')}. ${e.run ? `Run ${esc(e.run)}. ` : ''}First mention order measures textual appearance, not recommendation rank. Citations do not establish quotations or conversions.</p>
${e.coverage ? `<p class="note">Coverage: ${esc((e.coverage.engines || []).join(', '))}${e.coverage.raw_rows != null ? `; ${fmt(e.coverage.raw_rows)} raw rows` : ''}${e.coverage.retry_rows_removed != null ? `; ${fmt(e.coverage.retry_rows_removed)} retry rows excluded` : ''}${e.coverage.raw_failed_rows != null ? `; ${fmt(e.coverage.raw_failed_rows)} raw failed captures` : ''}.</p>` : ''}
${e.unavailable_engines?.length ? `<p class="note">Unavailable engines: ${e.unavailable_engines.map(x => typeof x === 'string' ? esc(x) : `${esc(x.engine)} (${esc(x.reason || 'not captured')})`).join('; ')}.</p>` : ''}
${e.planned_engines?.length ? `<p class="note">Planned engines: ${esc(e.planned_engines.join(', '))}.</p>` : ''}
${e.warnings?.length ? `<p class="note">Method notes: ${e.warnings.map(esc).join('; ')}.</p>` : ''}</div>`;
}
const logo = logoDataUri(B, slug);
const html = `<!doctype html><html><head><meta charset="utf-8"><title>${esc(B.name)} ${esc(D.title || 'Weekly report')}</title>${brandCss(B)}<style>
*{box-sizing:border-box}body{margin:0;font:13.5px/1.5 var(--fb);color:var(--ink);-webkit-print-color-adjust:exact;print-color-adjust:exact}
@page{size:A4;margin:0}.cover{height:297mm;display:flex;flex-direction:column;justify-content:space-between;padding:22mm 18mm;background:linear-gradient(135deg,var(--primary),color-mix(in srgb,var(--primary) 65%,#000));color:var(--on-primary);break-after:page}
.cover img{height:40px;filter:brightness(0) invert(1)}.cover h1{font:800 44px/1.1 var(--fh);margin:0 0 10px}.cover p{font-size:17px;opacity:.9;margin:0}.cover p .nw{white-space:nowrap}
.pg{padding:16mm 16mm 18mm}h2{font:700 22px var(--fh);margin:0 0 14px;color:var(--ink);border-bottom:3px solid var(--primary);padding-bottom:6px}
h3{font:700 15px var(--fh);margin:22px 0 8px}.tiles{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-bottom:14px}
.tile{background:var(--surface);border-radius:10px;padding:12px 14px}.tl{font-size:11.5px;color:var(--muted);text-transform:uppercase;letter-spacing:.06em}
.tv{font:800 26px var(--fh);margin:4px 0 2px}.tp{font-size:11.5px;color:var(--muted)}.d{font-weight:700}.d.up{color:#0E9F6E}.d.down{color:#D93F3F}
table{width:100%;border-collapse:collapse;font-size:12px;margin-bottom:8px}th{background:var(--surface);text-align:left;padding:7px 8px}td{padding:6px 8px;border-bottom:1px solid var(--border)}
td,th{vertical-align:top}td.n,th.n{text-align:right;font-variant-numeric:tabular-nums}td.n{white-space:nowrap}th.n{min-width:56px}.legend{margin:-6px 0 16px}.tb{margin-bottom:6px}ul{margin:6px 0 0;padding-left:18px}li{margin:4px 0}.sec{break-inside:avoid;margin-bottom:18px}
.sec.flow{break-inside:auto}h2,h3{break-after:avoid}tr{break-inside:avoid}thead{display:table-header-group}td.ok{color:#0E9F6E;font-weight:700}td.bad{color:#D93F3F;font-weight:700}td.warn{color:#B7791F;font-weight:700}.note{font-size:11.5px;color:var(--muted)}
.hl{background:color-mix(in srgb,var(--primary) 7%,#fff);border-left:4px solid var(--primary);padding:12px 16px;border-radius:6px}
.gs>p{break-after:avoid}.gs p{margin:0 0 10px}.tb.keep{break-inside:avoid}
</style></head><body>
<div class="cover">${logo ? `<img src="${logo}">` : `<div style="font:700 20px var(--fh)">${esc(B.name)}</div>`}
<div><h1>${esc(D.title || 'Weekly search & AI visibility report')}</h1><p>${esc(B.name)} · <span class="nw">${esc(D.period?.from)} to ${esc(D.period?.to)}</span>${D.compare ? ` · compared with <span class="nw">${esc(D.compare.from)} to ${esc(D.compare.to)}</span>` : ''}</p></div><div></div></div>
<div class="pg">
${D.highlights?.length ? `<div class="sec"><h2>This week in brief</h2><div class="hl"><ul>${D.highlights.map(h => `<li>${esc(h)}</li>`).join('')}</ul></div></div>` : ''}
${D.compare ? `<p class="note legend">In every table, <b>Previous</b> is ${esc(D.compare.from)} to ${esc(D.compare.to)} and <b>Current</b> is ${esc(D.period?.from)} to ${esc(D.period?.to)}. Numeric change is Current minus Previous; changes labelled % are relative changes.</p>` : ''}
${D.source_coverage?.length ? `<div class="sec flow">${coverage(D.source_coverage)}</div>` : ''}
${(D.sections || []).map(custom).join('')}
${g.totals ? `<div class="sec"><h2>Google Search</h2><div class="tiles">${tile('Clicks', g.totals.clicks, g.prev?.clicks)}${tile('Impressions', g.totals.impressions, g.prev?.impressions)}
${tile('CTR', g.totals.ctr, g.prev?.ctr, { f: v => (v * 100).toFixed(2) + '%' })}${tile('Avg position', g.totals.position, g.prev?.position, { invert: true, f: v => (+v).toFixed(1) })}</div>${line(g.daily)}
${table('Top queries', [['Query', r => esc(r.query)], ['Clicks prev.', r => fmt(pv(r, 'clicks')), 'n'], ['Clicks now', r => fmt(r.clicks), 'n'], ['Impr. prev.', r => fmt(pv(r, 'impressions')), 'n'], ['Impr. now', r => fmt(r.impressions), 'n'], ['Position', r => r.position != null ? (+r.position).toFixed(1) : '', 'n']], (g.top_queries || []).slice(0, 12))}
${table('Top pages', [['Page', r => esc((r.page || '').replace(/^https?:\/\/[^/]+/, ''))], ['Clicks prev.', r => fmt(pv(r, 'clicks')), 'n'], ['Clicks now', r => fmt(r.clicks), 'n'], ['Impr. prev.', r => fmt(pv(r, 'impressions')), 'n'], ['Impr. now', r => fmt(r.impressions), 'n']], (g.top_pages || []).slice(0, 10))}
${table('Biggest gains', [['Query / page', r => esc(r.query || r.page)], ['Metric', r => esc(r.metric || 'Clicks')], ['Previous', r => fmt(r.prev), 'n'], ['Current', r => fmt(r.cur), 'n'], ['Change', r => sgn(r.cur != null && r.prev != null ? r.cur - r.prev : r.change), 'n']], (g.movers_up || []).slice(0, 6))}
${table('Biggest drops', [['Query / page', r => esc(r.query || r.page)], ['Metric', r => esc(r.metric || 'Clicks')], ['Previous', r => fmt(r.prev), 'n'], ['Current', r => fmt(r.cur), 'n'], ['Change', r => sgn(r.cur != null && r.prev != null ? r.cur - r.prev : r.change), 'n']], (g.movers_down || []).slice(0, 6))}</div>` : ''}
${a.totals ? `<div class="sec"><h2>Website analytics</h2><div class="tiles">${tile('Sessions', a.totals.sessions, a.prev?.sessions)}${tile('Engaged sessions', a.totals.engaged_sessions, a.prev?.engaged_sessions)}
${tile('Users', a.totals.users, a.prev?.users)}${tile('Conversions', a.totals.conversions, a.prev?.conversions)}</div>
${table('Sessions by channel', [['Channel', r => esc(r.channel)], ['Previous', r => fmt(r.prev), 'n'], ['Current', r => fmt(r.sessions), 'n'], ['Change', r => delta(r.sessions, r.prev), 'n']], a.channels)}
${table('Visits from AI assistants', [['Source', r => esc(r.source)], ['Previous', r => fmt(r.prev), 'n'], ['Current', r => fmt(r.sessions), 'n'], ['Change', r => delta(r.sessions, r.prev), 'n']], a.ai_referrals)}
${table('Top landing pages', [['Page', r => esc(r.page)], ['Previous', r => fmt(r.prev), 'n'], ['Current', r => fmt(r.sessions), 'n'], ['Key events', r => fmt(r.conversions), 'n']], (a.landing_pages || []).slice(0, 10))}</div>` : ''}
${evalSection()}
${['published','refreshed','drafted','in_review'].some(k => c[k] != null) ? `<div class="sec"><h2>Content</h2><div class="tiles">${tile('Published', Array.isArray(c.published) ? c.published.length : null)}${tile('Refreshed', Array.isArray(c.refreshed) ? c.refreshed.length : null)}${tile('In review', c.in_review)}${tile('Drafted', c.drafted)}</div>
${table('Published this period', [['Title', r => esc(r.title)], ['Type', r => esc(r.type)], ['Date', r => esc(r.date)]], c.published)}
${table('Refreshed this period', [['Title', r => esc(r.title)], ['Date', r => esc(r.date)]], c.refreshed)}</div>` : ''}
${D.next_steps?.length ? `<div class="sec"><h2>Next steps</h2><ul>${D.next_steps.map(h => `<li>${esc(h)}</li>`).join('')}</ul></div>` : ''}
${D.notes ? `<div class="sec"><h3>Notes</h3><p>${esc(D.notes)}</p></div>` : ''}
</div></body></html>`;

const out = arg('out') || path.join(clientDir(slug), 'output', 'deliverables', `${D.period?.to || 'report'}_weekly-report.pdf`);
fs.mkdirSync(path.dirname(out), { recursive: true });
const htmlOut = out.replace(/\.pdf$/, '.html');
fs.writeFileSync(htmlOut, html);
if (!flag('html-only')) {
  const b = await launch();
  const p = await b.newPage();
  await p.setContent(html, { waitUntil: 'networkidle' });
  await p.evaluate(() => document.fonts.ready);
  await p.pdf({ path: out, format: 'A4', printBackground: true, preferCSSPageSize: true });
  await b.close();
  fs.unlinkSync(htmlOut);
  console.log('pdf:', out);
} else console.log('html:', htmlOut);
