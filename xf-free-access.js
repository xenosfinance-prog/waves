/* 2026-11-02 — Accesso gratuito ai tool AI (email autorizzate).
   2026-12-02 — PREMIUM ELIMINATO: l'AI è gratis per tutti. xfFreeOk() ora dice
   sempre sì e le chiamate "gemini-free-chat" non vanno più al Worker (che
   accettava solo le email in whitelist) ma a /api/ai-free (Pages Function:
   Gemini gratis + Groq di riserva, 5 analisi al giorno per strumento).
   L'admin resta su Claude come prima (le sue chiamate non sono di tipo
   gemini-free-chat). Il vecchio controllo SHA-256 resta sotto, non più usato. */
(function () {
  var ALLOWED_SHA256 = ['953104220512b23e35d38fb51180a4b886c7c75043f9ab345c26969b38d9ee8a',
                        '00f04c8851bf769221641c4e3a5e7a4839ea6aa10e8b6c4fa9b0ccb1feeec840'];   // 2026-12-01

  function sha256(str) {
    function r(n, x) { return (x >>> n) | (x << (32 - n)); }
    var K = [], H = [], i, j, p = 2, b, w = [];
    for (var c = 0; c < 64; p++) {
      for (b = 2; b * b <= p; b++) if (p % b === 0) break;
      if (b * b > p) { if (c < 8) H[c] = (Math.pow(p, 1 / 2) * 4294967296) | 0; K[c++] = (Math.pow(p, 1 / 3) * 4294967296) | 0; }
    }
    var s = unescape(encodeURIComponent(str)), l = s.length * 8, m = [];
    for (i = 0; i < s.length; i++) m[i >> 2] |= s.charCodeAt(i) << (24 - (i % 4) * 8);
    m[l >> 5] |= 0x80 << (24 - l % 32);
    m[(((l + 64) >> 9) << 4) + 15] = l;
    for (i = 0; i < m.length; i += 16) {
      var a = H.slice(0);
      for (j = 0; j < 64; j++) {
        if (j < 16) w[j] = m[i + j] | 0;
        else {
          var x = w[j - 15], y = w[j - 2];
          w[j] = (w[j - 16] + (r(7, x) ^ r(18, x) ^ (x >>> 3)) + w[j - 7] + (r(17, y) ^ r(19, y) ^ (y >>> 10))) | 0;
        }
        var t1 = (a[7] + (r(6, a[4]) ^ r(11, a[4]) ^ r(25, a[4])) + ((a[4] & a[5]) ^ (~a[4] & a[6])) + K[j] + w[j]) | 0;
        var t2 = ((r(2, a[0]) ^ r(13, a[0]) ^ r(22, a[0])) + ((a[0] & a[1]) ^ (a[0] & a[2]) ^ (a[1] & a[2]))) | 0;
        a = [(t1 + t2) | 0].concat(a);
        a[4] = (a[4] + t1) | 0;
        a.pop();
      }
      for (j = 0; j < 8; j++) H[j] = (H[j] + a[j]) | 0;
    }
    var out = '';
    for (i = 0; i < 8; i++) out += ('00000000' + (H[i] >>> 0).toString(16)).slice(-8);
    return out;
  }

  window.xfWhitelisted = function (e) {
    var v = String(e || '').trim().toLowerCase();
    return !!v && ALLOWED_SHA256.indexOf(sha256(v)) >= 0;
  };
  window.xfFreeOk = function () { return true; };   // 2026-12-02: AI gratis per tutti

  // Chiamate AI gratuite → /api/ai-free (stessa forma di richiesta e risposta)
  var FREE_AI_URL = '/api/ai-free';
  var _fetch = window.fetch;
  if (_fetch && !window.__xfFreeAiPatched) {
    window.__xfFreeAiPatched = true;
    window.fetch = function (input, init) {
      try {
        var b = init && typeof init.body === 'string' ? init.body : '';
        if (b && b.indexOf('gemini-free-chat') !== -1 && /"type"\s*:\s*"gemini-free-chat"/.test(b)) {
          var opts = {};
          for (var k in init) opts[k] = init[k];
          opts.method = 'POST';
          opts.headers = { 'Content-Type': 'application/json' };
          return _fetch.call(window, FREE_AI_URL, opts);
        }
      } catch (_) {}
      return _fetch.apply(window, arguments);
    };
  }
})();
