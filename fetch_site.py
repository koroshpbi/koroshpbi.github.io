"""
خواندن قیمت‌ها و تحلیل تکنیکال از navasanplus.net با مرورگر headless (Playwright).

خروجی‌ها:
  market.json    همه‌ی جدول‌های قیمت (برای جدول قیمت در سایت)
  prices.json    قیمت‌های اصلی (ربات تلگرام و ماشین‌حساب)
  analysis.json  تحلیل تکنیکال همه‌ی نمادها: نقاط محوری (استاندارد/فیبوناچی/کاماریلا)، اندیکاتورها
                 (RSI, STOCH, MACD, Williams %R, CCI, ATR, ROC)، میانگین‌های متحرک، گیج خرید/فروش
  debug/         متن و اسکرین‌شات صفحه و گزارش خطای هر نماد

ساختار صفحه (طبق اسکرین‌شات‌ها): در بخش «نمودار و ابزار تحلیل» یک لیست کشویی (select) نماد را
انتخاب می‌کند. ربات خودش یکی‌یکی نمادها را انتخاب می‌کند، صبر می‌کند پنل تحلیل همان نماد بیاید،
و فقط وقتی ذخیره می‌کند که نامِ نمادِ داخل پنل با نماد انتخابی یکی باشد.

اگر زمان اجرا برای همه‌ی نمادها کافی نباشد، اجرای بعدی از همان‌جا ادامه می‌دهد (cursor) و
تحلیل قبلیِ نمادهای باقی‌مانده نگه داشته می‌شود.
"""
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from playwright.sync_api import sync_playwright

# سایت‌ها به ترتیب امتحان می‌شوند. اجرای GitHub Actions خارج از ایران است؛ فیلتر بودن یک سایت
# در ایران روی آن اثری ندارد. اگر سایتی ربات خارجی را نپذیرد، سایت بعدی امتحان می‌شود.
SOURCES = [u.strip() for u in (os.environ.get("SOURCE_URL") or "").split(",") if u.strip()] or [
    "https://www.navasanplus.net/", "https://www.navasan.net/"]
STALE_MIN = 180                                           # قیمت قدیمی‌تر از این «کهنه» است
ANALYSIS_BUDGET = int(os.environ.get("ANALYSIS_BUDGET") or 240)   # ثانیه برای خواندن تحلیل نمادها
SYMBOL_WAIT_MS = 12000                                    # حداکثر انتظار برای بارگذاری تحلیل یک نماد
ANALYSIS_MAX_AGE = 24 * 3600                              # تحلیل قدیمی‌تر از این از فایل حذف می‌شود

FA = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩٬،٫−–", "01234567890123456789,,.--")

# کلید داخلی: نام‌های ممکن، بخش (ctx)، تطبیق دقیق، واحد
CORE = {
    "usd":      dict(names=["دلار آمریکا"], ctx="اسکناس", exact=True),
    "herat":    dict(names=["دلار آمریکا هرات", "دلار هرات"]),
    "aed":      dict(names=["درهم امارات"], ctx="اسکناس", exact=True),
    "usdt":     dict(names=["تتر"], ctx="دیجیتال", exact=True),
    "ounce":    dict(names=["اونس طلا"], ctx="سکه و طلا", unit="usd"),
    "g18":      dict(names=["گرم طلا 18"], ctx="سکه و طلا"),
    "abshodeh": dict(names=["مثقال طلای آبشده"], ctx="سکه و طلا"),
    "sekkeh":   dict(names=["سکه طرح امامی"], ctx="سکه و طلا"),
    "bahar":    dict(names=["سکه بهار آزادی"], ctx="سکه و طلا"),
    "nim":      dict(names=["سکه نیم"], ctx="سکه و طلا"),
    "rob":      dict(names=["سکه ربع"], ctx="سکه و طلا"),
    "gerami":   dict(names=["سکه گرمی"], ctx="سکه و طلا"),
    "b_sekkeh": dict(names=["حباب سکه امامی"], bubble=True),
    "b_bahar":  dict(names=["حباب بهار آزادی"], bubble=True),
    "b_nim":    dict(names=["حباب سکه نیم"], bubble=True),
    "b_rob":    dict(names=["حباب سکه ربع"], bubble=True),
    "b_g18":    dict(names=["حباب گرم طلا 18"], bubble=True),
    "b_gerami": dict(names=["حباب سکه گرمی"], bubble=True),
}

