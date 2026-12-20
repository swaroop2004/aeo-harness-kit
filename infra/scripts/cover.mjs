// Cover builder for render_visual.mjs (1200x630, rendered at 2x = 2400x1260 master).
// Varies by layout, background, pattern and motif so a series of covers does not look the same.
// Spec: {"type":"cover","kicker":"Guide","title":"...","highlight":"phrase in the title shown in the accent colour",
//        "layout":"split|split-flip|center|hero|art","bg":"gradient|deep|glow","pattern":"grid|dots|arcs|none",
//        "motif":{"kind":"cards|flow|bars|compare|phone|coins|store|wallets|funnel|orbit","items":["..."]},
//        "show_title":true, "variant":3}
// Anything left out is picked from a hash of the title (+ variant), so each article gets a different but stable mix.
// show_title:false (or layout "art") gives a text-free cover with the motif centred.
import { esc } from './lib.mjs';

const LAYOUTS = ['split', 'split-flip', 'center', 'hero'];
const BGS = ['gradient', 'deep', 'glow'];
const PATTERNS = ['grid', 'dots', 'arcs', 'none'];

function hash(str) {
  let h = 2166136261;
  for (const ch of str) { h ^= ch.codePointAt(0); h = Math.imul(h, 16777619); }
  return h >>> 0;
}
const pick = (arr, h, salt) => arr[(h >>> salt) % arr.length];

function titleHtml(title, highlight) {
  const t = esc(title);
  if (!highlight || !title.includes(highlight)) return t;
  return t.replace(esc(highlight), `<em>${esc(highlight)}</em>`);
}

const coin = (cls = '') => `<span class="coin ${cls}"><i></i></span>`;

function motifHtml(kind, items) {
  const last = items.length - 1;
  const L = i => esc(items[i] ?? '');
  switch (kind) {
    case 'flow':
      return `<div class="flow">${items.map((t, i) => `<div class="node ${i === last ? 'hl' : ''}">${esc(t)}</div>${i < last ? '<div class="arrow"></div>' : ''}`).join('')}</div>`;
    case 'bars':
      return `<div class="cbars">${items.map((t, i) => `<div class="cb"><div class="cbf" style="height:${40 + ((i * 37) % 55)}%"></div><span>${esc(t)}</span></div>`).join('')}</div>`;
    case 'compare':
      return `<div class="cmp">${items.map((t, i) => `<div class="col ${i === last ? 'hl' : ''}"><b>${esc(t)}</b>${'<i></i>'.repeat(4)}</div>`).join('')}</div>`;
    case 'phone':
      return `<div class="phone-wrap"><div class="phone"><div class="notch"></div><div class="hud">${coin('sm')}<span class="hbar"></span></div>
<div class="grid3">${Array.from({ length: 9 }, (_, i) => `<span class="${i === 4 ? 'star' : ''}"></span>`).join('')}</div><div class="btn"></div></div>
<div class="reward"><div class="rib"></div><b>${L(0) || '&nbsp;'}</b><span class="bars"><i></i><i></i><i></i><i></i><i></i></span></div></div>`;
    case 'coins':
      return `<div class="coins-wrap"><div class="stack">${coin()}${coin()}${coin()}${coin()}</div><div class="dash"></div>
<div class="reward big"><div class="rib"></div><b>${L(0) || '&nbsp;'}</b>${items[1] ? `<span class="sub">${L(1)}</span>` : ''}<span class="bars"><i></i><i></i><i></i><i></i><i></i></span></div></div>`;
    case 'store':
      return `<div class="store"><div class="shead">${coin('sm')}<span class="hbar"></span><span class="pill"></span></div><div class="shelf">${Array.from({ length: 6 }, (_, i) => {
        const label = items[i] ? `<b>${esc(items[i])}</b>` : '<span class="ln"></span>';
        return `<div class="item ${i === 4 ? 'hl' : ''}"><span class="ic ic${i % 3}"></span>${label}</div>`;
      }).join('')}</div></div>`;
    case 'wallets':
      return `<div class="wallets">${items.slice(0, 3).map((t, i) => `<div class="wallet w${i} ${i === Math.min(2, last) ? 'hl' : ''}"><span class="flap"></span><b>${esc(t)}</b><span class="ln"></span><span class="ln s"></span></div>`).join('')}</div>`;
    case 'funnel':
      return `<div class="funnel">${items.map((t, i) => `<div class="fs ${i === last ? 'hl' : ''}" style="width:${100 - i * (55 / Math.max(1, last))}%">${esc(t)}</div>`).join('')}</div>`;
    case 'orbit': {
      const sat = items.slice(1, 6);
      const pos = [[8, 10], [72, 4], [80, 62], [6, 70], [44, 86]];
      return `<div class="orbit"><svg class="lines" viewBox="0 0 100 100" preserveAspectRatio="none">${sat.map((_, i) => `<line x1="50" y1="48" x2="${pos[i][0] + 9}" y2="${pos[i][1] + 5}"/>`).join('')}</svg>
<div class="hub"><span class="dot"></span><b>${L(0)}</b></div>${sat.map((t, i) => `<div class="sat ${i === sat.length - 1 ? 'hl' : ''}" style="left:${pos[i][0]}%;top:${pos[i][1]}%">${esc(t)}</div>`).join('')}</div>`;
    }
    default:
      return `<div class="tiles">${items.map((t, i) => `<div class="tile ${i === last ? 'hl' : ''}"><span class="dot"></span><b>${esc(t)}</b><span class="bar"></span><span class="bar s"></span></div>`).join('')}</div>`;
  }
}

