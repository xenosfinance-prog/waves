// ══════════════════════════════════════════════════════════════════════════
// 🎄 Decorazione natalizia (2026-12-24): filo di luci, neve leggera e auguri SOLO nella testata.
// Si spegne da sola dopo il 6 gennaio 2027. Niente librerie, niente immagini, non copre dati o clic.
// Chi ha "riduci movimento" attivo vede luci fisse e niente neve.
// ══════════════════════════════════════════════════════════════════════════
(function () {
  var FROM = new Date(2026, 11, 24), TO = new Date(2027, 0, 7), now = new Date();
  if (now < FROM || now >= TO) return;
  var TXT = { en: "Season's Greetings", it: 'Buone Feste', es: 'Felices Fiestas', ru: 'С праздниками', uk: 'Зі святами' };
  var COL = ['#f59e0b', '#ef4444', '#10b981', '#60a5fa'];
  var CSS =
    '.xh-host{position:relative!important;overflow:hidden!important}' +
    '.xh-host>*:not(.xh-deco){position:relative;z-index:1}' +
    '.xh-deco{position:absolute;inset:0;pointer-events:none;z-index:0;overflow:hidden}' +
    '.xh-deco svg{position:absolute;top:0;left:0;display:block}' +
    '.xh-b{animation:xh-glow 3.6s ease-in-out infinite}' +
    '.xh-s{position:absolute;top:-6px;border-radius:50%;background:#dbe8f7;animation:xh-fall linear infinite}' +
    '.xh-t{font-family:"Playfair Display",Georgia,serif;font-style:italic;font-size:15px;letter-spacing:.5px;' +
    'text-transform:none;color:#f3c76a;margin-top:8px;line-height:1.2}' +
    '@keyframes xh-glow{0%,100%{opacity:1}50%{opacity:.4}}' +
    '@keyframes xh-fall{to{transform:translate3d(14px,240px,0)}}' +
    '@media(max-width:768px){.xh-t{font-size:13px;margin-top:6px}}' +
    '@media(prefers-reduced-motion:reduce){.xh-b{animation:none}.xh-s{display:none}}' +
    // newsletter, substack, about: le bandierine hanno un margine negativo sotto, la scritta ci finiva sopra
    '.masthead .xf-lang.inline+.xh-t{margin-top:20px}' +
    '@media print{.xh-deco,.xh-t{display:none}}';

  function lang() {
    try { return TXT[localStorage.getItem('xenos_lang')] ? localStorage.getItem('xenos_lang') : 'en'; } catch (e) { return 'en'; }
  }
  // filo a festoni con una lampadina ogni ~1/3 di festone
  function lights(w) {
    var n = Math.max(3, Math.round(w / 190)), s = w / n, sag = w < 600 ? 9 : 15, d = 'M0 2', b = '', k = 0;
    for (var i = 0; i < n; i++) {
      d += ' Q' + (i * s + s / 2).toFixed(1) + ' ' + (2 + sag * 2) + ' ' + ((i + 1) * s).toFixed(1) + ' 2';
      for (var j = 1; j <= 3; j++, k++) {
        var t = j / 4, x = (i + t) * s, y = 2 + 4 * sag * t * (1 - t), c = COL[k % 4];
        b += '<g class="xh-b" style="animation-delay:-' + ((k * 0.9) % 3.6).toFixed(1) + 's">' +
          '<circle cx="' + x.toFixed(1) + '" cy="' + (y + 6).toFixed(1) + '" r="8" fill="' + c + '" opacity=".18"/>' +
          '<ellipse cx="' + x.toFixed(1) + '" cy="' + (y + 6).toFixed(1) + '" rx="2.6" ry="4" fill="' + c + '"/></g>' +
          '<rect x="' + (x - 1.5).toFixed(1) + '" y="' + (y - 0.5).toFixed(1) + '" width="3" height="3" fill="#4a628c"/>';
      }
    }
    return '<svg width="' + w + '" height="48" viewBox="0 0 ' + w + ' 48"><path d="' + d +
      '" fill="none" stroke="#4a628c" stroke-width="1.2"/>' + b + '</svg>';
  }
  function snow(w) {
    var n = w < 600 ? 12 : 30, h = '';
    for (var i = 0; i < n; i++) {
      var z = 1.5 + (i * 7 % 5) * 0.45, dur = 11 + (i * 5 % 9);
      h += '<i class="xh-s" style="left:' + ((i * 61.8) % 100).toFixed(1) + '%;width:' + z + 'px;height:' + z +
        'px;opacity:' + (0.25 + (i % 4) * 0.12).toFixed(2) + ';animation-duration:' + dur + 's;animation-delay:-' + (i * 3.7 % dur).toFixed(1) + 's"></i>';
    }
    return h;
  }
  function place() {
    var host = document.querySelector('.masthead .masthead-center');
    if (!host || host.querySelector('.xh-deco')) return;
    var st = document.createElement('style');
    st.textContent = CSS;
    document.head.appendChild(st);
    host.classList.add('xh-host');
    // spazio per le lampadine: non devono toccare la scritta sotto
    host.style.paddingTop = (host.clientWidth < 600 ? 28 : 36) + 'px';
    var deco = document.createElement('div');
    deco.className = 'xh-deco';
    deco.setAttribute('aria-hidden', 'true');
    host.insertBefore(deco, host.firstChild);
    var msg = document.createElement('div');
    msg.className = 'xh-t';
    msg.textContent = TXT[lang()];
    host.appendChild(msg);
    var last = 0;
    function draw() {
      var w = host.clientWidth;
      if (!w || w === last) return;
      last = w;
      deco.innerHTML = lights(w) + snow(w);
    }
    draw();
    var tm;
    window.addEventListener('resize', function () { clearTimeout(tm); tm = setTimeout(draw, 200); });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', place);
  else place();
})();