VERDICTS = ["توصیه فروش", "موقعیت فروش", "خنثی", "موقعیت خرید", "توصیه خرید"]
VERDICT_SET = set(VERDICTS)
VERD_RX = re.compile("|".join(VERDICTS))

JS = r"""() => {
  const vis = e => { const r = e.getBoundingClientRect(), s = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const txt = e => (e.innerText || e.textContent || '').replace(/\s+/g, ' ').trim();
  const sections = []; let heading = '';
  document.querySelectorAll('h1,h2,h3,h4,table').forEach(el => {
    if (el.tagName !== 'TABLE') { const t = txt(el); if (t) heading = t; return; }
    const rows = [...el.querySelectorAll('tr')].map(tr => [...tr.querySelectorAll('th,td')].map(c => c.innerText.trim()));
    sections.push({heading, rows, visible: vis(el)});
  });
  const leaves = [];
  document.querySelectorAll('body *').forEach(e => {
    const own = [...e.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join(' ').replace(/\s+/g, ' ').trim();
    if (!own || own.length > 80 || !vis(e)) return;
    const r = e.getBoundingClientRect();
    leaves.push({t: own, x: r.left + r.width / 2, y: r.top + window.scrollY + r.height / 2,
                 fs: parseFloat(getComputedStyle(e).fontSize) || 0});
  });
  return {sections, leaves, body: document.body.innerText};
}"""

SELECT_JS = r"""() => [...document.querySelectorAll('select')].map((s, i) => {
  const r = s.getBoundingClientRect();
  return {i, vis: r.width > 0 && r.height > 0,
          opts: [...s.options].map(o => ({v: o.value, t: (o.textContent || '').trim(), d: o.disabled}))};
})"""


def norm(s):
    s = (s or "").replace("ي", "ی").replace("ك", "ک").replace("\u200c", " ").replace("\u00a0", " ")
    return re.sub(r"[ \t]+", " ", s.translate(FA)).strip()


def jload(path, default):
    try:
        return json.load(open(path, encoding="utf-8"))
    except Exception:
        return default


def to_num(s):
    m = re.search(r"-?\d[\d,]*(?:\.\d+)?", norm(s).replace(" ", ""))
    return float(m.group().replace(",", "")) if m else None


# ---------------------------------------------------------------- قیمت‌ها
SKIP_TABLE = re.compile(r"MA\s*\d|اندیکاتور|حمایت|مقاومت|توصیه|دوره|ساده|نقاط محوری|میانگین|فیبوناچی|کاماریلا")


def parse_market(data):
    out = []
    for sec in data["sections"]:
        rows = [r for r in sec["rows"] if r]
        if len(rows) < 2:
            continue
        flat = norm(" ".join(" ".join(r) for r in rows[:3]))
        if SKIP_TABLE.search(flat) or any(re.match(r"MA\s*\d", norm(r[0])) for r in rows):
            continue                          # جدول‌های تحلیل، جدول قیمت نیستند
        head = norm(rows[0][0])
        unit = "rial" if "ریال" in norm(" ".join(rows[0])) else "toman"
        items = []
        for r in rows[1:]:
            if len(r) < 2:
                continue
            price = to_num(r[1])
            name = norm(r[0])
            if not name or price is None:
                continue
            items.append({"name": name, "price": price,
                          "change": to_num(r[2]) if len(r) > 2 else None,
                          "time": norm(r[3]) if len(r) > 3 else ""})
        if items:
            out.append({"heading": norm(sec["heading"]), "title": head, "unit": unit, "items": items})
    return out


def pick_core(tables, prev_prices):
    found = {}
    for key, rule in CORE.items():
        cands = []
        for t in tables:
            ctx = t["heading"] + " " + t["title"]
            if rule.get("ctx") and rule["ctx"] not in ctx:
                continue
            for it in t["items"]:
                n = it["name"]
                if not rule.get("bubble") and "حباب" in n:
                    continue
                if any((n == a) if rule.get("exact") else (a in n) for a in rule["names"]):
                    cands.append((it, t["unit"]))
        if not cands:
            continue
        it, _ = cands[0]
        v = it["price"]
        pv = (prev_prices.get(key) or {}).get("toman")
        if pv and not rule.get("bubble") and pv > 0 and not (0.5 <= v / pv <= 2):
            print(f"رد شد (ناسازگار با قیمت قبلی): {key} {v} vs {pv}", flush=True)
            continue
        found[key] = {"toman": v, "unit": rule.get("unit", "toman"), "change": it.get("change"), "time": it.get("time")}
    return found


