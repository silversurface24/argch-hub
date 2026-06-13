// Sentry Monitoring (Optional)
// Uncomment to enable Sentry error tracking
// import * as Sentry from "@sentry/cloudflare";

// Sentry.init({
//   dsn: env.SENTRY_DSN,
//   environment: env.SENTRY_ENVIRONMENT || "production",
//   tracesSampleRate: 1.0,
// });

const SELF_HOST = "ndvi-map-worker.silversurfacebkk.workers.dev";

function isSelfUrl(urlString) {
  try {
    const u = new URL(urlString);
    return u.host === SELF_HOST || u.host === "localhost" || u.host === "127.0.0.1";
  } catch {
    return false;
  }
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);

    if (url.pathname === "/health") {
      return new Response("OK", { status: 200 });
    }

    if (url.pathname === "/memory" && env.DB) {
      try {
        const result = await env.DB.prepare("SELECT * FROM leads LIMIT 10").all();
        return new Response(JSON.stringify(result), { headers: {"Content-Type": "application/json"} });
      } catch (e) {
        return new Response(JSON.stringify({ error: "Database error", detail: e.message }),
          { status: 500, headers: {"Content-Type": "application/json"} });
      }
    }

    if (url.pathname.startsWith("/api/")) {
      const cacheKey = url.pathname + url.search;
      const ttl = parseInt(env.CACHE_TTL || "300");

      const cached = await env.CACHE?.get(cacheKey);
      if (cached) {
        const headers = { "Content-Type": "application/json", "X-Cache": "HIT" };
        return new Response(cached, { headers });
      }

      const apiBase = env.API_BASE || "https://ndvi-map-worker.silversurfacebkk.workers.dev";

      if (isSelfUrl(apiBase)) {
        return new Response(JSON.stringify({
          error: "Upstream unavailable",
          detail: "API_BASE resolves to self; proxy loop prevented"
        }), { status: 502, headers: {"Content-Type": "application/json"} });
      }

      const targetUrl = `${apiBase}${url.pathname}${url.search}`;
      const req = new Request(targetUrl, request);
      
      try {
        const resp = await fetch(req, { cf: { cacheEverything: true, cacheTtl: ttl } });
        const data = await resp.text();
        
        // Store in KV cache with TTL
        ctx.waitUntil(env.CACHE?.put(cacheKey, data, { expirationTtl: ttl }));
        
        return new Response(data, { 
          status: resp.status, 
          headers: { 
            ...Object.fromEntries(resp.headers),
            "X-Cache": "MISS",
            "Cache-Control": `max-age=${ttl}`
          } 
        });
      } catch (e) {
        // Sentry.captureException(e); // Uncomment if using Sentry
        return new Response(JSON.stringify({ 
          error: "Upstream unavailable", 
          detail: e.message 
        }), {status: 502, headers: {"Content-Type": "application/json"}});
      }
    }
    
    return env.ASSETS.fetch(request);
  }
};