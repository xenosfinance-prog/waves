/* 2026-12-03 — XenosFinance: battito di presenza (utenti online adesso).
   Id anonimo nel browser, pagina, lingua, mobile/desktop, sito di provenienza. Nessun dato personale.
   Ogni 60 s solo mentre la scheda è visibile. Le visite dell'admin non vengono contate. */
(function () {
  try {
    /* 2026-12-06: l'indirizzo tecnico di Cloudflare (copia del sito) porta su xenosfinance.com;
       anteprime delle PR (*.waves-2qc.pages.dev) e localhost non vengono contate nelle statistiche */
    var host = location.hostname;
    if (host === 'waves-2qc.pages.dev') {
      location.replace('https://xenosfinance.com' + location.pathname + location.search + location.hash);
      return;
    }
    if (!/(^|\.)xenosfinance\.com$/.test(host)) return;
    /* 2026-12-22: pagine dentro un riquadro (es. /technical-summary?embed=1 nella Dashboard) non contano:
       mandavano un secondo battito e gonfiavano le pagine viste (Dashboard/Technical Summary +1 al minuto ciascuna) */
    if (window.top !== window.self) return;
    if (window.__xfPresenceOn) return;
    window.__xfPresenceOn = true;
    if (navigator.webdriver) return;
    var ls = window.localStorage;
    if (/[?&]xf_noping=1/.test(location.search)) ls.setItem('xf_noping', '1');
    if (ls.getItem('xf_noping') === '1') return;
    if (String(ls.getItem('xenos_premium_code') || '').indexOf('xf-admin-') === 0) return;
    var v = ls.getItem('xf_vid');
    if (!v) {
      v = 'v' + Math.random().toString(36).slice(2, 12) + Date.now().toString(36);
      ls.setItem('xf_vid', v);
    }
    var ref = '';
    try { if (document.referrer) { var h = new URL(document.referrer).hostname.replace(/^www\./, ''); if (h && h.indexOf('xenosfinance.com') < 0) ref = h; } } catch (e) {}
    /* 2026-12-26: ChatGPT e altre app spesso non passano la provenienza, ma la scrivono nel link (utm_source=chatgpt.com) */
    if (!ref) { var um = /[?&]utm_source=([A-Za-z0-9._-]{2,40})(?:&|$)/.exec(location.search); if (um) ref = um[1].toLowerCase().replace(/^www\./, ''); }
    if (/[?&]src=tg\b/.test(location.search)) ref = 'telegram channel';   /* 2026-12-05: pulsanti dei post brevi del canale */
    var URL_P = 'https://waves-production-ddbf.up.railway.app/presence';
    var payload = function () {
      return JSON.stringify({ v: v, p: location.pathname.replace(/\.html$/, '') || '/', l: (navigator.language || '').slice(0, 5),
                              m: /Mobi|Android|iPhone/i.test(navigator.userAgent) ? 1 : 0, r: ref });
    };
    var ping = function () {
      if (document.visibilityState === 'hidden') return;
      try { fetch(URL_P, { method: 'POST', body: payload(), headers: { 'Content-Type': 'text/plain' }, keepalive: true, mode: 'cors' }).catch(function () {}); } catch (e) {}
      ref = '';
    };
    ping();
    setInterval(ping, 60000);
    document.addEventListener('visibilitychange', function () { if (document.visibilityState === 'visible') ping(); });
  } catch (e) {}
})();