TICKER_NAMES = ["دلار آمریکا نقدی تهران", "سکه طرح امامی", "یک مثقال طلای آبشده", "یک گرم طلای 18 عیار",
                "حواله درهم", "دلار آمریکا هرات", "حواله دلار کانادا"]
TICKER_KEYS = {"دلار آمریکا نقدی تهران": "usd", "سکه طرح امامی": "sekkeh",
               "یک مثقال طلای آبشده": "abshodeh", "یک گرم طلای 18 عیار": "g18"}


def herat_from_ticker(leaves, found):
    """«دلار هرات» فقط در تایم‌لاین بالای صفحه است. قیمت‌ها را به ترتیب ردیف با نام‌ها جفت می‌کنیم و
    فقط وقتی می‌پذیریم که جفت‌شدنِ نمادهای شناخته‌شده (دلار، امامی، آبشده، ۱۸ عیار) با جدول‌ها بخواند."""
    first = {}
    for l in leaves:
        n = norm(l["t"])
        if n in TICKER_NAMES and (n not in first or l["y"] < first[n]["y"]):
            first[n] = l
    if "دلار آمریکا هرات" not in first or len(first) < len(TICKER_NAMES):
        return None, "نام‌های تایم‌لاین کامل پیدا نشد"
    names = sorted(first.values(), key=lambda l: l["y"])
    y0, y1, xmin = names[0]["y"] - 45, names[-1]["y"] + 45, min(l["x"] for l in names)
    prices = []
    for l in leaves:
        t = re.sub(r"^[^\d-]+|[^\d]+$", "", norm(l["t"]))
        if y0 <= l["y"] <= y1 and l["x"] < xmin and re.fullmatch(r"-?\d[\d,]*(\.\d+)?", t):
            prices.append((l["y"], float(t.replace(",", ""))))
    prices.sort()
    if len(prices) != len(names):
        return None, f"تعداد قیمت‌ها ({len(prices)}) با تعداد نام‌ها ({len(names)}) نمی‌خواند"
    paired = {norm(n["t"]): p[1] for n, p in zip(names, prices)}
    ok = 0
    for name, key in TICKER_KEYS.items():
        if key in found:
            ref = found[key]["toman"]
            if abs(paired[name] - ref) / ref > 0.03:
                return None, f"جفت‌شدن ترتیبی با جدول نمی‌خواند ({key}: {paired[name]} / {ref})"
            ok += 1
    if ok < 2:
        return None, "برای تأیید جفت‌شدن، نماد مرجع کافی نبود"
    return paired["دلار آمریکا هرات"], None


def sanity(found):
    """قیمتی که با قیمت‌های دیگر نمی‌خواند (مثلاً دلار هرات برابر قیمت طلا) منتشر نمی‌شود."""
    f, rej = dict(found), []

    def drop(k, why):
        if k in f:
            rej.append(f"{k}: {why}")
            del f[k]
    usd = f["usd"]["toman"] if "usd" in f else None
    if usd:
        for k, lo, hi in (("herat", .8, 1.25), ("usdt", .8, 1.25), ("aed", .2, .33)):
            if k in f and not lo <= f[k]["toman"] / usd <= hi:
                drop(k, f"نسبت به دلار منطقی نیست ({f[k]['toman'] / usd:.2f})")
    if "g18" in f and "abshodeh" in f and not 3.9 <= f["abshodeh"]["toman"] / f["g18"]["toman"] <= 4.8:
        drop("abshodeh", "نسبت به طلای ۱۸ منطقی نیست")
    if "sekkeh" in f:
        e = f["sekkeh"]["toman"]
        for k, lo, hi in (("nim", .40, .65), ("rob", .22, .36), ("gerami", .08, .20)):
            if k in f and not lo <= f[k]["toman"] / e <= hi:
                drop(k, "نسبت به سکه امامی منطقی نیست")
    if "ounce" in f and not 300 <= f["ounce"]["toman"] <= 20000:
        drop("ounce", "اونس خارج از بازه")
    return f, rej


