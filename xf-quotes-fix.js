/* XenosFinance — correzione delle variazioni % (2026-12-26).
 * Il Worker dà il prezzo giusto ma, su alcuni simboli, una variazione sbagliata:
 *  1) Nat Gas, Brent, argento e rame dopo il roll: prezzo del contratto nuovo contro chiusura di quello vecchio
 *     (26/12: Nat Gas -11,80% invece di -1,76%, Brent -2,68% invece di -0,26%,
 *     argento +3,12% invece di +2,26%, rame +1,89% invece di +0,77%);
 *  2) S&P 500, DAX, FTSE: variazione su due sedute (26/12: S&P +1,54% invece di +0,71%).
 * Qui il prezzo non cambia mai: si ricalcola solo change_pct da dati reali (server waves,
 * /futures-flow/latest.json, chiusure giornaliere). Se una fonte non risponde resta il valore del Worker.
 */
(function () {
  var WORKER = 'https://xenos-ai-proxy.xenosfinance.workers.dev';
  var QUOTES = 'https://waves-production-ddbf.up.railway.app/quotes?symbols=';
  var TTL = 10 * 60 * 1000, cache = {};

  function cached(key, load) {
    var c = cache[key];
    if (c && Date.now() - c.ts < TTL) return c.p;
    var p = load().catch(function () { delete cache[key]; return null; });
    cache[key] = { ts: Date.now(), p: p };
    return p;
  }

  function flow() {
    return cached('flow', async function () {
      var r = await fetch('/futures-flow/latest.json', { cache: 'no-store', signal: AbortSignal.timeout(6000) });
      if (!r.ok) throw new Error('flow ' + r.status);
      var d = await r.json();
      // report fermo da più di 5 giorni: non è una base affidabile
      if (Date.now() - new Date(d.session + 'T21:00:00Z').getTime() > 5 * 86400000) return null;
      return d;
    });
  }

  // Solo se la chiusura usata dal Worker è di un altro contratto rispetto al prezzo mostrato.
  // A mercato aperto il contratto si riconosce con certezza solo se le scadenze distano molto (Nat Gas):
  // per gli altri si corregge soltanto quando il prezzo coincide con la chiusura del contratto attivo.
  function rolled(p, prod) {
    if (!p || !(p.price > 0) || !prod || !(prod.active_price > 0)) return null;
    if (!prod.rolling || !prod.rolling.length) return null;
    var workerPrev = p.price / (1 + (p.change_pct || 0) / 100);
    if (Math.abs(p.price - prod.active_price) >= Math.abs(p.price - workerPrev)) return null;
    if (Math.abs(p.price / prod.active_price - 1) < 0.0005) return prod.price_chg;   // mercato fermo: variazione della seduta
    if (prod.key !== 'ng') return null;
    return (p.price / prod.active_price - 1) * 100;
  }

  function closes(sym) {
    return cached('c:' + sym, async function () {
      var r = await fetch(WORKER, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ type: 'yahoocandles', symbol: sym, interval: '1d', range: '3mo' }),
        signal: AbortSignal.timeout(8000)
      });
      if (!r.ok) throw new Error('candles ' + r.status);
      var rows = ((await r.json()).candles || [])
        .filter(function (k) { return k && k.close > 0 && isFinite(k.close); })
        .sort(function (a, b) { return new Date(a.datetime) - new Date(b.datetime); });
      return rows.length > 5 ? rows : null;
    });
  }

  function fromCloses(p, rows) {
    if (!p || !(p.price > 0) || !rows) return null;
    var n = rows.length, last = rows[n - 1];
    var day = function (d) { return new Date(d).toISOString().slice(0, 10); };
    // ultima candela = seduta del prezzo mostrato → base = chiusura precedente
    var same = day(last.datetime) === day(Date.now()) || Math.abs(p.price / last.close - 1) < 0.0005;
    var prev = same ? rows[n - 2].close : last.close;
    var chg = (p.price / prev - 1) * 100;
    return Math.abs(chg) < 15 ? chg : null;
  }

  function set(prices, key, chg) {
    if (chg == null || !isFinite(chg) || !prices[key]) return;
    prices[key] = Object.assign({}, prices[key], { change_pct: chg });
  }

  window.xfFixQuotes = async function (prices) {
    if (!prices) return prices;
    var jobs = [];
    [['NG=F', 'ng'], ['NGAS', 'ng'], ['BZ=F', 'bz'], ['SI=F', 'si'], ['XAGUSD', 'si'], ['HG=F', 'hg']].forEach(function (x) {
      if (prices[x[0]]) jobs.push(flow().then(function (d) {
        if (d) set(prices, x[0], rolled(prices[x[0]], (d.products || []).find(function (q) { return q.key === x[1]; })));
      }));
    });
    if (prices['^GSPC']) jobs.push((async function () {
      try {
        var r = await fetch(QUOTES + encodeURIComponent('^GSPC'), { cache: 'no-store', signal: AbortSignal.timeout(8000) });
        var q = r.ok && ((await r.json()).prices || {})['^GSPC'];
        if (q && q.price > 0 && typeof q.change_pct === 'number') prices['^GSPC'] = Object.assign({}, prices['^GSPC'], q);
      } catch (e) {}
    })());
    ['^GDAXI', '^FTSE'].forEach(function (s) {
      if (prices[s]) jobs.push(closes(s).then(function (rows) { set(prices, s, fromCloses(prices[s], rows)); }));
    });
    await Promise.all(jobs.map(function (j) { return j.catch(function () {}); }));
    return prices;
  };
})();
