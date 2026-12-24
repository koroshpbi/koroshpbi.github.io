/* Cloudflare Worker: قیمت زنده + اشتراک نمودار (D1)
   اتصال‌ها: D1 با نام DB؛ Secret: INGEST_TOKEN؛ متغیرها (اختیاری): CARD_NUMBER، CARD_OWNER، CARD_BANK، GH_REPO */
const ORIGINS = ["https://koroshpbi.github.io"];
const PLANS = {
  month:   { title: "ماهانه",   days: 30,  price: 200000 },
  quarter: { title: "سه‌ماهه",  days: 90,  price: 500000 },
  year:    { title: "سالانه",   days: 365, price: 1500000 },
};
const NAMES = { usd: "دلار آمریکا", herat: "دلار هرات", aed: "درهم امارات", usdt: "تتر", g18: "طلای ۱۸ عیار (هر گرم)",
  abshodeh: "آب‌شده (مثقال)", sekkeh: "سکه امامی", bahar: "سکه بهار آزادی", nim: "نیم‌سکه", rob: "ربع‌سکه",
  gerami: "سکه گرمی", ounce: "اونس جهانی طلا ($)" };
const MAX_SESSIONS = 3;
const CHART_FREE = true;   /* فعلاً نمودار برای همه رایگان است. برای برگرداندن اشتراک پولی: false */
const adminCache = new Map();