export function cover(s, { logo = '', palette = [] } = {}) {
  const items = s.motif?.items || [];
  const kind = s.motif?.kind || 'cards';
  const h = hash(`${s.title || ''}|${kind}|${s.variant ?? 0}`);
  const showTitle = s.show_title !== false && s.title && s.layout !== 'art';
  const layout = showTitle ? (s.layout || pick(LAYOUTS, h, 0)) : 'art';
  const bg = s.bg || pick(BGS, h, 5);
  const pattern = s.pattern || pick(PATTERNS, h, 11);
  const grad2 = palette.find(p => (p.roles || []).some(r => /gradient/i.test(r)))?.hex || 'color-mix(in srgb,var(--primary) 70%,#fff)';
  const tlen = (s.title || '').length;
  const tsize = layout === 'hero' ? (tlen > 50 ? 56 : 66) : layout === 'center' ? (tlen > 55 ? 44 : 52) : (tlen > 60 ? 42 : tlen > 40 ? 48 : 54);

  const BG = {
    gradient: `linear-gradient(135deg,var(--primary) 0%,${grad2} 100%)`,
    deep: `radial-gradient(circle at 85% 15%,color-mix(in srgb,var(--primary) 55%,transparent) 0,transparent 55%),linear-gradient(160deg,var(--ink) 0%,color-mix(in srgb,var(--ink) 55%,var(--primary)) 55%,var(--primary) 100%)`,
    glow: `radial-gradient(circle at 92% 8%,color-mix(in srgb,var(--accent) 22%,transparent) 0,transparent 38%),radial-gradient(circle at 0% 100%,color-mix(in srgb,#fff 18%,transparent) 0,transparent 45%),linear-gradient(135deg,var(--primary) 0%,${grad2} 100%)`,
  }[bg];
  const PAT = {
    grid: `background-image:linear-gradient(rgba(255,255,255,.07) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.07) 1px,transparent 1px);background-size:40px 40px`,
    dots: `background-image:radial-gradient(rgba(255,255,255,.16) 1.6px,transparent 1.8px);background-size:26px 26px`,
    arcs: `background:radial-gradient(circle at 105% 110%,transparent 0 260px,rgba(255,255,255,.10) 261px 263px,transparent 264px 360px,rgba(255,255,255,.08) 361px 363px,transparent 364px)`,
    none: '',
  }[pattern];

  const txt = showTitle ? `<div class="txt">${s.kicker ? `<div class="kick"><span></span>${esc(s.kicker)}</div>` : ''}<h1>${titleHtml(s.title, s.highlight)}</h1><div class="rule"></div></div>` : '';
  const art = `<div class="art">${motifHtml(kind, items)}</div>`;
  const body = layout === 'split-flip' ? art + txt : txt + art;

  return { w: 1200, h: 630, html: `<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@600&display=swap"><style>
.cv{width:1200px;height:630px;position:relative;overflow:hidden;background:${BG};color:#fff;display:flex;align-items:center;padding:0 72px;gap:56px}
.cv:before{content:"";position:absolute;inset:0;${PAT}}
.txt{position:relative;flex:1.15;z-index:2}.art{position:relative;flex:1;display:flex;justify-content:center;align-items:center;z-index:1}
.kick{display:inline-flex;align-items:center;gap:10px;font-family:'JetBrains Mono',ui-monospace,monospace;font-size:14px;font-weight:600;letter-spacing:.16em;text-transform:uppercase;background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.22);padding:8px 14px;border-radius:999px;margin-bottom:24px}
.kick span{width:9px;height:9px;border-radius:50%;background:var(--accent)}
.cv h1{font-family:var(--fh);font-size:${tsize}px;line-height:1.06;font-weight:800;letter-spacing:-.02em;max-width:620px}
.cv h1 em{font-style:italic;color:var(--accent)}
.rule{width:84px;height:6px;border-radius:3px;background:var(--accent);margin-top:26px}
.logo{position:absolute;left:72px;bottom:40px;height:32px;filter:brightness(0) invert(1);opacity:.92;z-index:3}
/* layouts */
.cv.split-flip{padding:0 72px 0 64px}.cv.split-flip .txt{flex:1.1}
.cv.center{flex-direction:column;justify-content:center;gap:34px;padding:44px 96px;text-align:center}
.cv.center .txt{flex:none;display:flex;flex-direction:column;align-items:center}.cv.center h1{max-width:960px}.cv.center .rule{display:none}
.cv.center .art{flex:none;width:820px;transform:scale(.78);margin:-60px 0}
.cv.hero{align-items:flex-end;padding:0 72px 92px}.cv.hero .txt{flex:none;width:720px}.cv.hero h1{max-width:720px}
.cv.hero .art{position:absolute;right:40px;top:44px;width:520px;transform:rotate(-5deg) scale(.86);transform-origin:top right}
.cv.art .art{flex:none;width:660px;margin:0 auto}
/* shared bits */
.coin{display:inline-block;width:64px;height:64px;border-radius:50%;background:#F5C842;border:4px solid var(--ink);position:relative;box-shadow:0 6px 0 #D9A21F}
.coin i{position:absolute;inset:11px;border-radius:50%;border:3px solid #D9A21F}.coin.sm{width:30px;height:30px;border-width:3px;box-shadow:none}.coin.sm i{inset:5px;border-width:2px}
.hbar{flex:1;height:10px;border-radius:6px;background:var(--surface)}
.reward{background:#fff;color:var(--ink);border:4px solid var(--accent);border-radius:18px;padding:16px 18px 14px;width:200px;position:relative;box-shadow:0 18px 40px rgba(20,16,42,.28)}
.reward .rib{position:absolute;top:-4px;right:34px;width:22px;height:calc(100% + 8px);background:color-mix(in srgb,var(--primary) 22%,#fff)}
.reward b{position:relative;display:block;font-family:var(--fh);font-size:18px;line-height:1.2;margin-bottom:12px;max-width:120px}.reward .sub{position:relative;display:block;font-size:14px;color:var(--muted);margin:-6px 0 12px}
.reward .bars{position:relative;display:flex;gap:4px;height:22px}.reward .bars i{flex:1;background:var(--ink);border-radius:2px}.reward .bars i:nth-child(2n){flex:.4}
/* motifs: tiles, flow, bars, compare */
.tiles{display:grid;gap:18px;width:100%}.tile{background:#fff;color:var(--ink);border-radius:var(--r-card);padding:18px 22px;display:grid;grid-template-columns:34px 1fr;grid-template-rows:auto auto auto;column-gap:14px;row-gap:8px;box-shadow:0 18px 40px rgba(20,16,42,.22)}
.tile .dot{grid-row:span 3;width:34px;height:34px;border-radius:10px;background:color-mix(in srgb,var(--primary) 18%,#fff)}
.tile b{font-family:var(--fh);font-size:19px}.tile .bar{height:8px;border-radius:5px;background:var(--surface)}.tile .bar.s{width:60%}
.tile.hl{outline:4px solid var(--accent);transform:translateX(-18px)}.tile.hl .dot{background:var(--accent)}
.flow{display:flex;flex-direction:column;align-items:center;width:100%}.node{background:#fff;color:var(--ink);font-family:var(--fh);font-weight:700;font-size:20px;padding:18px 26px;border-radius:var(--r-card);width:88%;text-align:center;box-shadow:0 14px 30px rgba(20,16,42,.2)}
.node.hl{background:var(--accent);color:var(--ink)}.arrow{width:4px;height:30px;background:rgba(255,255,255,.8);position:relative}.arrow:after{content:"";position:absolute;left:-7px;bottom:-4px;border:9px solid transparent;border-top-color:rgba(255,255,255,.8)}
.cbars{display:flex;align-items:flex-end;gap:22px;height:380px;width:100%;background:#fff;border-radius:var(--r-card);padding:28px;box-shadow:0 18px 40px rgba(20,16,42,.22)}
.cb{flex:1;height:100%;display:flex;flex-direction:column;justify-content:flex-end;align-items:center;gap:10px}.cbf{width:100%;border-radius:8px 8px 0 0;background:var(--primary)}.cb:last-child .cbf{background:var(--accent)}
.cb span{color:var(--ink);font-size:14px;font-weight:600;text-align:center}
.cmp{display:flex;gap:14px;width:100%}.col{flex:1;background:#fff;color:var(--ink);border-radius:var(--r-card);padding:18px;display:flex;flex-direction:column;gap:12px;box-shadow:0 18px 40px rgba(20,16,42,.22)}
.col b{font-family:var(--fh);font-size:17px}.col i{display:block;height:9px;border-radius:5px;background:var(--surface)}.col.hl{outline:4px solid var(--accent);transform:translateY(-14px)}
/* phone */
.phone-wrap{position:relative;width:420px;height:470px}.phone{position:absolute;left:40px;top:0;width:250px;height:470px;background:#fff;border:6px solid var(--ink);border-radius:40px;padding:34px 20px 20px;box-shadow:14px 14px 0 rgba(20,16,42,.28)}
.notch{position:absolute;top:10px;left:50%;margin-left:-36px;width:72px;height:12px;border-radius:8px;background:var(--ink)}
.hud{display:flex;align-items:center;gap:10px;background:var(--surface);border-radius:14px;padding:8px 10px;margin-bottom:18px}
.grid3{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}.grid3 span{aspect-ratio:1;border-radius:12px;background:color-mix(in srgb,var(--primary) 16%,#fff)}.grid3 span:nth-child(3n+1){background:color-mix(in srgb,var(--primary) 32%,#fff)}
.grid3 .star{background:var(--primary)!important}.btn{margin-top:22px;height:44px;border-radius:14px;background:var(--primary)}
.phone-wrap .reward{position:absolute;right:0;top:150px;transform:rotate(6deg)}
/* coins */
.coins-wrap{display:flex;align-items:center;gap:6px;width:100%;justify-content:center}.stack{display:flex;flex-direction:column-reverse;align-items:center}.stack .coin{width:120px;height:44px;border-radius:50%;margin-top:-18px}.stack .coin i{inset:7px 18px}
.dash{width:90px;height:0;border-top:5px dashed rgba(255,255,255,.85);position:relative;margin:0 8px}.dash:after{content:"";position:absolute;right:-6px;top:-13px;border:10px solid transparent;border-left:14px solid rgba(255,255,255,.85)}
.reward.big{width:250px;padding:22px 22px 18px}.reward.big b{font-size:22px;max-width:150px}
/* store */
.store{width:100%;max-width:470px;background:#fff;border:6px solid var(--ink);border-radius:30px;padding:18px;box-shadow:14px 14px 0 rgba(20,16,42,.28);color:var(--ink)}
.shead{display:flex;align-items:center;gap:12px;margin-bottom:16px}.shead .pill{width:70px;height:26px;border-radius:999px;background:var(--primary)}
.shelf{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}.item{background:var(--surface);border-radius:16px;padding:14px 10px;display:flex;flex-direction:column;align-items:center;gap:10px;min-height:118px}
.item b{font-family:var(--fh);font-size:14px;text-align:center;line-height:1.2}.item .ln{width:70%;height:8px;border-radius:5px;background:color-mix(in srgb,var(--primary) 20%,#fff)}
.item.hl{background:#fff;outline:4px solid var(--accent);transform:translateY(-8px)}
.ic{width:44px;height:44px;border-radius:12px;background:#fff;border:3px solid var(--ink)}.ic1{border-radius:50%}.ic2{border-radius:6px;background:linear-gradient(90deg,var(--ink) 0 18%,#fff 18% 30%,var(--ink) 30% 42%,#fff 42% 60%,var(--ink) 60% 70%,#fff 70%)}
.item.hl .ic{background:var(--accent)}
/* wallets */
.wallets{position:relative;width:440px;height:400px}.wallet{position:absolute;width:250px;height:170px;background:#fff;color:var(--ink);border-radius:24px;border:5px solid var(--ink);padding:52px 22px 18px;box-shadow:12px 12px 0 rgba(20,16,42,.25)}
.wallet .flap{position:absolute;right:-5px;top:40px;width:86px;height:50px;border-radius:14px 0 0 14px;border:5px solid var(--ink);background:var(--surface)}
.wallet b{display:block;font-family:var(--fh);font-size:19px;margin-bottom:12px;max-width:150px}.wallet .ln{display:block;height:8px;border-radius:5px;background:var(--surface);margin-bottom:8px;width:60%}.wallet .ln.s{width:40%}
.w0{left:0;top:0;transform:rotate(-9deg)}.w1{left:90px;top:100px;transform:rotate(-2deg)}.w2{left:180px;top:205px;transform:rotate(5deg)}
.wallet.hl{border-color:var(--ink);outline:5px solid var(--accent);outline-offset:4px}.wallet.hl .flap{background:var(--accent)}
/* funnel */
.funnel{display:flex;flex-direction:column;align-items:center;gap:10px;width:100%}.fs{background:#fff;color:var(--ink);font-family:var(--fh);font-weight:700;font-size:18px;text-align:center;padding:16px 10px;border-radius:16px;box-shadow:0 12px 28px rgba(20,16,42,.22)}
.fs.hl{background:var(--accent)}
/* orbit */
.orbit{position:relative;width:480px;height:420px}.orbit .lines{position:absolute;inset:0;width:100%;height:100%}.orbit line{stroke:rgba(255,255,255,.75);stroke-width:.7;stroke-dasharray:2 1.6}
.hub{position:absolute;left:50%;top:48%;transform:translate(-50%,-50%);background:#fff;color:var(--ink);border:5px solid var(--ink);border-radius:26px;padding:22px 26px;display:flex;align-items:center;gap:14px;box-shadow:12px 12px 0 rgba(20,16,42,.25)}
.hub .dot{width:40px;height:40px;border-radius:12px;background:var(--primary)}.hub b{font-family:var(--fh);font-size:21px;max-width:170px}
.sat{position:absolute;background:#fff;color:var(--ink);font-family:var(--fh);font-weight:700;font-size:15px;padding:10px 14px;border-radius:999px;box-shadow:0 10px 24px rgba(20,16,42,.22);white-space:nowrap}
.sat.hl{background:var(--accent)}
</style><div class="cv ${layout}">${body}${logo ? `<img class="logo" src="${logo}">` : ''}</div>`,
    picked: { layout, bg, pattern, kind } };
}