# ---------------------------------------------------------------- تحلیل
L3 = "(موقعیت فروش|خنثی|موقعیت خرید)"
PAIR = r"(\d+)\s+" + L3
TRIPLE_A = re.compile(rf"{PAIR}\s+{PAIR}\s+{PAIR}")                     # «۲ موقعیت فروش ۰ خنثی ۱ موقعیت خرید»
TRIPLE_B = re.compile(rf"(\d+)\s+(\d+)\s+(\d+)\s+{L3}\s+{L3}\s+{L3}")  # «۲ ۰ ۱ موقعیت فروش خنثی موقعیت خرید»
CNT = {"موقعیت فروش": "sell", "خنثی": "neutral", "موقعیت خرید": "buy"}


def parse_cell(t):
    t = norm(t)
    m = re.search(r"-?\d+(?:\.\d+)?", t.replace(",", ""))
    if not m:
        return None
    sig = re.sub(r"\s+", " ", t.replace(",", "").replace(m.group(), "")).strip()
    return {"value": float(m.group()), "signal": sig}


def summary(seg):
    def c(label):
        m = re.search(label + r"\s*:\s*(\d+)", seg)
        return int(m.group(1)) if m else None
    r = re.search(r"نتیجه\s*:\s*(توصیه فروش|موقعیت فروش|خنثی|موقعیت خرید|توصیه خرید)", seg)
    return {"buy": c("موقعیت خرید"), "sell": c("موقعیت فروش"), "neutral": c("خنثی"),
            "result": r.group(1) if r else None}


def analysis_from(data):
    """پنل تحلیلی که الان روی صفحه است را می‌خواند. اگر پنل تحلیل نبود None."""
    body = norm(data["body"])
    g = body.find("نشانگر موقعیت خرید یا فروش")
    if g < 0:
        return None
    inst = re.search(r"نشانگر موقعیت خرید یا فروش\s+(.+?)\s+بر اساس", body[g:], re.S)
    name = inst.group(1).strip() if inst else None
    pivots, inds, ma, stamp = [], [], [], None

    for sec in data["sections"]:
        rows = [[norm(c) for c in r] for r in sec["rows"] if r]
        if not rows:
            continue
        flat = " ".join(" ".join(r) for r in rows[:3])
        # --- نقاط محوری: ستون‌ها از روی ردیف سرتیتر خوانده می‌شوند (حمایت ۲، حمایت ۱، نقطه محوری، مقاومت ۱، مقاومت ۲)
        hi = next((i for i, r in enumerate(rows[:4])
                   if any("حمایت" in c for c in r) and any("مقاومت" in c for c in r)), None)
        if hi is not None:
            keys = []
            for c in rows[hi]:
                m = re.search(r"(حمایت|مقاومت)\s*(\d)", c)
                keys.append((("s" if m.group(1) == "حمایت" else "r") + m.group(2)) if m
                            else "p" if "محوری" in c else "name" if "نام" in c else None)
            for r in rows[hi + 1:]:
                d = {k: (r[i] if k == "name" else to_num(r[i])) for i, k in enumerate(keys) if k and i < len(r)}
                if d.get("name") and sum(d.get(k) is not None for k in ("s2", "s1", "p", "r1", "r2")) >= 3:
                    pivots.append(d)
            m = re.search(r"\d{1,2} \S+ \d{4} \d{1,2}:\d{2}", flat)
            stamp = m.group() if m else stamp
            continue
        # --- اندیکاتورها: نام | مقدار | توصیه
        hi = next((i for i, r in enumerate(rows[:4])
                   if any("مقدار" in c for c in r) and any("توصیه" in c for c in r)), None)
        if hi is not None:
            hdr = rows[hi]
            i_n = next((i for i, c in enumerate(hdr) if "نام" in c), 0)
            i_v = next((i for i, c in enumerate(hdr) if "مقدار" in c), 1)
            i_s = next((i for i, c in enumerate(hdr) if "توصیه" in c), 2)
            for r in rows[hi + 1:]:
                if len(r) > max(i_n, i_v, i_s) and r[i_n]:
                    inds.append({"name": r[i_n], "value": to_num(r[i_v]), "signal": r[i_s]})
            continue
        # --- میانگین متحرک: MA5 … MA200
        if any(re.match(r"MA\s*\d+", r[0]) for r in rows):
            hdr = next((r for r in rows[:4] if any("ساده" in c for c in r) and any("نمایی" in c for c in r)), None)
            i_s = next((i for i, c in enumerate(hdr) if "ساده" in c), 1) if hdr else 1
            i_e = next((i for i, c in enumerate(hdr) if "نمایی" in c), 2) if hdr else 2
            for r in rows:
                m = re.match(r"MA\s*(\d+)", r[0])
                if m and len(r) > max(i_s, i_e):
                    s, e = parse_cell(r[i_s]), parse_cell(r[i_e])
                    if s or e:
                        ma.append({"period": "MA" + m.group(1), "simple": s, "exp": e})

    if not stamp:
        m = re.search(r"نقاط محوری\s*\n?\s*(\d{1,2} \S+ \d{4} \d{1,2}:\d{2})", body)
        stamp = m.group(1) if m else None

    # خلاصه‌ها از متن صفحه: «موقعیت خرید: N موقعیت فروش: N خنثی: N نتیجه: X»
    i_ma = body.rfind("میانگین متحرک", 0, g)
    i_ind = body.rfind("اندیکاتور", 0, i_ma if i_ma >= 0 else g)
    ind_seg = body[i_ind:i_ma] if 0 <= i_ind < i_ma else ""
    ma_seg = body[i_ma:g] if i_ma >= 0 else ""

    # گیج: شمارنده‌ها و جمع‌بندی بزرگ (بزرگ‌ترین فونتِ کلمه‌ی نتیجه بعد از عنوان گیج)
    gauge_seg = body[g:]
    counts, start = {}, None
    m = TRIPLE_A.search(gauge_seg)
    if m:
        gg = m.groups()
        for i in (0, 2, 4):
            counts[CNT[gg[i + 1]]] = int(gg[i])
        start = m.start()
    else:
        m = TRIPLE_B.search(gauge_seg)
        if m:
            gg = m.groups()
            for n, lab in zip(gg[:3], gg[3:]):
                counts[CNT[lab]] = int(n)
            start = m.start()
    y0 = next((l["y"] for l in data["leaves"] if "نشانگر" in l["t"]), None)
    cands = [l for l in data["leaves"] if norm(l["t"]) in VERDICT_SET and (y0 is None or l["y"] > y0)]
    verdict = norm(max(cands, key=lambda l: l["fs"])["t"]) if cands else None
    if not verdict and start is not None:
        f = list(VERD_RX.finditer(gauge_seg[:start]))
        verdict = f[-1].group(0) if f else None
    overall = {"buy": counts.get("buy"), "sell": counts.get("sell"), "neutral": counts.get("neutral"),
               "verdict": verdict}
    if not (ma or inds or pivots) and not verdict:
        return None
    return {"name": name, "stamp": stamp, "pivots": pivots, "indicators": inds, "ind_summary": summary(ind_seg),
            "ma": ma, "ma_summary": summary(ma_seg), "overall": overall}


