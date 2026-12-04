"""
خواندن قیمت‌ها و تحلیل تکنیکال از navasan.net با مرورگر headless (Playwright).

خروجی‌ها:
  market.json    همه جدول‌های سایت (برای جدول قیمت در سایت شما و چارت‌های بعدی)
  prices.json    قیمت‌های اصلی با همان فرمت قبلی (برای ربات تلگرام و ماشین‌حساب)
  analysis.json  تحلیل تکنیکال (میانگین متحرک، اندیکاتورها، نقاط محوری، گیج) برای چند نماد
  debug/         متن و اسکرین‌شات صفحه برای عیب‌یابی

حفاظت: اگر عددی با قیمت قبلی ناسازگار باشد (مثلاً نصف یا دو برابر)، رد می‌شود.
"""
import json, os, re, sys, time
from datetime import datetime
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright

SOURCE_URL = os.environ.get("SOURCE_URL") or "https://www.navasan.net/"
TGJU_OK = os.environ.get("TGJU_OK") == "success"
FA = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩٬،٫−–", "01234567890123456789,,.--")

# کلید داخلی: نام‌های ممکن، بخش (ctx)، تطبیق دقیق، واحد
CORE = {
    "usd":      dict(names=["دلار آمریکا"], ctx="اسکناس", exact=True),
    "herat":    dict(names=["دلار آمریکا هرات", "دلار هرات"], geometry=True),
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

# نمادهای تحلیل: شناسه، نام تب در سایت
TABS = [("usd", "دلار آمریکا"), ("aed", "درهم امارات"), ("sekkeh", "سکه امامی"),
        ("abshodeh", "مثقال طلای آبشده"), ("g18", "گرم طلای 18"),
        ("ounce", "اونس جهانی طلا"), ("btc", "بیت کوین")]
VERDICTS = {"توصیه خرید", "موقعیت خرید", "خنثی", "موقعیت فروش", "توصیه فروش"}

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
def parse_market(data):
    out = []
    for sec in data["sections"]:
        rows = sec["rows"]
        hdr = norm(" ".join(rows[0])) if rows else ""
        if len(rows) < 2 or re.search(r"MA\s*\d|اندیکاتور|حمایت|توصیه|دوره|ساده", hdr) \
                or any(re.match(r"MA\s*\d", norm(r[0])) for r in rows if r):
            continue
        head = norm(rows[0][0]) if rows[0] else ""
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


def pick_core(tables, leaves, prev_prices):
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
                ok = any((n == a) if rule.get("exact") else (a in n) for a in rule["names"])
                if ok:
                    cands.append((it, t["unit"]))
        if not cands and rule.get("geometry"):
            nums = [l for l in leaves if re.fullmatch(r"[^\d\w]{0,3}\d[\d,]*(?:\.\d+)?\D{0,2}", norm(l["t"])) and ":" not in l["t"]]
            for lab in leaves:
                if any(a in norm(lab["t"]) for a in rule["names"]):
                    near = sorted((n for n in nums if abs(n["y"] - lab["y"]) <= 30),
                                  key=lambda n: (abs(n["y"] - lab["y"]), abs(n["x"] - lab["x"])))
                    if near and to_num(near[0]["t"]) is not None:
                        cands.append(({"name": norm(lab["t"]), "price": to_num(near[0]["t"]), "change": None, "time": ""}, "toman"))
                        break
        if not cands:
            continue
        it, unit = cands[0]
        v = it["price"]
        pv = (prev_prices.get(key) or {}).get("toman")
        if pv and not rule.get("bubble") and pv > 0 and not (0.5 <= v / pv <= 2):
            print(f"رد شد (ناسازگار با قیمت قبلی): {key} {v} vs {pv}", flush=True)
            continue
        found[key] = {"toman": v, "unit": rule.get("unit", "toman"), "change": it.get("change"), "time": it.get("time")}
    return found


# ---------------------------------------------------------------- تحلیل
def parse_cell(t):
    t = norm(t)
    m = re.search(r"\d+(?:\.\d+)?", t.replace(",", ""))
    if not m:
        return None
    return {"value": float(m.group()), "signal": re.sub(r"\s+", " ", t.replace(",", "").replace(m.group(), "")).strip()}


def cnt(pattern, seg, last=False):
    r = re.findall(pattern, seg)
    return int(r[-1] if last else r[0]) if r else None


def analysis_from(data):
    body = norm(data["body"].replace("\n", " \n "))
    body = re.sub(r" ?\n ?", "\n", body)
    ma, pivots, inds = [], [], []
    for sec in data["sections"]:
        rows = sec["rows"]
        if not rows:
            continue
        header = [norm(c) for c in rows[0]]
        joined = " ".join(header)
        if any(re.match(r"MA\s*\d+", norm(r[0])) for r in rows if r):
            i_s = next((i for i, c in enumerate(header) if "ساده" in c), 1)
            i_e = next((i for i, c in enumerate(header) if "نمایی" in c), 2)
            for r in rows:
                m = re.match(r"MA\s*(\d+)", norm(r[0])) if r else None
                if m and len(r) > max(i_s, i_e):
                    s, e = parse_cell(r[i_s]), parse_cell(r[i_e])
                    if s or e:
                        ma.append({"period": "MA" + m.group(1), "simple": s, "exp": e})
        elif "محوری" in joined and "حمایت" in joined:
            keys = []
            for c in header[1:]:
                keys.append("s2" if "حمایت 2" in c else "s1" if "حمایت 1" in c else "p" if "محوری" in c
                            else "r1" if "مقاومت 1" in c else "r2" if "مقاومت 2" in c else None)
            for r in rows[1:]:
                if len(r) > 1:
                    d = {k: to_num(v) for k, v in zip(keys, r[1:]) if k}
                    pivots.append({"name": norm(r[0]), **d})
        elif "توصیه" in joined and "مقدار" in joined:
            for r in rows[1:]:
                if len(r) >= 3:
                    inds.append({"name": norm(r[0]), "value": to_num(r[1]), "signal": norm(r[2])})
    i_ind, i_ma = body.find("اندیکاتور"), body.find("میانگین")
    g = body.find("نشانگر موقعیت")
    if g < 0 and not (ma or inds):
        return None
    ind_seg = body[i_ind:i_ma] if 0 <= i_ind < i_ma else ""
    ma_seg = body[i_ma:g] if 0 <= i_ma < g else (body[i_ma:] if i_ma >= 0 else "")
    gauge_seg = body[g:] if g >= 0 else ""

    def summary(seg):
        r = re.search(r"نتیجه\s*:\s*([^\n]+)", seg)
        return {"buy": cnt(r"موقعیت خرید\s*:\s*(\d+)", seg), "sell": cnt(r"موقعیت فروش\s*:\s*(\d+)", seg),
                "neutral": cnt(r"خنثی\s*:\s*(\d+)", seg), "result": r.group(1).strip() if r else None}
    cands = [l for l in data["leaves"] if norm(l["t"]) in VERDICTS]
    overall = {"buy": cnt(r"(\d+)\s+موقعیت خرید", gauge_seg, True), "sell": cnt(r"(\d+)\s+موقعیت فروش", gauge_seg, True),
               "neutral": cnt(r"(\d+)\s+خنثی", gauge_seg, True),
               "verdict": norm(max(cands, key=lambda l: l["fs"])["t"]) if cands else None}
    inst = re.search(r"نشانگر موقعیت خرید یا فروش\s+(.+?)\s+بر اساس", body, re.S)
    when = re.search(r"\d{1,2}\s+\S+\s+\d{4}\s+\d{1,2}:\d{2}", body)
    return {"name": inst.group(1).strip() if inst else None, "stamp": when.group() if when else None,
            "pivots": pivots, "indicators": inds, "ind_summary": summary(ind_seg),
            "ma": ma, "ma_summary": summary(ma_seg), "overall": overall}


def grab_analyses(page):
    res = []
    def snap(pid, label):
        for fr in page.frames:
            try:
                a = analysis_from(fr.evaluate(JS))
            except Exception:
                continue
            if a:
                a["id"], a["label"] = pid, label
                return a
        return None
    first = snap(TABS[0][0], TABS[0][1])
    if first:
        res.append(first)
    for pid, label in TABS:
        try:
            sec = page.locator("#sec6")
            if not sec.count():
                break
            el = sec.get_by_text(label, exact=True).first
            if not el.count():
                continue
            el.click(timeout=4000)
            page.wait_for_timeout(2500)
            a = snap(pid, label)
            if a and not any(x["id"] == pid for x in res):
                res.append(a)
            elif a:
                res = [a if x["id"] == pid else x for x in res]
        except Exception as e:
            print("تب تحلیل", label, "خوانده نشد:", repr(e)[:80], flush=True)
    return res


# ---------------------------------------------------------------- اجرا
def main():
    os.makedirs("debug", exist_ok=True)
    prev_prices = {k: v for k, v in jload("prices.json", {}).items() if isinstance(v, dict) and "toman" in v}
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        pg = b.new_page(locale="fa-IR", timezone_id="Asia/Tehran", viewport={"width": 1280, "height": 1600})
        pg.goto(SOURCE_URL, wait_until="domcontentloaded", timeout=60000)
        try:
            pg.wait_for_load_state("networkidle", timeout=15000)
        except Exception:
            pass
        pg.wait_for_timeout(6000)
        data = pg.evaluate(JS)
        open("debug/page_text.txt", "w", encoding="utf-8").write(data["body"])
        pg.screenshot(path="debug/page.png", full_page=True)
        analyses = grab_analyses(pg)
        b.close()

    tehran = datetime.now(ZoneInfo("Asia/Tehran"))
    tables = parse_market(data)
    found = pick_core(tables, data["leaves"], prev_prices)
    print("جدول‌ها:", [(t["title"], len(t["items"])) for t in tables], flush=True)
    print("قیمت‌های اصلی پیدا شد:", {k: v["toman"] for k, v in found.items()}, flush=True)
    print("تحلیل‌ها:", [(a["id"], a["overall"].get("verdict")) for a in analyses], flush=True)

    if analyses:
        json.dump({"fetched_at": time.time(), "updated": tehran.strftime("%Y-%m-%d %H:%M"), "list": analyses},
                  open("analysis.json", "w", encoding="utf-8"), ensure_ascii=False)
    if tables and found:
        groups = {}
        for t in tables:
            groups.setdefault(t["heading"] or "قیمت‌ها", []).append(
                {"title": t["title"], "unit": t["unit"], "items": t["items"]})
        json.dump({"fetched_at": time.time(), "updated": tehran.strftime("%H:%M:%S"),
                   "sections": [{"title": k, "tables": v} for k, v in groups.items()]},
                  open("market.json", "w", encoding="utf-8"), ensure_ascii=False)

    if not found:
        print("هیچ قیمت اصلی‌ای پیدا نشد → tgju", flush=True)
        sys.exit(1)
    out = dict(prev_prices)
    if not TGJU_OK:
        for v in out.values():
            v["stale"] = True
    for k, v in found.items():
        out[k] = {"symbol": "site", "toman": v["toman"], "unit": v["unit"], "change": v["change"],
                  "time": v["time"] or tehran.strftime("%H:%M"), "stale": False}
    json.dump(out, open("prices.json", "w", encoding="utf-8"), ensure_ascii=False)
    print("OK:", len(found), "قیمت از سایت", flush=True)


main()
