import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const harness = path.join(root, '.harness');
fs.mkdirSync(harness, {recursive:true});
const temp = fs.mkdtempSync(path.join(harness, 'report-tests-'));
let counter = 0;
function render(extra) {
  const id = ++counter;
  const input = path.join(temp, `input-${id}.json`), out = path.join(temp, `report-${id}.pdf`);
  fs.writeFileSync(input, JSON.stringify({period:{from:'2026-11-01',to:'2026-11-07'}, ...extra}));
  execFileSync(process.execPath, ['infra/scripts/render_report.mjs', input, '--out', out, '--html-only'], {cwd:root});
  return fs.readFileSync(out.replace(/\.pdf$/, '.html'), 'utf8');
}
test.after(() => {
  const rel = path.relative(harness, temp);
  assert.ok(rel && !rel.startsWith('..') && !path.isAbsolute(rel));
  fs.rmSync(temp, {recursive:true, force:true});
});

test('missing AI rates are omitted, observed zeros retained', () => {
  const html = render({evals:{totals:{mention_rate:null,citation_rate:0,answers:3,failed:1}, unavailable_engines:[{engine:'claude',reason:'login required'}]}});
  assert.doesNotMatch(html, /<div class="tl">Mentioned in AI answers<\/div>/);
  assert.match(html, /<div class="tl">Cited as a source<\/div><div class="tv">0\.0%/);
  assert.match(html, /claude \(login required\)/);
  assert.doesNotMatch(html, /NaN|undefined/);
});

test('incompatible comparison never prints a numerical delta', () => {
  const html = render({evals:{mention_rate:.5,vs_previous:{comparable:false,matched_answers:0,mention_rate:.4,reason:'configuration changed'}}});
  assert.match(html, /No comparable change: configuration changed/);
  assert.doesNotMatch(html, /40\.0 percentage points/);
});

test('matched rate changes use percentage points and show sample count', () => {
  const html = render({evals:{totals:{mention_rate:.5,citation_rate:.2},vs_previous:{comparable:true,matched_answers:12,run:'baseline',mention_rate:.25,citation_rate:-.1}}});
  assert.match(html, /12 matched observations/);
  assert.match(html, /\+25\.0 percentage points/);
  assert.match(html, /-10\.0 percentage points/);
});

test('legacy inferred quotations are never presented as citations', () => {
  const html = render({evals:{kpis:{by_engine:{sample:{brand:{answers:3,quoted_own_site:3}}}}}});
  assert.doesNotMatch(html, /Captured citations by cohort/);
  assert.doesNotMatch(html, /Answers quoting/);
});

test('v2 citations and source coverage are disclosed', () => {
  const html = render({source_coverage:[{source:'gsc',status:'partial',collected_at:'2026-11-09',latest_observed_date:'2026-11-05',timezone:'America/Los_Angeles',note:'two dates unavailable'}],
    evals:{kpis:{schema_version:2,by_engine:{sample:{category:{answers:4,cited_own_site:2,sources:8,own_sources:3}}}},coverage:{engines:['sample'],raw_rows:5,retry_rows_removed:1,raw_failed_rows:1}}});
  assert.match(html, /Answers citing owned sites/);
  assert.match(html, /two dates unavailable/);
  assert.match(html, /1 retry rows excluded/);
});

test('missing content counters do not become zero', () => {
  const html = render({content:{drafted:0}});
  assert.match(html, /<div class="tl">Drafted<\/div><div class="tv">0<\/div>/);
  assert.doesNotMatch(html, /<div class="tl">Published<\/div>/);
});

test('CTR is consistently a fraction including one hundred percent', () => {
  const html = render({gsc:{totals:{ctr:1},daily:[{date:'2026-11-01',clicks:null}]}});
  assert.match(html, /100\.00%/);
  assert.doesNotMatch(html, /<circle/);
});
