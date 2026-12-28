// XenosFinance — backtest of every Signal Engine pattern on real daily data (2026-12-04).
// Loads the real engine code from signals.html (same detectPattern, same gate), walks forward
// bar by bar on Yahoo daily candles and records the outcome of each setup in R multiples.
// Usage: node tools/backtest_patterns.js [years]   → backtest/report.json + backtest/report.md
const fs = require('fs'), vm = require('vm'), path = require('path');

const SYMBOLS = {   // pair del motore → simbolo Yahoo
  EURUSD:'EURUSD=X', GBPUSD:'GBPUSD=X', USDJPY:'JPY=X', USDCHF:'CHF=X', AUDUSD:'AUDUSD=X', USDCAD:'CAD=X',
  NZDUSD:'NZDUSD=X', EURGBP:'EURGBP=X', EURJPY:'EURJPY=X', GBPJPY:'GBPJPY=X', EURNZD:'EURNZD=X', GBPNZD:'GBPNZD=X',
  AUDJPY:'AUDJPY=X', EURAUD:'EURAUD=X', EURCHF:'EURCHF=X', CADJPY:'CADJPY=X',
  XAUUSD:'GC=F', XAGUSD:'SI=F', USOIL:'CL=F', UKOIL:'BZ=F', NGAS:'NG=F', COPPER:'HG=F',
  US500:'^GSPC', NAS100:'^NDX', US30:'^DJI', GER40:'^GDAXI', UK100:'^FTSE', JPN225:'^N225',
  BTCUSD:'BTC-USD', ETHUSD:'ETH-USD',
};
// 2026-12-28: spread stimato (frazione del prezzo), tolto da ogni trade e dagli ingressi casuali di confronto.
// Prima le medie erano lorde: su H1, con stop stretti, lo spread vale anche 0,1-0,2R.
const MAJORS = ['EURUSD','GBPUSD','USDJPY','USDCHF','AUDUSD','USDCAD','NZDUSD'];
const costFrac = p => MAJORS.includes(p) ? 0.0001 : /^(XAU|XAG|USOIL|UKOIL|NGAS|COPPER)/.test(p) ? 0.0003
  : /^(US|NAS|GER|UK|JPN)\d/.test(p) ? 0.0001 : /^(BTC|ETH)/.test(p) ? 0.0008 : 0.00018;
const costR = (p, entry, sl) => costFrac(p) * entry / Math.abs(entry - sl);
const WINDOW = 200;
// 2026-12-04: più timeframe. H1 da candele orarie (Yahoo: max 730 giorni), H4 = H1 raggruppate a 4 ore UTC.
const TF_CFG = { D1: { interval: '1d', range: '5y', horizon: 30, maxSl: 5.0 },
                 H4: { interval: '1h', range: '730d', horizon: 60, maxSl: 4.0, group: 4 },
                 H1: { interval: '1h', range: '730d', horizon: 72, maxSl: 3.0 } };

function loadEngine() {
  const html = fs.readFileSync(path.join(__dirname, '..', 'signals.html'), 'utf8');
  const scripts = [...html.matchAll(/<script(?![^>]*src)[^>]*>([\s\S]*?)<\/script>/g)].map(m => m[1]);
  const code = scripts.find(c => c.includes('function detectPattern'));
  const stub = new Proxy(function () {}, { get: (t, k) => k === Symbol.toPrimitive ? () => '' : stub,
                                           apply: () => stub, construct: () => stub, set: () => true });
  const ctx = { console: { log(){}, warn(){}, error(){} }, document: stub, window: stub, localStorage: stub,
    sessionStorage: stub, navigator: stub, location: stub, fetch: () => new Promise(() => {}),
    setTimeout: () => 0, setInterval: () => 0, clearInterval(){}, clearTimeout(){},
    requestAnimationFrame: () => 0, addEventListener(){}, AbortSignal: { timeout: () => stub },
    Intl, Math, Date, JSON, Number, String, Array, Object, Set, Map, Promise, RegExp, Error, isFinite, parseFloat, parseInt };
  vm.createContext(ctx);
  vm.runInContext(code + '\n;globalThis.__E={detectPattern,sigEwRun,calcATR,setTF:v=>{selectedTF=v;},MIN_RR};', ctx);
  return ctx.__E;
}

