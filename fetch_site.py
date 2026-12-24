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

import requests
from playwright.sync_api import sync_playwright

# سایت‌ها به ترتیب امتحان می‌شوند. اجرای GitHub Actions خارج از ایران است؛ فیلتر بودن یک سایت
# در ایران روی آن اثری ندارد. اگر سایتی ربات خارجی را نپذیرد، سایت بعدی امتحان می‌شود.
VERSION = "2026-12-23-v16-analysis-fresh"      # در لاگ چاپ می‌شود تا معلوم باشد نسخه‌ی جدید اجرا شده
SOURCES = [u.strip() for u in (os.environ.get("SOURCE_URL") or "").split(",") if u.strip()] or [
    "https://www.navasanplus.net/", "https://www.navasan.net/"]
STALE_MIN = 180                                           # قیمت قدیمی‌تر از این «کهنه» است
ANALYSIS_BUDGET = int(os.environ.get("ANALYSIS_BUDGET") or 200)   # ثانیه برای خواندن تحلیل نمادها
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



# ---------------------------------------------------------------- تایم‌لاین لحظه‌ای بالای صفحه (دلار نقدی تهران و دلار هرات)
TL_KNOWN = [("sekkeh", r"^سکه طرح امامی$"), ("abshodeh", r"^(یک )?مثقال طلای آبشده$"), ("g18", r"^(یک )?گرم طلای 18 عیار$")]
TIME_RX = re.compile(r"^(\d{1,2}):(\d{2})(?::(\d{2}))?$")


