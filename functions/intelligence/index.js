/**
 * Cloudflare Pages Function — /intelligence/  (ADDED 2026-12-21, SEO)
 *
 * Search Console: 399 impressioni in posizione 9 e zero clic. Gli eventi venivano caricati solo dal
 * browser (feed.json), quindi nell'HTML non c'era nessuna notizia, e il titolo non diceva cosa si trova.
 * Qui gli stessi eventi pubblicati finiscono già nell'HTML; lo script della pagina poi li aggiorna come
 * prima. Titolo con la data e descrizione dall'ultimo evento vero. Qualsiasi errore → pagina originale.
 */
const MAX = 15;
const esc = t => String(t == null ? '' : t).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const utc = ts => new Date(ts).toISOString().slice(0, 16).replace('T', ' ') + ' UTC';

export function meta(events, now = new Date()) {
  const day = now.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' });
  const title = `Geopolitical News Today, ${day}: Oil, Gold & Market Impact`;
  const tail = 'Wars, central banks and energy shocks, and the markets they move.';
  const last = events[0] && now - Date.parse(events[0].ts) < 48 * 3600e3 ? String(events[0].title || '').trim() : '';
  const desc = last && last.length + tail.length + 10 <= 158 ? `Latest: ${last.replace(/[.\s]+$/, '')}. ${tail}`
    : `Geopolitical and macro events checked across independent sources. ${tail}`;
  return { title, desc };
}
export function cards(events) {
  return events.slice(0, MAX).map(e => `<div class="ev"><div class="ev-h"><div class="ev-t">${esc(e.title)}</div><div class="ev-time">${esc(utc(e.ts))}</div></div>
    <div class="ev-place">${esc(e.place)} · ${esc((e.assets || []).join(', '))}</div>
    <p style="white-space:pre-line">${esc(e.body)}</p>${e.market ? `<p class="mkt">${esc(e.market)}</p>` : ''}</div>`).join('');
}
class Attr { constructor(v) { this.v = v; } element(el) { el.setAttribute('content', this.v); } }
class Text { constructor(v, html = false) { this.v = v; this.html = html; } element(el) { el.setInnerContent(this.v, { html: this.html }); } }

export async function onRequestGet(context) {
  const res = await context.next();
  try {
    if (!(res.headers.get('content-type') || '').includes('text/html')) return res;
    const r = await context.env.ASSETS.fetch(new URL('/intelligence/feed.json', context.request.url));
    if (!r.ok) return res;
    const feed = await r.json();
    const ev = (Array.isArray(feed) ? feed : []).filter(e => e && e.published && !isNaN(Date.parse(e.ts)))
      .sort((a, b) => Date.parse(b.ts) - Date.parse(a.ts));
    if (!ev.length) return res;
    const { title, desc } = meta(ev);
    return new HTMLRewriter()
      .on('title', new Text(title))
      .on('meta[name="description"]', new Attr(desc))
      .on('meta[property="og:title"]', new Attr(title))
      .on('meta[property="og:description"]', new Attr(desc))
      .on('meta[name="twitter:title"]', new Attr(title))
      .on('meta[name="twitter:description"]', new Attr(desc))
      .on('#list', new Text(cards(ev), true))
      .transform(res);
  } catch (_) { return res; }
}