// 2026-12-18: tentativi multipli e host di riserva (query1 → query2). Un errore di rete non deve
// produrre un report vuoto che sembra valido.
async function fetchCandles(sym, cfg) {
  let last;
  for (let a = 0; a < 6; a++) {
    const host = a % 2 ? 'query2' : 'query1';
    const url = `https://${host}.finance.yahoo.com/v8/finance/chart/${encodeURIComponent(sym)}?interval=${cfg.interval}&range=${cfg.range}`;
    try {
      const r = await fetch(url, { headers: { 'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36', 'Accept': 'application/json' } });
      if (!r.ok) throw new Error('HTTP ' + r.status);
      const j = await r.json();
      const res = j.chart && j.chart.result && j.chart.result[0];
      if (!res || !res.timestamp) throw new Error('no data');
      const q = res.indicators.quote[0];
      const c = res.timestamp.map((t, i) => ({ t, open: q.open[i], high: q.high[i], low: q.low[i], close: q.close[i], volume: q.volume[i] || 0 }))
        .filter(c => [c.open, c.high, c.low, c.close].every(v => v != null && isFinite(v)));
      if (c.length < WINDOW + 50) throw new Error('only ' + c.length + ' bars');
      return c;
    } catch (e) { last = e; await new Promise(r => setTimeout(r, 2000 * (a + 1))); }
  }
  throw last;
}
// 2026-12-28: daily FX di Yahoo: la chiusura è l'apertura dello stesso giorno (dal 2015 circa). La chiusura vera
// è l'apertura del giorno dopo, entro il range della candela. L'ultima candela si scarta.
function fixFxDaily(c) {
  return c.slice(0, -1).map((x, i) => ({ ...x, close: Math.min(x.high, Math.max(x.low, c[i + 1].open)) }));
}
function group(c, h) {   // candele orarie → h ore (bucket UTC)
  const out = [];
  for (const x of c) {
    const k = Math.floor(x.t / (h * 3600));
    const last = out[out.length - 1];
    if (last && last.k === k) { last.high = Math.max(last.high, x.high); last.low = Math.min(last.low, x.low); last.close = x.close; last.volume += x.volume; }
    else out.push({ k, t: x.t, open: x.open, high: x.high, low: x.low, close: x.close, volume: x.volume });
  }
  return out;
}

// 2026-12-04: alcuni pattern (es. Fib 61.8% Bounce) danno un ingresso DIVERSO dal prezzo attuale.
// Prima il backtest lo considerava eseguito subito a quel prezzo anche se il mercato non ci tornava mai
// (risultati gonfiati). Ora: se l'ingresso è lontano dalla chiusura è un ordine LIMIT, eseguito solo se
// una candela successiva lo tocca entro FILL_BARS; annullato se prima tocca il target; candela di
// esecuzione che tocca anche lo stop = stop.
const FILL_BARS = { D1: 3, H4: 6, H1: 12 };
function outcomeFill(c, i, s, HORIZON, fillBars) {
  const risk = Math.abs(s.entry - s.sl);
  if (!(risk > 0)) return null;
  if (Math.abs(c[i].close - s.entry) <= 0.05 * risk) return outcome(c, i, s, HORIZON);
  const buy = s.direction === 'BUY';
  for (let k = i + 1; k <= Math.min(c.length - 1, i + fillBars); k++) {
    const tpFirst = buy ? c[k].high >= s.tp : c[k].low <= s.tp;
    const touched = c[k].low <= s.entry && c[k].high >= s.entry;
    if (touched) {
      const slSame = buy ? c[k].low <= s.sl : c[k].high >= s.sl;
      if (slSame) return { r: -1, bars: k - i, exit: 'SL', fill: 'limit' };
      const o = outcome(c, k, s, HORIZON);
      return o ? { ...o, bars: o.bars + (k - i), fill: 'limit' } : null;
    }
    if (tpFirst) return null;   // target raggiunto prima dell'ingresso: ordine annullato
  }
  return null;                  // mai eseguito
}
function outcome(c, i, s, HORIZON) {   // prima toccata SL/TP dalla candela successiva; stesso bar = SL
  const buy = s.direction === 'BUY', risk = Math.abs(s.entry - s.sl);
  for (let k = i + 1; k < Math.min(c.length, i + 1 + HORIZON); k++) {
    const hitSL = buy ? c[k].low <= s.sl : c[k].high >= s.sl;
    const hitTP = buy ? c[k].high >= s.tp : c[k].low <= s.tp;
    if (hitSL) return { r: -1, bars: k - i, exit: 'SL' };
    if (hitTP) return { r: Math.abs(s.tp - s.entry) / risk, bars: k - i, exit: 'TP' };
  }
  const last = c[Math.min(c.length - 1, i + HORIZON)];
  if (i + HORIZON >= c.length) return null;   // non ancora chiuso
  return { r: (buy ? last.close - s.entry : s.entry - last.close) / risk, bars: HORIZON, exit: 'TIME' };
}