def sym_key(s):
    toks = [t for t in re.sub(r"[()\[\]«»]", " ", norm(s)).split() if t not in ("یک", "عیار")]
    return "".join(toks)


def find_symbol_select(page):
    best = None
    for s in page.evaluate(SELECT_JS):
        texts = [norm(o["t"]) for o in s["opts"]]
        if len(texts) >= 3 and any(t.startswith("دلار آمریکا") for t in texts):
            if best is None or len(texts) > len(best["opts"]):
                best = s
    return best


def grab_analyses(page, prev, errors):
    """همه‌ی نمادهای لیست کشویی را یکی‌یکی انتخاب و تحلیلشان را می‌خواند."""
    sel = find_symbol_select(page)
    if not sel:
        errors["_select"] = "لیست کشویی انتخاب نماد پیدا نشد"
        print("لیست کشویی انتخاب نماد پیدا نشد", flush=True)
        return [], 0, {}
    opts, seen, used = [], set(), set()
    has_values = any(o["v"] for o in sel["opts"])
    for k, o in enumerate(sel["opts"]):
        label = norm(o["t"])
        if not label or o["d"] or label in seen or (has_values and not o["v"]):
            continue                                  # گزینه‌ی خالی/راهنما («انتخاب کنید») نماد نیست
        seen.add(label)
        sid = re.sub(r"[^A-Za-z0-9_-]+", "", o["v"] or "") or f"s{k}"
        while sid in used:
            sid += "_"
        used.add(sid)
        opts.append({"k": k, "id": sid, "label": label})
    with open("debug/symbols.txt", "w", encoding="utf-8") as fh:
        fh.write("\n".join(f"{o['k']}\t{o['id']}\t{o['label']}" for o in opts))
    print(f"{len(opts)} نماد در لیست کشویی", flush=True)

    prev_by = {x["id"]: x for x in (prev.get("list") or []) if isinstance(x, dict) and "id" in x}
    n = len(opts)
    start = int(prev.get("cursor") or 0) % max(n, 1)
    order = opts[start:] + opts[:start]
    loc = page.locator("select").nth(sel["i"])
    t_end = time.time() + ANALYSIS_BUDGET
    results, done = {}, 0
    cur = analysis_from(page.evaluate(JS))
    prev_name = sym_key(cur["name"]) if cur and cur.get("name") else ""

    for o in order:
        if time.time() > t_end:
            break
        done += 1
        want = sym_key(o["label"])
        try:
            loc.select_option(index=o["k"], force=True, timeout=5000)
        except Exception as e:
            errors[o["id"]] = "انتخاب نماد ممکن نشد: " + repr(e)[:100]
            continue
        got, last_name = None, None
        for _ in range(SYMBOL_WAIT_MS // 700):
            page.wait_for_timeout(700)
            try:
                cand = analysis_from(page.evaluate(JS))
            except Exception:
                continue
            if not cand or not cand.get("name"):
                continue
            last_name = cand["name"]
            ck = sym_key(cand["name"])
            same = ck == want or ((want in ck or ck in want) and ck != prev_name)
            if same and (cand["ma"] or cand["indicators"] or cand["pivots"]):
                page.wait_for_timeout(900)                  # جدول‌ها بعد از عنوان کامل می‌شوند
                try:
                    cand2 = analysis_from(page.evaluate(JS))
                except Exception:
                    cand2 = None
                got = cand2 if cand2 and sym_key(cand2.get("name") or "") == ck else cand
                break
        if not got:
            errors[o["id"]] = f"تحلیل «{o['label']}» بارگذاری نشد" + (f" (نام در پنل: {last_name})" if last_name else "")
            print("  ✗", errors[o["id"]], flush=True)
            continue
        prev_name = sym_key(got["name"])
        got.update({"id": o["id"], "label": o["label"], "captured_at": time.time()})
        results[o["id"]] = got
        print(f"  ✓ {o['label']}: {got['overall'].get('verdict')}", flush=True)

    final = []
    now = time.time()
    for o in opts:                                          # به ترتیب لیست سایت؛ قدیمی‌ها نگه داشته می‌شوند
        x = results.get(o["id"]) or prev_by.get(o["id"])
        if x and now - x.get("captured_at", 0) < ANALYSIS_MAX_AGE:
            final.append(x)
    return final, (start + done) % max(n, 1), results


# ---------------------------------------------------------------- اجرا
BLOCK = re.compile(r"just a moment|attention required|captcha|access denied|forbidden", re.I)


def age_min(tstr, now):
    m = re.fullmatch(r"(\d{1,2}):(\d{2})(?::(\d{2}))?", norm(tstr or ""))
    if not m:
        return None
    h, mi, s = int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)
    if h > 23 or mi > 59 or s > 59:
        return None
    t = now.replace(hour=h, minute=mi, second=s, microsecond=0)
    if t > now + timedelta(minutes=5):
        t -= timedelta(days=1)
    return (now - t).total_seconds() / 60


