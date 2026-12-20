// Restricted renderer. Status is measured; external resources and new navigations are blocked.
import { launch } from './lib.mjs';
import dns from 'node:dns/promises';
import net from 'node:net';
const blocked = new net.BlockList();
for (const [ip, prefix] of [['0.0.0.0',8],['10.0.0.0',8],['100.64.0.0',10],['127.0.0.0',8],
  ['169.254.0.0',16],['172.16.0.0',12],['192.0.0.0',24],['192.0.2.0',24],['192.168.0.0',16],
  ['198.18.0.0',15],['198.51.100.0',24],['203.0.113.0',24],['224.0.0.0',4],['240.0.0.0',4]]) blocked.addSubnet(ip,prefix,'ipv4');
const v6global = new net.BlockList(); v6global.addSubnet('2000::',3,'ipv6');
const v6reserved = new net.BlockList(); v6reserved.addSubnet('2001:db8::',32,'ipv6');
const publicAddress = ({ address, family }) => family === 4 ? !blocked.check(address,'ipv4') : v6global.check(address,'ipv6') && !v6reserved.check(address,'ipv6');
async function permitted(raw, target) {
  const u = new URL(raw);
  if (!['http:','https:'].includes(u.protocol) || u.username || u.password || (u.port && !['80','443'].includes(u.port))) return false;
  if (u.hostname.replace(/^www\./,'') !== target.hostname.replace(/^www\./,'')) return false;
  const ips = await dns.lookup(u.hostname,{all:true});
  return ips.length > 0 && ips.every(publicAddress);
}
const urls = JSON.parse(await new Promise(r => { let s=''; process.stdin.on('data',d => s+=d); process.stdin.on('end',()=>r(s)); }));
if (!Array.isArray(urls) || urls.length > 500) throw new Error('Expected at most 500 URLs');
const browser = await launch();
const out = {};
try {
  for (const raw of urls) {
    let context;
    try {
      const target = new URL(raw);
      if (!await permitted(raw,target)) throw new Error('Non-public or unauthorized target');
      context = await browser.newContext({serviceWorkers:'block', userAgent:'Mozilla/5.0 (compatible; AEOHarnessBot/1.0; site audit for the site owner)'});
      await context.routeWebSocket('**/*', socket => socket.close());
      await context.route('**/*', async route => {
        try {
          const request = route.request();
          const u = new URL(request.url()); u.hash='';
          const original = new URL(raw); original.hash='';
          // Raw crawl resolves permitted redirects and robots before rendering this final URL.
          if (request.isNavigationRequest() && u.href !== original.href) return route.abort();
          if (!await permitted(u.href,target)) return route.abort();
          await route.continue();
        } catch { await route.abort().catch(()=>{}); }
      });
      const page = await context.newPage();
      const response = await page.goto(raw,{waitUntil:'domcontentloaded',timeout:30000});
      await page.waitForLoadState('networkidle',{timeout:5000}).catch(()=>{});
      if (!response) throw new Error('No navigation response');
      out[raw] = {url:page.url(),status:response.status(),headers:await response.allHeaders(),html:await page.content(),
        fetched_at:new Date().toISOString(), restrictions:'Same-host resources only; external CDNs blocked; DNS checked but not pinned'};
    } catch (e) { out[raw] = {url:raw,html:'',error:String(e).slice(0,200)}; }
    finally { await context?.close(); }
  }
} finally { await browser.close(); }
process.stdout.write(JSON.stringify(out));
