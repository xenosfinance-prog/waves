/**
 * Cloudflare Pages Function — /guides/*   (ADDED 2026-12-26)
 *
 * The full PDF guide is a welcome gift for newsletter subscribers: it is served only with the
 * signed link created by /api/newsletter after the reader confirms the e-mail address
 *   /guides/financial-markets-guide.pdf?t=EXP.SIG     (SIG = HMAC(NEWSLETTER_SECRET, 'guide|' + EXP))
 * Without a valid link → the sign-up card on /daily-education. Preview and cover stay public.
 */
const PUBLIC = ['/guides/financial-markets-preview.pdf', '/guides/financial-markets-cover.webp'];
const FULL = '/guides/financial-markets-guide.pdf';

const b64u = (bytes) => btoa(String.fromCharCode(...bytes)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
async function hmac(secret, msg) {
  const key = await crypto.subtle.importKey('raw', new TextEncoder().encode(secret),
    { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  return b64u(new Uint8Array(await crypto.subtle.sign('HMAC', key, new TextEncoder().encode(msg))));
}

export async function onRequest(context) {
  const { request, env, next } = context;
  const url = new URL(request.url);
  if (PUBLIC.includes(url.pathname)) return next();
  const back = (why) => new Response(null, { status: 302, headers: {
    Location: url.origin + '/daily-education' + (why ? '?guide=' + why : '') + '#guide', 'Cache-Control': 'no-store' } });
  if (url.pathname !== FULL) return back('');
  const secret = String(env.NEWSLETTER_SECRET || '').replace(/\\n/g, '').trim();   // same clean-up as /api/newsletter
  const [exp, sig] = String(url.searchParams.get('t') || '').split('.');
  if (!secret || !/^\d{9,11}$/.test(exp || '') || !sig || sig !== await hmac(secret, 'guide|' + exp)) return back('');
  if (Date.now() / 1000 > Number(exp)) return back('expired');
  const res = await next();
  if (!res.ok && res.status !== 206 && res.status !== 304) return res;
  const h = new Headers(res.headers);
  h.set('Cache-Control', 'private, no-store');
  h.set('X-Robots-Tag', 'noindex');
  h.set('Content-Disposition', (url.searchParams.get('dl') ? 'attachment' : 'inline') + '; filename="Financial Markets - A Practical Introduction.pdf"');
  return new Response(res.body, { status: res.status, headers: h });
}
