/**
 * Cloudflare Pages Function — /substack  (ADDED 2026-12-27, SEO)
 *
 * La pubblicazione Substack non ha una sitemap propria: questa pagina dà a Google i link alle lettere.
 * L'elenco viene dal feed RSS (cache 1 ora). Qualsiasi errore → resta l'elenco già scritto in substack.html.
 */
const BASE = 'https://xenosfinancewaves.substack.com/';
const MAX = 12;
const esc = t => String(t == null ? '' : t).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const NAMED = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: ' ' };
const chr = n => { try { return String.fromCodePoint(n); } catch (_) { return ''; } };
const decode = t => String(t).replace(/&(?:#x([0-9a-f]+)|#(\d+)|(amp|lt|gt|quot|apos|nbsp));/gi,
  (m, h, d, k) => h ? chr(parseInt(h, 16)) : d ? chr(+d) : NAMED[k.toLowerCase()]);

function field(item, tag) {
  const m = item.match(new RegExp(`<${tag}>\\s*(?:<!\\[CDATA\\[([\\s\\S]*?)\\]\\]>|([^<]*))\\s*</${tag}>`));
  return m ? decode(m[1] != null ? m[1] : m[2]).trim() : '';
}
export function parse(xml) {
  return String(xml).split('<item>').slice(1).map(raw => {
    const item = raw.split('<content:encoded>')[0];   // il testo dell'articolo non serve
    return { title: field(item, 'title'), text: field(item, 'description'), url: field(item, 'link'), date: new Date(field(item, 'pubDate')) };
  }).filter(p => p.title && p.url.startsWith(BASE + 'p/') && !isNaN(p.date))
    .sort((a, b) => b.date - a.date).slice(0, MAX);
}
export function cards(posts) {
  return posts.map(p => `<li class="post"><time datetime="${p.date.toISOString().slice(0, 10)}">${p.date.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' })}</time><h3><a href="${esc(p.url)}">${esc(p.title)}</a></h3><p>${esc(p.text)}</p></li>`).join('\n');
}

export async function onRequestGet(context) {
  const res = await context.next();
  try {
    if (!(res.headers.get('content-type') || '').includes('text/html')) return res;
    const r = await fetch(BASE + 'feed', { cf: { cacheTtl: 3600, cacheEverything: true }, signal: AbortSignal.timeout(2500) });
    if (!r.ok) return res;
    const posts = parse(await r.text());
    if (posts.length < 3) return res;
    return new HTMLRewriter()
      .on('#posts', { element(el) { el.setInnerContent(cards(posts), { html: true }); } })
      .transform(res);
  } catch (_) { return res; }
}