(async () => {
  const TF = (process.argv[2] || 'D1').toUpperCase(), cfg = TF_CFG[TF], HORIZON = cfg.horizon, MAX_SL_ATR = cfg.maxSl;
  const years = TF === 'D1' ? 5 : 2;
  const E = loadEngine(); E.setTF(TF);
  const trades = [], errors = [], CANDLES = {};
  for (const [pair, sym] of Object.entries(SYMBOLS)) {
    // 2026-12-28: il daily Yahoo di argento e rame segue un contratto quasi non scambiato (massimi e minimi sbagliati)
    if (TF === 'D1' && (sym === 'SI=F' || sym === 'HG=F')) continue;
    let c;
    try { c = await fetchCandles(sym, cfg); if (cfg.group) c = group(c, cfg.group); if (TF === 'D1' && sym.endsWith('=X')) c = fixFxDaily(c); } catch (e) { errors.push(pair + ': ' + e.message); continue; }
    CANDLES[pair] = c;
    const openUntil = {};   // pattern → indice di chiusura (niente trade sovrapposti sullo stesso pattern)
    for (let i = WINDOW; i < c.length - 1; i++) {
      const win = c.slice(i - WINDOW + 1, i + 1);
      const atr = E.calcATR(win); if (!atr) continue;
      const price = win[win.length - 1].close;
      const ew = E.sigEwRun(win);
      const found = [];
      try { E.detectPattern(win, atr, price, { ew, collect: (r, why, chk) => found.push({ r: Object.assign({}, r), why, chk }) }); } catch (e) { continue; }
      for (const { r, why, chk } of found) {
        if (openUntil[r.pattern] != null && i < openUntil[r.pattern]) continue;
        if (!(Math.abs(r.sl - r.entry) > 0) || Math.abs(r.sl - r.entry) > atr * MAX_SL_ATR) continue;
        const o = outcomeFill(c, i, r, HORIZON, FILL_BARS[TF]); if (!o) continue;
        openUntil[r.pattern] = i + o.bars;
        trades.push({ pair, date: new Date(c[i].t * 1000).toISOString().slice(0, 10), pattern: r.pattern,
                      dir: r.direction, entry: r.entry, sl: r.sl, tp: r.tp, gate: why ? 'rejected' : 'passed', why: why || '',
                      chk: Object.fromEntries(Object.entries(chk || {}).map(([k, v]) => [k, !!v])), ...o, gross: o.r, r: o.r - costR(pair, r.entry, r.sl) });
      }
    }
    console.log(pair, c.length, 'bars, trades so far', trades.length);
  }
  const gross = list => list.length ? +(list.reduce((a, t) => a + t.gross, 0) / list.length).toFixed(3) : 0;
  const stat = list => {
    const n = list.length, w = list.filter(t => t.r > 0).length, sum = list.reduce((a, t) => a + t.r, 0);
    let peak = 0, eq = 0, dd = 0; for (const t of list) { eq += t.r; peak = Math.max(peak, eq); dd = Math.max(dd, peak - eq); }
    return { trades: n, winRate: n ? +(w / n * 100).toFixed(1) : 0, avgR: n ? +(sum / n).toFixed(3) : 0, totalR: +sum.toFixed(1), maxDD_R: +dd.toFixed(1) };
  };
  // insiemi di regole valutati (rr sempre: il sito scarta comunque R:R < MIN_RR)
  const RULESETS = { rr: ['rr'], trend: ['rr', 'trend'], trend_ew: ['rr', 'trend', 'ew'],
                     no_mid: ['rr', 'trend', 'ew', 'level'], full: ['rr', 'trend', 'ew', 'mid', 'level'] };
  const pass = (t, rules) => rules.every(k => !(t.chk && t.chk[k]));
  const sorted = trades.slice().sort((a, b) => a.date < b.date ? -1 : 1);
  const mid = sorted.length ? sorted[Math.floor(sorted.length / 2)].date : '';
  const by = {}; for (const t of trades) (by[t.pattern] = by[t.pattern] || []).push(t);
  // Controllo anti-illusione: stesso mercato, stessa direzione, stesse distanze di stop e target,
  // ma ingresso in una candela CASUALE. Se il pattern vale quanto il caso, il "vantaggio" è solo
  // la tendenza del mercato o la geometria stop/target, non il pattern.
  let seed = 12345; const rnd = () => (seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648;
  const control = (t) => {
    const c = CANDLES[t.pair]; if (!c || c.length < WINDOW + HORIZON + 2) return null;
    let acc = 0, k = 0;
    for (let rep = 0; rep < 5; rep++) {
      const j = WINDOW + Math.floor(rnd() * (c.length - WINDOW - HORIZON - 2));
      const px = c[j].close, f = px / t.entry;
      const o = outcome(c, j, { direction: t.dir, entry: px, sl: t.sl * f, tp: t.tp * f }, HORIZON);
      if (o) { acc += o.r - costR(t.pair, t.entry, t.sl); k++; }
    }
    return k ? acc / k : null;
  };
  const sets = {};
  for (const [p, l] of Object.entries(by)) {
    sets[p] = {};
    for (const [name, rules] of Object.entries(RULESETS)) {
      const f = l.filter(t => pass(t, rules));
      const ctl = f.map(control).filter(v => v != null);
      const byDir = d => stat(f.filter(t => t.dir === d)).avgR;
      sets[p][name] = { ...stat(f), gross: gross(f), h1: stat(f.filter(t => t.date < mid)).avgR, h2: stat(f.filter(t => t.date >= mid)).avgR,
                        buy: byDir('BUY'), sell: byDir('SELL'), nBuy: f.filter(t => t.dir === 'BUY').length,
                        random: ctl.length ? +(ctl.reduce((a, b) => a + b, 0) / ctl.length).toFixed(3) : null,
                        markets: new Set(f.map(t => t.pair)).size };
    }
  }
  const rows = Object.entries(by).map(([p, l]) => ({ pattern: p, all: stat(l), passed: stat(l.filter(t => t.gate === 'passed')) }))
    .sort((a, b) => b.passed.avgR - a.passed.avgR);
  const out = { generated: new Date().toISOString(), years, timeframe: TF, horizonBars: HORIZON, split: mid, sets,
                markets: Object.keys(SYMBOLS), errors, total: stat(trades), totalPassed: stat(trades.filter(t => t.gate === 'passed')), rows };
  // 2026-12-18: se più di metà dei mercati non ha dati il report non vale: errore, niente file
  if (errors.length > Object.keys(SYMBOLS).length / 2) { console.error('Too many fetch errors:', errors.join('; ')); process.exit(1); }
  fs.mkdirSync('backtest', { recursive: true });
  fs.writeFileSync(`backtest/report-${TF}.json`, JSON.stringify(out, null, 1));
  fs.writeFileSync(`backtest/trades-${TF}.json`, JSON.stringify(trades));
  let md = `# Signal Engine backtest — ${TF}, ${years}y, ${Object.keys(SYMBOLS).length} markets\n\nGenerated ${out.generated}. Exit: SL / TP / ${HORIZON} bars. R = profit in units of initial risk, estimated spread included.\n\n`;
  md += `| Pattern | Trades (all) | Win% | Avg R | Trades (after gate) | Win% | Avg R | Total R | Max DD R |\n|---|---|---|---|---|---|---|---|---|\n`;
  for (const r of rows) md += `| ${r.pattern} | ${r.all.trades} | ${r.all.winRate} | ${r.all.avgR} | ${r.passed.trades} | ${r.passed.winRate} | ${r.passed.avgR} | ${r.passed.totalR} | ${r.passed.maxDD_R} |\n`;
  md += `\n**All:** ${JSON.stringify(out.total)}\n\n**After gate:** ${JSON.stringify(out.totalPassed)}\n` + (errors.length ? `\nErrors: ${errors.join('; ')}\n` : '');
  fs.writeFileSync(`backtest/report-${TF}.md`, md);
  console.log('SETS_JSON ' + JSON.stringify({ tf: TF, split: mid, sets }));
  console.log(md);
})();
