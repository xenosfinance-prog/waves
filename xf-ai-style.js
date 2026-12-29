/* xf-ai-style.js — 2026-12-29: stile unico degli AI interpreter, uguale ai post Education (daily-education.html).
   Usato da: Calendar, Dashboard (Technical + Intermarket), Elliott Wave, Options Interpreter, ETF Research.
   Un solo posto per colori, caratteri, spazi ed evidenziature: per cambiare lo stile si modifica SOLO questo file.
   Tocca solo l'aspetto: numeri, livelli e testi restano quelli calcolati o scritti dagli interpreter. */
(function () {
  'use strict';
  var BOX = '.xfai, .ai-panel-inner, .ta-panel, .ews-full-analysis, .xfr-body';
  var css = `
:is(${BOX}){--x-blue:#3b82f6;--x-blue2:#8ab8ff;--x-line:rgba(59,130,246,.3);--x-bg:#203049;--x-text:#e8eaf0;--x-soft:#c8d7e6;--x-dim:#9db0c6;
  --x-amber:#f0c040;--x-green:#34d399;--x-red:#f87171;--x-body:'Inter',system-ui,sans-serif;--x-mono:'IBM Plex Mono','PT Mono',monospace;}
/* ── contenitore ── */
.xfai,.ai-panel-inner,.ta-panel{background:var(--x-bg);font-family:var(--x-body);font-size:15px;line-height:1.75;color:var(--x-text);padding:24px 26px;letter-spacing:normal;white-space:normal;}
.ai-panel-inner,.ta-panel{border-left:3px solid var(--x-blue);}
/* ── testata ── */
.xfai-head,.ai-panel-inner .ai-panel-header,.ta-panel .ta-h{font-family:var(--x-mono);font-size:12px;letter-spacing:.08em;color:var(--x-dim);text-transform:uppercase;margin-bottom:16px;line-height:1.6;}
.xfai-head{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;}
.ta-panel .ta-h span:last-child{color:var(--x-dim);letter-spacing:.04em;}
/* ── titoletto di sezione (= .edu-section-title) ── */
.xfai-h,.ai-panel-inner .ai-sec-h,.ta-panel .ta-sh,.ews-full-analysis .ews-fa-title,.ews-full-analysis .ews-checks-title,.xfr-body .xfr-section-title{
  font-family:var(--x-mono);font-size:12.5px;font-weight:400;letter-spacing:.12em;color:var(--x-blue2);text-transform:uppercase;line-height:1.5;
  margin:0 0 12px;padding:0 0 6px;border:0;border-bottom:1px solid var(--x-line);}
.xfai-sec,.ai-panel-inner .ai-sec,.ta-panel .ta-sec{margin:26px 0 0;}
.xfr-body .xfr-section-title{margin-top:26px;}
/* ── paragrafi (= .edu-paragraph) ── */
.xfai-p,.ai-panel-inner .ai-panel-text,.ai-panel-inner .ai-sec-t,.ai-panel-inner .ai-bias-why,.ai-panel-inner .ai-narr p,.ta-panel .ta-p,.ews-full-analysis .ews-fa-text,.xfr-body .xfr-opinion{
  font-family:var(--x-body);font-size:15px;line-height:1.75;color:var(--x-text);letter-spacing:normal;}
.xfai-p,.ai-panel-inner .ai-narr p,.ews-full-analysis .ews-fa-text p{margin:0 0 10px;}
.xfai-p:last-child,.ai-panel-inner .ai-narr p:last-child{margin-bottom:0;}
.ta-panel .ta-title{font-size:22px;color:var(--x-text);margin:0 0 6px;}
.ta-panel .ta-price{font-family:var(--x-mono);font-size:14px;color:var(--x-text);margin-bottom:12px;}
/* ── evidenziature ── */
.x-k,.ai-panel-inner .ai-sec-t strong,.ai-panel-inner .ai-bias-why strong,.ai-panel-inner .ai-narr strong{color:var(--x-amber,#f0c040);font-weight:600;}
.x-n{color:#fff;font-weight:600;white-space:nowrap;}
.x-up{color:var(--x-green,#34d399);font-weight:600;} .x-dn{color:var(--x-red,#f87171);font-weight:600;} .x-nt{color:var(--x-amber,#f0c040);font-weight:600;}
.ews-full-analysis .ew-hl-wave{color:var(--x-blue2);} .ews-full-analysis .ew-hl-num{color:#fff;} .ews-full-analysis :is(.ew-hl-term,.ew-hl-neutral){color:var(--x-amber);font-weight:600;}
.ews-full-analysis :is(.ews-story-warn,.ews-story-ai,.ews-story-nt) p:last-child{margin-bottom:0;}
/* ── riquadri (= PRO TIP ambra, SMART MONEY RULE blu) ── */
.xfai-tip,.xfai-rule{border-radius:0 8px 8px 0;padding:14px 18px;margin:26px 0 0;font-family:var(--x-body);font-size:15px;line-height:1.7;color:var(--x-text);}
.xfai-tip{background:rgba(240,192,64,.08);border-left:3px solid var(--x-amber);}
.xfai-rule{background:rgba(59,130,246,.15);border-left:3px solid var(--x-blue);}
.xfai-tip>.xfai-t,.xfai-rule>.xfai-t{display:block;font-family:var(--x-mono);font-size:12.5px;letter-spacing:.08em;text-transform:uppercase;margin-bottom:4px;}
.xfai-tip>.xfai-t{color:var(--x-amber);} .xfai-rule>.xfai-t{color:var(--x-blue2);}
/* ── bias, etichette, badge ── */
.ai-panel-inner .ai-bias,.ta-panel .ta-bias{gap:8px 12px;margin:0 0 12px;}
.ai-panel-inner :is(.ai-bias-tag,.ai-bias-conf,.ai-data-k,.ai-lv-k),.ta-panel .ta-tag{font-family:var(--x-mono);font-size:12px;letter-spacing:.06em;color:var(--x-dim);}
.ai-panel-inner .ai-bias-asset{font-size:16px;font-weight:600;color:#fff;letter-spacing:0;}
.xfai-badge,.ai-panel-inner .ai-bias-dir,.ta-panel .ta-dir,.ta-panel .ta-q{font-family:var(--x-mono);font-size:12px;letter-spacing:.06em;text-transform:uppercase;padding:3px 10px;border:1px solid currentColor;border-radius:4px;}
.ai-panel-inner .ai-bias-neutral .ai-bias-dir,.ta-panel .ta-neutral .ta-dir,.ta-panel .ta-q.ok{color:var(--x-amber);}
/* ── dati, livelli, tabelle ── */
.ai-panel-inner :is(.ai-data-v,.ai-lv-p,.ai-data-dev),.ta-panel .ta-zp{font-family:var(--x-mono);font-size:14px;color:#fff;letter-spacing:0;}
.ai-panel-inner .ai-data-dev{color:var(--x-blue2);text-transform:none;}
.ai-panel-inner :is(.ai-lv,.ai-dt){gap:8px 18px;}
.ai-panel-inner :is(.ai-lv-n,.ai-dt-n){font-size:14.5px;color:var(--x-soft);}
.ai-panel-inner .ai-lv-k.support{color:var(--x-green);} .ai-panel-inner .ai-lv-k.resistance{color:var(--x-red);} .ai-panel-inner .ai-lv-k.pivot{color:var(--x-amber);}
.ai-panel-inner .ai-scen{gap:12px;}
.ai-panel-inner .ai-scen-c{border:1px solid var(--x-line);border-radius:8px;padding:12px 14px;background:rgba(255,255,255,.02);}
.ai-panel-inner .ai-scen-t{font-size:15px;font-weight:600;color:var(--x-amber);margin-bottom:4px;}
.ai-panel-inner .ai-scen-c .ai-sec-t{font-size:14.5px;line-height:1.65;color:var(--x-soft);}
.ta-panel .ta-grid{gap:20px;} .ta-panel .ta-zone{gap:6px 14px;}
.ta-panel .ta-zm{font-size:13.5px;color:var(--x-dim);} .ta-panel .ta-zs{color:var(--x-amber);font-size:10px;}
.ta-panel .ta-chips{gap:8px;margin-top:10px;} .ta-panel .ta-chip{font-family:var(--x-mono);font-size:12.5px;padding:4px 10px;border-color:var(--x-line);border-radius:4px;color:var(--x-soft);}
.ta-panel .ta-chip b{color:#fff;font-weight:500;}
.ta-panel .ta-table{font-family:var(--x-mono);font-size:13.5px;}
.market-table .ta-panel .ta-table th{font-size:12px;letter-spacing:.06em;color:var(--x-dim);padding:6px 10px;background:transparent;border-bottom:1px solid var(--x-line);}
.market-table .ta-panel .ta-table td{padding:9px 10px;color:var(--x-text);border-bottom:1px solid rgba(255,255,255,.06);background:transparent;}
.market-table .ta-panel .ta-table tr.poor td{color:var(--x-dim);}
.ta-panel .ta-trig{font-family:var(--x-mono);font-size:13.5px;gap:8px 24px;margin-top:10px;}
.xfai-table{width:100%;border-collapse:collapse;font-family:var(--x-mono);font-size:13.5px;}
.xfai-table th{font-size:12px;font-weight:400;letter-spacing:.06em;text-transform:uppercase;color:var(--x-dim);text-align:right;padding:6px 10px;border-bottom:1px solid var(--x-line);}
.xfai-table td{padding:6px 10px;text-align:right;color:#fff;} .xfai-table :is(th,td):first-child{text-align:left;padding-left:0;}
.xfai-table td:first-child{font-family:var(--x-body);color:var(--x-soft);}
.xfai-table .g td{font-family:var(--x-mono);font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:var(--x-blue2);padding-top:14px;}
/* ── lista (= .edu-list) ── */
.xfai-list{list-style:none;margin:0;padding:0;}
.xfai-list li{font-size:14.5px;line-height:1.65;color:var(--x-soft);padding:3px 0 3px 20px;position:relative;}
.xfai-list li:before{content:'—';position:absolute;left:0;color:var(--x-blue);}
/* ── schede dei setup opzioni ── */
.xfai-card{border:1px solid var(--x-line);border-radius:8px;padding:18px 20px;margin:16px 0 0;background:rgba(255,255,255,.02);}
.xfai-card-h{display:flex;align-items:center;gap:12px;flex-wrap:wrap;font-size:18px;font-weight:600;color:#fff;margin-bottom:12px;}
.xfai-kv{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:10px 18px;margin-bottom:14px;}
.xfai-kv>div>span{display:block;font-family:var(--x-mono);font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:var(--x-dim);}
.xfai-kv b,.xfai-kv b span{font-family:var(--x-mono);font-size:14px;font-weight:500;color:#fff;}
/* ── nota finale (= .edu-footer) ── */
.xfai-foot,.ai-panel-inner .ai-src,.ta-panel .ta-foot,.xfr-body .xfr-foot{font-family:var(--x-mono);font-size:12px;line-height:1.7;letter-spacing:.03em;color:var(--x-dim);margin:24px 0 0;padding:14px 0 0;border-top:1px solid rgba(255,255,255,.08);text-align:left;}
/* ── Elliott Wave ── */
.ews-full-analysis{background:var(--x-bg);padding:24px 26px;gap:32px;}
.ews-full-analysis .ews-story h4.ews-story-hook{font-family:'Playfair Display',Georgia,serif;font-size:22px;line-height:1.35;margin:0 0 14px;color:var(--x-text);}
.ews-full-analysis .ews-story > div{margin:0 0 14px;}
.ews-full-analysis .ews-story-fc>b,.ews-full-analysis .ews-story-ai>b{color:var(--x-amber);}
.ews-full-analysis .ews-story-fc ol{margin:8px 0 0 20px;} .ews-full-analysis .ews-story-fc li{margin:4px 0;color:var(--x-soft);font-size:14.5px;line-height:1.65;}
.ews-full-analysis .ews-story-warn{background:rgba(240,192,64,.08);border-left:3px solid var(--x-amber);border-radius:0 8px 8px 0;padding:14px 18px;}
.ews-full-analysis .ews-story > .ews-story-nt{opacity:1;font-size:14.5px;color:var(--x-soft);}
.ews-full-analysis .ews-story-ai{background:rgba(59,130,246,.15);border:0;border-left:3px solid var(--x-blue);border-radius:0 8px 8px 0;padding:14px 18px;margin-top:18px;}
.ews-full-analysis summary{font-size:12.5px;color:var(--x-blue2);letter-spacing:.04em;}
.ews-full-analysis .ews-check-lb{font-family:var(--x-body);font-size:14px;color:var(--x-text);} .ews-full-analysis .ews-check-tx{font-family:var(--x-body);font-size:13.5px;line-height:1.6;color:var(--x-soft);}
/* ── ETF Research ── */
.xfr-header{background:rgba(59,130,246,.15);border:1px solid rgba(59,130,246,.3);border-left:3px solid #3b82f6;}
.xfr-header .xfr-brand{font-size:12.5px;letter-spacing:.1em;color:#8ab8ff;} .xfr-header .xfr-badge{font-size:11px;letter-spacing:.05em;color:#9db0c6;}
.xfr-body{background:var(--x-bg);border:1px solid var(--x-line);border-top:0;padding:22px;}
.xfr-body .xfr-generate-btn{font-size:12px;letter-spacing:.12em;color:var(--x-blue2);} .xfr-body .xfr-generate-btn:hover{background:rgba(59,130,246,.15);}
.xfr-body :is(.xfr-score-label,.xfr-rec-label,.xfr-rating-label,.xfr-outlook-period){font-size:12px;letter-spacing:.05em;color:var(--x-dim);}
.xfr-body :is(.xfr-score-block,.xfr-rec-block,.xfr-case,.xfr-outlook-item){border-radius:8px;background:rgba(255,255,255,.02);}
.xfr-body :is(.xfr-score-block,.xfr-case,.xfr-outlook-item){border-color:var(--x-line);}
.xfr-body .xfr-score-val{color:#fff;} .xfr-body .xfr-rec-val{font-size:17px;}
.xfr-body .xfr-rating-grid{gap:10px;} .xfr-body .xfr-rating-row{grid-template-columns:90px 1fr 34px;} .xfr-body .xfr-rating-num{font-size:13.5px;}
.xfr-body .xfr-outlook-item{font-size:13.5px;padding:10px 12px;} .xfr-body .xfr-metrics{font-family:var(--x-mono);font-size:12.5px;line-height:1.8;color:var(--x-soft);margin-top:12px;}
.xfr-body .xfr-opinion{background:rgba(59,130,246,.15);border-left:3px solid var(--x-blue);border-radius:0 8px 8px 0;padding:14px 18px;}
.xfr-body .xfr-two-col{gap:14px;margin-top:22px;} .xfr-body .xfr-case{padding:16px;} .xfr-body .xfr-bull{border-top:2px solid var(--x-green);} .xfr-body .xfr-bear{border-top:2px solid var(--x-red);}
.xfr-body .xfr-case-title{font-size:13px;letter-spacing:.04em;color:var(--x-text);}
.xfr-body .xfr-case-item{font-family:var(--x-body);font-size:14.5px;line-height:1.6;color:var(--x-soft);padding:4px 0;}
/* le regole mobile della tabella mercati nascondevano una colonna anche negli scenari (Target) */
.market-table .ta-panel .ta-table :is(th,td){display:table-cell;}
.xfai-bar{font-family:'IBM Plex Mono','PT Mono',monospace;font-size:12.5px !important;letter-spacing:.12em !important;color:#8ab8ff !important;}
@media(max-width:700px){
  .ta-panel{max-width:calc(100vw - 24px);box-sizing:border-box;overflow-wrap:anywhere;}
  .market-table .ta-panel .ta-table,.market-table .ta-panel .ta-table tbody{display:block;}
  .market-table .ta-panel .ta-table tr{display:grid;grid-template-columns:1fr 1fr;gap:8px 14px;border:1px solid var(--x-line);border-radius:8px;padding:12px 14px;margin-bottom:10px;}
  .market-table .ta-panel .ta-table tr:first-child{display:none;}
  .market-table .ta-panel .ta-table td{display:block;border:0;padding:0;font-size:14px;overflow-wrap:normal;}
  .market-table .ta-panel .ta-table td:first-child{font-family:var(--x-body);font-size:15px;font-weight:600;color:#fff;}
  .market-table .ta-panel .ta-table td:last-child{grid-row:1;grid-column:2;text-align:right;}
  .market-table .ta-panel .ta-table td[data-l]:before{content:attr(data-l);display:block;font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:var(--x-dim);}
  .xfai,.ai-panel-inner,.ta-panel,.ews-full-analysis,.xfr-body{padding:18px 16px;}
  .ta-panel .ta-grid,.xfr-body .xfr-two-col{grid-template-columns:minmax(0,1fr);}
  .xfai-card{padding:14px;} .xfai-kv{grid-template-columns:1fr 1fr;}
  .xfai-table :is(th,td){padding-left:5px;padding-right:5px;} .xfai-table{font-size:12.5px;}
}`;
  var st = document.createElement('style');
  st.id = 'xf-ai-style';
  st.textContent = css;
  // in fondo a <body>/<head>: deve venire dopo gli stili della pagina
  function mount() { (document.body || document.head).appendChild(st); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mount); else mount();

  // ── evidenziature: rialzo verde, ribasso rosso, neutro e termini chiave ambra, numeri bianchi ──
  var L = '(?<![\\p{L}\\p{N}])', R = '(?![\\p{L}\\p{N}])';
  var UP = 'bullish|risk[- ]on|rialzist[aei]|alcistas?|быч\\p{L}+|бич\\p{L}+';
  var DN = 'bearish|risk[- ]off|ribassist[aei]|bajistas?|медвеж\\p{L}+|ведмеж\\p{L}+';
  var NT = 'neutral|neutrale|нейтральн\\p{L}+';
  var KEY = 'support|resistance|breakout|breakdown|invalidation|confluence|momentum|volatility|divergence|correlation|pullback|stop[- ]loss|take[- ]profit|'
    + 'supporto|resistenza|rottura|invalidazione|confluenza|volatilità|divergenza|correlazione|ritracciamento|'
    + 'soporte|resistencia|ruptura|volatilidad|поддержк\\p{L}+|сопротивлени\\p{L}+|підтримк\\p{L}+|волатильн\\p{L}+';
  var re = new RegExp(
    '(?<pct>(?<![\\p{L}\\p{N}.,–-])[+\\-−]\\d[\\d,]*(?:\\.\\d+)?\\s?(?:%|bps?' + R + '))'
    + '|' + L + '(?<up>' + UP + ')' + R + '|' + L + '(?<dn>' + DN + ')' + R + '|' + L + '(?<nt>' + NT + ')' + R
    + '|' + L + '(?<key>' + KEY + ')' + R
    + '|(?<num>(?<![\\p{L}\\p{N}.,])\\$?(?:\\d{1,3}(?:,\\d{3})+(?:\\.\\d+)?|\\d+\\.\\d+|\\d+,\\d{1,2}(?!\\d)|\\d+(?=\\s?(?:%|bps?' + R + ')))(?:\\s?%|\\s?bps?' + R + ')?(?![\\p{L}\\p{N}]))', 'giu');

  /** html GIÀ sicuro (testo con & < > convertiti, più eventuali tag nostri) → stesso html evidenziato. */
  function hl(html) {
    var seen = {};
    return String(html == null ? '' : html).split(/(<[^>]*>)/).map(function (p) {
      if (!p || p.charAt(0) === '<') return p;
      return p.replace(re, function (m) {
        var g = arguments[arguments.length - 1];
        if (g.pct) return '<span class="' + (/^\+/.test(m) ? 'x-up' : 'x-dn') + '">' + m + '</span>';
        if (g.up) return '<span class="x-up">' + m + '</span>';
        if (g.dn) return '<span class="x-dn">' + m + '</span>';
        if (g.nt) return '<span class="x-nt">' + m + '</span>';
        if (g.num) return '<span class="x-n">' + m + '</span>';
        var k = m.toLowerCase();                      // termine chiave: solo la prima volta in ogni paragrafo
        if (seen[k]) return m;
        seen[k] = 1;
        return '<span class="x-k">' + m + '</span>';
      });
    }).join('');
  }
  function esc(t) { return String(t == null ? '' : t).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;'); }
  function txt(t) { return hl(esc(t).replace(/\*\*(.+?)\*\*/g, '<span class="x-k">$1</span>')); }
  function box(kind, title, text) { return '<div class="xfai-' + kind + '"><span class="xfai-t">' + title + '</span>' + txt(text) + '</div>'; }

  /** Report dell'Options Interpreter: schede per coppia, quadro di mercato, rischi, nota finale. */
  function options(raw) {
    var out = [], card = null, mode = '', risk = [], foot = '', over = [];
    function close() { if (card) { out.push('<div class="xfai-card"><div class="xfai-card-h">' + card.h + '</div>' + (card.kv.length ? '<div class="xfai-kv">' + card.kv.join('') + '</div>' : '') + card.p.join('') + '</div>'); card = null; } }
    String(raw || '').split('\n').forEach(function (l0) {
      var l = l0.trim(), c = l.replace(/\*\*/g, '').trim();
      if (!c || /^[-─━_\s]+$/.test(c)) return;
      if (/^⚠/.test(c)) { foot = c; return; }
      var sec = c.match(/^[─━\-\s#]*(MARKET OVERVIEW|RISK WARNINGS?)[─━\-\s:]*(.*)$/i);
      if (sec) { close(); mode = /risk/i.test(sec[1]) ? 'risk' : 'over'; if (sec[2]) (mode === 'risk' ? risk : over).push(sec[2]); return; }
      var pr = c.match(/^\[?([A-Z0-9][A-Z0-9\/.&\- ]{1,20}?)\]?\s*(?:→|->)\s*(.+)$/);
      if (pr) {
        close(); mode = 'card';
        var put = /\bput\b/i.test(pr[2]), call = /\bcall\b/i.test(pr[2]);
        card = { h: esc(pr[1].trim()) + ' <span class="xfai-badge ' + (call ? 'x-up' : put ? 'x-dn' : 'x-nt') + '">' + esc(pr[2].replace(/[\[\]]/g, '')) + '</span>', kv: [], p: [] };
        return;
      }
      if (mode === 'risk') { risk.push(c); return; }
      if (mode === 'over') { over.push(c); return; }
      if (card) {
        var ra = c.match(/^rationale\s*:\s*(.*)$/i);
        if (ra) { if (ra[1]) card.p.push('<p class="xfai-p">' + txt(ra[1]) + '</p>'); return; }
        var parts = c.split(/\s*\|\s*/);
        if (!card.p.length && parts.every(function (x) { return /^[^:]{2,24}:\s*\S/.test(x) && x.length < 70; })) {
          parts.forEach(function (x) { var i = x.indexOf(':'); card.kv.push('<div><span>' + esc(x.slice(0, i)) + '</span><b>' + hl(esc(x.slice(i + 1).trim())) + '</b></div>'); });
          return;
        }
        card.p.push('<p class="xfai-p">' + txt(c) + '</p>'); return;
      }
      out.push('<p class="xfai-p">' + txt(c) + '</p>');
    });
    close();
    if (over.length) out.push('<div class="xfai-sec"><div class="xfai-h">🌍 Market overview</div><p class="xfai-p">' + txt(over.join(' ')) + '</p></div>');
    if (risk.length) out.push(box('tip', '⚠️ Risk warnings', risk.join(' ')));
    if (foot) out.push('<div class="xfai-foot">' + esc(foot) + '</div>');
    return out.join('');
  }

  window.XFAI = { hl: hl, esc: esc, txt: txt, box: box, options: options };
})();
