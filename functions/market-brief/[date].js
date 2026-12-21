/**
 * Cloudflare Pages Function — /market-brief/<YYYY-MM-DD>  (ADDED 2026-11-30, SEO / AI search)
 * Brief di un giorno preciso, dall'archivio market-brief-archive/<data>.html
 * (salvato da .github/workflows/brief-archive.yml). Stesso menu e stessi script
 * della pagina /market-brief, con titolo, H1 e canonical del giorno.
 */
import {
  SITE, DATE_RE, dateLabel, briefTitle, archiveDates, archiveLinks,
  NAV_HTML, NAV_CSS, NAV_JS, SetAttr, SetTitle, HeadTags, ToH1, SetInner, AppendHtml,
} from './index.js';

export async function onRequestGet(context) {
  const iso = String(context.params.date || '');
  // 2026-11-30: solo le date in archivio; le altre sono 404 veri (senza questo controllo il fallback
  // del sito restituiva la home con il titolo del brief → contenuto duplicato / soft 404)
  const dates = await archiveDates(context);
  const notFound = () => new Response('Brief not found', { status: 404, headers: { 'content-type': 'text/plain; charset=utf-8' } });
  if (!DATE_RE.test(iso) || !dates.includes(iso)) return notFound();
  let src;
  try {
    src = await context.env.ASSETS.fetch(new URL(`/market-brief-archive/${iso}`, context.request.url));
  } catch (_) { return notFound(); }
  if (!src.ok || !(src.headers.get('content-type') || '').includes('text/html')) return notFound();

  const label = dateLabel(iso);
  // 2026-12-16 SEO: le ricerche che portano qui sono "market news december 4 2026", "global markets
  // december 8 2026", "overnight markets…" (Bing: posizione 1-5 ma quasi zero clic con il titolo uguale per
  // tutti i giorni). Titolo con la data per esteso e le parole cercate; descrizione dal riassunto VERO del
  // giorno (primo paragrafo del brief), non una frase uguale per ogni data.
  const longDate = new Date(iso + 'T12:00:00Z').toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric', timeZone: 'UTC' });
  const t1 = `Market News ${longDate}: Stocks, Oil, Gold, Crypto | XenosFinance`;
  const title = t1.length <= 70 ? t1 : `Market News ${longDate}: Stocks, Oil, Gold, Crypto`;
  const url = `${SITE}/market-brief/${iso}`;
  let html = '';
  try { html = await src.text(); } catch (_) { return notFound(); }
  const plain = t => String(t || '').replace(/<[^>]+>/g, ' ').replace(/&amp;/g, '&').replace(/&#39;|&rsquo;/g, "'")
    .replace(/&quot;/g, '"').replace(/&[a-z#0-9]+;/gi, ' ').replace(/\s+/g, ' ').trim();
  const m = html.match(/class="brief-p"[^>]*>([\s\S]*?)<\/(?:p|div)>/);
  let summary = m ? plain(m[1]) : '';
  const budget = 158 - longDate.length - 2;          // descrizione totale ≤ 160 caratteri, parole intere
  if (summary) {
    let cut = '';
    for (const sent of summary.split(/(?<=[.!?])\s+/)) {
      if ((cut + ' ' + sent).trim().length > budget) break;
      cut = (cut + ' ' + sent).trim();
    }
    summary = cut || summary.slice(0, budget - 1).replace(/\s+\S*$/, '').replace(/[,;:]$/, '') + '…';
  }
  const desc = summary
    ? `${longDate}: ${summary}`
    : `What moved markets on ${longDate} in the US, Europe and Asia: stocks, bonds, forex, gold, oil and crypto, with the macro drivers.`;
  const i = dates.indexOf(iso);
  const newer = i > 0 ? dates[i - 1] : null;
  const older = i >= 0 && i < dates.length - 1 ? dates[i + 1] : null;
  const navDays = `<div style="max-width:1100px;margin:14px auto 0;padding:0 22px;display:flex;gap:18px;flex-wrap:wrap;font-family:var(--mono);font-size:11px;letter-spacing:1px;">
${older ? `<a href="/market-brief/${older}" style="color:var(--gold2,#60a5fa);text-decoration:none;">← ${dateLabel(older)}</a>` : ''}
<a href="/market-brief" style="color:var(--gold2,#60a5fa);text-decoration:none;">Latest brief</a>
${newer ? `<a href="/market-brief/${newer}" style="color:var(--gold2,#60a5fa);text-decoration:none;">${dateLabel(newer)} →</a>` : ''}</div>`;
  // 2026-12-21 SEO: i brief con la data raccolgono migliaia di impressioni in posizione 5-6 ma quasi nessun
  // clic. Chi arriva (e Google) trova subito le analisi aggiornate dei mercati di cui parla il brief.
  const A = [['gold', 'Gold'], ['wti-crude-oil', 'WTI crude oil'], ['oil-market', 'Oil market'], ['sp500', 'S&amp;P 500'],
    ['nasdaq', 'Nasdaq 100'], ['eur-usd', 'EUR/USD'], ['bitcoin', 'Bitcoin']];
  const todayLinks = `<div style="max-width:1100px;margin:10px auto 0;padding:0 22px;font-family:var(--mono);font-size:12px;line-height:1.9;color:var(--ink2,#b0c4d8);">Where these markets stand today: `
    + A.map(([h, t]) => `<a href="/analysis/${h}" style="color:#f5c542;text-decoration:none;font-weight:600">${t}</a>`).join(' · ') + '</div>';
  const schema = {
    '@context': 'https://schema.org', '@type': 'NewsArticle', headline: title.split(' | ')[0],
    datePublished: iso, dateModified: iso, url, description: desc,
    author: { '@type': 'Person', name: 'Manolis Evlogimenos' },
    publisher: { '@type': 'Organization', name: 'XenosFinance', url: SITE },
    image: `${SITE}/assets/blog/premarket.png`,
  };
  const head = [
    `<link rel="canonical" href="${url}">`,
    `<meta property="og:title" content="${title}">`,
    `<meta property="og:description" content="${desc}">`,
    `<meta property="og:type" content="article">`,
    `<meta property="og:url" content="${url}">`,
    `<meta property="og:image" content="${SITE}/assets/blog/premarket.png">`,
    `<meta property="og:site_name" content="XenosFinance">`,
    `<meta name="twitter:card" content="summary_large_image">`,
    `<meta name="twitter:title" content="${title}">`,
    `<meta name="twitter:description" content="${desc}">`,
    `<script type="application/ld+json">${JSON.stringify(schema)}</script>`,
  ].join('\n');

  const page = new Response(html, {
    status: 200,
    headers: { 'content-type': 'text/html; charset=utf-8', 'cache-control': 'public, max-age=3600' },
  });
  try {
    return new HTMLRewriter()
      .on('title', new SetTitle(title))
      .on('meta[name="description"]', new SetAttr('content', desc))
      .on('link[rel="canonical"]', new SetAttr('href', url))
      .on('head', new HeadTags(head))
      .on('head', new AppendHtml(NAV_CSS))
      .on('nav.masthead-nav', new SetInner(NAV_HTML))
      .on('nav.masthead-nav', new AppendHtml(navDays))
      .on('nav.masthead-nav', new AppendHtml(todayLinks))
      .on('body', new AppendHtml(NAV_JS))
      .on('body', new AppendHtml('<script src="/tg-banner.js?v=2" defer></script>'))
      .on('body', new AppendHtml('<script src="/xf-translate.js?v=3" defer></script><script src="/mb-it.js?v=1" defer></script>'))
      .on('.ai-title', new ToH1(`Market News ${longDate} — Overnight Moves in the US, Europe & Asia`))
      .on('body', new AppendHtml(archiveLinks(dates, iso)))
      .transform(page);
  } catch (_) {
    return page;
  }
}
