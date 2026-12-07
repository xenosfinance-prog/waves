// ══════════════════════════════════════════════════════════════════════════
// 📲 Banner canale Telegram (2026-10-27) — Market Brief, pagine Analisi, Elliott Wave.
// Inglese di base, italiano se la lingua scelta sul sito (localStorage 'xenos_lang')
// è IT. Posizione: sopra la nota legale delle pagine Analisi (.disc), sotto il testo
// del Market Brief (section.ai-section), sopra il piè di pagina di Elliott Wave.
// ══════════════════════════════════════════════════════════════════════════
(function () {
  var URL = 'https://t.me/xenoswavefinance';
  var TXT = {
    en: { t1: 'XenosWave Finance on Telegram',
          t2: 'Elliott Wave setups, MKO signals and the Market Brief in real time — before they reach the site.',
          bt: 'Join the channel →' },
    it: { t1: 'XenosWave Finance su Telegram',
          t2: 'Setup Elliott Wave, segnali MKO e Market Brief in tempo reale — prima che arrivino sul sito.',
          bt: 'Unisciti al canale →' }
  };
  var CSS =
    '.xtg{margin:28px 0;border:1px solid #355281;border-left:3px solid #229ED9;' +
    'background:linear-gradient(90deg,rgba(34,158,217,.10),rgba(30,49,73,.6));border-radius:6px;' +
    'padding:16px 18px;display:flex;align-items:center;gap:16px;flex-wrap:wrap;box-sizing:border-box}' +
    '.xtg .xtg-ic{width:40px;height:40px;border-radius:50%;background:#229ED9;color:#fff;display:flex;' +
    'align-items:center;justify-content:center;flex:none}' +
    '.xtg .xtg-tx{flex:1;min-width:220px}' +
    '.xtg .xtg-t1{font-family:"IBM Plex Mono",monospace;font-size:13px;letter-spacing:.06em;' +
    'text-transform:uppercase;color:#edf2f8;font-weight:600}' +
    '.xtg .xtg-t2{font-family:"Inter",system-ui,sans-serif;font-size:15px;color:#c8d7e6;margin-top:4px;line-height:1.45}' +
    '.xtg .xtg-bt{font-family:"IBM Plex Mono",monospace;font-size:13px;font-weight:600;color:#fff !important;' +
    'background:#229ED9;padding:10px 16px;border-radius:4px;text-decoration:none !important;white-space:nowrap}' +
    '.xtg .xtg-bt:hover{background:#1c8cc2}' +
    '@media(max-width:560px){.xtg .xtg-bt{width:100%;text-align:center;box-sizing:border-box}}';
  var PLANE = '<svg viewBox="0 0 24 24" width="22" height="22" fill="currentColor" aria-hidden="true">' +
    '<path d="M9.8 15.6 9.6 19c.4 0 .6-.2.8-.4l1.9-1.8 4 2.9c.7.4 1.3.2 1.5-.7l2.7-12.6c.3-1.1-.4-1.6-1.1-1.3' +
    'L3.6 10.9c-1.1.4-1.1 1-.2 1.3l4.1 1.3 9.5-6c.4-.3.9-.1.6.2"/></svg>';

  function lang() {
    try { return localStorage.getItem('xenos_lang') === 'it' ? 'it' : 'en'; } catch (e) { return 'en'; }
  }
  function build() {
    var t = TXT[lang()];
    var d = document.createElement('div');
    d.className = 'xtg';
    d.id = 'xf-tg-banner';
    d.innerHTML = '<div class="xtg-ic">' + PLANE + '</div><div class="xtg-tx"><div class="xtg-t1"></div>' +
      '<div class="xtg-t2"></div></div><a class="xtg-bt" target="_blank" rel="noopener"></a>';
    d.querySelector('.xtg-t1').textContent = t.t1;
    d.querySelector('.xtg-t2').textContent = t.t2;
    var a = d.querySelector('.xtg-bt');
    a.href = URL;
    a.textContent = t.bt;
    return d;
  }
  function place() {
    if (document.getElementById('xf-tg-banner')) return;
    var s = document.createElement('style');
    s.textContent = CSS;
    document.head.appendChild(s);
    var el;
    if ((el = document.querySelector('main .disc'))) { el.parentNode.insertBefore(build(), el); return; }
    if ((el = document.querySelector('section.ai-section'))) { el.parentNode.insertBefore(build(), el.nextSibling); return; }
    if ((el = document.querySelector('.page-footer'))) {
      // pagine a tutta larghezza (Elliott Wave): banner centrato con margini laterali
      var d = build();
      d.style.cssText = 'max-width:1200px;width:calc(100% - 32px);margin:28px auto;';
      el.parentNode.insertBefore(d, el);
      return;
    }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', place);
  else place();
})();

/* ══════════════════════════════════════════════════════════════════════════
   2026-12-07: più iscritti al canale dal sito, gratis.
   1) invito compatto DENTRO le pagine più viste: Analisi (dopo supporti/resistenze, prima di "Momentum")
      e articoli del Blog (dopo il 3° paragrafo);
   2) barra fissa in basso su mobile, dopo un terzo di pagina; chiudibile (non torna per 7 giorni).
   ══════════════════════════════════════════════════════════════════════════ */
(function () {
  var URL = 'https://t.me/xenoswavefinance';
  var HIDE_KEY = 'xtg_bar_hide_until';
  var T = {
    en: { in1: 'Get our analysis before it reaches the site', in2: 'Live alerts, Elliott Wave setups and market flashes — free on Telegram.',
          bt: 'Join free →', bar: 'Free market alerts on Telegram', bbt: 'Join' },
    it: { in1: 'Le nostre analisi prima che arrivino sul sito', in2: 'Alert in tempo reale, setup Elliott Wave e flash di mercato — gratis su Telegram.',
          bt: 'Entra gratis →', bar: 'Alert di mercato gratis su Telegram', bbt: 'Entra' }
  };
  function lang() { try { return localStorage.getItem('xenos_lang') === 'it' ? 'it' : 'en'; } catch (e) { return 'en'; } }
  var CSS =
    '.xtg-in{margin:22px 0;padding:12px 14px;border:1px dashed #2f5d86;border-radius:6px;background:rgba(34,158,217,.07);' +
    'display:flex;align-items:center;gap:12px;flex-wrap:wrap;box-sizing:border-box}' +
    '.xtg-in .a{flex:1;min-width:200px;font-family:"Inter",system-ui,sans-serif}' +
    '.xtg-in b{display:block;color:#edf2f8;font-size:14px}.xtg-in span{color:#a9bdd2;font-size:13px;line-height:1.45}' +
    '.xtg-in a.b{font-family:"IBM Plex Mono",monospace;font-size:12px;font-weight:600;color:#fff !important;background:#229ED9;' +
    'padding:8px 14px;border-radius:4px;text-decoration:none !important;white-space:nowrap}' +
    '.xtg-bar{position:fixed;left:8px;right:8px;bottom:8px;z-index:9999;display:flex;align-items:center;gap:10px;' +
    'background:#12263d;border:1px solid #229ED9;border-radius:8px;padding:9px 10px;box-shadow:0 6px 24px rgba(0,0,0,.45);' +
    'font-family:"Inter",system-ui,sans-serif;transform:translateY(140%);transition:transform .35s ease}' +
    '.xtg-bar.on{transform:none}.xtg-bar .t{flex:1;color:#edf2f8;font-size:13px}' +
    '.xtg-bar a{color:#fff !important;background:#229ED9;border-radius:4px;padding:7px 12px;font-size:13px;font-weight:600;text-decoration:none !important}' +
    '.xtg-bar button{background:none;border:0;color:#8a9bb5;font-size:20px;line-height:1;padding:0 4px;cursor:pointer}';
  function css() { if (document.getElementById('xtg-css2')) return; var s = document.createElement('style'); s.id = 'xtg-css2'; s.textContent = CSS; document.head.appendChild(s); }
  function inline() {
    var t = T[lang()], d = document.createElement('div');
    d.className = 'xtg-in';
    d.innerHTML = '<div class="a"><b></b><span></span></div><a class="b" target="_blank" rel="noopener"></a>';
    d.querySelector('b').textContent = t.in1;
    d.querySelector('span').textContent = t.in2;
    var a = d.querySelector('a.b'); a.href = URL; a.textContent = t.bt;
    return d;
  }
  function placeAnalysis() {
    var hs = document.querySelectorAll('main h2');
    for (var i = 0; i < hs.length; i++) {
      if (/^(Momentum|Structure)/.test((hs[i].textContent || '').trim())) { hs[i].parentNode.insertBefore(inline(), hs[i]); return; }
    }
  }
  function placeBlog(body) {
    if (!body || body.querySelector('.xtg-in') || body.querySelector('.loading')) return;
    var ps = body.querySelectorAll('p');
    if (ps.length < 4) return;
    ps[2].parentNode.insertBefore(inline(), ps[2].nextSibling);
  }
  function bar() {
    if (window.innerWidth > 760) return;
    try { if (Date.now() < +(localStorage.getItem(HIDE_KEY) || 0)) return; } catch (e) {}
    var t = T[lang()], b = document.createElement('div');
    b.className = 'xtg-bar';
    b.innerHTML = '<span class="t"></span><a target="_blank" rel="noopener"></a><button aria-label="Close">×</button>';
    b.querySelector('.t').textContent = '✈ ' + t.bar;
    var a = b.querySelector('a'); a.href = URL; a.textContent = t.bbt;
    function hide() { b.classList.remove('on'); try { localStorage.setItem(HIDE_KEY, String(Date.now() + 7 * 864e5)); } catch (e) {} }
    b.querySelector('button').onclick = hide;
    a.addEventListener('click', hide);
    document.body.appendChild(b);
    function onScroll() {
      var h = document.documentElement.scrollHeight - window.innerHeight;
      if (h > 0 && window.scrollY / h > 0.33) { b.classList.add('on'); window.removeEventListener('scroll', onScroll); }
    }
    window.addEventListener('scroll', onScroll, { passive: true });
  }
  function init() {
    css();
    if (/^\/analysis\/./.test(location.pathname)) placeAnalysis();
    var body = document.getElementById('artBody');
    if (body) { placeBlog(body); new MutationObserver(function () { placeBlog(body); }).observe(body, { childList: true }); }
    bar();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();

/* 2026-12-03: presenza utenti online (vedi /xf-presence.js) */
(function(){try{if(window.__xfPresenceLoad)return;window.__xfPresenceLoad=1;var s=document.createElement("script");s.src="/xf-presence.js";s.defer=true;(document.head||document.documentElement).appendChild(s);}catch(e){}})();
