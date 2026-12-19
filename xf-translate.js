// XenosFinance — traduttore live EN → IT (2026-10-25); ES/RU/UK automatico (2026-11-14, in fondo)
// Sostituisce LibreTranslate (Railway): il servizio non rispondeva più e le
// chiamate dirette erano comunque bloccate dalla CSP (connect-src).
// Usa l'endpoint pubblico gratuito di Google Translate (nessuna chiave, nessun
// costo), con cache in memoria + localStorage. In caso di errore restituisce
// sempre il testo originale: la pagina non si blocca mai.
// I contenuti salvati (blog, education) NON passano di qui se esiste già la
// versione italiana pre-generata in /i18n/it/ (qualità migliore, zero attese).
(function () {
  var MEM = {};
  var LS_PREFIX = 'xft1:';
  var MAX_CHUNK = 1800;

  // Termini di trading che Google rende male: si correggono dopo la traduzione.
  var FIX_IT = [
    [/\bpregiudizi?o? (rialzista|ribassista|neutrale|neutro)/gi, 'bias $1'],
    [/\bpregiudizio\b/gi, 'bias'],
    [/\bdenaro intelligente\b/gi, 'smart money'],
    [/\bsoldi intelligenti\b/gi, 'smart money'],
    [/\bfermare la perdita\b/gi, 'stop loss'],
    [/\bfermata della perdita\b/gi, 'stop loss'],
    [/\barresto delle perdite\b/gi, 'stop loss'],
    [/\bprendere profitto\b/gi, 'take profit'],
    [/\bprendi profitto\b/gi, 'take profit'],
    [/\bonde di Elliot\b/g, 'onde di Elliott'],
    [/\bOnda di Elliot\b/g, 'Onda di Elliott'],
    [/\bpetrolio greggio WTI\b/gi, 'petrolio WTI'],
    [/\bBuste per il petrolio\b/gi, 'Scorte di petrolio'],
    // 2026-12-19: altri termini di trading resi male dal traduttore automatico
    [/\btrappola per (?:i )?tori\b/gi, 'bull trap'],
    [/\btrappola per (?:gli )?orsi\b/gi, 'bear trap'],
    [/\bzig[- ]zag\b/gi, 'zigzag'],
    [/\binvalidamento\b/gi, 'invalidazione'],
    [/\bposizion([ei]) lung(?:he|a)\b/gi, 'posizion$1 long'],
    [/\bposizion([ei]) cort(?:e|a)\b/gi, 'posizion$1 short'],
    [/\bandare lungo\b/gi, 'andare long'],
    [/\bandare corto\b/gi, 'andare short'],
    [/\bprezzo di esercizio\b/gi, 'strike'],
    [/\bmuro di chiamata\b/gi, 'call wall'],
    [/\bmuro di put\b/gi, 'put wall'],
    [/\bintervallo medio vero\b/gi, 'ATR'],
    [/\bRichieste iniziali di disoccupazione\b/gi, 'Richieste iniziali di sussidio di disoccupazione'],
    [/\bSchiocco\b/g, 'Snap'],
    [/\bOnde Elliott\b/g, 'Onde di Elliott']
  ];

  function hash(s) {
    var h = 5381;
    for (var i = 0; i < s.length; i++) h = ((h << 5) + h + s.charCodeAt(i)) | 0;
    return (h >>> 0).toString(36) + '_' + s.length;
  }

  function lsGet(k) {
    try { return localStorage.getItem(LS_PREFIX + k); } catch (e) { return null; }
  }
  function lsSet(k, v) {
    try { localStorage.setItem(LS_PREFIX + k, v); }
    catch (e) {
      // quota piena: si svuota solo la cache delle traduzioni
      try {
        Object.keys(localStorage).forEach(function (key) { if (key.indexOf(LS_PREFIX) === 0) localStorage.removeItem(key); });
        localStorage.setItem(LS_PREFIX + k, v);
      } catch (e2) {}
    }
  }

  // Divide il testo in blocchi ≤ MAX_CHUNK rispettando gli a capo.
  // Ogni blocco porta il separatore che lo seguiva ('\n' o ' ').
  function chunks(text) {
    if (text.length <= MAX_CHUNK) return [[text, '']];
    var out = [], cur = '';
    var lines = text.split('\n');
    lines.forEach(function (line, idx) {
      if (cur && (cur.length + 1 + line.length) > MAX_CHUNK) { out.push([cur, '\n']); cur = line; }
      else cur = idx === 0 ? line : cur + '\n' + line;
      while (cur.length > MAX_CHUNK) {          // riga singola troppo lunga
        var cut = cur.lastIndexOf('. ', MAX_CHUNK);
        cut = cut < 200 ? cur.lastIndexOf(' ', MAX_CHUNK) : cut + 1;
        if (cut < 200) cut = MAX_CHUNK;
        out.push([cur.slice(0, cut), ' ']); cur = cur.slice(cut).replace(/^ /, '');
      }
    });
    if (cur || !out.length) out.push([cur, '']);
    return out;
  }

  function fixTerms(s, target) {
    if (target !== 'it') return s;
    FIX_IT.forEach(function (r) { s = s.replace(r[0], r[1]); });
    return s;
  }

  async function gtx(text, target, source) {
    var url = 'https://translate.googleapis.com/translate_a/single?client=gtx&dt=t' +
      '&sl=' + encodeURIComponent(source || 'en') + '&tl=' + encodeURIComponent(target) +
      '&q=' + encodeURIComponent(text);
    var ctrl = new AbortController();
    var tid = setTimeout(function () { ctrl.abort(); }, 9000);
    try {
      var r = await fetch(url, { signal: ctrl.signal });
      if (!r.ok) throw new Error('HTTP ' + r.status);
      var d = await r.json();
      var parts = (d && d[0]) || [];
      var out = parts.map(function (p) { return p && p[0] ? p[0] : ''; }).join('');
      if (!out) throw new Error('empty');
      return out;
    } finally { clearTimeout(tid); }
  }

  // 2026-11-14: testi già usciti dal traduttore (righe) — il traduttore automatico
  // della pagina non li ritraduce (le pagine traducono da sé news, card, analisi AI).
  var DONE = new Set();
  function markDone(out) {
    try {
      String(out || '').split('\n').forEach(function (l) {
        l = l.trim();
        if (l.length > 1) { DONE.add(l); if (l.length > 60) DONE.add(l.slice(0, 60)); }
      });
    } catch (e) {}
  }
  window.__xfDone = function (t) {
    t = String(t || '').trim();
    return DONE.has(t) || (t.length > 60 && DONE.has(t.slice(0, 60)));
  };

  // API pubblica: xfTranslate(testo, 'it') → Promise<string>
  window.xfTranslate = async function (text, target, source) {
    if (!text || typeof text !== 'string' || !target || target === (source || 'en')) return text;
    if (!/[A-Za-z]{2,}/.test(text)) return text;       // solo numeri/simboli
    var key = target + '|' + hash(text);
    if (MEM[key]) { markDone(MEM[key]); return MEM[key]; }
    var cached = lsGet(key);
    if (cached) { MEM[key] = cached; markDone(cached); return cached; }
    try {
      var parts = chunks(text);
      var res = '';
      for (var i = 0; i < parts.length; i++) {
        var p = parts[i][0];
        res += (p.trim() ? await gtx(p, target, source) : p) + parts[i][1];
      }
      var out = fixTerms(res, target);
      markDone(out);
      MEM[key] = out;
      lsSet(key, out);
      return out;
    } catch (e) {
      return text;                                       // fallback: originale
    }
  };

  // Lingua corrente del sito (stessa chiave di i18n-engine.js)
  // 2026-11-14: lingue del sito EN, IT, ES, RU, UK.
  var SITE_LANGS = ['en', 'it', 'es', 'ru', 'uk'];
  // ?lang=xx nell'URL vale subito (questo script può girare prima di i18n-engine.js, che la salva)
  try {
    var _ul = new URLSearchParams(location.search).get('lang');
    if (SITE_LANGS.indexOf(_ul) >= 0) localStorage.setItem('xenos_lang', _ul);
  } catch (e) {}
  window.xfLang = function () {
    try { var l = localStorage.getItem('xenos_lang') || 'en'; return SITE_LANGS.indexOf(l) >= 0 ? l : 'en'; }
    catch (e) { return 'en'; }
  };

  // ════════════════════════════════════════════════════════════════════════
  // 2026-11-14 — TRADUZIONE AUTOMATICA DELLA PAGINA (ES, RU, UK)
  // L'italiano ha versioni fatte a mano pagina per pagina. Per spagnolo, russo e
  // ucraino: etichette dal dizionario (i18n/ui/<lingua>.js, via i18n-engine.js),
  // blog/education pre-tradotti (i18n/<lingua>/), e TUTTO il testo rimasto in
  // inglese — anche quello che arriva dopo (news, analisi AI, tabelle) — viene
  // tradotto qui, a blocchi, con lo stesso traduttore gratuito e una cache per
  // frase (memoria + localStorage). Numeri, ticker e codice non vengono toccati.
  // Un elemento con class "notranslate", translate="no" o data-no-xft resta com'è.
  // ════════════════════════════════════════════════════════════════════════
  // 2026-12-19: anche l'italiano. Prima l'IT contava solo sulle versioni fatte a mano: tutto ciò che non
  // aveva una voce nel dizionario (calendario, pagina Elliott Wave, testi generati dagli script) restava
  // in inglese. Ora vale per tutte le lingue: 1) frasi curate a mano (/i18n/phrases/<lingua>.js, hanno
  // sempre la precedenza), 2) dizionario delle etichette, 3) traduttore automatico per il resto.
  var AUTO_LANGS = ['it', 'es', 'ru', 'uk'];
  var AUTO = window.xfLang();
  if (AUTO_LANGS.indexOf(AUTO) < 0 || window.__xfAuto) return;
  window.__xfAuto = true;

  // 2026-12-19: date, giorni e orari tradotti in locale (niente traduttore online: "UPDATED AT 07:29 CET"
  // cambia ogni minuto e "Mon 21 Dec" va reso con i nomi corretti della lingua).
  var DATE_MAP = null;
  function dateMap() {
    if (DATE_MAP) return DATE_MAP;
    DATE_MAP = {};
    try {
      var loc = { it: 'it-IT', es: 'es-ES', ru: 'ru-RU', uk: 'uk-UA' }[AUTO];
      for (var m = 0; m < 12; m++) {
        var d = new Date(Date.UTC(2026, m, 15, 12));
        var en = d.toLocaleString('en-US', { month: 'long', timeZone: 'UTC' });
        var ens = d.toLocaleString('en-US', { month: 'short', timeZone: 'UTC' });
        // nominativo ("dicembre"), non genitivo ("декабря"): con il numero del giorno il genitivo è giusto in RU/UK
        DATE_MAP[en.toLowerCase()] = (AUTO === 'ru' || AUTO === 'uk')
          ? d.toLocaleString(loc, { day: 'numeric', month: 'long', timeZone: 'UTC' }).replace(/[\d\s.]+/g, ' ').trim()   // "декабря"
          : d.toLocaleString(loc, { month: 'long', timeZone: 'UTC' });                                                     // "dicembre", "diciembre"
        DATE_MAP[ens.toLowerCase()] = d.toLocaleString(loc, { day: 'numeric', month: 'short', timeZone: 'UTC' }).replace(/[\d\s]+/g, ' ').trim();
      }
      for (var w = 0; w < 7; w++) {
        var dd = new Date(Date.UTC(2026, 10, 1 + w, 12));
        DATE_MAP[dd.toLocaleString('en-US', { weekday: 'long', timeZone: 'UTC' }).toLowerCase()] = dd.toLocaleString(loc, { weekday: 'long', timeZone: 'UTC' });
        DATE_MAP[dd.toLocaleString('en-US', { weekday: 'short', timeZone: 'UTC' }).toLowerCase()] = dd.toLocaleString(loc, { weekday: 'short', timeZone: 'UTC' }).replace(/\.$/, '');
      }
    } catch (e) {}
    return DATE_MAP;
  }
  var DATE_WORDS = '(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?|mon(?:day)?|tue(?:sday)?|wed(?:nesday)?|thu(?:rsday)?|fri(?:day)?|sat(?:urday)?|sun(?:day)?)';
  var DATE_ONLY = new RegExp('^(?:' + DATE_WORDS + '|\\d{1,4}|\\d{1,2}:\\d{2}|CET|CEST|UTC|ET|GMT|[\\s,·\\-–—/()])+$', 'i');
  var LOCAL_TXT = {
    it: { upd: 'AGGIORNATO ALLE', in_d: 'tra $1 g', today: 'oggi', tomorrow: 'domani', ltd: '$1: ultimo giorno di negoziazione' },
    es: { upd: 'ACTUALIZADO A LAS', in_d: 'en $1 d', today: 'hoy', tomorrow: 'mañana', ltd: '$1: último día de negociación' },
    ru: { upd: 'ОБНОВЛЕНО В', in_d: 'через $1 дн.', today: 'сегодня', tomorrow: 'завтра', ltd: '$1: последний торговый день' },
    uk: { upd: 'ОНОВЛЕНО О', in_d: 'через $1 дн.', today: 'сьогодні', tomorrow: 'завтра', ltd: '$1: останній торговий день' }
  }[AUTO] || {};
  function localPattern(t) {
    var m = t.match(/^UPDATED AT (\d{1,2}:\d{2}) (CET|CEST|UTC)$/i);
    if (m && LOCAL_TXT.upd) return LOCAL_TXT.upd + ' ' + m[1] + ' ' + m[2];
    m = t.match(/^in (\d+)d$/);
    if (m && LOCAL_TXT.in_d) return LOCAL_TXT.in_d.replace('$1', m[1]);
    m = t.match(/^(⏳ )?(.+?) last trading day$/);        // scadenze futures: "⏳ WTI Jan-27 (CLF7) last trading day"
    if (m && LOCAL_TXT.ltd) return (m[1] || '') + LOCAL_TXT.ltd.replace('$1', m[2]);
    if (/^today$/i.test(t) && LOCAL_TXT.today) return LOCAL_TXT.today;
    if (/^tomorrow$/i.test(t) && LOCAL_TXT.tomorrow) return LOCAL_TXT.tomorrow;
    if (/[A-Za-z]{3}/.test(t) && DATE_ONLY.test(t)) {
      var map = dateMap(), upper = t === t.toUpperCase();
      var out = t.replace(new RegExp('\\b' + DATE_WORDS + '\\b', 'gi'), function (w, off) {
        var v = map[w.toLowerCase()];
        if (v === undefined) return w;
        if (upper) return v.toUpperCase();
        // maiuscola solo a inizio testo: in IT/ES/RU/UK mesi e giorni dentro la frase sono minuscoli
        return off === 0 ? v.charAt(0).toUpperCase() + v.slice(1) : v;
      });
      // "DECEMBER 19, 2026" → "19 DICEMBRE 2026" (ordine europeo)
      out = out.replace(/^([^\d\s,]+) (\d{1,2}), (\d{4})$/, AUTO === 'es' ? '$2 de $1 de $3' : '$2 $1 $3');
      return upper ? out.toUpperCase() : out;
    }
    return undefined;
  }

  // frasi curate: testo inglese esatto → traduzione (caricate subito, prima della prima scansione)
  var PHRASES = {};
  function phrase(t) {
    t = String(t || '').replace(/\s+/g, ' ').trim();     // nel sorgente HTML i testi lunghi vanno a capo
    var lp = localPattern(t);
    if (lp !== undefined) return lp;
    var d = (window.XF_PHRASES || {})[AUTO];
    if (d && Object.prototype.hasOwnProperty.call(d, t)) return d[t];
    var c = (window.XF_PHRASES || {}).all;                 // invariati in ogni lingua (marchi, ticker…)
    if (c && Object.prototype.hasOwnProperty.call(c, t)) return c[t] === null ? t : c[t];
    return undefined;
  }
  try {
    if (!document.querySelector('script[src*="/i18n/phrases/' + AUTO + '.js"]')) {
      var _ps = document.createElement('script');
      _ps.src = '/i18n/phrases/' + AUTO + '.js?v=1';
      _ps.onload = _ps.onerror = function () { window.__xfPhrasesReady = true; if (window.__xfStartWaiting) window.__xfStartWaiting(); };
      (document.head || document.documentElement).appendChild(_ps);
    }
  } catch (e) {}

  var AMEM = {};
  var SKIP_TAGS = { SCRIPT: 1, STYLE: 1, NOSCRIPT: 1, CODE: 1, PRE: 1, TEXTAREA: 1, SVG: 1, CANVAS: 1,
    IFRAME: 1, KBD: 1, SAMP: 1, VAR: 1, MATH: 1, INPUT: 1, SELECT: 0 };
  var SKIP_SEL = '.notranslate,[translate="no"],[data-no-xft],#xenos-lang-switcher,.xf-lang,[contenteditable="true"],' +
    '.masthead-name,.footer-logo,.brand,.nav-logo,.logo';   // logo XENOS FINANCE
  if (AUTO === 'it') SKIP_SEL += ',[data-it]';              // pagine editoriali: testo italiano già nella pagina
  var TICKER = /^[A-Z0-9&\/\.\-:+%$€£¥()·•|,\s]+$/;
  var seen = new WeakMap();          // nodo di testo → testo che ci abbiamo scritto noi
  var dictVals = null;
  var queue = [], queued = new Set(), timer = null, inflight = 0, failures = 0, pausedUntil = 0;

  function aKey(s) { return 'a' + AUTO + '|' + hash(s); }
  function cacheGet(s) {
    if (AMEM[s] !== undefined) return AMEM[s];
    var v = lsGet(aKey(s));
    if (v !== null) AMEM[s] = v;
    return v;
  }
  function cacheSet(s, v) { AMEM[s] = v; lsSet(aKey(s), v); markDone(v); }

  function knownTranslation(t) {
    if (!dictVals) {
      dictVals = new Set();
      try {
        var d = (AUTO === 'it' && typeof XENOS_I18N !== 'undefined') ? (XENOS_I18N.it || {})
          : ((window.XF_I18N_EXTRA || {})[AUTO] || {});
        Object.keys(d).forEach(function (k) { dictVals.add(String(d[k]).trim()); });
      } catch (e) {}
      try {
        var ph = (window.XF_PHRASES || {})[AUTO] || {};
        Object.keys(ph).forEach(function (k) { dictVals.add(String(ph[k]).trim()); });
      } catch (e) {}
      if (!dictVals.size) dictVals = null;                // dizionari non ancora caricati: riprova dopo
    }
    return !!dictVals && dictVals.has(t);
  }

  // 2026-12-19 (IT): testo già in italiano (articoli e lezioni pre-tradotti, pagine con data-it) → non si
  // manda al traduttore. Conta parole funzione italiane contro inglesi.
  var IT_W = /\b(il|lo|la|gli|le|di|del|della|delle|dei|che|per|non|una|sono|nel|nella|con|alla|anche|più|questo|questa|come|dalla|dal|sul|sulla|ed|ma|si)\b/gi;
  var EN_W = /\b(the|and|of|to|is|in|for|with|that|this|are|on|by|from|as|it|be|or|at|an|its|was|has|have|will|not)\b/gi;
  function alreadyTarget(t) {
    if (AUTO !== 'it') return false;
    var it = (t.match(IT_W) || []).length, en = (t.match(EN_W) || []).length;
    return it > 0 && it > en;
  }

  // Parole che restano come sono (marchio, nomi di sezioni) e brevi etichette che
  // Google traduce male fuori contesto (OPEN → "ABRIR" invece di "ABIERTO").
  var KEEP = {};
  ['premium', '✦ premium', 'xenosfinance', 'xenos finance', 'trading ideas', 'live setups', 'market brief',
   'swing high', 'swing low', 'bias', 'setup', 'setups', 'trade setups', 'pullback', 'breakout', 'stop loss',
   'take profit', 'supertrend', 'futures flow', 'risk-on', 'risk-off', 'smart money']
    .forEach(function (k) { KEEP[k] = 1; });
  var FIXED = {
    es: { 'OPEN': 'ABIERTO', '● OPEN': '● ABIERTO', 'CLOSED': 'CERRADO', '○ CLOSED': '○ CERRADO', 'LIVE': 'EN VIVO' },
    ru: { 'OPEN': 'ОТКРЫТ', '● OPEN': '● ОТКРЫТ', 'CLOSED': 'ЗАКРЫТ', '○ CLOSED': '○ ЗАКРЫТ', 'LIVE': 'ОНЛАЙН' },
    uk: { 'OPEN': 'ВІДКРИТО', '● OPEN': '● ВІДКРИТО', 'CLOSED': 'ЗАКРИТО', '○ CLOSED': '○ ЗАКРИТО', 'LIVE': 'НАЖИВО' }
  }[AUTO] || {};
  // il marchio non si traduce mai ("XenosFinanzas", "Xenos Финансы"…)
  function brand(src, out) {
    if (!/xenos\s?finance/i.test(src)) return out;
    return out.replace(/Xenos\s?(?:Financ|Finanz|Финанс|Фінанс)[A-Za-zÀ-ÿА-Яа-яЁёІіЇїЄєҐґ]*/gi, function (m) {
      return m === m.toUpperCase() ? 'XENOSFINANCE' : 'XenosFinance';
    });
  }

  function wanted(t) {
    if (t && phrase(t) !== undefined) return true;          // frase curata: vince su tutto (anche sui nomi tenuti in inglese)
    if (KEEP[t.toLowerCase().replace(/^[^a-z]+|[^a-z]+$/g, '')]) return false;   // anche con icone/punteggiatura intorno
    if (!t || t.length < 2 || t.length > 4000) return false;
    if (!/[A-Za-z]{2,}/.test(t)) return false;                // niente lettere latine: numeri o già tradotto (cirillico)
    if (TICKER.test(t) && t.split(/[\s\/]+/).every(function (w) { return w.length <= 4 || /\d/.test(w); })) return false;
    if (/^(https?:\/\/|www\.)\S+$/.test(t) || /^[\w.+-]+@[\w-]+\.[\w.]+$/.test(t)) return false;
    if (/^[A-Z][A-Z0-9.\-]{0,6} · /.test(t)) return false;  // "AAPL · Apple": ticker + nome società, non si traduce
    if (knownTranslation(t) || window.__xfDone(t) || alreadyTarget(t)) return false;
    return true;
  }

  function skipped(el) {
    for (var e = el; e && e !== document.body; e = e.parentElement) {
      if (SKIP_TAGS[e.tagName] || e.namespaceURI === 'http://www.w3.org/2000/svg') return true;
    }
    return !!(el && el.closest && el.closest(SKIP_SEL));
  }

  function enqueue(item) {
    var key = item.src;
    var ph = phrase(key);
    if (ph !== undefined) { apply(item, ph); return; }
    if (FIXED[key]) { apply(item, FIXED[key]); return; }
    var hit = cacheGet(key);
    if (hit !== null && hit !== undefined) { apply(item, hit); return; }
    queue.push(item);
    queued.add(key);
    if (!timer) timer = setTimeout(flush, 250);
  }

  function apply(item, out) {
    if (!out || out === item.src) return;
    if (item.node) {
      if (!item.node.parentNode) return;
      var cur = item.node.nodeValue;
      if (cur.trim() !== item.src) return;                     // nel frattempo è cambiato: lo riprende l'observer
      var lead = cur.match(/^\s*/)[0], trail = cur.match(/\s*$/)[0];
      var v = lead + out + trail;
      seen.set(item.node, v);
      item.node.nodeValue = v;
    } else if (item.el) {
      if ((item.el.getAttribute(item.attr) || '').trim() !== item.src) return;
      item.el.setAttribute(item.attr, out);
      item.el.setAttribute('data-xfa-' + item.attr, out);
    } else if (item.title) {
      if (document.title.trim() === item.src) document.title = out;
    }
  }

  function dictLabel(el) {
    try {
      var host = el && el.closest && el.closest('[data-i18n]');
      if (!host) return undefined;
      var k = host.getAttribute('data-i18n');
      var d = (AUTO === 'it' && typeof XENOS_I18N !== 'undefined') ? XENOS_I18N.it : (window.XF_I18N_EXTRA || {})[AUTO];
      return d && d[k] !== undefined ? String(d[k]) : undefined;
    } catch (e) { return undefined; }
  }

  function scanText(node) {
    if (seen.get(node) === node.nodeValue) return;            // scritto da noi
    var t = node.nodeValue.trim();
    var dl = t && dictLabel(node.parentElement);              // etichetta aggiunta dopo dagli script della pagina
    if (dl !== undefined && dl.trim() !== t && node.parentElement.childNodes.length === 1) {
      seen.set(node, dl); node.nodeValue = dl; return;
    }
    if (!wanted(t) || skipped(node.parentElement)) return;
    enqueue({ node: node, src: t });
  }

  function scanAttrs(el) {
    ['placeholder', 'title', 'aria-label'].forEach(function (a) {
      if (!el.hasAttribute || !el.hasAttribute(a)) return;
      var v = (el.getAttribute(a) || '').trim();
      if (v === el.getAttribute('data-xfa-' + a)) return;
      if (wanted(v) && !skipped(el)) enqueue({ el: el, attr: a, src: v });
    });
  }

  function scan(root) {
    if (!root) return;
    if (root.nodeType === 3) { scanText(root); return; }
    if (root.nodeType !== 1 || skipped(root)) return;
    scanAttrs(root);
    var w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT, null);
    var n;
    while ((n = w.nextNode())) {
      if (n.nodeType === 3) scanText(n);
      else scanAttrs(n);
    }
  }

  function flush() {
    timer = null;
    if (Date.now() < pausedUntil) { timer = setTimeout(flush, pausedUntil - Date.now()); return; }
    while (queue.length && inflight < 2) {
      // un blocco: frasi uniche fino a ~1500 caratteri, una per riga
      var batch = [], items = [], size = 0, uniq = {};
      while (queue.length && size < 1500 && batch.length < 60) {
        var it = queue.shift();
        if (!uniq[it.src]) {
          var c = cacheGet(it.src);
          if (c !== null && c !== undefined) { apply(it, c); continue; }
          uniq[it.src] = [];
          batch.push(it.src);
          size += it.src.length + 1;
        }
        uniq[it.src].push(it);
        items.push(it);
      }
      if (!batch.length) continue;
      run(batch, uniq);
    }
  }

  function run(batch, uniq) {
    inflight++;
    var src = batch.map(function (s) { return s.replace(/\s*\n\s*/g, ' '); });
    gtx(src.join('\n'), AUTO, 'auto').then(function (out) {
      failures = 0;
      var lines = String(out || '').split('\n');
      if (lines.length === src.length) return lines;
      // allineamento perso: frase per frase
      return Promise.all(src.map(function (s) { return gtx(s, AUTO, 'auto').catch(function () { return s; }); }));
    }).then(function (lines) {
      batch.forEach(function (s, i) {
        var t = fixTerms(brand(s, (lines[i] || '').trim()), AUTO);
        if (!t) return;
        cacheSet(s, t);
        (uniq[s] || []).forEach(function (it) { apply(it, t); });
      });
    }).catch(function () {
      failures++;
      if (failures >= 3) pausedUntil = Date.now() + 60000;   // il traduttore non risponde: pausa di 1 minuto
      batch.forEach(function (s) { (uniq[s] || []).forEach(function (it) { queue.push(it); }); });
    }).then(function () {
      batch.forEach(function (s) { queued.delete(s); });
      inflight--;
      if (queue.length && !timer) timer = setTimeout(flush, failures ? 3000 : 50);
    });
  }

  function start() {
    window.__xfStarted = true;
    try {
      document.documentElement.lang = AUTO;
      var t = (document.title || '').trim();
      if (wanted(t)) enqueue({ title: true, src: t });
      scan(document.body);
      new MutationObserver(function (muts) {
        muts.forEach(function (m) {
          if (m.type === 'characterData') scanText(m.target);
          else if (m.type === 'attributes') scanAttrs(m.target);
          else m.addedNodes.forEach(function (n) { scan(n); });
        });
      }).observe(document.body, { childList: true, subtree: true, characterData: true,
        attributes: true, attributeFilter: ['placeholder', 'title', 'aria-label'] });
    } catch (e) { /* mai bloccare la pagina */ }
  }

  // dopo il motore lingua (dizionario applicato) e gli script della pagina; 2026-12-19: e dopo le frasi
  // curate (/i18n/phrases), altrimenti un testo poteva uscire nella versione automatica — al massimo 2,5 s
  function later() {
    setTimeout(function () {
      if ((window.XF_PHRASES || {})[AUTO] || window.__xfPhrasesReady) { start(); return; }
      var done = false, go = function () { if (!done) { done = true; start(); } };
      window.__xfStartWaiting = go;
      setTimeout(go, 2500);
    }, 400);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', later);
  else later();
})();
