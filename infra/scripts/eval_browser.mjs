// Run prompts on consumer AI engines in a real browser and capture each answer + cited links + a screenshot.
// Usage:
//   node infra/scripts/eval_browser.mjs --login [--engines chatgpt,gemini]     one-time: opens each engine so you can sign in
//   node infra/scripts/eval_browser.mjs --client <slug> --prompts <prompts.json> [--engines all] [--attempts 2] [--run <dir>] [--headless]
// prompts.json: [{"id":"p1","prompt":"best way to ...","intent":"commercial"}]
// Writes <run>/answers.jsonl (one line per engine x prompt x attempt) and <run>/screens/*.png. Default run dir:
// clients/<slug>/output/evals/<YYYY-MM-DD>/. Browser profiles (your logins) live in .harness/browser-profiles/<engine> (git-ignored).
// Engines change their pages often: if one returns empty answers, update its selectors below, or let /evals fall back to a browser automation MCP.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { ROOT, arg, flag, clientDir, safePath, require, today } from './lib.mjs';

const EXTRACTION_VERSION = '2';
const canonical = v => Array.isArray(v) ? v.map(canonical) : v && typeof v === 'object' ? Object.fromEntries(Object.keys(v).sort().map(k => [k, canonical(v[k])])) : v;
const hash = v => crypto.createHash('sha256').update(JSON.stringify(canonical(v))).digest('hex');

const { chromium } = require('playwright');
const ENGINES = {
  chatgpt: { home: 'https://chatgpt.com/', url: q => `https://chatgpt.com/?q=${encodeURIComponent(q)}&hints=search`,
    answer: ['[data-message-author-role="assistant"]', 'section[aria-label="DIL content"]'], input: '#prompt-textarea, div[contenteditable="true"]' },
  perplexity: { home: 'https://www.perplexity.ai/', url: q => `https://www.perplexity.ai/search?q=${encodeURIComponent(q)}`,
    answer: ['div[id^="markdown-content"]', '.prose'], input: 'textarea, div[contenteditable="true"]' },
  gemini: { home: 'https://gemini.google.com/app', url: null,
    answer: ['message-content', '.model-response-text'], input: 'rich-textarea div[contenteditable="true"], div[contenteditable="true"]' },
  'google-ai-mode': { home: 'https://www.google.com/', url: q => `https://www.google.com/search?q=${encodeURIComponent(q)}&udm=50&hl=en`,
    answer: ['[data-subtree="aimc"]', 'div[data-container-id="main-col"]'], input: null },
  claude: { home: 'https://claude.ai/new', url: q => `https://claude.ai/new?q=${encodeURIComponent(q)}`,
    answer: ['.font-claude-response', '[data-is-streaming]'], input: 'div[contenteditable="true"]' },
  copilot: { home: 'https://copilot.microsoft.com/', url: q => `https://copilot.microsoft.com/?q=${encodeURIComponent(q)}`,
    answer: ['[data-content="ai-message"]', '[class*="ai-message"]'], input: 'textarea' },
};
const pick = arg('engines', 'all');
const engines = pick === 'all' ? Object.keys(ENGINES) : pick.split(',').map(s => s.trim()).filter(e => ENGINES[e]);
if (!engines.length || (pick !== 'all' && pick.split(',').some(e => !ENGINES[e.trim()]))) throw new Error('Unknown or empty engine selection');
const PROFILES = path.join(ROOT, '.harness', 'browser-profiles');
const sleep = ms => new Promise(r => setTimeout(r, ms));
const open = (engine, headless) => chromium.launchPersistentContext(path.join(PROFILES, engine), {
  headless, viewport: { width: 1280, height: 900 }, locale: arg('locale', 'en-US') })
  .catch(() => chromium.launchPersistentContext(path.join(PROFILES, engine), { headless, channel: 'chrome', viewport: { width: 1280, height: 900 }, locale: arg('locale', 'en-US') }));

if (flag('login')) {
  fs.mkdirSync(PROFILES, { recursive: true });
  for (const e of engines) {
    console.log(`\n[${e}] A browser window is opening. Sign in if you want answers from a logged-in account (optional), then CLOSE the window to continue.`);
    const ctx = await open(e, false);
    const p = ctx.pages()[0] || await ctx.newPage();
    await p.goto(ENGINES[e].home).catch(() => {});
    await new Promise(r => ctx.on('close', r));
  }
  console.log('\nSaved browser profiles in .harness/browser-profiles/');
  process.exit(0);
}

