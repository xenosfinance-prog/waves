/**
 * Cloudflare Pages Function — POST /api/ai-free   (ADDED 2026-12-02)
 *
 * Free AI for every visitor (Premium removed: the site is free, supported by
 * voluntary contributions). Replaces the Worker's whitelisted
 * "gemini-free-chat" path, which only accepted authorised emails.
 *
 * Same request/response contract as gemini-free-chat, so pages need no change:
 *   request : { type: 'gemini-free-chat', message: '<prompt>', email?: ignored }
 *   success : 200 { reply: '<text>', model: '<model>' }
 *   errors  : 429 { error: 'daily_limit_reached', message }
 *             4xx/5xx { error: '<code>', message }
 *
 * Zero cost: Google Gemini free tier first, Groq free tier as fallback.
 * Keys come from the Pages project's environment variables (Settings →
 * Variables and Secrets): GEMINI_API_KEY and GROQ_API_KEY.
 *
 * Abuse protection: only requests from xenosfinance.com pages, prompt size
 * cap, and DAILY_LIMIT requests (≈5 analyses) per visitor (IP) per tool per day (best-effort
 * counter in the Cloudflare cache; the pages also count on their side).
 */
const DAILY_LIMIT = 15;        // AI requests per visitor per tool per day ≈ 5 analyses (an analysis makes 1–3 requests)
const MAX_PROMPT = 60000;
const GEMINI_MODELS = ['gemini-flash-latest', 'gemini-flash-lite-latest'];
const GROQ_MODELS = ['openai/gpt-oss-120b', 'llama-3.3-70b-versatile', 'openai/gpt-oss-20b'];
const ALLOWED_HOSTS = ['xenosfinance.com', 'www.xenosfinance.com'];

const json = (obj, status = 200) => new Response(JSON.stringify(obj), {
  status,
  headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' },
});

function hostOf(u) { try { return new URL(u).hostname; } catch (_) { return ''; } }

function allowedOrigin(request) {
  const src = request.headers.get('Origin') || request.headers.get('Referer') || '';
  const h = hostOf(src);
  return ALLOWED_HOSTS.includes(h) || h.endsWith('.pages.dev') || h === 'localhost' || h === '127.0.0.1';
}

// Tool = first path segment of the page that asked (dashboard, calendar, elliottwave…)
function toolOf(request) {
  try {
    const p = new URL(request.headers.get('Referer') || '').pathname.replace(/\.html$/, '');
    return (p.split('/').filter(Boolean)[0] || 'home').toLowerCase().replace(/[^a-z0-9_-]/g, '').slice(0, 40) || 'home';
  } catch (_) { return 'home'; }
}

async function sha(s) {
  const d = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s));
  return [...new Uint8Array(d)].map(b => b.toString(16).padStart(2, '0')).join('').slice(0, 24);
}

async function counterKey(request) {
  const ip = request.headers.get('CF-Connecting-IP') || 'unknown';
  const day = new Date().toISOString().slice(0, 10);
  return 'https://xf-ai-free.internal/count/' + day + '/' + toolOf(request) + '/' + await sha(ip + '|xf');
}

async function getCount(key) {
  try {
    const r = await caches.default.match(key);
    return r ? (parseInt(await r.text(), 10) || 0) : 0;
  } catch (_) { return 0; }
}

async function setCount(key, n) {
  try {
    await caches.default.put(key, new Response(String(n), { headers: { 'Cache-Control': 'max-age=90000' } }));
  } catch (_) { /* best effort */ }
}

async function callGemini(key, prompt) {
  let lastErr = 'gemini_unavailable';
  for (const model of GEMINI_MODELS) {
    try {
      const r = await fetch(`https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent?key=${encodeURIComponent(key)}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          contents: [{ role: 'user', parts: [{ text: prompt }] }],
          generationConfig: { temperature: 0.4, maxOutputTokens: 4096 },
        }),
      });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) { lastErr = 'gemini ' + r.status; continue; }
      const text = (d.candidates?.[0]?.content?.parts || []).map(p => p.text || '').join('').trim();
      if (text) return { reply: text, model };
      lastErr = 'gemini_empty';
    } catch (e) { lastErr = 'gemini ' + (e.message || 'error'); }
  }
  throw new Error(lastErr);
}

async function callGroq(key, prompt) {
  let lastErr = 'groq_unavailable';
  for (const model of GROQ_MODELS) {
    try {
      const body = { model, messages: [{ role: 'user', content: prompt }], max_tokens: 4096, temperature: 0.4 };
      if (model.includes('gpt-oss')) body.reasoning_effort = 'low';
      const r = await fetch('https://api.groq.com/openai/v1/chat/completions', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + key, 'User-Agent': 'XenosFinance/1.0 (+https://xenosfinance.com)' },
        body: JSON.stringify(body),
      });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) { lastErr = 'groq ' + r.status; continue; }
      const text = (d.choices?.[0]?.message?.content || '').trim();
      if (text) return { reply: text, model };
      lastErr = 'groq_empty';
    } catch (e) { lastErr = 'groq ' + (e.message || 'error'); }
  }
  throw new Error(lastErr);
}

export async function onRequestPost(context) {
  const { request, env } = context;
  if (!allowedOrigin(request)) return json({ error: 'forbidden', message: 'Not allowed.' }, 403);

  let body = {};
  try { body = await request.json(); } catch (_) { return json({ error: 'bad_request', message: 'Invalid JSON.' }, 400); }
  const prompt = String(body.message || '').trim();
  if (!prompt) return json({ error: 'bad_request', message: 'Empty prompt.' }, 400);
  if (prompt.length > MAX_PROMPT) return json({ error: 'bad_request', message: 'Prompt too long.' }, 413);

  const gKey = (env.GEMINI_API_KEY || '').trim();
  const qKey = (env.GROQ_API_KEY || '').trim();
  if (!gKey && !qKey) return json({ error: 'not_configured', message: 'AI is not configured yet. Please try again later.' }, 503);

  const key = await counterKey(request);
  const used = await getCount(key);
  if (used >= DAILY_LIMIT) {
    return json({
      error: 'daily_limit_reached',
      message: "You've reached today's free AI limit for this tool (about 5 analyses). It resets tomorrow (UTC).",
    }, 429);
  }

  const errors = [];
  for (const [k, fn] of [[gKey, callGemini], [qKey, callGroq]]) {
    if (!k) continue;
    try {
      const out = await fn(k, prompt);
      await setCount(key, used + 1);
      return json(out);
    } catch (e) { errors.push(e.message); }
  }
  console.log('[ai-free] all providers failed:', errors.join(' | '));
  return json({ error: 'ai_unavailable', message: 'AI is busy right now. Please try again in a minute.' }, 503);
}

export async function onRequest(context) {
  if (context.request.method === 'OPTIONS') return new Response(null, { status: 204 });
  if (context.request.method === 'POST') return onRequestPost(context);
  return json({ error: 'method_not_allowed' }, 405);
}