def open_source(p, url, prev_prices):
    """سایت را باز می‌کند؛ اگر قیمت طلای ۱۸ عیار پیدا شد (browser, page, data, tables, found) برمی‌گرداند."""
    b = p.chromium.launch(headless=True)
    try:
        pg = b.new_page(locale="fa-IR", timezone_id="Asia/Tehran", viewport={"width": 1280, "height": 1600})
        resp = pg.goto(url, wait_until="domcontentloaded", timeout=60000)
        status = resp.status if resp else None
        title = pg.title()
        print(f"{url} → status={status} title={title!r}", flush=True)
        if status in (401, 403, 429, 503) or BLOCK.search(title or ""):
            print("  سایت دسترسی خودکار را نپذیرفت؛ دور زده نمی‌شود.", flush=True)
            b.close()
            return None
        try:
            pg.wait_for_load_state("networkidle", timeout=15000)
        except Exception:
            pass
        try:   # صبر کن جدول سکه و طلا بیاید (ارقام فارسی هم درست دیده می‌شوند)
            pg.wait_for_function(
                r"""() => { const t = document.body.innerText.replace(/[۰-۹]/g, d => '۰۱۲۳۴۵۶۷۸۹'.indexOf(d)).replace(/٬/g, ',');
                            return /امامی/.test(t) && /\d{1,3}(,\d{3}){2,}/.test(t); }""", timeout=30000)
        except Exception:
            print("  جدول قیمت‌ها تا ۳۰ ثانیه نیامد", flush=True)
        pg.wait_for_timeout(3000)
        data = pg.evaluate(JS)
        open("debug/page_text.txt", "w", encoding="utf-8").write(data["body"])
        pg.screenshot(path="debug/page.png", full_page=True)
        tables = parse_market(data)
        found = pick_core(tables, prev_prices)
        print("  جدول‌ها:", [(t["title"], len(t["items"])) for t in tables], flush=True)
        if "g18" in found:
            if "herat" not in found:
                v, why = herat_from_ticker(data["leaves"], found)
                if v:
                    found["herat"] = {"toman": v, "unit": "toman", "change": None, "time": ""}
                else:
                    print("  دلار هرات خوانده نشد:", why, flush=True)
            return b, pg, data, tables, found
        print("  قیمت طلای ۱۸ عیار پیدا نشد؛ سایت بعدی", flush=True)
    except Exception as e:
        print("  خطا:", repr(e)[:200], flush=True)
    b.close()
    return None