const slug = arg('client');
const client = clientDir(slug);
const prompts = JSON.parse(fs.readFileSync(safePath(client, path.resolve(arg('prompts'))), 'utf8'));
if (!Array.isArray(prompts) || !prompts.length || prompts.some(p => !/^[a-zA-Z0-9_-]{1,80}$/.test(p.id) || typeof p.prompt !== 'string' || !p.prompt.trim()) || new Set(prompts.map(p => p.id)).size !== prompts.length) throw new Error('Prompts need unique safe IDs and nonempty text');
for (const p of prompts) {
  if (!['brand', 'category'].includes(p.cohort)) {
    if (!p.intent) throw new Error(`Prompt ${p.id} needs cohort brand/category`);
    p.cohort = p.intent === 'brand' ? 'brand' : 'category'; p.cohort_migration = 'legacy_intent';
  }
}
const attempts = +arg('attempts', '3');
if (!Number.isInteger(attempts) || attempts < 1 || attempts > 20) throw new Error('Attempts must be an integer from 1 to 20');
const surface = { locale: arg('locale', 'en-US'), region: arg('region', 'unknown'), account_state: arg('account-state', 'unknown'),
  model: arg('model', 'unknown'), search_mode: arg('search-mode', 'auto'), headless: flag('headless'), extraction_version: EXTRACTION_VERSION, surface_type: 'consumer-browser' };
if (!['unknown', 'logged-in', 'logged-out'].includes(surface.account_state)) throw new Error('Invalid account state');
const promptHash = hash(prompts);
const run = safePath(client, path.resolve(arg('run') || path.join(client, 'output', 'evals', `${today()}_${promptHash.slice(0,8)}_${hash(surface).slice(0,8)}`)));
safePath(path.join(client, 'output', 'evals'), run);
fs.mkdirSync(path.join(run, 'screens'), { recursive: true });
const manifestPath = path.join(run, 'manifest.json');
const manifest = fs.existsSync(manifestPath) ? JSON.parse(fs.readFileSync(manifestPath, 'utf8')) : null;
if (manifest && (manifest.prompt_set_hash !== promptHash || hash(manifest.surface_config) !== hash(surface))) throw new Error('Run inputs changed; use a new run directory');
const record = { schema_version: 1, client: slug, prompt_set_hash: promptHash, prompts, surface_config: surface, extraction_version: EXTRACTION_VERSION,
  attempts: Math.max(attempts, manifest?.attempts || 0), engines: [...new Set([...(manifest?.engines || []), ...engines])].sort(), created: manifest?.created || new Date().toISOString() };
fs.writeFileSync(manifestPath, JSON.stringify(record, null, 2));
const outFile = path.join(run, 'answers.jsonl');
const surfaceHash = engine => hash({ engine, ...surface, selectors: ENGINES[engine].answer });
const done = new Set(fs.existsSync(outFile) ? fs.readFileSync(outFile, 'utf8').split('\n').filter(Boolean).map(l => { const r = JSON.parse(l); return r.ok ? `${r.engine}|${r.prompt_id}|${r.attempt}|${r.prompt_hash}|${r.surface_hash}` : ''; }) : []);