const cors = (req) => {
  const o = req.headers.get("Origin") || "";
  return { "Access-Control-Allow-Origin": ORIGINS.includes(o) ? o : ORIGINS[0], "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    "Access-Control-Allow-Headers": "Authorization, Content-Type, X-Auth", "Vary": "Origin" };
};
const json = (obj, req, status = 200, extra = {}) => new Response(JSON.stringify(obj), {
  status, headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store", ...cors(req), ...extra } });
const bearer = (req) => (req.headers.get("Authorization") || "").replace(/^Bearer\s+/i, "").trim();
const enc = new TextEncoder();
const hex = (buf) => [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
const sha256 = async (s) => hex(await crypto.subtle.digest("SHA-256", enc.encode(s)));
const randHex = (n) => hex(crypto.getRandomValues(new Uint8Array(n)));
async function pbkdf2(pass, salt) {
  const key = await crypto.subtle.importKey("raw", enc.encode(pass), "PBKDF2", false, ["deriveBits"]);
  return hex(await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt: enc.encode(salt), iterations: 10000 }, key, 256));
}
const faToEn = (s) => String(s || "").replace(/[۰-۹]/g, (d) => "۰۱۲۳۴۵۶۷۸۹".indexOf(d)).replace(/[٠-٩]/g, (d) => "٠١٢٣٤٥٦٧٨٩".indexOf(d));
const normPhone = (s) => faToEn(s).replace(/\D/g, "");
const clip = (s, n) => String(s == null ? "" : s).replace(/[\u0000-\u001f<>]/g, " ").trim().slice(0, n);
const body = async (req, max = 60000) => { const t = await req.text(); if (t.length > max) throw new Error("big"); return t ? JSON.parse(t) : {}; };

async function throttle(env, key, limit, windowSec) {
  const now = Date.now(), row = await env.DB.prepare("SELECT n, ts FROM attempts WHERE key=?").bind(key).first();
  if (!row || now - row.ts > windowSec * 1000) { await env.DB.prepare("INSERT OR REPLACE INTO attempts(key,n,ts) VALUES(?,1,?)").bind(key, now).run(); return true; }
  if (row.n >= limit) return false;
  await env.DB.prepare("UPDATE attempts SET n=n+1 WHERE key=?").bind(key).run();
  return true;
}
const ipOf = (req) => req.headers.get("CF-Connecting-IP") || "0";

let adminWhy = "";                                              // علت رد شدن ورود مدیر (برای نمایش در صفحه‌ی نمودار)
async function isAdmin(req, env) {
  adminWhy = "";
  if (req.headers.get("X-Auth") !== "admin") return false;
  const tok = bearer(req); if (!tok) { adminWhy = "no_token"; return false; }
  const h = await sha256(tok), c = adminCache.get(h);
  if (c && c > Date.now()) return true;
  try {
    const r = await fetch(`https://api.github.com/repos/${env.GH_REPO || "koroshpbi/koroshpbi.github.io"}`, {
      headers: { Authorization: "Bearer " + tok, "User-Agent": "koroshpbi-live", Accept: "application/vnd.github+json" } });
    if (!r.ok) { adminWhy = "github_" + r.status; return false; }
    const j = await r.json();
    if (j && j.permissions && (j.permissions.push || j.permissions.admin)) { adminCache.set(h, Date.now() + 5 * 60 * 1000); return true; }
    adminWhy = "no_push";
  } catch (e) { adminWhy = "github_unreachable"; }
  return false;
}
async function sessionUser(req, env) {
  if (req.headers.get("X-Auth") === "admin") return null;
  const tok = bearer(req); if (!tok) return null;
  const h = await sha256(tok);
  const row = await env.DB.prepare("SELECT u.id, u.name, u.phone, u.expires, u.status FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token_hash=? AND s.expires>?").bind(h, Date.now()).first();
  if (!row || row.status !== "active" || row.expires <= Date.now()) return null;
  return row;
}
const ingestOk = (req, env) => !!env.INGEST_TOKEN && bearer(req) === env.INGEST_TOKEN;

const M1_KEEP_DAYS = 30, M1_SEND_DAYS = 3;                     // کندل ۱ دقیقه‌ای: ۳۰ روز نگهداری، آخرین ۳ روز برای نمودار
const tehDay = (ms) => new Date(ms + 12600000).toISOString().slice(0, 10).replace(/-/g, "");
function mergeBars(oldB, addB) {
  const m = new Map(); for (const b of oldB) m.set(b[0], b);
  for (const b of addB) { const x = m.get(b[0]); m.set(b[0], x ? [b[0], x[1], Math.max(x[2], b[2]), Math.min(x[3], b[3]), b[4]] : b); }
  return [...m.values()].sort((a, b) => a[0] - b[0]);
}
function aggBars(bars, ms) {
  const out = []; let cur = null;
  for (const b of bars) {
    const t = Math.floor(b[0] / ms) * ms;
    if (cur && cur[0] === t) { cur[2] = Math.max(cur[2], b[2]); cur[3] = Math.min(cur[3], b[3]); cur[4] = b[4]; }
    else { cur = [t, b[1], b[2], b[3], b[4]]; out.push(cur); }
  }
  return out;
}
const cleanBar = (x) => {
  if (!Array.isArray(x) || x.length < 5) return null;
  const [t, o, h, l, c] = x.slice(0, 5).map(Number);
  if (![t, o, h, l, c].every(Number.isFinite) || o <= 0 || h <= 0 || l <= 0 || c <= 0) return null;
  return [Math.floor(t / 60000) * 60000, o, Math.max(h, o, c), Math.min(l, o, c), c];
};

const FIT_SCALES = [1, 1000, 0.001, 10, 0.1, 100, 0.01];
/* کندل‌های منبع گاهی به واحد دیگری‌اند (هزار تومان/ریال). با قیمت زنده‌ی همان نماد سنجیده و در صورت لزوم هم‌واحد می‌شوند. */
function fitBars(b, ref) {
  if (!b || !b.length) return null;
  if (!ref) return { bars: b, scale: 1 };
  const last = b[b.length - 1][4];
  const r1 = last / ref;
  if (r1 > 0.6 && r1 < 1.6) return { bars: b, scale: 1 };
  for (const s of FIT_SCALES.slice(1)) {
    const r = (last * s) / ref;
    if (r > 0.7 && r < 1.4) return { bars: b.map((x) => [x[0], x[1] * s, x[2] * s, x[3] * s, x[4] * s]), scale: s };
  }
  return null;
}
async function chartPayload(env, key) {
  const get = async (kind) => { const r = await env.DB.prepare("SELECT data, ts FROM chartdata WHERE key=? AND kind=?").bind(key, kind).first(); return r ? { d: JSON.parse(r.data), ts: r.ts } : null; };
  const [src, own, m5] = await Promise.all([get("src"), get("own"), get("m5")]);
  const live = await env.DB.prepare("SELECT data FROM live WHERE id=1").first();
  let ref = 0; try { ref = JSON.parse(live.data)[key].toman; } catch (e) {}
  const rows = await env.DB.prepare("SELECT data FROM chartdata WHERE key=? AND kind LIKE 'm1:%' ORDER BY kind DESC LIMIT ?").bind(key, M1_SEND_DAYS).all();
  let m1 = [];
  for (const r of (rows.results || []).reverse()) { try { m1 = m1.concat(JSON.parse(r.data)); } catch (e) {} }
  const info = { ref, scales: {}, raw: { m1: m1.length, m5: ((m5 && m5.d.m5) || []).length, src: {}, own: {} } };
  const f1 = fitBars(m1, ref); m1 = f1 ? f1.bars : []; if (m1.length) info.scales.m1 = f1.scale;
  const tf = {};
  for (const k of ["h1", "d1", "w1"]) {
    info.raw.src[k] = src && src.d[k] ? src.d[k].length : 0; info.raw.own[k] = own && own.d[k] ? own.d[k].length : 0;
    const a = src && fitBars(src.d[k], ref), b2 = !a && own && fitBars(own.d[k], ref), f = a || b2;
    if (f) { tf[k] = f.bars; info.scales[k] = f.scale; }
  }
  let m5bars = (m5 && m5.d.m5) || [];
  const f5 = fitBars(m5bars, ref); m5bars = f5 ? f5.bars : []; if (m5bars.length) info.scales.m5 = f5.scale;
  if (m1.length) m5bars = mergeBars(m5bars, aggBars(m1, 300000));      // کندل ۵ دقیقه‌ای دقیق از روی کندل‌های ۱ دقیقه‌ای
  return { key, name: NAMES[key] || key, tf, m1, m5: m5bars, info, updated: Math.max(src ? src.ts : 0, m5 ? m5.ts : 0, m1.length ? m1[m1.length - 1][0] : 0) };
}

export default {
  async fetch(req, env) {
    const url = new URL(req.url), p = url.pathname;
    if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: cors(req) });
    try {
      /* ---------- قیمت زنده ---------- */
      if (p === "/ingest" && req.method === "POST") {
        if (!ingestOk(req, env)) return json({ error: "unauthorized" }, req, 401);
        const prices = (await body(req, 200000)).prices;
        if (!prices || typeof prices !== "object") return json({ error: "no prices" }, req, 400);
        const clean = {};
        for (const [k, v] of Object.entries(prices)) {
          if (!/^[a-z0-9_]{1,20}$/.test(k) || !v || typeof v.toman !== "number" || !isFinite(v.toman) || v.toman <= 0) continue;
          clean[k] = { toman: v.toman, time: String(v.time || "").slice(0, 12), change: typeof v.change === "number" ? v.change : null, unit: v.unit === "usd" ? "usd" : "toman" };
        }
        if (!Object.keys(clean).length) return json({ error: "empty" }, req, 400);
        const ts = Date.now();
        await env.DB.prepare("INSERT INTO live(id,data,ts) VALUES(1,?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data, ts=excluded.ts").bind(JSON.stringify(clean), ts).run();
        return json({ ok: true, n: Object.keys(clean).length, ts }, req);
      }
      if (p === "/prices" && req.method === "GET") {
        const cache = caches.default, key = new Request(url.origin + "/prices");
        let res = await cache.match(key);
        if (!res) {
          const row = await env.DB.prepare("SELECT data, ts FROM live WHERE id=1").first();
          res = new Response(JSON.stringify(row ? { ts: row.ts, prices: JSON.parse(row.data) } : { ts: 0, prices: {} }),
            { headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "public, max-age=3" } });
          await cache.put(key, res.clone());
        }
        const out = new Response(res.body, res); Object.entries(cors(req)).forEach(([k, v]) => out.headers.set(k, v)); return out;
      }
      /* ---------- کندل‌های ۱ دقیقه‌ای از ربات پخش زنده ---------- */
      if (p === "/admin/bars" && req.method === "POST") {
        if (!ingestOk(req, env)) return json({ error: "unauthorized" }, req, 401);
        const b = await body(req, 600000); let n = 0;
        let livePx = {}; try { livePx = JSON.parse((await env.DB.prepare("SELECT data FROM live WHERE id=1").first()).data); } catch (e) {}
        for (const [key, arr] of Object.entries(b.bars || {}).slice(0, 20)) {
          if (!/^[a-z0-9_]{1,20}$/.test(key) || !Array.isArray(arr)) continue;
          const ref = livePx[key] && livePx[key].toman, byDay = {};
          for (const x of arr.slice(-600)) {
            const c = cleanBar(x);
            if (!c || (ref && (c[2] / ref > 1.6 || c[3] / ref < 0.6))) continue;      // کندل با قیمت نامنطقی ذخیره نمی‌شود
            (byDay[tehDay(c[0])] = byDay[tehDay(c[0])] || []).push(c);
          }
          for (const [day, add] of Object.entries(byDay)) {
            const kind = "m1:" + day;
            const r = await env.DB.prepare("SELECT data FROM chartdata WHERE key=? AND kind=?").bind(key, kind).first();
            let old = []; try { old = r ? JSON.parse(r.data) : []; } catch (e) {}
            await env.DB.prepare("INSERT INTO chartdata(key,kind,data,ts) VALUES(?,?,?,?) ON CONFLICT(key,kind) DO UPDATE SET data=excluded.data, ts=excluded.ts")
              .bind(key, kind, JSON.stringify(mergeBars(old, add)), Date.now()).run();
            n += add.length;
          }
        }
        if (Math.random() < 0.02) await env.DB.prepare("DELETE FROM chartdata WHERE kind LIKE 'm1:%' AND kind < ?").bind("m1:" + tehDay(Date.now() - M1_KEEP_DAYS * 86400000)).run();
        return json({ ok: true, n }, req);
      }
      /* ---------- داده‌ی نمودار از ربات ---------- */
      if (p === "/admin/data") {
        if (!ingestOk(req, env)) return json({ error: "unauthorized" }, req, 401);
        if (req.method === "GET") {
          const r = await env.DB.prepare("SELECT data FROM chartdata WHERE key=? AND kind=?").bind(url.searchParams.get("key") || "", url.searchParams.get("kind") || "").first();
          return json(r ? JSON.parse(r.data) : {}, req);
        }
        const b = await body(req, 1800000);
        if (!/^[a-z0-9_]{1,20}$/.test(b.key || "") || !["src", "own", "m5"].includes(b.kind) || typeof b.data !== "object") return json({ error: "bad" }, req, 400);
        await env.DB.prepare("INSERT INTO chartdata(key,kind,data,ts) VALUES(?,?,?,?) ON CONFLICT(key,kind) DO UPDATE SET data=excluded.data, ts=excluded.ts")
          .bind(b.key, b.kind, JSON.stringify(b.data), Date.now()).run();
        return json({ ok: true }, req);
      }
      /* ---------- اشتراک و ورود ---------- */
      if (p === "/plans" && req.method === "GET")
        return json({ plans: Object.entries(PLANS).map(([id, v]) => ({ id, ...v })), card: { number: env.CARD_NUMBER || "", owner: env.CARD_OWNER || "", bank: env.CARD_BANK || "" } }, req);
      if (p === "/chartinfo" && req.method === "GET") {                 /* عیب‌یابی: فقط تعداد کندل‌ها و واحد؛ داده‌ی نمودار را نشان نمی‌دهد */
        const k = (url.searchParams.get("key") || "usd").replace(/[^a-z0-9_]/g, "");
        const c = await chartPayload(env, k), n = (a) => (a || []).length, lt = (a) => (a && a.length ? a[a.length - 1][0] : null);
        return json({ key: k, live_price: c.info.ref, scale_applied: c.info.scales, raw_counts: c.info.raw,
          served: { h1: n(c.tf.h1), d1: n(c.tf.d1), w1: n(c.tf.w1), m5: n(c.m5), m1: n(c.m1) }, last_bar_ms: { m5: lt(c.m5), m1: lt(c.m1), h1: lt(c.tf.h1) }, free: CHART_FREE }, req);
      }
      if (p === "/symbols" && req.method === "GET") {
        const r = await env.DB.prepare("SELECT DISTINCT key FROM chartdata").all();
        const keys = (r.results || []).map((x) => x.key), order = Object.keys(NAMES);
        return json({ symbols: order.filter((k) => keys.includes(k)).map((k) => ({ key: k, name: NAMES[k] })) }, req);
      }
      if (p === "/request" && req.method === "POST") {
        if (!(await throttle(env, "req:" + ipOf(req), 6, 3600))) return json({ error: "تعداد درخواست زیاد است؛ بعداً تلاش کنید." }, req, 429);
        const b = await body(req), phone = normPhone(b.phone), plan = PLANS[b.plan] ? b.plan : null, pass = String(b.password || "");
        if (!/^09\d{9}$/.test(phone)) return json({ error: "شماره موبایل معتبر نیست (مثل ۰۹۱۲۳۴۵۶۷۸۹)." }, req, 400);
        if (!plan) return json({ error: "پلن نامعتبر است." }, req, 400);
        if (pass.length < 6 || pass.length > 64) return json({ error: "رمز باید حداقل ۶ کاراکتر باشد." }, req, 400);
        const name = clip(b.name, 60); if (name.length < 2) return json({ error: "نام را وارد کنید." }, req, 400);
        const pend = await env.DB.prepare("SELECT COUNT(*) AS c FROM requests WHERE phone=? AND status='pending'").bind(phone).first();
        if (pend && pend.c >= 3) return json({ error: "درخواست‌های قبلی شما هنوز در انتظار تأیید است." }, req, 429);
        const salt = randHex(16), hash = await pbkdf2(pass, salt);
        await env.DB.prepare("INSERT INTO requests(phone,name,pass_hash,salt,plan,card4,paid_at,note,status,created) VALUES(?,?,?,?,?,?,?,?, 'pending', ?)")
          .bind(phone, name, hash, salt, plan, clip(faToEn(b.card4), 4), clip(b.paid_at, 40), clip(b.note, 200), Date.now()).run();
        return json({ ok: true }, req);
      }
      if (p === "/auth/login" && req.method === "POST") {
        const b = await body(req), phone = normPhone(b.phone);
        if (!(await throttle(env, "login:" + phone + ":" + ipOf(req), 10, 3600))) return json({ error: "تلاش‌های ناموفق زیاد است؛ یک ساعت بعد دوباره امتحان کنید." }, req, 429);
        const u = await env.DB.prepare("SELECT * FROM users WHERE phone=?").bind(phone).first();
        if (!u || u.status !== "active" || (await pbkdf2(String(b.password || ""), u.salt)) !== u.pass_hash) return json({ error: "شماره یا رمز اشتباه است." }, req, 401);
        if (u.expires <= Date.now()) return json({ error: "اشتراک شما تمام شده است؛ تمدید کنید." }, req, 403);
        const tok = randHex(32), exp = Math.min(u.expires, Date.now() + 30 * 86400000);
        await env.DB.prepare("INSERT INTO sessions(token_hash,user_id,created,expires) VALUES(?,?,?,?)").bind(await sha256(tok), u.id, Date.now(), exp).run();
        await env.DB.prepare("DELETE FROM sessions WHERE user_id=? AND token_hash NOT IN (SELECT token_hash FROM sessions WHERE user_id=? ORDER BY created DESC LIMIT ?)").bind(u.id, u.id, MAX_SESSIONS).run();
        return json({ ok: true, token: tok, name: u.name, expires: u.expires }, req);
      }
      if (p === "/auth/logout" && req.method === "POST") {
        const tok = bearer(req); if (tok) await env.DB.prepare("DELETE FROM sessions WHERE token_hash=?").bind(await sha256(tok)).run();
        return json({ ok: true }, req);
      }
      if (p === "/access" && req.method === "GET") {
        if (await isAdmin(req, env)) return json({ mode: "admin" }, req);
        if (CHART_FREE) return json({ mode: "free" }, req);
        if (adminWhy) return json({ mode: "none", why: adminWhy }, req, 401);
        const u = await sessionUser(req, env);
        return u ? json({ mode: "user", name: u.name, expires: u.expires }, req) : json({ mode: "none" }, req, 401);
      }
      if (p === "/chart" && req.method === "GET") {
        const key = url.searchParams.get("key") || "";
        if (!/^[a-z0-9_]{1,20}$/.test(key)) return json({ error: "bad key" }, req, 400);
        if (!CHART_FREE && !(await isAdmin(req, env)) && !(await sessionUser(req, env))) return json({ error: "نیاز به اشتراک" }, req, 401);
        return json(await chartPayload(env, key), req);
      }
      /* ---------- مدیریت (با توکن GitHub مخزن) ---------- */
      if (p.startsWith("/admin/")) {
        if (!(await isAdmin(req, env))) return json({ error: "forbidden" }, req, 403);
        if (p === "/admin/requests" && req.method === "GET") {
          const st = ["pending", "approved", "rejected"].includes(url.searchParams.get("status")) ? url.searchParams.get("status") : "pending";
          const r = await env.DB.prepare("SELECT id,phone,name,plan,card4,paid_at,note,status,created FROM requests WHERE status=? ORDER BY id DESC LIMIT 100").bind(st).all();
          return json({ requests: r.results || [] }, req);
        }
        if (p === "/admin/users" && req.method === "GET") {
          const r = await env.DB.prepare("SELECT id,phone,name,plan,expires,status,created FROM users ORDER BY expires DESC LIMIT 300").all();
          return json({ users: r.results || [], now: Date.now() }, req);
        }
        const b = await body(req);
        if (p === "/admin/approve") {
          const rq = await env.DB.prepare("SELECT * FROM requests WHERE id=? AND status='pending'").bind(+b.id).first();
          if (!rq) return json({ error: "درخواست پیدا نشد" }, req, 404);
          const plan = PLANS[b.plan] ? b.plan : rq.plan, days = PLANS[plan].days, now = Date.now();
          const u = await env.DB.prepare("SELECT * FROM users WHERE phone=?").bind(rq.phone).first();
          if (u) await env.DB.prepare("UPDATE users SET expires=?, plan=?, status='active', pass_hash=?, salt=?, name=? WHERE id=?").bind(Math.max(now, u.expires) + days * 86400000, plan, rq.pass_hash, rq.salt, rq.name, u.id).run();
          else await env.DB.prepare("INSERT INTO users(phone,name,pass_hash,salt,plan,expires,status,created) VALUES(?,?,?,?,?,?, 'active', ?)").bind(rq.phone, rq.name, rq.pass_hash, rq.salt, plan, now + days * 86400000, now).run();
          await env.DB.prepare("UPDATE requests SET status='approved', handled=? WHERE id=?").bind(now, rq.id).run();
          return json({ ok: true }, req);
        }
        if (p === "/admin/reject") { await env.DB.prepare("UPDATE requests SET status='rejected', handled=? WHERE id=? AND status='pending'").bind(Date.now(), +b.id).run(); return json({ ok: true }, req); }
        if (p === "/admin/revoke") {
          await env.DB.prepare("UPDATE users SET status='revoked' WHERE id=?").bind(+b.id).run();
          await env.DB.prepare("DELETE FROM sessions WHERE user_id=?").bind(+b.id).run(); return json({ ok: true }, req);
        }
        if (p === "/admin/extend") {
          const d = Math.max(-3650, Math.min(3650, parseInt(b.days, 10) || 0)), u = await env.DB.prepare("SELECT expires FROM users WHERE id=?").bind(+b.id).first();
          if (!u) return json({ error: "کاربر پیدا نشد" }, req, 404);
          await env.DB.prepare("UPDATE users SET expires=?, status='active' WHERE id=?").bind(Math.max(Date.now(), u.expires) + d * 86400000, +b.id).run(); return json({ ok: true }, req);
        }
      }
      return json({ ok: true, service: "koroshpbi-live" }, req);
    } catch (e) {
      return json({ error: "خطای سرور" }, req, 500);
    }
  },
};
