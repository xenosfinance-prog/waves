// ─────────────────────────────────────────────────────────────────────────────
// Market status (2026-12-29): borse principali e futures sul petrolio, aperte o chiuse, con il conto alla rovescia,
// festività e chiusure anticipate dei prossimi giorni. Tutto calcolato qui: nessun servizio esterno.
// Date pubblicate dalle borse fino al 31 dicembre 2027; la stessa tabella è nel bot (market_hours.py).
// Dopo LAST la barra non si mostra: meglio niente che un orario sbagliato.
// ─────────────────────────────────────────────────────────────────────────────
(function () {
  'use strict';
  var LAST = '2027-12-31';
  function set(s) { var o = {}; s.split(' ').forEach(function (d) { if (d) o[d] = 1; }); return o; }
  var M = [
    { id: 'ny', tz: 'America/New_York', s: [[570, 960]], early: { '2027-11-26': 780 },
      closed: set('2027-01-01 2027-01-18 2027-02-15 2027-03-26 2027-05-31 2027-06-18 2027-07-05 2027-09-06 2027-11-25 2027-12-24') },
    { id: 'lon', tz: 'Europe/London', s: [[480, 990]], early: { '2026-12-31': 750, '2027-12-24': 750, '2027-12-31': 750 },
      closed: set('2026-12-28 2027-01-01 2027-03-26 2027-03-29 2027-05-03 2027-05-31 2027-08-30 2027-12-27 2027-12-28') },
    { id: 'fra', tz: 'Europe/Berlin', s: [[540, 1050]], early: { '2026-12-30': 840, '2027-12-30': 840 },
      closed: set('2026-12-31 2027-01-01 2027-03-26 2027-03-29 2027-12-24 2027-12-31') },
    { id: 'tyo', tz: 'Asia/Tokyo', s: [[540, 690], [750, 930]], early: {},
      closed: set('2026-12-31 2027-01-01 2027-01-11 2027-02-11 2027-02-23 2027-03-22 2027-04-29 2027-05-03 2027-05-04 2027-05-05 ' +
        '2027-07-19 2027-08-11 2027-09-20 2027-09-23 2027-10-11 2027-11-03 2027-11-23 2027-12-31') },
    // petrolio (NYMEX): la seduta comincia alle 17:00 di Chicago del giorno prima e finisce alle 16:00
    { id: 'oil', tz: 'America/Chicago', s: [[-420, 960]], early: {}, closed: set('2027-01-01 2027-03-26 2027-12-24'),
      short: set('2027-01-18 2027-02-15 2027-05-31 2027-06-18 2027-07-05 2027-09-06 2027-11-25 2027-11-26') }
  ];
  var T = {
    en: { title: 'Market status', ny: 'New York', lon: 'London', fra: 'Frankfurt', tyo: 'Tokyo', oil: 'Oil futures', open: 'Open', closed: 'Closed',
      hol: 'Holiday hours', closes: 'closes in', opens: 'opens in', d: 'd', h: 'h', m: 'm', shut: 'closed', early: 'closes at', short: 'holiday hours', local: 'local time' },
    it: { title: 'Stato dei mercati', ny: 'New York', lon: 'Londra', fra: 'Francoforte', tyo: 'Tokyo', oil: 'Futures petrolio', open: 'Aperta', closed: 'Chiusa', openM: 'Aperti', closedM: 'Chiusi',
      hol: 'Orario festivo', closes: 'chiude tra', opens: 'apre tra', closesM: 'chiudono tra', opensM: 'aprono tra', d: 'g', h: 'h', m: 'm', shut: 'chiusura', early: 'chiude alle', short: 'orario festivo', local: 'ora locale' },
    es: { title: 'Estado de los mercados', ny: 'Nueva York', lon: 'Londres', fra: 'Fráncfort', tyo: 'Tokio', oil: 'Futuros del petróleo', open: 'Abierta', closed: 'Cerrada', openM: 'Abiertos', closedM: 'Cerrados',
      hol: 'Horario festivo', closes: 'cierra en', opens: 'abre en', closesM: 'cierran en', opensM: 'abren en', d: 'd', h: 'h', m: 'm', shut: 'cierre', early: 'cierra a las', short: 'horario festivo', local: 'hora local' },
    ru: { title: 'Статус рынков', ny: 'Нью-Йорк', lon: 'Лондон', fra: 'Франкфурт', tyo: 'Токио', oil: 'Фьючерсы на нефть', open: 'Открыто', closed: 'Закрыто',
      hol: 'Праздничный режим', closes: 'закрытие через', opens: 'открытие через', d: 'д', h: 'ч', m: 'мин', shut: 'закрыто', early: 'закрытие в', short: 'праздничный режим', local: 'местное время' },
    uk: { title: 'Статус ринків', ny: 'Нью-Йорк', lon: 'Лондон', fra: 'Франкфурт', tyo: 'Токіо', oil: "Ф'ючерси на нафту", open: 'Відкрито', closed: 'Закрито',
      hol: 'Святковий режим', closes: 'закриття через', opens: 'відкриття через', d: 'д', h: 'год', m: 'хв', shut: 'закрито', early: 'закриття о', short: 'святковий режим', local: 'місцевий час' }
  };
  function lang() { var l = 'en'; try { l = localStorage.getItem('xenos_lang') || 'en'; } catch (e) {} return T[l] ? l : 'en'; }

  var fmt = {};
  function local(ms, tz) {                       // orologio locale letto come se fosse UTC
    var f = fmt[tz] || (fmt[tz] = new Intl.DateTimeFormat('en-US', { timeZone: tz, hourCycle: 'h23', year: 'numeric', month: 'numeric', day: 'numeric', hour: 'numeric', minute: 'numeric', second: 'numeric' }));
    var p = {}; f.formatToParts(new Date(ms)).forEach(function (x) { p[x.type] = +x.value; });
    return Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute, p.second);
  }
  function toUtc(wall, tz) { var g = wall - (local(wall, tz) - wall); return wall - (local(g, tz) - g); }
  var DAY = 864e5, MIN = 6e4;
  function iso(d) { return new Date(d).toISOString().slice(0, 10); }
  function trades(m, d) { var w = new Date(d).getUTCDay(); return w > 0 && w < 6 && !m.closed[iso(d)]; }

  // {state: open|closed|holiday, next: ms UTC del prossimo cambio, oppure 0}
  function status(m, now) {
    now = Math.floor(now / 1000) * 1000;
    var d0 = Math.floor(local(now, m.tz) / DAY) * DAY;
    for (var i = 0; i < 12; i++) {
      var d = d0 + i * DAY, k = iso(d);
      if (k > LAST) return { state: 'closed', next: 0 };
      if (!trades(m, d)) continue;
      for (var j = 0; j < m.s.length; j++) {
        var end = m.early[k] ? Math.min(m.early[k], m.s[j][1]) : m.s[j][1];
        if (m.s[j][0] >= end) continue;
        var a = toUtc(d + m.s[j][0] * MIN, m.tz), b = toUtc(d + end * MIN, m.tz);
        if (now >= b) continue;
        if (now >= a) return m.short && m.short[k] ? { state: 'holiday', next: 0 } : { state: 'open', next: b };
        return { state: 'closed', next: a };
      }
    }
    return { state: 'closed', next: 0 };
  }
  function left(ms, t) {
    var n = Math.max(1, Math.ceil(ms / MIN)), d = Math.floor(n / 1440), h = Math.floor(n % 1440 / 60), m = n % 60;
    return d ? d + t.d + ' ' + h + t.h : h ? h + t.h + ' ' + m + t.m : m + t.m;
  }
  function hm(n) { return Math.floor(n / 60) + ':' + ('0' + n % 60).slice(-2); }
  // giorni particolari nei prossimi 4 giorni (data di New York)
  function notices(now, l) {
    var t = T[l], out = [], d0 = Math.floor(local(now, 'America/New_York') / DAY) * DAY;
    for (var i = 0; i < 4; i++) {
      var d = d0 + i * DAY, k = iso(d), w = new Date(d).getUTCDay(); if (w === 0 || w === 6 || k > LAST) continue;
      var shut = M.filter(function (m) { return m.closed[k]; }).map(function (m) { return t[m.id]; }), b = [];
      if (shut.length) b.push(shut.join(', ') + ': ' + t.shut);
      M.forEach(function (m) {
        if (m.early[k]) b.push(t[m.id] + ' ' + t.early + ' ' + hm(m.early[k]) + ' (' + t.local + ')');
        if (m.short && m.short[k]) b.push(t[m.id] + ': ' + t.short);
      });
      if (b.length) out.push([new Date(d).toLocaleDateString(l === 'en' ? 'en-GB' : l, { weekday: 'short', day: 'numeric', month: 'short', timeZone: 'UTC' }), b.join(' · ')]);
    }
    return out;
  }
  if (typeof module !== 'undefined' && module.exports) { module.exports = { M: M, status: status, notices: notices }; return; }

  var CSS = '.xms{background:var(--bg,#0b1220);border-bottom:1px solid var(--border,#1e2a40);font-size:12px;line-height:1.4;color:var(--muted,#8fa3bf)}' +
    '.xms-row{display:flex;justify-content:center;flex-wrap:wrap;gap:4px 26px;padding:8px 16px;margin:0;list-style:none}' +
    '.xms-row li{display:flex;align-items:center;gap:7px;white-space:nowrap}' +
    '.xms-row b{color:var(--ink,#e8eef7);font-weight:600}' +
    '.xms-dot{width:8px;height:8px;border-radius:50%;border:1.5px solid #7f93b0;flex:none}' +
    '.xms-open .xms-dot{background:#34d399;border-color:#34d399}.xms-open .xms-st{color:#34d399}' +
    '.xms-holiday .xms-dot{background:#f59e0b;border-color:#f59e0b}.xms-holiday .xms-st{color:#f59e0b}' +
    '.xms-note{text-align:center;padding:0 16px 8px}.xms-note span{display:inline-block;margin:0 10px}.xms-note b{color:#f3c76a;font-weight:600}' +
    '@media(max-width:768px){.xms-row{display:grid;grid-template-columns:1fr;gap:5px;padding:9px 16px}.xms-row li{justify-content:flex-start}' +
    '.xms-row .xms-in{margin-left:auto}.xms-note{text-align:left}.xms-note span{display:block;margin:2px 0}}';

  function draw(box) {
    var now = Date.now(), l = lang(), t = T[l];
    if (iso(local(now, 'America/New_York')) > LAST) { box.hidden = true; return; }
    box.setAttribute('aria-label', t.title);
    var li = M.map(function (m) {
      var s = status(m, now), pl = m.id === 'oil';
      var st = s.state === 'holiday' ? t.hol : (pl && t[s.state + 'M']) || t[s.state];
      var w = s.state === 'open' ? 'closes' : 'opens';
      return '<li class="xms-' + s.state + '"><i class="xms-dot"></i><b>' + t[m.id] + '</b><span class="xms-st">' + st + '</span>' +
        (s.next ? '<span class="xms-in">' + ((pl && t[w + 'M']) || t[w]) + ' ' + left(s.next - now, t) + '</span>' : '') + '</li>';
    }).join('');
    var n = notices(now, l).map(function (x) { return '<span><b>' + x[0] + '</b> ' + x[1] + '</span>'; }).join('');
    var h = '<ul class="xms-row">' + li + '</ul>' + (n ? '<div class="xms-note">' + n + '</div>' : '');
    if (box._h !== h) { box._h = h; box.innerHTML = h; }
  }
  function start() {
    var bar = document.querySelector('.ticker-bar'); if (!bar || document.querySelector('.xms')) return;
    var st = document.createElement('style'); st.textContent = CSS; document.head.appendChild(st);
    var box = document.createElement('section'); box.className = 'xms notranslate'; box.setAttribute('data-no-xft', '');
    bar.parentNode.insertBefore(box, bar.nextSibling);
    try { draw(box); } catch (e) { box.remove(); return; }
    setInterval(function () { draw(box); }, 5000);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
