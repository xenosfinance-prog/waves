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
const WINDOW = 200, HORIZON = 30, MAX_SL_ATR = 5.0;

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

async function fetchDaily(sym, years) {
  const url = `https://query1.finance.yahoo.com/v8/finance/chart/${encodeURIComponent(sym)}?interval=1d&range=${years}y`;
  const r = await fetch(url, { headers: { 'User-Agent': 'Mozilla/5.0' } });
  const j = await r.json();
  const res = j.chart.result[0], q = res.indicators.quote[0];
  return res.timestamp.map((t, i) => ({ t, open: q.open[i], high: q.high[i], low: q.low[i], close: q.close[i], volume: q.volume[i] || 0 }))
    .filter(c => [c.open, c.high, c.low, c.close].every(v => v != null && isFinite(v)));
}

function outcome(c, i, s) {   // prima toccata SL/TP dalla candela successiva; stesso bar = SL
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
  const years = +(process.argv[2] || 5);
  const E = loadEngine(); E.setTF('D1');
  const trades = [], errors = [];
  for (const [pair, sym] of Object.entries(SYMBOLS)) {
    let c;
    try { c = await fetchDaily(sym, years); } catch (e) { errors.push(pair + ': ' + e.message); continue; }
    const openUntil = {};   // pattern → indice di chiusura (niente trade sovrapposti sullo stesso pattern)
    for (let i = WINDOW; i < c.length - 1; i++) {
      const win = c.slice(i - WINDOW + 1, i + 1);
      const atr = E.calcATR(win); if (!atr) continue;
      const price = win[win.length - 1].close;
      const ew = E.sigEwRun(win);
      const found = [];
      try { E.detectPattern(win, atr, price, { ew, collect: (r, why) => found.push({ r: Object.assign({}, r), why }) }); } catch (e) { continue; }
      for (const { r, why } of found) {
        if (openUntil[r.pattern] != null && i < openUntil[r.pattern]) continue;
        if (!(Math.abs(r.sl - r.entry) > 0) || Math.abs(r.sl - r.entry) > atr * MAX_SL_ATR) continue;
        const o = outcome(c, i, r); if (!o) continue;
        openUntil[r.pattern] = i + o.bars;
        trades.push({ pair, date: new Date(c[i].t * 1000).toISOString().slice(0, 10), pattern: r.pattern,
                      dir: r.direction, gate: why ? 'rejected' : 'passed', why: why || '', ...o });
      }
    }
    console.log(pair, c.length, 'bars, trades so far', trades.length);
  }
  const stat = list => {
    const n = list.length, w = list.filter(t => t.r > 0).length, sum = list.reduce((a, t) => a + t.r, 0);
    let peak = 0, eq = 0, dd = 0; for (const t of list) { eq += t.r; peak = Math.max(peak, eq); dd = Math.max(dd, peak - eq); }
    return { trades: n, winRate: n ? +(w / n * 100).toFixed(1) : 0, avgR: n ? +(sum / n).toFixed(3) : 0, totalR: +sum.toFixed(1), maxDD_R: +dd.toFixed(1) };
  };
  const by = {}; for (const t of trades) (by[t.pattern] = by[t.pattern] || []).push(t);
  const rows = Object.entries(by).map(([p, l]) => ({ pattern: p, all: stat(l), passed: stat(l.filter(t => t.gate === 'passed')) }))
    .sort((a, b) => b.passed.avgR - a.passed.avgR);
  const out = { generated: new Date().toISOString(), years, timeframe: 'D1', horizonBars: HORIZON,
                markets: Object.keys(SYMBOLS), errors, total: stat(trades), totalPassed: stat(trades.filter(t => t.gate === 'passed')), rows };
  fs.mkdirSync('backtest', { recursive: true });
  fs.writeFileSync('backtest/report.json', JSON.stringify(out, null, 1));
  fs.writeFileSync('backtest/trades.json', JSON.stringify(trades));
  let md = `# Signal Engine backtest — D1, ${years}y, ${Object.keys(SYMBOLS).length} markets\n\nGenerated ${out.generated}. Exit: SL / TP / ${HORIZON} bars. R = profit in units of initial risk.\n\n`;
  md += `| Pattern | Trades (all) | Win% | Avg R | Trades (after gate) | Win% | Avg R | Total R | Max DD R |\n|---|---|---|---|---|---|---|---|---|\n`;
  for (const r of rows) md += `| ${r.pattern} | ${r.all.trades} | ${r.all.winRate} | ${r.all.avgR} | ${r.passed.trades} | ${r.passed.winRate} | ${r.passed.avgR} | ${r.passed.totalR} | ${r.passed.maxDD_R} |\n`;
  md += `\n**All:** ${JSON.stringify(out.total)}\n\n**After gate:** ${JSON.stringify(out.totalPassed)}\n` + (errors.length ? `\nErrors: ${errors.join('; ')}\n` : '');
  fs.writeFileSync('backtest/report.md', md);
  console.log(md);
})();
