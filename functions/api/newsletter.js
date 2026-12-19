/**
 * Cloudflare Pages Function — /api/newsletter   (ADDED 2026-12-19)
 *
 * Weekly newsletter sign-up with double opt-in (GDPR):
 *   POST /api/newsletter        { email, website? }  → sends a confirmation e-mail
 *   GET  /api/newsletter?c=TOKEN                     → confirms, adds the contact, redirects to /newsletter
 *
 * The weekly issue itself is sent by the Telegram bot (owner preview → Send),
 * through the same e-mail service, to the same segment.
 *
 * Zero cost: Resend free plan. Pages project variables (Settings → Variables and Secrets):
 *   RESEND_API_KEY      (secret)  API key
 *   RESEND_SEGMENT_ID   (text)    segment (audience) of the newsletter subscribers
 *   NEWSLETTER_SECRET   (secret)  any long random string, signs the confirmation links
 *   NEWSLETTER_FROM     (text)    optional, default "XenosFinance <newsletter@xenosfinance.com>"
 *
 * Abuse protection: only xenosfinance.com pages, hidden honeypot field,
 * SIGNUP_LIMIT sign-up requests per visitor (IP) per day (Cloudflare cache counter).
 */
const SIGNUP_LIMIT = 5;
const TOKEN_TTL_H = 72;
const SITE = 'https://xenosfinance.com';
const ALLOWED_HOSTS = ['xenosfinance.com', 'www.xenosfinance.com'];
const EMAIL_RE = /^[^\s@<>()"',;:]{1,64}@[A-Za-z0-9.-]{1,190}\.[A-Za-z]{2,24}$/;

const json = (obj, status = 200) => new Response(JSON.stringify(obj), {
  status,
  headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' },
});

function hostOf(u) { try { return new URL(u).hostname; } catch (_) { return ''; } }

function allowedOrigin(request) {
  const h = hostOf(request.headers.get('Origin') || request.headers.get('Referer') || '');
  return ALLOWED_HOSTS.includes(h) || h.endsWith('.pages.dev') || h === 'localhost' || h === '127.0.0.1';
}

const b64u = (bytes) => btoa(String.fromCharCode(...bytes)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
const b64uText = (s) => b64u(new TextEncoder().encode(s));
function b64uDecode(s) {
  s = s.replace(/-/g, '+').replace(/_/g, '/');
  while (s.length % 4) s += '=';
  return new TextDecoder().decode(Uint8Array.from(atob(s), c => c.charCodeAt(0)));
}

async function hmac(secret, msg) {
  const key = await crypto.subtle.importKey('raw', new TextEncoder().encode(secret),
    { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  return b64u(new Uint8Array(await crypto.subtle.sign('HMAC', key, new TextEncoder().encode(msg))));
}

async function makeToken(secret, email) {
  const payload = b64uText(JSON.stringify({ e: email, t: Math.floor(Date.now() / 1000) }));
  return payload + '.' + await hmac(secret, payload);
}

async function readToken(secret, token) {
  const [payload, sig] = String(token || '').split('.');
  if (!payload || !sig || sig !== await hmac(secret, payload)) return { error: 'invalid' };
  let d;
  try { d = JSON.parse(b64uDecode(payload)); } catch (_) { return { error: 'invalid' }; }
  if (!d.e || !EMAIL_RE.test(d.e)) return { error: 'invalid' };
  if (Date.now() / 1000 - (d.t || 0) > TOKEN_TTL_H * 3600) return { error: 'expired' };
  return { email: d.e };
}

async function ipKey(request) {
  const ip = request.headers.get('CF-Connecting-IP') || 'unknown';
  const d = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(ip + '|xf-nl'));
  const h = [...new Uint8Array(d)].map(b => b.toString(16).padStart(2, '0')).join('').slice(0, 24);
  return 'https://xf-newsletter.internal/count/' + new Date().toISOString().slice(0, 10) + '/' + h;
}

async function bump(key) {
  let n = 0;
  try { const r = await caches.default.match(key); n = r ? (parseInt(await r.text(), 10) || 0) : 0; } catch (_) {}
  try { await caches.default.put(key, new Response(String(n + 1), { headers: { 'Cache-Control': 'max-age=90000' } })); } catch (_) {}
  return n + 1;
}

function resend(env, path, method, body) {
  return fetch('https://api.resend.com' + path, {
    method,
    headers: { Authorization: 'Bearer ' + env.RESEND_API_KEY, 'Content-Type': 'application/json',
               'User-Agent': 'XenosFinance/1.0 (+https://xenosfinance.com)' },
    body: body ? JSON.stringify(body) : undefined,
  });
}

function confirmEmailHtml(link) {
  return `<!DOCTYPE html><html><body style="margin:0;padding:0;background:#0b1220;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#0b1220;padding:32px 12px;">
<tr><td align="center">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;background:#0f1724;border:1px solid #1e2a40;border-radius:10px;">
<tr><td style="padding:28px 28px 8px;font-family:Georgia,'Times New Roman',serif;font-size:22px;color:#e8eef7;">XENOS<span style="color:#3b82f6;">FINANCE</span></td></tr>
<tr><td style="padding:8px 28px 0;font-family:Arial,Helvetica,sans-serif;font-size:15px;line-height:1.6;color:#c9d4e5;">
<p style="margin:0 0 14px;">Thanks for signing up for the XenosFinance weekly letter: the week's market recap, the key events of the week ahead and my best analyses from the blog, every Saturday.</p>
<p style="margin:0 0 22px;">Please confirm your e-mail address:</p>
<p style="margin:0 0 24px;"><a href="${link}" style="display:inline-block;background:#3b82f6;color:#ffffff;text-decoration:none;font-weight:bold;padding:12px 22px;border-radius:6px;">Confirm subscription</a></p>
<p style="margin:0 0 10px;font-size:13px;color:#7f93b0;">The link is valid for ${TOKEN_TTL_H} hours. If you did not ask for this, just ignore this e-mail: you will not be subscribed.</p>
</td></tr>
<tr><td style="padding:18px 28px 26px;font-family:Arial,Helvetica,sans-serif;font-size:11px;color:#5f7290;">xenosfinance.com · Market analysis and trading education · Not investment advice</td></tr>
</table></td></tr></table></body></html>`;
}

// valori incollati nel pannello: via spazi e a-capo finali
function cleanEnv(env) {
  const out = {};
  for (const k of ['RESEND_API_KEY', 'RESEND_SEGMENT_ID', 'NEWSLETTER_SECRET', 'NEWSLETTER_FROM']) {
    out[k] = String(env[k] || '').replace(/\\n/g, '').trim();
  }
  return out;
}

export async function onRequestPost(context) {
  const { request } = context;
  const env = cleanEnv(context.env);
  if (!allowedOrigin(request)) return json({ error: 'forbidden' }, 403);
  if (!env.RESEND_API_KEY || !env.NEWSLETTER_SECRET || !env.RESEND_SEGMENT_ID) {
    return json({ error: 'not_configured', message: 'Newsletter not available yet.' }, 503);
  }
  let body = {};
  try { body = await request.json(); } catch (_) { return json({ error: 'bad_request' }, 400); }
  if (body.website) return json({ ok: true });            // honeypot: bots get a silent "ok"
  const email = String(body.email || '').trim().toLowerCase();
  if (!EMAIL_RE.test(email)) return json({ error: 'invalid_email', message: 'Please enter a valid e-mail address.' }, 400);
  if (await bump(await ipKey(request)) > SIGNUP_LIMIT) {
    return json({ error: 'too_many', message: 'Too many requests today. Please try again tomorrow.' }, 429);
  }
  const link = SITE + '/api/newsletter?c=' + encodeURIComponent(await makeToken(env.NEWSLETTER_SECRET, email));
  const r = await resend(env, '/emails', 'POST', {
    from: env.NEWSLETTER_FROM || 'XenosFinance <newsletter@xenosfinance.com>',
    to: [email],
    subject: 'Confirm your XenosFinance weekly letter',
    html: confirmEmailHtml(link),
    text: `Confirm your subscription to the XenosFinance weekly letter: ${link}\n\nIf you did not ask for this, ignore this e-mail.`,
  });
  if (!r.ok) return json({ error: 'send_failed', message: 'Could not send the confirmation e-mail. Please try again later.' }, 502);
  return json({ ok: true });
}

export async function onRequestGet(context) {
  const { request } = context;
  const env = cleanEnv(context.env);
  const go = (status) => Response.redirect(SITE + '/newsletter?status=' + status, 302);
  const token = new URL(request.url).searchParams.get('c');
  if (!token) return go('error');
  if (!env.RESEND_API_KEY || !env.NEWSLETTER_SECRET || !env.RESEND_SEGMENT_ID) return go('error');
  const t = await readToken(env.NEWSLETTER_SECRET, token);
  if (t.error) return go(t.error === 'expired' ? 'expired' : 'error');
  const r = await resend(env, '/contacts', 'POST', {
    email: t.email, unsubscribed: false, segments: [{ id: env.RESEND_SEGMENT_ID }],
  });
  if (r.ok) return go('ok');
  // already a contact (e.g. unsubscribed earlier and signing up again): re-enable and add to the segment
  const u = await resend(env, '/contacts/' + encodeURIComponent(t.email), 'PATCH', { unsubscribed: false });
  if (!u.ok) return go('error');
  await resend(env, '/contacts/' + encodeURIComponent(t.email) + '/segments/' + env.RESEND_SEGMENT_ID, 'POST');
  return go('ok');
}