async function ask(page, eng, q) {
  if (eng.url) await page.goto(eng.url(q), { waitUntil: 'domcontentloaded', timeout: 60000 });
  else {
    await page.goto(eng.home, { waitUntil: 'domcontentloaded', timeout: 60000 });
    const box = page.locator(eng.input).first();
    await box.waitFor({ timeout: 30000 });
    await box.click(); await page.keyboard.type(q, { delay: 8 }); await page.keyboard.press('Enter');
  }
  await sleep(4000);
  // wait until the answer text stops growing
  let last = '', stable = 0, text = '', links = [], selected = '';
  for (let i = 0; i < 90 && stable < 4; i++) {
    if (page.isClosed()) throw new Error('Answer collection cancelled');
    const r = await page.evaluate(sels => {
      for (const s of sels) {
        const els = [...document.querySelectorAll(s)].filter(e => e.innerText.trim().length > 20);
        if (els.length) { const el = els[els.length - 1]; const scope = el.closest('article, section, main') || el;
          const busy = !!document.querySelector('[aria-busy="true"], button[aria-label*="Stop generating"], button[data-testid="stop-button"], [data-is-streaming="true"]');
          return { text: el.innerText, links: [...new Set([...el.querySelectorAll('a[href^="http"]')].map(a => a.href))], sel: s, busy }; }
      }
      return { text: '', links: [], sel: '' };
    }, eng.answer).catch(() => null); // the page may still be navigating (redirects); try again next tick
    if (!r) { await sleep(1500); continue; }
    text = r.text; links = r.links; selected = r.sel;
    if (text.length > 40 && text === last && !r.busy) stable++; else stable = 0;
    last = text; await sleep(1500);
  }
  const host = new URL(eng.home).hostname.replace('www.', '');
  const citations = links.flatMap(u => { try {
    let parsed = new URL(u);
    if (/(^|\.)google\.[a-z.]+$/.test(parsed.hostname) && parsed.pathname === '/url') {
      const target = parsed.searchParams.get('q') || parsed.searchParams.get('url'); if (target) parsed = new URL(target);
    }
    const h = parsed.hostname;
    return h === host || h.endsWith('.' + host) || /(^|\.)(gstatic\.com|googleusercontent\.com)$/.test(h) || /\/(policies|privacy|terms)(\/|$)/.test(parsed.pathname) ? [] : [parsed.href];
  } catch { return []; } });
  const blocked = /captcha|unusual traffic|verify you are human|log in to continue|sign in to continue/i.test(text) || (!text && /captcha|unusual traffic|verify you are human|log in to continue|sign in to continue/i.test(await page.locator('body').innerText()));
  return { text, citations, blocked, complete: stable >= 4, selector: selected };
}

const total = engines.length * prompts.length * attempts;
let n = 0;
for (const e of engines) {
  const ctx = await open(e, flag('headless'));
  for (const pr of prompts) for (let at = 1; at <= attempts; at++) {
    n++;
    const ph = hash(pr.prompt), sh = surfaceHash(e);
    if (done.has(`${e}|${pr.id}|${at}|${ph}|${sh}`)) continue;
    const page = await ctx.newPage();
    const row = { engine: e, prompt_id: pr.id, prompt: pr.prompt, intent: pr.intent || '', cohort: pr.cohort, attempt: at,
      prompt_hash: ph, surface_hash: sh, surface_config: surface, extraction_version: EXTRACTION_VERSION,
      comparison_eligible: surface.account_state !== 'unknown' && surface.region !== 'unknown',
      ...(pr.cohort_migration ? { cohort_migration: pr.cohort_migration } : {}), at: new Date().toISOString() };
    let timer;
    try {
      // hard limit per answer so one stuck page cannot hang the whole run (re-run later to retry it)
      const r = await Promise.race([ask(page, ENGINES[e], pr.prompt),
        new Promise((_, reject) => { timer = setTimeout(() => reject(new Error('timed out after 4 minutes')), 240000); })]);
      const shot = `screens/${e}_${pr.id}_${at}.png`;
      await page.screenshot({ path: path.join(run, shot), fullPage: false }).catch(() => {});
      Object.assign(row, { ok: !!r.text && !r.blocked && r.complete, answer: r.text, citations: r.citations, screenshot: shot,
        extraction_confidence: r.complete ? 'answer-container-complete' : 'incomplete', selector: r.selector,
        error: r.blocked ? 'blocked (captcha or login wall): run --login for this engine' : !r.text ? 'no answer found (selectors may need updating)' : !r.complete ? 'answer did not complete' : '' });
    } catch (err) { Object.assign(row, { ok: false, error: String(err).slice(0, 200) }); }
    finally { clearTimeout(timer); await page.close().catch(() => {}); }
    fs.appendFileSync(outFile, JSON.stringify(row) + '\n');
    console.log(`[${n}/${total}] ${e} ${pr.id} #${at}: ${row.ok ? `${row.answer.length} chars, ${row.citations.length} links` : 'FAILED ' + row.error}`);
    await sleep(2500 + Math.random() * 3000);
  }
  await ctx.close();
}
console.log('answers:', outFile);