def timeline_rows(leaves, found):
    """تایم‌لاین بالای صفحه را می‌خواند. ردیف‌ها با «مقدار» شناسایی می‌شوند، نه فقط با مختصات:
    قیمت سکه امامی / آبشده / ۱۸ عیار تایم‌لاین باید با جدول بخواند (گاهی به هزار تومان) تا ستون قیمت‌ها تأیید شود؛
    بعد دو قیمتِ نزدیک به دلار، به ترتیب ردیف‌ها دلار نقدی تهران و دلار هرات‌اند.
    خروجی: ({'usd': (قیمت, ساعت), 'herat': (قیمت, ساعت)}, None) یا (None, دلیل)"""
    anch = {}
    for l in leaves:
        t = norm(l["t"])
        if len(t) < 30 and "دلار" in t:
            k = "usd" if ("نقدی" in t and "تهران" in t) else "herat" if "هرات" in t else None
            if k and (k not in anch or l["y"] < anch[k]["y"]):
                anch[k] = l                                    # بالاترین نمونه = خود تایم‌لاین (نه برچسب‌های پایینش)
    if not anch:
        return None, "نام دلار در تایم‌لاین پیدا نشد"
    A = min(anch.values(), key=lambda l: l["y"])
    nums = []
    for l in leaves:
        t = re.sub(r"^[^\d-]+|[^\d]+$", "", norm(l["t"]))
        if abs(l["y"] - A["y"]) <= 900 and l["x"] < A["x"] - 150 and re.fullmatch(r"-?\d[\d,]*(\.\d+)?", t) \
                and len(t.replace(",", "")) >= 4:
            nums.append((l["y"], l["x"], float(t.replace(",", ""))))
    if len(nums) < 3:
        return None, "قیمت‌های تایم‌لاین پیدا نشد"
    nums.sort()
    gaps = sorted(b[0] - a[0] for a, b in zip(nums, nums[1:]) if b[0] - a[0] > 5)
    med = gaps[len(gaps) // 2] if gaps else 60
    runs, run = [], [nums[0]]
    for a_, b_ in zip(nums, nums[1:]):
        if b_[0] - a_[0] > med * 2.2:
            runs.append(run)
            run = []
        run.append(b_)
    runs.append(run)
    nums = min(runs, key=lambda r: min(abs(p[0] - A["y"]) for p in r))
    vals = [p[2] for p in nums]

    def close(v, ref):
        return any(abs(v * m - ref) / ref < 0.03 for m in (1, 1000))

    conf = {}                                                  # نماد مرجع -> شماره‌ی ردیف قیمت
    for key, _rx in TL_KNOWN:
        if key in found:
            hit = [j for j, v in enumerate(vals) if close(v, found[key]["toman"])]
            if len(hit) == 1:
                conf[key] = hit[0]
    if len(conf) < 2 or len(set(conf.values())) < len(conf):
        return None, f"ستون قیمت تایم‌لاین با جدول تأیید نشد (قیمت‌ها: {vals}؛ تأییدشده: {sorted(conf)})"
    ref_usd = (found.get("usdt") or found.get("usd") or {}).get("toman")
    if not ref_usd:
        return None, "قیمت مرجع دلار/تتر در جدول نبود"
    cand = [j for j, v in enumerate(vals) if j not in conf.values() and 0.85 <= v / ref_usd <= 1.15]
    pick = {}
    if "usd" in anch and "herat" in anch:
        if len(cand) == 2:
            first, second = cand                                # ردیف‌ها از بالا به پایین
            pick = {"usd": first, "herat": second} if anch["usd"]["y"] < anch["herat"]["y"] else {"usd": second, "herat": first}
    elif len(cand) == 1:
        pick = {("usd" if "usd" in anch else "herat"): cand[0]}
    if not pick:
        return None, f"ردیف دلار در تایم‌لاین مشخص نشد (قیمت‌ها: {vals}؛ نامزدهای دلار: {cand})"
    out = {}
    for key, j in pick.items():
        y, x, v = nums[j]
        tm = ""
        for l in leaves:
            t = norm(l["t"])
            if TIME_RX.match(t) and abs(l["x"] - x) < 120 and 0 <= l["y"] - y < med:
                tm = t
                break
        out[key] = (v, tm)
    return out, None


def apply_timeline(found, leaves, quiet=False):
    """دلار نقدی تهران و دلار هرات را از تایم‌لاین (زنده) در found می‌گذارد. True اگر دلار از تایم‌لاین آمد."""
    try:
        rows, why = timeline_rows(leaves, found)
    except Exception as e:
        rows, why = None, "خطا: " + repr(e)[:100]
    if not rows:
        if not quiet:
            print("  تایم‌لاین بالا خوانده نشد:", why, flush=True)
        return False
    for k, (v, tm) in rows.items():
        old = (found.get(k) or {}).get("toman")
        found[k] = {"toman": v, "unit": "toman", "change": (found.get(k) or {}).get("change") if k == "usd" else None,
                    "time": tm}
        if not quiet and k == "usd":
            print(f"  دلار از تایم‌لاین بالا: {v} (جدول پایین: {old}) ساعت {tm}", flush=True)
        if not quiet and k == "herat":
            print(f"  دلار هرات از تایم‌لاین بالا: {v} ساعت {tm}", flush=True)
    return "usd" in rows


KNOWN_ROWS = [(r"^دلار آمریکا نقدی تهران$", "usd"), (r"^سکه طرح امامی$", "sekkeh"),
              (r"^(یک )?مثقال طلای آبشده$", "abshodeh"), (r"^(یک )?گرم طلای 18 عیار$", "g18")]
PERSIAN = re.compile(r"[\u0600-\u06FF]")


def dump_ticker(leaves):
    """برای عیب‌یابی: متن‌ها و عددهای اطراف تایم‌لاین با مختصاتشان."""
    try:
        hdr = [l for l in leaves if norm(l["t"]).startswith("آخرین قیمت")]
        y0 = (hdr[0]["y"] - 80) if hdr else 0
        with open("debug/ticker.txt", "w", encoding="utf-8") as fh:
            for l in sorted(leaves, key=lambda l: (l["y"], l["x"])):
                if y0 <= l["y"] <= y0 + 1800:
                    fh.write(f"y={l['y']:.0f}\tx={l['x']:.0f}\tfs={l['fs']:.0f}\t{norm(l['t'])}\n")
    except Exception:
        pass


def herat_calibrated(leaves, found):
    """جایگاه ردیف‌ها را از نمادهای شناخته‌شده (دلار، امامی، آبشده، ۱۸ عیار) یاد می‌گیرد: قیمت‌هایی که تقریباً با
    جدول‌ها برابرند ردیف‌شان را نشان می‌دهند؛ با رگرسیون خطی ردیف «دلار هرات» پیش‌بینی می‌شود."""
    hl = [l for l in leaves if "هرات" in norm(l["t"]) and "دلار" in norm(l["t"]) and len(norm(l["t"])) < 30]
    if not hl or "usd" not in found:
        return None
    L = min(hl, key=lambda l: l["y"])
    prices = []
    for l in leaves:
        t = re.sub(r"^[^\d-]+|[^\d]+$", "", norm(l["t"]))
        if abs(l["y"] - L["y"]) <= 900 and l["x"] < L["x"] - 150 and re.fullmatch(r"-?\d[\d,]*(\.\d+)?", t) and len(t.replace(",", "")) >= 4:
            prices.append((l["y"], float(t.replace(",", ""))))
    if len(prices) < 3:
        return None
    pairs, used = [], set()
    for rx, key in KNOWN_ROWS:
        nm = [l for l in leaves if re.search(rx, norm(l["t"])) and "حواله" not in norm(l["t"])]
        if not nm or key not in found:
            continue
        n = min(nm, key=lambda l: l["y"])
        ref = found[key]["toman"]
        cand = [(abs(v - ref) / ref, y, v) for y, v in prices if abs(v - ref) / ref < 0.05 and y not in used]
        if cand:
            best = min(cand)
            used.add(best[1])
            pairs.append((n["y"], best[1]))
    if len(pairs) < 2:
        return None
    mx, my = sum(p[0] for p in pairs) / len(pairs), sum(p[1] for p in pairs) / len(pairs)
    den = sum((p[0] - mx) ** 2 for p in pairs) or 1
    a = sum((p[0] - mx) * (p[1] - my) for p in pairs) / den
    pred = my + a * (L["y"] - mx)
    ys = sorted(y for y, _ in prices)
    gap = sorted(b - a2 for a2, b in zip(ys, ys[1:]) if b - a2 > 5)
    tol = max(20, 0.45 * (gap[len(gap) // 2] if gap else 60))
    y, v = min(prices, key=lambda p: abs(p[0] - pred))
    if abs(y - pred) > tol or not 0.8 <= v / found["usd"]["toman"] <= 1.25:
        return None
    return v


def herat_from_ticker(leaves, found):
    """«دلار هرات» در تایم‌لاین بالای صفحه است (نام‌ها سمت راست، قیمت‌ها سمت چپ). قیمت‌ها و نام‌ها را
    به ترتیب ردیف جفت می‌کنیم (مستقل از اینکه کدام نمادها در تایم‌لاین هستند) و فقط وقتی می‌پذیریم که
    جفت‌شدنِ نمادهای شناخته‌شده‌ی همان تایم‌لاین (دلار، امامی، آبشده، ۱۸ عیار) با جدول‌ها بخواند."""
    v0 = herat_calibrated(leaves, found)
    if v0:
        return v0, None
    hl = [l for l in leaves if "هرات" in norm(l["t"]) and "دلار" in norm(l["t"]) and len(norm(l["t"])) < 30]
    if not hl:
        return None, "برچسب «دلار هرات» در صفحه پیدا نشد"
    L = min(hl, key=lambda l: l["y"])
    prices = []
    for l in leaves:
        t = re.sub(r"^[^\d-]+|[^\d]+$", "", norm(l["t"]))
        if abs(l["y"] - L["y"]) <= 900 and l["x"] < L["x"] - 150 and re.fullmatch(r"-?\d[\d,]*(\.\d+)?", t) \
                and len(t.replace(",", "")) >= 4:
            prices.append((l["y"], l["x"], float(t.replace(",", ""))))
    if len(prices) < 2:
        return None, "قیمت‌های تایم‌لاین پیدا نشد"
    prices.sort()
    # ردیف‌های تایم‌لاین فاصله‌ی تقریباً یکسان دارند؛ عددهای دیگرِ نزدیک (مثلاً جدول‌ها) با فاصله‌ی بزرگ جدا می‌شوند
    gaps = sorted(b[0] - a[0] for a, b in zip(prices, prices[1:]) if b[0] - a[0] > 5)
    med = gaps[len(gaps) // 2] if gaps else 0
    if med:
        runs, run = [], [prices[0]]
        for a, b in zip(prices, prices[1:]):
            if b[0] - a[0] > med * 2.2:
                runs.append(run)
                run = []
            run.append(b)
        runs.append(run)
        prices = min(runs, key=lambda r: min(abs(p[0] - L["y"]) for p in r))
    pxmax = max(p[1] for p in prices)
    ylo, yhi = prices[0][0] - 45, prices[-1][0] + 55
    names = []
    for l in leaves:
        t = norm(l["t"])
        if ylo <= l["y"] <= yhi and l["x"] > pxmax + 120 and PERSIAN.search(t) and ":" not in t and 3 <= len(t) <= 30:
            names.append(l)
    names.sort(key=lambda l: l["y"])
    # ردیف‌های هم‌ارتفاع (مثلاً دو متن در یک ردیف) را یکی کن
    rows = []
    for l in names:
        if rows and abs(l["y"] - rows[-1]["y"]) < 20:
            continue
        rows.append(l)
    if len(rows) != len(prices):
        return None, f"تعداد نام‌ها ({len(rows)}) با تعداد قیمت‌ها ({len(prices)}) نمی‌خواند"
    paired = [(norm(n["t"]), p[2]) for n, p in zip(rows, prices)]
    ok = 0
    for name, val in paired:
        for rx, key in KNOWN_ROWS:
            if re.search(rx, name) and "حواله" not in name and key in found:
                ref = found[key]["toman"]
                if abs(val - ref) / ref > 0.03:
                    return None, f"جفت‌شدن ترتیبی با جدول نمی‌خواند ({key}: {val} / {ref})"
                ok += 1
    if ok < 2:
        return None, "برای تأیید جفت‌شدن، نماد مرجع کافی نبود"
    for name, val in paired:
        if "هرات" in name and "دلار" in name:
            return val, None
    return None, "ردیف هرات در جفت‌ها نبود"


def herat_from_select(page, found):
    """راه دوم: اگر «دلار هرات» در لیست کشویی نمادها باشد، پنل تحلیلش قیمت زنده‌اش را بالای صفحه نشان می‌دهد."""
    sel = find_symbol_select(page)
    if not sel or "usd" not in found:
        return None, "لیست کشویی یا قیمت دلار نیست"
    k = next((i for i, o in enumerate(sel["opts"]) if "هرات" in norm(o["t"]) and "دلار" in norm(o["t"])), None)
    if k is None:
        return None, "«دلار هرات» در لیست کشویی نیست"
    loc = page.locator("select").nth(sel["i"])
    box = loc.bounding_box() or {"y": 0}
    loc.select_option(index=k, force=True, timeout=5000)
    want = sym_key(sel["opts"][k]["t"])
    ok = False
    for _ in range(16):
        page.wait_for_timeout(500)
        a = analysis_from(page.evaluate(JS))
        if a and sym_key(a.get("name") or "") == want:
            ok = True
            break
    if not ok:
        return None, "پنل هرات بارگذاری نشد"
    page.wait_for_timeout(1000)
    sy = box["y"] + page.evaluate("window.scrollY")
    best = None
    for l in page.evaluate(JS)["leaves"]:
        t = re.sub(r"^[^\d-]+|[^\d]+$", "", norm(l["t"]))
        if sy - 20 <= l["y"] <= sy + 450 and re.fullmatch(r"\d[\d,]*(\.\d+)?", t) and l["fs"] >= 18:
            v = float(t.replace(",", ""))
            if 0.8 <= v / found["usd"]["toman"] <= 1.25 and (best is None or l["fs"] > best[0]):
                best = (l["fs"], v)
    return (best[1], None) if best else (None, "قیمت بالای پنل پیدا نشد")


def sanity(found):
    """قیمتی که با قیمت‌های دیگر نمی‌خواند (مثلاً دلار هرات برابر قیمت طلا) منتشر نمی‌شود."""
    f, rej = dict(found), []

    def drop(k, why):
        if k in f:
            rej.append(f"{k}: {why}")
            del f[k]
    usd = f["usd"]["toman"] if "usd" in f else None
    if usd:
        for k, lo, hi in (("herat", .93, 1.07), ("usdt", .8, 1.25), ("aed", .2, .33)):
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


FRAMES = [("weekly", r"Weekly"), ("daily", r"Daily"), ("h5", r"[5۵]\s*Hours?"), ("h1", r"[1۱]\s*Hours?")]
PRIMARY_FRAME = "daily"
JS_LIGHT = r"""() => {
  const txt = e => (e.innerText || e.textContent || '').replace(/\s+/g, ' ').trim();
  const sections = []; let heading = '';
  document.querySelectorAll('h1,h2,h3,h4,table').forEach(el => {
    if (el.tagName !== 'TABLE') { const t = txt(el); if (t) heading = t; return; }
    sections.push({heading, rows: [...el.querySelectorAll('tr')].map(tr => [...tr.querySelectorAll('th,td')].map(c => c.innerText.trim()))});
  });
  return {sections, body: document.body.innerText};
}"""
ACTIVE_JS = r"""() => {
  const want = /^(weekly|daily|[5۵]\s*hours?|[1۱]\s*hours?)$/i;
  const it = [...document.querySelectorAll('button,a,div,span,li,label')].filter(e => {
    if (e.children.length > 0) return false;
    const r = e.getBoundingClientRect();
    return want.test((e.innerText || '').trim()) && r.width > 0 && r.height > 0;
  }).map(e => ({t: e.innerText.trim(),
                k: getComputedStyle(e).backgroundColor + '|' + (e.parentElement ? getComputedStyle(e.parentElement).backgroundColor : '') + '|' + e.className}));
  const cnt = {}; it.forEach(x => cnt[x.k] = (cnt[x.k] || 0) + 1);
  const keys = Object.keys(cnt);
  let active = null;
  if (it.length >= 3 && keys.length === 2) { const minority = keys.find(k => cnt[k] === 1); if (minority) active = it.find(x => x.k === minority).t; }
  return {n: it.length, active};
}"""


def frame_id(text):
    t = norm(text).lower()
    if t.startswith("week"):
        return "weekly"
    if t.startswith("daily"):
        return "daily"
    if re.match(r"5\s*hour", t):
        return "h5"
    if re.match(r"1\s*hour", t):
        return "h1"
    return None


def click_frame(page, fid):
    rx = dict(FRAMES)[fid]
    pat = re.compile(rf"^\s*{rx}\s*$", re.I)
    for getter in (lambda: page.get_by_role("button", name=pat), lambda: page.get_by_text(pat)):
        try:
            loc = getter()
            for k in range(min(loc.count(), 6)):
                el = loc.nth(k)
                if el.is_visible():
                    try:
                        el.scroll_into_view_if_needed(timeout=3000)
                        el.click(timeout=4000)
                    except Exception:
                        el.evaluate("e => e.click()")             # اگر چیزی روی دکمه افتاده بود
                    return True
        except Exception:
            continue
    try:                                                          # آخرین راه: کلیک مستقیم با جاوااسکریپت
        return bool(page.evaluate(
            """(rx) => { const re = new RegExp(rx, 'i');
              const el = [...document.querySelectorAll('button,a,div,span,li,label')].find(e =>
                e.children.length === 0 && re.test((e.innerText || '').trim()) && e.getBoundingClientRect().width > 0);
              if (!el) return false; el.click(); return true; }""", rf"^\s*{rx}\s*$"))
    except Exception:
        return False


def wait_frame_active(page, fid, ms=3000):
    """منتظر می‌ماند دکمه‌ی همان بازه فعال (هایلایت) شود. اگر تشخیص ممکن نبود True برمی‌گرداند."""
    t0 = time.time()
    while (time.time() - t0) * 1000 < ms:
        try:
            r = page.evaluate(ACTIVE_JS)
        except Exception:
            return True
        if r["active"] is None:
            page.wait_for_timeout(500)                    # قابل تشخیص نیست؛ فقط کمی صبر
            return True
        if frame_id(r["active"]) == fid:
            return True
        page.wait_for_timeout(300)
    return False


def read_panel(page, want, prev_name, prev_sig, min_wait=2200, max_wait=12000, validate=None, require_change=True):
    """منتظر می‌ماند پنل تحلیلِ «همین نماد/همین بازه» واقعاً تازه شود و دو بار پشت‌سرهم یکسان بخوانَد.
    مشکل قبلی: منبع گاهی بیش از چند ثانیه عدد‌های نماد یا بازه‌ی قبلی را نشان می‌دهد و فقط «گذشتن زمان» کافی نبود.
    حالا خوانش فقط وقتی پذیرفته می‌شود که (۱) با خوانش قبلی فرق کرده باشد (مگر تغییری انتظار نرود) و
    (۲) با قیمت فعلی همین نماد بخواند (validate). در غیر این صورت صبر می‌کند و در نهایت None برمی‌گرداند."""
    t0, last_sig, stable, last_name, why = time.time(), None, 0, None, ""
    while (time.time() - t0) * 1000 < max_wait:
        page.wait_for_timeout(450)
        try:
            a = analysis_from({**page.evaluate(JS_LIGHT), "leaves": []})
        except Exception:
            continue
        if not a or not a.get("name"):
            continue
        ck = sym_key(a["name"])
        last_name = a["name"]
        if not (ck == want or ((want in ck or ck in want) and ck != prev_name)):
            stable = 0
            continue
        if not (a["ma"] or a["indicators"] or a["pivots"]):
            continue
        sig = json.dumps([a["pivots"], a["indicators"], a["ma"]], sort_keys=True, ensure_ascii=False)
        stable = stable + 1 if sig == last_sig else 1
        last_sig = sig
        if stable < 2:
            continue
        changed = sig != prev_sig
        if require_change and not changed:
            why = "تغییری نسبت به خوانش قبلی نکرده"
            continue
        if not require_change and not changed and (time.time() - t0) * 1000 < min_wait:
            continue
        if validate is not None:
            ok, vwhy = validate(a)
            if not ok:
                why = vwhy
                continue
        try:
            full = analysis_from(page.evaluate(JS))           # نسخه‌ی کامل (با فونت‌ها برای جمع‌بندی)
        except Exception:
            continue
        if full and sym_key(full.get("name") or "") == ck:
            return full, sig, ck, None
    return None, None, None, (last_name or "") + ((" | " + why) if why else "")


# ---------------------------------------------------------------- اعتبارسنجی اعداد تحلیل با قیمت فعلی
# پنل تحلیل منبع گاهی عددهای نماد قبلی را نشان می‌دهد (مثلاً مثقال با اعداد سکه امامی) یا واحدش فرق دارد (هزار تومان).
# هر خوانش با قیمت فعلی همان نماد سنجیده می‌شود؛ اگر نخواند منتشر نمی‌شود (خوانش قبلیِ درست می‌ماند).
EXTRA_KEYS = [("abshodeh", r"مثقال"), ("g18", r"طلای?\s*18|18\s*عیار"), ("ounce", r"انس|ounce|xau")]
SCALES = (1, 1000, 0.001, 10, 0.1, 100, 0.01)
FRAME_TOL = {"weekly": .25, "daily": .15, "h5": .10, "h1": .08, "default": .25}


def price_key(label):
    t = norm(label or "")
    for key, pat in list(CHART_KEYS) + EXTRA_KEYS:
        if re.search(pat, t):
            return key
    return None


def fit_scale(p, cur, tol):
    if not isinstance(p, (int, float)) or p <= 0 or not cur or cur <= 0:
        return None
    for k in SCALES:
        if abs(p * k / cur - 1) <= tol:
            return k
    return None


def check_frame(fr, key, ref, fid="default"):
    """(درست؟، توضیح). اگر واحد فرق داشت (مثلاً هزار تومان) اعداد قیمتی همین‌جا به واحد قیمت‌های سایت برمی‌گردند."""
    cur = (ref or {}).get(key)
    if not key or not cur:
        return True, "بدون مرجع قیمت"
    tol = FRAME_TOL.get(fid, .25)
    rows = [r for r in (fr.get("pivots") or []) if isinstance(r, dict) and r.get("p") is not None]
    if not rows:
        return True, "بدون نقطه‌ی محوری"
    scales = {fit_scale(r.get("p"), cur, tol) for r in rows}
    if None in scales or len(scales) != 1:
        return False, f"محوری {rows[0].get('p')} با قیمت فعلی {cur} نمی‌خواند"
    k = scales.pop()
    if k != 1:
        for r in fr.get("pivots") or []:
            for f in ("s2", "s1", "p", "r1", "r2"):
                if isinstance(r.get(f), (int, float)):
                    r[f] = round(r[f] * k, 6)
        for r in fr.get("ma") or []:
            for kind in ("simple", "exp"):
                if isinstance(r.get(kind), dict) and isinstance(r[kind].get("value"), (int, float)):
                    r[kind]["value"] = round(r[kind]["value"] * k, 6)
        fr["scale"] = k
    return True, f"مقیاس {k}"


def frame_ok(fr, key, ref, fid):
    """مثل check_frame ولی چیزی را تغییر نمی‌دهد (برای تصمیم‌گیری هنگام انتظار)."""
    import copy
    return check_frame(copy.deepcopy(fr), key, ref, fid)


def grab_analyses(page, prev, errors, ref=None):
    """همه‌ی نمادها × چهار تایم‌فریم (هفتگی، روزانه، ۵ ساعته، ۱ ساعته) را می‌خواند."""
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
    prev_sig = None
    frames_ok = None                                  # آیا دکمه‌های تایم‌فریم در صفحه هست؟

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
        pkey = price_key(o["label"])
        base, sig, ck, last_name = read_panel(page, want, prev_name, prev_sig, validate=lambda a: frame_ok(a, pkey, ref, "default"))
        for attempt in range(2):                      # عددهای نماد قبلی؟ یک بار به نماد دیگری برو و برگرد
            if not base:
                break
            okb, why = check_frame(base, pkey, ref, "default")
            if okb:
                break
            print(f"  ⚠ {o['label']}: {why} (تلاش {attempt + 1})", flush=True)
            try:
                loc.select_option(index=opts[(o["k"] != opts[0]["k"]) and 0 or min(1, len(opts) - 1)]["k"], force=True, timeout=5000)
                page.wait_for_timeout(1200)
                loc.select_option(index=o["k"], force=True, timeout=5000)
            except Exception:
                pass
            base, sig, ck, last_name = read_panel(page, want, "", None, validate=lambda a: frame_ok(a, pkey, ref, "default"))
        if base and not check_frame(base, pkey, ref, "default")[0]:
            errors[o["id"]] = f"اعداد تحلیل «{o['label']}» با قیمت فعلی نمی‌خواند؛ منتشر نشد"
            print("  ✗", errors[o["id"]], flush=True)
            continue
        if not base:
            errors[o["id"]] = f"تحلیل «{o['label']}» بارگذاری نشد" + (f" (نام در پنل: {last_name})" if last_name else "")
            print("  ✗", errors[o["id"]], flush=True)
            continue
        prev_name, prev_sig = ck, sig
        frames = {}
        now_t = time.time()
        for fid, _ in FRAMES:
            if time.time() > t_end + 40:              # فرصت اضافه برای تمام کردن همین نماد
                break
            try:
                act_before = frame_id((page.evaluate(ACTIVE_JS) or {}).get("active") or "")
            except Exception:
                act_before = None
            if not click_frame(page, fid):
                errors[f"{o['id']}/{fid}"] = "دکمه‌ی تایم‌فریم پیدا نشد"
                frames_ok = frames_ok or False
                continue
            frames_ok = True
            if not wait_frame_active(page, fid):
                errors[f"{o['id']}/{fid}"] = "دکمه‌ی تایم‌فریم فعال نشد"
                continue
            fr, fsig, fck, lname = read_panel(page, want, "", prev_sig, validate=lambda a, _f=fid: frame_ok(a, pkey, ref, _f),
                                              require_change=(act_before != fid))
            if not fr:
                errors[f"{o['id']}/{fid}"] = "تحلیل این تایم‌فریم بارگذاری نشد" + (f" (نام در پنل: {lname})" if lname else "")
                continue
            okf, whyf = check_frame(fr, pkey, ref, fid)
            if not okf:
                errors[f"{o['id']}/{fid}"] = f"اعداد این تایم‌فریم نخواند: {whyf}"
                continue
            prev_sig = fsig
            fr["captured_at"] = time.time()
            frames[fid] = fr
        if not frames:
            if frames_ok is False:                    # صفحه اصلاً تایم‌فریم ندارد: همان پنل پیش‌فرض
                base["captured_at"] = now_t
                frames["default"] = base
            else:
                errors[o["id"]] = f"هیچ تایم‌فریمی برای «{o['label']}» خوانده نشد"
                print("  ✗", errors[o["id"]], flush=True)
                continue
        old = (prev_by.get(o["id"]) or {}).get("frames") or {}
        for fid, fr in old.items():                   # تایم‌فریمی که این بار نیامد، خوانش قبلی (تازه‌تر از ۲۴ ساعت) می‌ماند
            if fid not in frames and time.time() - fr.get("captured_at", 0) < ANALYSIS_MAX_AGE:
                frames[fid] = fr
        results[o["id"]] = make_entry(o, frames)
        got = {k: v["overall"].get("verdict") for k, v in frames.items()}
        print(f"  ✓ {o['label']}: {got}", flush=True)
        prev_name = want

    final, now = [], time.time()
    for o in opts:                                    # به ترتیب لیست سایت؛ قدیمی‌ها نگه داشته می‌شوند
        x = results.get(o["id"]) or prev_by.get(o["id"])
        if x and now - x.get("captured_at", 0) < ANALYSIS_MAX_AGE:
            final.append(x)
    return final, (start + done) % max(n, 1), results


def make_entry(o, frames):
    primary = PRIMARY_FRAME if PRIMARY_FRAME in frames else ("default" if "default" in frames else next(iter(frames)))
    p = frames[primary]
    e = {"id": o["id"], "label": o["label"], "name": p.get("name"), "frames": frames, "primary": primary,
         "captured_at": time.time()}
    for k in ("stamp", "pivots", "indicators", "ind_summary", "ma", "ma_summary", "overall"):
        e[k] = p.get(k)                               # کپی بازه‌ی اصلی در سطح بالا (برای ربات تلگرام)
    return e



# ---------------------------------------------------------------- نمودار (کندل)
CHART_KEYS = [  # کلید سایت ← الگوی نام نماد در لیست کشویی منبع (به ترتیب اولویت)
    ("usd", r"^دلار آمریکا$"), ("herat", r"هرات"), ("aed", r"درهم"), ("usdt", r"تتر"),
    ("g18", r"گرم طلا.*18|18.*گرم"), ("abshodeh", r"آبشده"), ("sekkeh", r"امامی"), ("bahar", r"بهار"),
    ("nim", r"نیم"), ("rob", r"ربع"), ("gerami", r"گرمی"), ("ounce", r"اونس")]
CHART_NAMES = {"usd": "دلار آمریکا", "herat": "دلار هرات", "aed": "درهم امارات", "usdt": "تتر",
               "g18": "طلای ۱۸ عیار (هر گرم)", "abshodeh": "آب‌شده (مثقال)", "sekkeh": "سکه امامی",
               "bahar": "سکه بهار آزادی", "nim": "نیم‌سکه", "rob": "ربع‌سکه", "gerami": "سکه گرمی", "ounce": "اونس جهانی طلا ($)"}
FRAME_TO_TF = {"h1": "h1", "daily": "d1", "weekly": "w1"}      # بازه‌ی منبع ← کلید ذخیره
TF_KEEP = {"h1": 1000, "d1": 1000, "w1": 400}                    # حداکثر تعداد کندل نگه‌داشته‌شده
M5_KEEP = 1728                                                               # ۶ روز کندل ۵ دقیقه‌ای
CHART_JS = r"""() => {
  const H = window.Highcharts;
  if (!H || !H.charts) return {err: 'Highcharts در صفحه نیست'};
  const alive = H.charts.filter(c => c && c.container && c.series);
  const vis = alive.filter(c => document.body.contains(c.container) && c.container.getBoundingClientRect().width > 0);
  const order = (vis.length ? vis : alive).slice().reverse();          // جدیدترین نمودار اول (نمودارهای قدیمیِ نمادهای قبلی ممکن است بمانند)
  const info = [];
  for (const ch of order) {
    for (const s of (ch.series || [])) {
      info.push((s.type || '?') + ':' + (s.name || ''));
      if (!['candlestick', 'ohlc'].includes(s.type)) continue;
      const xs = s.xData || [], ys = s.yData || [];
      if (xs.length && ys.length && Array.isArray(ys[0]) && ys[0].length >= 4)
        return {name: s.name || '', type: s.type, data: xs.map((x, i) => [x, ys[i][0], ys[i][1], ys[i][2], ys[i][3]]), charts: order.length};
      const od = s.options && s.options.data;
      if (od && od.length && Array.isArray(od[0]) && od[0].length >= 5)
        return {name: s.name || '', type: s.type, data: od.map(r => r.slice(0, 5)), charts: order.length};
    }
  }
  return {err: 'سری کندلی پیدا نشد', info};
}"""


def find_ohlc(obj, depth=0):
    """در یک پاسخ JSON دنبال آرایه‌ی کندل می‌گردد: ردیف‌هایی مثل [زمان, باز, بالا, پایین, بسته]."""
    if depth > 5:
        return None
    if isinstance(obj, list):
        if len(obj) >= 5 and all(isinstance(r, list) and len(r) >= 5 for r in obj[:5]):
            rows = []
            for r in obj:
                try:
                    t, o, h, l, c = (float(x) for x in r[:5])
                except Exception:
                    return None
                rows.append([t * 1000 if t < 1e11 else t, o, h, l, c])
            if rows and all(r[0] > 1e11 for r in rows[:5]):
                return rows
            return None
        for it in obj[:20]:
            r = find_ohlc(it, depth + 1)
            if r:
                return r
    elif isinstance(obj, dict):
        for v in list(obj.values())[:30]:
            r = find_ohlc(v, depth + 1)
            if r:
                return r
    return None


def net_candles(net, since):
    """پاسخ‌های شبکه که بعد از زمان since آمده‌اند را می‌خواند و اولین آرایه‌ی کندل را برمی‌گرداند."""
    for ts, resp in reversed(net):
        if ts < since:
            break
        try:
            if "json" not in (resp.headers.get("content-type") or "") and not resp.url.endswith(".json"):
                continue
            rows = find_ohlc(json.loads(resp.text()))
        except Exception:
            continue
        if rows:
            return rows, resp.url
    return None, None


def chart_key(label):
    n = norm(label)
    for key, rx in CHART_KEYS:
        if re.search(rx, n):
            return key
    return None


def clean_candles(rows):
    out, last = [], None
    for r in rows:
        try:
            t, o, h, l, c = (float(x) for x in r[:5])
        except Exception:
            continue
        if not (o > 0 and h > 0 and l > 0 and c > 0) or h < l:
            continue
        if last is not None and t <= last:
            continue
        last = t
        out.append([int(t), round(o, 4), round(h, 4), round(l, 4), round(c, 4)])
    return out


def read_chart(page):
    try:
        return page.evaluate(CHART_JS)
    except Exception as e:
        return {"err": repr(e)[:100]}


def grab_charts(page, errors):
    """نمادهای سایت را یکی‌یکی انتخاب می‌کند، چهار تایم‌فریم منبع (۱ ساعت، ۵ ساعت، روزانه، هفتگی) را می‌زند و
    کندل‌های داخل نمودار منبع (Highcharts) را می‌خواند. فقط وقتی ذخیره می‌کند که نام سری با نماد بخواند."""
    sel = find_symbol_select(page)
    if not sel:
        errors["_select"] = "لیست کشویی انتخاب نماد پیدا نشد"
        return []
    wanted, seen = [], set()
    for k, o in enumerate(sel["opts"]):
        label = norm(o["t"])
        if not label or o["d"] or (any(x["v"] for x in sel["opts"]) and not o["v"]):
            continue
        key = chart_key(label)
        if key and key not in seen:
            seen.add(key)
            wanted.append({"k": k, "key": key, "label": label})
    print(f"{len(wanted)} نماد نمودار:", [w["key"] for w in wanted], flush=True)
    os.makedirs("charts", exist_ok=True)
    loc = page.locator("select").nth(sel["i"])
    t_end = time.time() + ANALYSIS_BUDGET
    done_keys = []
    seen_sig = {}
    prices_now = jload("prices.json", {})
    net, net_log = [], []
    page.on("response", lambda r: net.append((time.time(), r)))
    prev_pname = ""
    for w in wanted:
        if time.time() > t_end:
            errors[w["key"]] = "زمان تمام شد؛ اجرای بعدی"
            continue
        try:
            loc.select_option(index=w["k"], force=True, timeout=5000)
        except Exception as e:
            errors[w["key"]] = "انتخاب نماد ممکن نشد: " + repr(e)[:100]
            continue
        want = sym_key(w["label"])
        base, _sg, ck0, _ln = read_panel(page, want, prev_pname, None, min_wait=800)   # مطمئن شو صفحه به همین نماد رفته
        if ck0:
            prev_pname = ck0
        try:
            page.evaluate("(document.querySelector('.highcharts-container')||{scrollIntoView(){}}).scrollIntoView({block:'center'})")
        except Exception:
            pass
        tfs, prev_sig = {}, None
        r0 = read_chart(page)                                # وضعیت فعلی نمودار؛ هر بازه باید با آن فرق کند
        if r0.get("data"):
            d0 = r0["data"]
            prev_sig = (len(d0), d0[0][0], d0[-1][0])
        for fid, _ in FRAMES:
            if fid == "h5":                                  # ۴ ساعته از روی کندل ۱ ساعته ساخته می‌شود؛ ۵ ساعته لازم نیست
                continue
            if not click_frame(page, fid):
                errors[f"{w['key']}/{fid}"] = "دکمه‌ی تایم‌فریم پیدا نشد"
                continue
            t_click = time.time()
            wait_frame_active(page, fid)
            got, last_err = None, ""
            for _ in range(18):                              # تا ~۹ ثانیه برای عوض شدن داده‌ی نمودار
                page.wait_for_timeout(500)
                r = read_chart(page)
                if r.get("err") or not r.get("data"):
                    last_err = r.get("err") or "داده‌ی خالی"
                    continue
                ck = sym_key(r.get("name") or "")
                if ck and not (ck == want or want in ck or ck in want):
                    last_err = f"نام سری ({r.get('name')}) با نماد نمی‌خواند"
                    continue
                d = r["data"]
                sig = (len(d), d[0][0], d[-1][0])
                if sig != prev_sig and sig != seen_sig.get(fid):
                    got = d
                    prev_sig = sig
                    break
                last_err = "داده‌ی نماد قبلی هنوز روی نمودار است"
            if not got:                                      # راه دوم: داده‌ی JSON که خود صفحه همین الان از شبکه گرفته
                rows, url = net_candles(net, t_click - 1)
                if rows:
                    c2 = clean_candles(rows)
                    if len(c2) >= 5 and ratio_ok(w["key"], c2[-1][4], prices_now):
                        sg = (len(c2), c2[0][0], c2[-1][0])
                        if sg != seen_sig.get(fid):
                            got, prev_sig = c2, sg
                            net_log.append({"key": w["key"], "frame": fid, "url": url[:160], "n": len(c2)})
            if not got:
                errors[f"{w['key']}/{fid}"] = "کندل بارگذاری نشد: " + last_err
                continue
            c = clean_candles(got)
            if len(c) >= 5 and not ratio_ok(w["key"], c[-1][4], prices_now):
                errors[f"{w['key']}/{fid}"] = f"رد شد: قیمت کندل ({c[-1][4]}) با قیمت امروز نمی‌خواند"
                continue
            if len(c) >= 5:
                seen_sig[fid] = prev_sig
                tfs[FRAME_TO_TF[fid]] = c[-TF_KEEP[FRAME_TO_TF[fid]]:]
        if tfs:
            json.dump({"key": w["key"], "name": CHART_NAMES.get(w["key"], w["label"]), "updated": time.time(), "tf": tfs},
                      open(f"charts/{w['key']}.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
            done_keys.append(w["key"])
            print(f"  ✓ نمودار {w['key']}: " + ", ".join(f"{k}={len(v)}" for k, v in tfs.items()), flush=True)
        else:
            print(f"  ✗ نمودار {w['key']}: هیچ تایم‌فریمی خوانده نشد", flush=True)
    try:
        urls = []
        for ts, r in net[-400:]:
            ct = r.headers.get("content-type") or ""
            if "json" in ct or r.url.endswith(".json"):
                urls.append({"url": r.url[:200], "status": r.status, "type": ct[:40]})
        json.dump({"used": net_log, "json_responses": urls[-60:]}, open("debug/chart_net.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    except Exception:
        pass
    return done_keys


def wk_cfg():
    url, tok = os.environ.get("LIVE_URL", ""), os.environ.get("LIVE_TOKEN", "")
    return (url.rstrip("/"), tok) if url and tok and os.environ.get("CHARTS_PRIVATE", "1") != "0" else None


WK_FILE = {"src": "charts/{k}.json", "own": "charts/own-{k}.json", "m5": "charts/m5-{k}.json"}


def wk_pull(kinds):
    """وضعیت ذخیره‌شده‌ی کندل‌ها را از Worker می‌گیرد (داده‌ی نمودار در مخزن عمومی نگه داشته نمی‌شود)."""
    cfg = wk_cfg()
    if not cfg:
        return
    os.makedirs("charts", exist_ok=True)
    for key in CHART_NAMES:
        for kind in kinds:
            try:
                r = requests.get(cfg[0] + "/admin/data", params={"key": key, "kind": kind}, timeout=15,
                                 headers={"Authorization": "Bearer " + cfg[1]})
                d = r.json() if r.ok else {}
            except Exception:
                continue
            if not d:
                continue
            obj = {"key": key, "m5": d.get("m5", [])} if kind == "m5" else {"key": key, "tf": d}
            json.dump(obj, open(WK_FILE[kind].format(k=key), "w", encoding="utf-8"), separators=(",", ":"))


def wk_push(kinds):
    cfg = wk_cfg()
    if not cfg:
        return
    for key in CHART_NAMES:
        for kind in kinds:
            path = WK_FILE[kind].format(k=key)
            if not os.path.exists(path):
                continue
            try:
                d = json.load(open(path, encoding="utf-8"))
                data = {"m5": d.get("m5", [])} if kind == "m5" else d.get("tf", {})
                if not data or not any(data.values()):
                    continue
                r = requests.post(cfg[0] + "/admin/data", json={"key": key, "kind": kind, "data": data}, timeout=30,
                                  headers={"Authorization": "Bearer " + cfg[1]})
                if not r.ok:
                    print("  push", key, kind, r.status_code, flush=True)
            except Exception as e:
                print("  push خطا:", key, kind, repr(e)[:80], flush=True)


def update_charts_index():
    syms = []
    for key, _ in CHART_KEYS:
        if any(os.path.exists(f"charts/{p}{key}.json") for p in ("", "m5-", "own-")):
            syms.append({"key": key, "name": CHART_NAMES[key]})
    if syms:
        json.dump({"updated": time.time(), "symbols": syms}, open("charts/index.json", "w", encoding="utf-8"),
                  ensure_ascii=False, separators=(",", ":"))


def sample_prices(page, tehran, first_found, seconds):
    """چند بار پشت‌سرهم جدول‌ها را می‌خواند تا برای هر قیمت باز/بالا/پایین/بسته‌ی همین چند دقیقه ساخته شود."""
    ohlc = {k: [v["toman"]] * 4 for k, v in first_found.items() if k in CHART_NAMES}   # o,h,l,c
    t_end = time.time() + seconds
    n = 1
    while time.time() < t_end:
        page.wait_for_timeout(12000)
        try:
            _d = page.evaluate(JS)
            tables = parse_market({**_d})
            found = pick_core(tables, {})
            if "g18" in found:
                apply_timeline(found, _d.get("leaves", []), quiet=True)
        except Exception:
            continue
        n += 1
        for k, v in found.items():
            if k in ohlc and v["toman"] > 0:
                o = ohlc[k]
                o[1], o[2], o[3] = max(o[1], v["toman"]), min(o[2], v["toman"]), v["toman"]
    return ohlc, n


def update_m5(ohlc, now_ms):
    """کندل ۵ دقیقه‌ای را به فایل هر نماد اضافه می‌کند (اگر هم‌بازه بود ادغام می‌کند)."""
    os.makedirs("charts", exist_ok=True)
    t0 = int(now_ms // 300000 * 300000)
    for key, (o, h, l, c) in ohlc.items():
        path = f"charts/m5-{key}.json"
        try:
            bars = json.load(open(path, encoding="utf-8")).get("m5", [])
        except Exception:
            bars = []
        if bars and bars[-1][0] == t0:
            b = bars[-1]
            b[2], b[3], b[4] = max(b[2], h), min(b[3], l), c
        elif not bars or bars[-1][0] < t0:
            bars.append([t0, o, h, l, c])
        json.dump({"key": key, "m5": bars[-M5_KEEP:]}, open(path, "w", encoding="utf-8"), separators=(",", ":"))
        try:
            merge_own(key, now_ms, o, h, l, c)
        except Exception as e:
            print("ثبت کندل خودی ناموفق:", key, repr(e)[:100], flush=True)



TEH_MS = 12600000          # +03:30
OWN_KEEP = {"h1": 1000, "d1": 1000, "w1": 400}


def ratio_ok(key, close, prices=None):
    """کندلی که قیمتش با قیمت امروزِ همین نماد نمی‌خواند (مثلاً نمودار دلار روی سکه) پذیرفته نمی‌شود."""
    prices = prices if prices is not None else jload("prices.json", {})
    ref = (prices.get(key) or {}).get("toman")
    if not ref or not close:
        return True
    return 0.6 <= close / ref <= 1.6


def _bucket(tf, ms):
    if tf == "h1":
        return (ms + TEH_MS) // 3600000 * 3600000 - TEH_MS
    if tf == "d1":
        return (ms + TEH_MS) // 86400000 * 86400000 - TEH_MS
    off = 2 * 86400000                                   # هفته‌ی ایران از شنبه شروع می‌شود
    return (ms + TEH_MS - off) // 604800000 * 604800000 + off - TEH_MS


def merge_own(key, now_ms, o, h, l, c):
    """کندل ۱ ساعته، روزانه و هفتگیِ «خودِ سایت» را از نمونه‌های قیمت می‌سازد؛ وقتی منبع خالی یا اشتباه بود جایگزین می‌شود."""
    path = f"charts/own-{key}.json"
    try:
        tf = json.load(open(path, encoding="utf-8")).get("tf", {})
    except Exception:
        tf = {}
    for name, keep in OWN_KEEP.items():
        bars = tf.get(name, [])
        b = _bucket(name, int(now_ms))
        if bars and bars[-1][0] == b:
            x = bars[-1]
            x[2], x[3], x[4] = max(x[2], h), min(x[3], l), c
        elif not bars or bars[-1][0] < b:
            bars.append([b, bars[-1][4] if bars else o, max(h, o), min(l, o), c])
            x = bars[-1]
            x[2], x[3] = max(x[2], h, x[1]), min(x[3], l, x[1])
        tf[name] = bars[-keep:]
    json.dump({"key": key, "tf": tf}, open(path, "w", encoding="utf-8"), separators=(",", ":"))


def purge_bad_charts():
    """فایل‌های نموداری که قبلاً با داده‌ی نماد دیگر ذخیره شده‌اند را پاک می‌کند."""
    prices = jload("prices.json", {})
    for key, _ in CHART_KEYS:
        path = f"charts/{key}.json"
        if not os.path.exists(path):
            continue
        try:
            d = json.load(open(path, encoding="utf-8"))
        except Exception:
            os.remove(path)
            continue
        tf = {k: v for k, v in (d.get("tf") or {}).items() if v and ratio_ok(key, v[-1][4], prices)}
        if len(tf) != len(d.get("tf") or {}):
            print(f"نمودار اشتباه حذف شد: {key}", flush=True)
        if tf:
            d["tf"] = tf
            json.dump(d, open(path, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        else:
            os.remove(path)


# ---------------------------------------------------------------- پخش زنده‌ی قیمت (Cloudflare Worker)
def post_live(url, token, found, tries=2):
    payload = {"prices": {k: {"toman": v["toman"], "time": v.get("time") or "", "change": v.get("change"),
                              "unit": v.get("unit", "toman")} for k, v in found.items()}}
    for _ in range(tries):
        try:
            r = requests.post(url.rstrip("/") + "/ingest", json=payload, timeout=10,
                              headers={"Authorization": "Bearer " + token})
            if r.ok:
                return True
            print("  ingest:", r.status_code, r.text[:100], flush=True)
        except Exception as e:
            print("  ingest خطا:", repr(e)[:100], flush=True)
        time.sleep(1)
    return False


def m1_update(bars1, pending, found, now_ms):
    """قیمت‌های همین لحظه را در کندل ۱ دقیقه‌ی در حال ساخت می‌ریزد؛ کندل دقیقه‌ی قبل به صف ارسال می‌رود."""
    t0 = int(now_ms) // 60000 * 60000
    for k, v in found.items():
        if k not in CHART_NAMES:
            continue
        pr = v.get("toman")
        if not isinstance(pr, (int, float)) or pr <= 0:
            continue
        cur = bars1.get(k)
        if cur and cur[0] == t0:
            cur[2], cur[3], cur[4] = max(cur[2], pr), min(cur[3], pr), pr
        else:
            if cur:
                pending.setdefault(k, []).append(cur)
                del pending[k][:-400]                              # سقف صف اگر Worker مدتی در دسترس نبود
            o = cur[4] if cur else pr
            bars1[k] = [t0, o, max(o, pr), min(o, pr), pr]


def post_bars(url, token, pending):
    """کندل‌های ۱ دقیقه‌ی بسته‌شده را یک‌جا به Worker می‌فرستد. True اگر ذخیره شد."""
    if not pending:
        return True
    try:
        r = requests.post(url.rstrip("/") + "/admin/bars", json={"bars": pending}, timeout=20,
                          headers={"Authorization": "Bearer " + token})
        if r.ok:
            return True
        print("  bars:", r.status_code, r.text[:100], flush=True)
    except Exception as e:
        print("  bars خطا:", repr(e)[:100], flush=True)
    return False


def live_loop(page, url, token, seconds, interval):
    """صفحه‌ی منبع را باز نگه می‌دارد (خودش از سوکت قیمت زنده می‌گیرد) و هر چند ثانیه قیمت‌ها را به Worker می‌فرستد."""
    t_end = time.time() + seconds
    herat, ok_n, bad_n, last_reload, i = None, 0, 0, time.time(), 0
    prev = jload("prices.json", {})
    bars1, pending, last_flush = {}, {}, time.time()
    while time.time() < t_end:
        t0 = time.time()
        try:
            i += 1
            data = page.evaluate(JS)                            # هر بار خوانش کامل: تایم‌لاین زنده‌ی بالای صفحه هم لازم است
            tables = parse_market(data)
            found = pick_core(tables, prev)
            if "g18" in found:
                apply_timeline(found, data.get("leaves", []), quiet=(i % 50 != 1))
            if "herat" in found:
                herat = found["herat"]["toman"]
            elif herat:
                found["herat"] = {"toman": herat, "unit": "toman", "change": None, "time": ""}
            found, _rej = sanity(found)
            if "g18" in found and post_live(url, token, found):
                ok_n += 1
                bad_n = 0
                m1_update(bars1, pending, found, time.time() * 1000)      # کندل ۱ دقیقه‌ای برای نمودار
            else:
                bad_n += 1
            if pending and time.time() - last_flush >= 20:
                if post_bars(url, token, pending):
                    pending.clear()
                last_flush = time.time()
        except Exception as e:
            bad_n += 1
            print("  خطا در خوانش:", repr(e)[:120], flush=True)
        if bad_n >= 12:                                         # صفحه گیر کرده؛ خروج تا workflow دوباره شروع کند
            print("چند خوانش پیاپی ناموفق؛ پایان.", flush=True)
            return ok_n, False
        if time.time() - last_reload > 25 * 60:                  # هر ۲۵ دقیقه صفحه تازه شود
            try:
                page.reload(wait_until="domcontentloaded", timeout=60000)
                page.wait_for_timeout(8000)
            except Exception:
                pass
            last_reload = time.time()
        if i % 50 == 0:
            print(f"  live: {ok_n} ارسال موفق", flush=True)
        time.sleep(max(0.5, interval - (time.time() - t0)))
    for k, cur in bars1.items():                                  # کندل نیمه‌کاره‌ی آخر هم ذخیره شود (Worker ادغام می‌کند)
        pending.setdefault(k, []).append(cur)
    post_bars(url, token, pending)
    return ok_n, True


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
            dump_ticker(data["leaves"])
            apply_timeline(found, data["leaves"])
            if "herat" not in found:
                print("  دلار هرات خوانده نشد (قیمت اشتباه نمایش داده نمی‌شود)", flush=True)
            return b, pg, data, tables, found
        print("  قیمت طلای ۱۸ عیار پیدا نشد؛ سایت بعدی", flush=True)
    except Exception as e:
        print("  خطا:", repr(e)[:200], flush=True)
    b.close()
    return None


def write_prices(found, prev_prices, tables, tehran, now):
    found, rejected = sanity(found)
    for r in rejected:
        print("رد شد:", r, flush=True)
    groups = {}
    for t in tables:
        groups.setdefault(t["heading"] or "قیمت‌ها", []).append(
            {"title": t["title"], "unit": t["unit"], "items": t["items"]})
    json.dump({"fetched_at": now, "updated": tehran.strftime("%H:%M:%S"),
               "sections": [{"title": k, "tables": v} for k, v in groups.items()]},
              open("market.json", "w", encoding="utf-8"), ensure_ascii=False)
    out = {}
    for k, v in prev_prices.items():          # قیمت قبلیِ تازه‌نشده: فقط تا ۲ ساعت و فقط اگر منطقی باشد نگه داشته می‌شود
        if k in found or now - v.get("ts", 0) > 2 * 3600:
            continue
        v["stale"] = True
        out[k] = v
    kept, _ = sanity({k: {"toman": v["toman"]} for k, v in out.items()})
    for k in list(out):
        if k not in kept:
            print("قیمت قدیمی حذف شد:", k, flush=True)
            del out[k]
    for k, v in found.items():
        age = age_min(v.get("time"), tehran)
        out[k] = {"symbol": "site", "toman": v["toman"], "unit": v["unit"], "change": v["change"],
                  "time": v["time"] or tehran.strftime("%H:%M"),
                  "stale": bool(age is not None and age > STALE_MIN), "ts": now}
    json.dump(out, open("prices.json", "w", encoding="utf-8"), ensure_ascii=False)
    print("قیمت‌های اصلی:", {k: v["toman"] for k, v in found.items()}, flush=True)
    print("OK:", len(found), "قیمت از سایت", flush=True)


def main():
    """MODE=prices: قیمت‌ها + کندل ۵ دقیقه‌ای  |  MODE=analysis: تحلیل نمادها  |  MODE=charts: کندل‌های منبع  |  بدون MODE: قیمت+تحلیل."""
    mode = (os.environ.get("MODE") or "all").lower()
    os.makedirs("debug", exist_ok=True)
    print("نسخه‌ی فایل:", VERSION, "| حالت:", mode, flush=True)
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
        tehran = datetime.now(ZoneInfo("Asia/Tehran"))

        if mode == "live":
            url, token = os.environ.get("LIVE_URL", ""), os.environ.get("LIVE_TOKEN", "")
            if not url or not token:
                print("LIVE_URL یا LIVE_TOKEN تنظیم نشده است.", flush=True)
                b.close()
                sys.exit(2)
            n, healthy = live_loop(pg, url, token, int(os.environ.get("LIVE_SECONDS") or 20000),
                                   float(os.environ.get("LIVE_INTERVAL") or 6))
            print(f"پخش زنده تمام شد: {n} ارسال", flush=True)
            b.close()
            sys.exit(0 if healthy else 1)

        if mode in ("all", "prices"):
            if "herat" not in found:
                try:
                    v, why = herat_from_select(pg, found)
                    if v:
                        found["herat"] = {"toman": v, "unit": "toman", "change": None, "time": ""}
                        print("دلار هرات از لیست کشویی خوانده شد:", v, flush=True)
                    else:
                        print("دلار هرات (راه دوم) خوانده نشد:", why, flush=True)
                except Exception as e:
                    print("دلار هرات (راه دوم) خطا:", repr(e)[:150], flush=True)
            write_prices(found, prev_prices, tables, tehran, time.time())   # اول قیمت‌ها نوشته می‌شوند، بعد تحلیل
            if mode == "prices":
                try:
                    secs = int(os.environ.get("SAMPLE_SECONDS") or 60)
                    wk_pull(("m5", "own"))
                    ohlc, n = sample_prices(pg, tehran, sanity(found)[0], secs)
                    update_m5(ohlc, time.time() * 1000)
                    purge_bad_charts()
                    update_charts_index()
                    wk_push(("m5", "own"))
                    print(f"کندل ۵ دقیقه‌ای برای {len(ohlc)} نماد از {n} نمونه ثبت شد", flush=True)
                except Exception as e:
                    print("ثبت کندل ۵ دقیقه‌ای ناموفق:", repr(e)[:150], flush=True)

        if mode == "charts":
            errors = {}
            purge_bad_charts()
            try:
                keys = grab_charts(pg, errors)
                update_charts_index()
                wk_push(("src",))
                print(f"نمودار: {len(keys)} نماد ذخیره شد، {len(errors)} خطا", flush=True)
            except Exception as e:
                errors["_fatal"] = repr(e)[:200]
                print("خطا در نمودار:", repr(e)[:200], flush=True)
            json.dump(errors, open("debug/charts_errors.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            try:
                with open("debug/chart_probe.json", "w", encoding="utf-8") as fh:
                    r = read_chart(pg)
                    json.dump({"err": r.get("err"), "info": r.get("info"), "name": r.get("name"),
                               "n": len(r.get("data") or []), "head": (r.get("data") or [])[:3]}, fh, ensure_ascii=False)
            except Exception:
                pass

        if mode in ("all", "analysis"):
            errors, analyses, cursor = {}, [], 0
            try:
                ref = {k: v["toman"] for k, v in sanity(found)[0].items() if isinstance(v, dict) and v.get("toman")}
                analyses, cursor, _ = grab_analyses(pg, prev_an, errors, ref)
            except Exception as e:
                errors["_fatal"] = repr(e)[:200]
                print("خطا در تحلیل:", repr(e)[:200], flush=True)
            print(f"تحلیل: {len(analyses)} نماد در فایل، {len(errors)} خطا", flush=True)
            json.dump(errors, open("debug/analysis_errors.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            if analyses:
                json.dump({"version": VERSION, "fetched_at": time.time(), "updated": tehran.strftime("%Y-%m-%d %H:%M"),
                           "cursor": cursor, "errors": errors, "list": analyses},
                          open("analysis.json", "w", encoding="utf-8"), ensure_ascii=False)
        b.close()


main()
