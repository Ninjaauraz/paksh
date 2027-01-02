/* One message in, one answer out. Used by the local server and by the online collector (edge/count/index.ts).
   It keeps no address, no browser name and no time of day. What it cannot accept it forgets. */
import { take, LIMITS } from './core.js';
const BOT = /bot|crawl|spider|slurp|preview|headless|lighthouse|pingdom|uptime|monitor|python|curl|wget|axios|node-fetch|facebookexternalhit|whatsapp\/|telegrambot/i;
export async function collect({ method, origin, agent = '', type = '', body = '' }, store, { allow, on, now = Date.now(), test = false }) {
  const cors = allow.includes(origin) ? { 'Access-Control-Allow-Origin': origin, 'Access-Control-Allow-Methods': 'POST', 'Access-Control-Allow-Headers': 'content-type', Vary: 'Origin' } : {}, R = (status, why) => ({ status, headers: { ...cors, 'Cache-Control': 'no-store', 'X-Result': why } });
  if (!on) return R(404, 'off'); if (method === 'OPTIONS') return R(204, 'ok'); if (method !== 'POST') return R(405, 'method'); if (!allow.includes(origin)) return R(403, 'origin');
  if (!test && BOT.test(agent)) return R(202, 'automatic'); if (body.length > LIMITS.body) return R(413, 'long'); let m; try { m = JSON.parse(body); } catch (e) { return R(400, 'json'); }
  const t = take(m, now); if (t.bad) return R(400, t.bad); try { return R(202, await store.take(m.n, m.q, m.d, t.rows, t.hold, now)); } catch (e) { return R(503, 'store'); }
}