def main():
    os.makedirs("debug", exist_ok=True)
    prev_prices = {k: v for k, v in jload("prices.json", {}).items() if isinstance(v, dict) and "toman" in v}
    prev_an = jload("analysis.json", {})
    opened = None
    with sync_playwright() as p:
        for url in SOURCES:
            for attempt in (1, 2):
                opened = open_source(p, url, prev_prices)
                if opened:
                    break
                time.sleep(5)
            if opened:
                break
        if not opened:
            print("هیچ‌کدام از سایت‌ها قیمت معتبر نداد. فایل‌های قبلی دست‌نخورده ماندند.", flush=True)
            sys.exit(1)
        b, pg, data, tables, found = opened
        errors, analyses, cursor = {}, [], 0
        try:
            analyses, cursor, _ = grab_analyses(pg, prev_an, errors)
        except Exception as e:
            errors["_fatal"] = repr(e)[:200]
            print("خطا در تحلیل:", repr(e)[:200], flush=True)
        b.close()

    found, rejected = sanity(found)
    for r in rejected:
        print("رد شد:", r, flush=True)
    tehran = datetime.now(ZoneInfo("Asia/Tehran"))
    now = time.time()
    print("قیمت‌های اصلی:", {k: v["toman"] for k, v in found.items()}, flush=True)
    print(f"تحلیل: {len(analyses)} نماد در فایل، {len(errors)} خطا", flush=True)
    json.dump(errors, open("debug/analysis_errors.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    if analyses:
        json.dump({"fetched_at": now, "updated": tehran.strftime("%Y-%m-%d %H:%M"), "cursor": cursor,
                   "errors": errors, "list": analyses},
                  open("analysis.json", "w", encoding="utf-8"), ensure_ascii=False)
    groups = {}
    for t in tables:
        groups.setdefault(t["heading"] or "قیمت‌ها", []).append(
            {"title": t["title"], "unit": t["unit"], "items": t["items"]})
    json.dump({"fetched_at": now, "updated": tehran.strftime("%H:%M:%S"),
               "sections": [{"title": k, "tables": v} for k, v in groups.items()]},
              open("market.json", "w", encoding="utf-8"), ensure_ascii=False)

    out = {}
    for k, v in prev_prices.items():          # قیمتی که این بار تازه نشد، کهنه علامت می‌خورد
        v["stale"] = True
        out[k] = v
    for k, v in found.items():
        age = age_min(v.get("time"), tehran)
        out[k] = {"symbol": "site", "toman": v["toman"], "unit": v["unit"], "change": v["change"],
                  "time": v["time"] or tehran.strftime("%H:%M"),
                  "stale": bool(age is not None and age > STALE_MIN), "ts": now}
    json.dump(out, open("prices.json", "w", encoding="utf-8"), ensure_ascii=False)
    print("OK:", len(found), "قیمت از سایت", flush=True)


main()
