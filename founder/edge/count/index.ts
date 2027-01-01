// PROPOSED, NOT DEPLOYED. The online collector: a Supabase Edge Function on the free plan (500,000 calls a month).
// Deploy only after the owner has approved: migrations/001_desk.sql first, then this, then "analytics" in features.json.
// COUNT_ON must be set to "yes" in the function's settings, otherwise it answers 404 to everybody.
import { collect } from "../../collect.js";
import { supabaseStore } from "../../stores.js";
const store = supabaseStore(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!);
Deno.serve(async (q: Request) => {
  const r = await collect({ method: q.method, origin: q.headers.get("origin") ?? "", agent: q.headers.get("user-agent") ?? "", body: (await q.text()).slice(0, 2000) }, store,
    { allow: ["https://paksh.news", "https://www.paksh.news"], on: Deno.env.get("COUNT_ON") === "yes" });
  if (r.headers["X-Result"] !== "off" && Math.random() < 0.02) { try { await store.close(); await store.prune(); } catch { /* the next one will */ } }
  return new Response(null, { status: r.status, headers: r.headers });
});
