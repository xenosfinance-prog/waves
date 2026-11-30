/**
 * Cloudflare Pages Function — /sitemap-briefs.xml  (ADDED 2026-11-30, SEO / AI search)
 * Un URL per ogni brief archiviato (/market-brief/<data>), da market-brief-archive/index.json.
 */
const SITE = 'https://xenosfinance.com';
const DATE_RE = /^\d{4}-\d{2}-\d{2}$/;

export async function onRequestGet(context) {
  let dates = [];
  try {
    const r = await context.env.ASSETS.fetch(new URL('/market-brief-archive/index.json', context.request.url));
    if (r.ok) dates = ((await r.json()).dates || []).filter(d => DATE_RE.test(d));
  } catch (_) { /* sitemap vuota */ }
  const urls = dates.map(d => `  <url><loc>${SITE}/market-brief/${d}</loc><lastmod>${d}</lastmod><priority>0.6</priority></url>`);
  const xml = `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${urls.join('\n')}\n</urlset>\n`;
  return new Response(xml, { headers: { 'content-type': 'application/xml; charset=utf-8', 'cache-control': 'public, max-age=3600' } });
}
