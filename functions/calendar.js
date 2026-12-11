/**
 * Cloudflare Pages Function — /calendar  (ADDED 2026-11-19, SEO)
 *
 * Search Console: the page shows for "gold economic calendar" / "economic calendar gold"
 * at positions 35–41, because the crawlable HTML had no events (they load via JS), a
 * stale date in the header and a generic H1. This function, on the way out:
 *  - title with today's date (like the /analysis pages, which rank and get clicks);
 *  - H1 "Gold & Forex Economic Calendar";
 *  - today's date in the header instead of the static one;
 *  - a server-rendered table of this week's high-impact USD events (the ones that move
 *    gold), from the same ForexFactory feed the page uses — real data, no estimates.
 * The rest of the page is untouched. Any error → original page.
 */

const FF_URL = 'https://waves-production-ddbf.up.railway.app/ff-calendar?weeks=thisweek';

const esc = s => String(s == null ? '' : s)
  .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

// ── 2026-12-11: actual nella tabella SEO ───────────────────────────────────────
// Il feed ForexFactory non ha gli actual: la tabella mostrava "—" anche per dati già usciti
// (Fed, CPI). Stesse fonti e stesse regole della pagina: prima i dati ufficiali FRED/EIA
// (Worker), poi il calendario Yahoo del server waves, accettato solo con stessa valuta,
// orario ±5 min, nome compatibile, "last" Yahoo = previous ForexFactory e riga non contesa.
// Eventi senza forecast né previous (comunicati, conferenze, discorsi) restano senza numero.
const WORKER_URL = 'https://xenos-ai-proxy.xenosfinance.workers.dev';
const ECON_URL = 'https://waves-production-ddbf.up.railway.app/econ-actuals';
const blank = v => !v || v === '—' || v === '-' || v === 'TBD';
const num = v => { const m = String(v == null ? '' : v).replace(/,/g, '').match(/-?\d+(\.\d+)?/); return m ? parseFloat(m[0]) : null; };
function calCanon(name) {
  const n = String(name || '').toLowerCase().replace(/\s+/g, ' ').trim();
  const per = /y\/y|yoy|year/.test(n) ? 'yy' : 'mm';
  if (/\badp\b/.test(n)) return 'adp';
  if (/non.?farm/.test(n)) return 'nfp';
  if (/unemployment rate/.test(n)) return 'unrate';
  if (/continuing/.test(n)) return 'contclaims';
  if (/jobless claims|unemployment claims/.test(n)) return 'claims';
  if (/average hourly earnings/.test(n)) return 'ahe_' + per;
  if (/jolts/.test(n)) return 'jolts';
  if (/core pce/.test(n)) return 'corepce_' + per;
  if (/pce price/.test(n)) return 'pce_' + per;
  if (/core cpi/.test(n)) return 'corecpi_' + per;
  if (/\bcpi\b/.test(n)) return 'cpi_' + per;
  if (/core ppi/.test(n)) return 'coreppi_' + per;
  if (/\bppi\b/.test(n)) return 'ppi_' + per;
  if (/core retail sales/.test(n)) return 'coreretail';
  if (/retail sales/.test(n)) return 'retail';
  if (/\bgdp\b/.test(n)) return 'gdp_' + (/y\/y/.test(n) ? 'yy' : n.match(/m\/m/) ? 'mm' : 'qq');
  if (/industrial production/.test(n)) return 'indpro';
  if (/building permits/.test(n)) return 'permits';
  if (/housing starts/.test(n)) return 'starts';
  if (/core durable/.test(n)) return 'coredurable';
  if (/durable goods/.test(n)) return 'durable';
  if (/\bapi\b.*crude/.test(n)) return 'api_crude';
  if (/cushing/.test(n)) return 'eia_cushing';
  if (/crude oil (inventor|stock)/.test(n)) return 'eia_crude';
  if (/gasoline (inventor|stock)/.test(n)) return 'eia_gas';
  if (/distillate (fuel )?(inventor|stock)/.test(n)) return 'eia_dist';
  if (/natural gas storage/.test(n)) return 'natgas';
  if (/ism manufacturing/.test(n)) return 'ism_mfg';
  if (/ism (services|non.?manufacturing)/.test(n)) return 'ism_svc';
  if (/consumer confidence/.test(n)) return 'consconf';
  if (/michigan|uom consumer sentiment|prelim uom/.test(n)) return 'umich';
  return n.replace(/^(us|eu|uk|eurozone|german|japan|canada|australia|swiss|china)\s+/, '')
          .replace(/\((flash|prelim|advance|final|2nd est)\)/g, '').replace(/[^a-z0-9/ ]/g, '').trim();
}

function _ecoTokens(name) {
  const n = String(name || '').toLowerCase()
    .replace(/m\/m/g, ' mm ').replace(/y\/y/g, ' yy ').replace(/q\/q/g, ' qq ')
    .replace(/n-mfg|non-manufacturing|services/g, ' svc ').replace(/manufacturing|mfg/g, ' mfg ')
    .replace(/inventories|inventory|invt|stocks?|stk/g, ' stock ')
    // 2026-12-11: decisioni sui tassi con nomi diversi tra le fonti ("Overnight Rate" = "BoC Rate Decision",
    // "Federal Funds Rate" = "FOMC Decision Fed Funds Tgt Rate", "Official Cash Rate" = "Cash Rate")
    .replace(/(official bank|official cash|overnight|cash|policy|interest|bank|federal funds|fed funds tgt|funds tgt|main refinancing|refinancing|deposit facility) rate|rate decision/g, ' cbrate ')
    .replace(/[^a-z0-9 ]/g, ' ');
  const stop = new Set(['the','and','for','of','us','eu','uk','sa','nsa','index','change','rate','prelim','final','flash','eia','wkly','weekly']);
  return n.split(/\s+/).filter(w => w.length >= 2 && !stop.has(w));
}
function _ecoScore(a, b) {
  const ta = _ecoTokens(a), tb = _ecoTokens(b);
  const per = t => t.find(x => x === 'mm' || x === 'yy' || x === 'qq');
  const pa = per(ta), pb = per(tb);
  if (pa && pb && pa !== pb) return -1;                     // m/m vs y/y: mai
  if (ta.includes('core') !== tb.includes('core')) return -1; // core vs headline: mai
  if ((ta.includes('svc') && tb.includes('mfg')) || (ta.includes('mfg') && tb.includes('svc'))) return -1; // servizi vs manifattura: mai
  let sc = 0;
  ta.forEach(w => { if (tb.some(x => x === w || (w.length >= 4 && x.length >= 4 && (x.startsWith(w.slice(0, 4)) || w.startsWith(x.slice(0, 4)))))) sc++; });
  return sc;
}
function _ecoFmt(v, tmpl) {
  if (v === null || v === undefined || !isFinite(v)) return '';
  const t = String(tmpl || '').trim();
  const dec = (x) => { const m = t.match(/\.(\d+)/); return x.toFixed(m ? m[1].length : (Number.isInteger(x) ? 0 : 1)); };
  if (/%$/.test(t)) return dec(v) + '%';
  if (/K$/i.test(t)) return dec(Math.abs(v) >= 10000 ? v / 1000 : v) + 'K';
  if (/M$/i.test(t)) return dec(Math.abs(v) >= 100000 ? v / 1e6 : v) + 'M';
  if (/B$/i.test(t)) return dec(Math.abs(v) >= 1e8 ? v / 1e9 : v) + 'B';
  return String(Math.round(v * 1000) / 1000);
}

async function fillActuals(ev) {
  const iso = d => d.toISOString().slice(0, 10);
  const days = ev.map(e => iso(e.t)).sort();
  const [fred, yahoo] = await Promise.all([
    fetch(WORKER_URL, { method: 'POST', headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ type: 'fred_actuals' }), signal: AbortSignal.timeout(8000) })
      .then(r => r.ok ? r.json() : {}).catch(() => ({})),
    fetch(`${ECON_URL}?from=${days[0]}&to=${days[days.length - 1]}`, { cf: { cacheTtl: 300, cacheEverything: true },
                                                                       signal: AbortSignal.timeout(8000) })
      .then(r => r.ok ? r.json() : {}).catch(() => ({})),
  ]);
  const official = fred.actuals || [], rows = (yahoo.events || []).map(y => ({ ...y, _t: new Date(y.time) }));
  const picks = [];
  for (const e of ev) {
    if (!blank(e.actual)) continue;
    if (blank(e.estimate) && blank(e.prev)) continue;
    const k = calCanon(e.event), day = iso(e.t);
    const dd = (a, b) => Math.abs((new Date(a + 'T12:00:00Z') - new Date(b + 'T12:00:00Z')) / 86400000);
    const hit = official.find(a => a.key === k && (a.release_date === day || (a.tolerance_days && dd(a.release_date, day) <= a.tolerance_days)));
    if (hit && hit.actual) { e.actual = hit.actual; continue; }
    const cands = rows.filter(y => y.currency === e.country && !isNaN(y._t) && Math.abs(y._t - e.t) <= 5 * 60000)
      .map(y => { const sc = _ecoScore(e.event, y.name); return { y, sc, extra: _ecoTokens(y.name).length - Math.max(sc, 0) }; })
      .filter(c => c.sc >= 1).sort((a, b) => (b.sc - a.sc) || (a.extra - b.extra));
    if (!cands.length || (cands[1] && cands[1].sc === cands[0].sc && cands[1].extra === cands[0].extra)) continue;
    const c = cands[0];
    const pFF = num(e.prev), pY = c.y.last == null ? null : num(_ecoFmt(c.y.last, e.prev));
    if (c.y.actual == null) continue;
    // tassi di banca centrale: "last" Yahoo = punto medio della forchetta Fed → controllo sull'actual
    const isRate = _ecoTokens(e.event).includes('cbrate'), fFF = num(e.estimate), aY = num(c.y.actual);
    const rateOk = isRate && aY !== null && pFF !== null && Math.abs(aY - pFF) <= 1.0 && (fFF === null || Math.abs(aY - fFF) <= 0.5);
    if (!rateOk && pFF !== null && pY !== null && Math.abs(pFF - pY) > Math.max(0.051, Math.abs(pFF) * 0.03)) continue;
    picks.push({ e, ...c });
  }
  const byRow = new Map();
  picks.forEach(p => { (byRow.get(p.y) || byRow.set(p.y, []).get(p.y)).push(p); });
  byRow.forEach(arr => {
    arr.sort((a, b) => (b.sc - a.sc) || (a.extra - b.extra));
    if (arr[1] && arr[1].sc === arr[0].sc && arr[1].extra === arr[0].extra) return;
    const { e, y } = arr[0];
    e.actual = _ecoFmt(y.actual, !blank(e.estimate) ? e.estimate : e.prev);
  });
}

class SetText { constructor(v) { this.v = v; } element(el) { el.setInnerContent(this.v); } }
class SetAttr { constructor(a, v) { this.a = a; this.v = v; } element(el) { el.setAttribute(this.a, this.v); } }
class Before { constructor(h) { this.h = h; } element(el) { el.before(this.h, { html: true }); } }

async function weekTable() {
  try {
    const r = await fetch(FF_URL, { cf: { cacheTtl: 900, cacheEverything: true }, signal: AbortSignal.timeout(6000) });
    if (!r.ok) return '';
    const d = await r.json();
    const ev = (d.events || [])
      .filter(e => e.country === 'USD' && e.impact === 'high' && e.time)
      .map(e => ({ ...e, t: new Date(e.time) }))
      .filter(e => !isNaN(e.t))
      .sort((a, b) => a.t - b.t);
    if (!ev.length) return '';
    try { await fillActuals(ev); } catch (e) { /* senza actual la tabella resta com'era */ }
    const day = t => t.toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', timeZone: 'UTC' });
    const hm = t => t.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', timeZone: 'UTC' });
    const td = 'style="padding:6px 10px;border-bottom:1px solid var(--border,#2e4570)"';
    const rows = ev.slice(0, 20).map(e =>
      `<tr><td ${td}>${esc(day(e.t))}</td><td ${td}>${esc(hm(e.t))}</td><td ${td}>${esc(e.event)}</td>` +
      `<td ${td}>${esc(e.actual || '—')}</td><td ${td}>${esc(e.estimate || '—')}</td><td ${td}>${esc(e.prev || '—')}</td></tr>`
    ).join('');
    const th = 'style="text-align:left;padding:6px 10px;border-bottom:1px solid var(--border,#2e4570);color:var(--ink,#e2e8f0);font-weight:500"';
    return `<h2 style="font-family:'IBM Plex Mono',monospace;font-size:12px;letter-spacing:1px;text-transform:uppercase;color:var(--ink,#e2e8f0);margin:16px 0 6px;font-weight:500">` +
      `High-impact US events for gold this week</h2>` +
      `<div style="overflow-x:auto"><table style="width:100%;border-collapse:collapse;font-family:var(--mono,monospace);font-size:11px;color:var(--muted)">` +
      `<thead><tr><th ${th}>Day</th><th ${th}>Time (UTC)</th><th ${th}>Event</th><th ${th}>Actual</th><th ${th}>Forecast</th><th ${th}>Previous</th></tr></thead>` +
      `<tbody>${rows}</tbody></table></div>` +
      `<p style="font-size:10px;margin-top:4px">Source: ForexFactory calendar feed. Times in UTC; full week, all currencies and impact levels in the live calendar below.</p>`;
  } catch (e) {
    return '';
  }
}

export async function onRequest(context) {
  const res = await context.next();
  try {
    const ct = res.headers.get('content-type') || '';
    if (!ct.includes('text/html')) return res;
    const now = new Date();
    const short = now.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' });
    const long = now.toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' }).toUpperCase();
    const title = `Gold Economic Calendar This Week (${short}) — NFP, CPI, FOMC | XenosFinance`;
    const desc = `Gold & forex economic calendar for this week: US CPI, NFP, FOMC and Fed events that move XAU/USD, ` +
      `with forecast, previous and official actuals. Updated ${short}.`;
    const table = await weekTable();
    let rw = new HTMLRewriter()
      .on('title', new SetText(title))
      .on('meta[name="description"]', new SetAttr('content', desc))
      .on('meta[property="og:title"]', new SetAttr('content', title))
      .on('#live-date', new SetText(long))
      .on('h1.page-title span', new SetText('🗓 Gold & Forex Economic Calendar'))
      .on('h1.page-title span', new SetAttr('data-i18n', 'h1_gold_forex_calendar'));
    if (table) rw = rw.on('p.cal-mkt-links', new Before(table));
    const out = rw.transform(res);
    const h = new Headers(out.headers);
    h.set('Cache-Control', 'public, max-age=0, s-maxage=900');
    return new Response(out.body, { status: out.status, headers: h });
  } catch (e) {
    return res;
  }
}
