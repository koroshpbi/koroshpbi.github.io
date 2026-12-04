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
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright

# سایت‌ها به ترتیب امتحان می‌شوند. اجرای GitHub Actions خارج از ایران است؛ فیلتر بودن یک سایت در ایران
# روی آن اثری ندارد. اگر یکی از سایت‌ها ربات‌های خارجی را نپذیرد (geo-block)، سایت بعدی امتحان می‌شود.
SOURCES = [u.strip() for u in (os.environ.get("SOURCE_URL") or "").split(",") if u.strip()] or [
    "https://www.navasanplus.net/", "https://www.navasan.net/"]
STALE_MIN = 180          # قیمتی که زمانش بیش از این قدیمی باشد «کهنه» علامت می‌خورد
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
# (شناسه، نام تب در سایت، الگویی که باید در «نام نماد» داخل پنل تحلیل باشد تا آن تحلیل را بپذیریم)
TABS = [("usd", "دلار آمریکا", r"^(?!.*(کانادا|هرات|حواله)).*دلار"), ("aed", "درهم امارات", r"درهم"),
        ("sekkeh", "سکه امامی", r"امامی"), ("abshodeh", "مثقال طلای آبشده", r"آبشده"),
        ("g18", "گرم طلای 18", r"18"), ("ounce", "اونس جهانی طلا", r"اونس"),
        ("btc", "بیت کوین", r"بیت|btc|bitcoin")]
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


def snap_frames(page):
    for fr in page.frames:
        try:
            a = analysis_from(fr.evaluate(JS))
        except Exception:
            continue
        if a:
            return a
    return None


def matches(a, must):
    return bool(a and a.get("name") and re.search(must, norm(a["name"]), re.I))


TAB_WORDS = {"usd": "دلار", "aed": "درهم", "sekkeh": "امامی", "abshodeh": "آبشده",
             "g18": "(18|۱۸)", "ounce": "اونس", "btc": "بیت"}
DUMP_JS = r"""() => {
  const all = [...document.querySelectorAll('body *')];
  const h = all.find(e => e.children.length === 0 && /نشانگر موقعیت خرید یا فروش/.test(e.textContent || ''))
         || all.find(e => /نشانگر موقعیت خرید یا فروش/.test(e.textContent || '') && e.children.length < 6);
  if (!h) return {html: '', clickable: []};
  let a = h;
  for (let i = 0; i < 6 && a.parentElement && a.parentElement !== document.body; i++) a = a.parentElement;
  const sec = document.getElementById('sec6') || a;
  const click = [...sec.querySelectorAll('button,[role=tab],a,li,label,span,div')]
    .filter(e => { const t = (e.innerText || '').trim(); return t && t.length <= 30 && e.children.length <= 1; })
    .map(e => (e.tagName + '.' + (e.className || '') + ' | ' + e.innerText.trim()).slice(0, 120));
  return {html: sec.outerHTML.slice(0, 9000), clickable: [...new Set(click)].slice(0, 80)};
}"""


def click_tab(page, label, scope):
    word = TAB_WORDS.get(label[0], "")
    tries = [re.compile(rf"^\s*{re.escape(label[1])}\s*$"), re.compile(word) if word else None]
    for pat in tries:
        if pat is None:
            continue
        for loc in (scope.get_by_role("button", name=pat), scope.get_by_role("tab", name=pat),
                    scope.get_by_text(pat)):
            try:
                n = loc.count()
            except Exception:
                continue
            for k in range(min(n, 8)):
                el = loc.nth(k)
                try:
                    txt = (el.inner_text(timeout=1500) or "").strip()
                    if len(txt) > 30 or not el.is_visible():
                        continue
                    el.scroll_into_view_if_needed(timeout=3000)
                    el.click(timeout=4000)
                    return True
                except Exception:
                    continue
    return False


def grab_analyses(page):
    """تحلیل هر نماد را می‌خواند و فقط وقتی می‌پذیرد که نامِ نمادِ داخل پنل با تب انتخابی بخواند
    (تا تحلیل دلار زیر برچسب سکه یا آبشده منتشر نشود)."""
    res = {}
    try:
        d = page.evaluate(DUMP_JS)
        open("debug/analysis_section.html", "w", encoding="utf-8").write(d["html"])
        open("debug/analysis_clickables.txt", "w", encoding="utf-8").write("\n".join(d["clickable"]))
    except Exception as e:
        print("dump تحلیل ناموفق:", repr(e)[:100], flush=True)
    a = snap_frames(page)                                   # حالت پیش‌فرض صفحه
    if a:
        for pid, label, must in TABS:
            if matches(a, must):
                a["id"], a["label"] = pid, label
                res[pid] = a
                break
    sec = page.locator("#sec6")
    scope = sec if sec.count() else page
    for pid, label, must in TABS:
        if pid in res:
            continue
        if not click_tab(page, (pid, label), scope):
            print("تب تحلیل پیدا/کلیک نشد:", label, flush=True)
            continue
        got = None
        for _ in range(5):                                  # تا ۷٫۵ ثانیه منتظر عوض شدن پنل
            page.wait_for_timeout(1500)
            a = snap_frames(page)
            if matches(a, must):
                got = a
                break
        if got:
            got["id"], got["label"] = pid, label
            res[pid] = got
        else:
            print("تحلیل", label, "با تب انتخابی نخواند؛ رد شد (نام در پنل:", (a or {}).get("name"), ")", flush=True)
    return [res[pid] for pid, _, _ in TABS if pid in res]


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
    """سایت را باز می‌کند؛ اگر قیمت‌های اصلی (طلای ۱۸ عیار) پیدا شد (browser, page, data, tables, found) برمی‌گرداند."""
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
        try:   # صبر کن جدول سکه و طلا بیاید
            pg.wait_for_function(r"""() => { const t = document.body.innerText.replace(/[۰-۹]/g, d => '۰۱۲۳۴۵۶۷۸۹'.indexOf(d)).replace(/٬/g, ',');
                                           return /امامی/.test(t) && /\d{1,3}(,\d{3}){2,}/.test(t); }""", timeout=30000)
        except Exception:
            print("  جدول قیمت‌ها تا ۳۰ ثانیه نیامد", flush=True)
        pg.wait_for_timeout(3000)
        data = pg.evaluate(JS)
        open("debug/page_text.txt", "w", encoding="utf-8").write(data["body"])
        pg.screenshot(path="debug/page.png", full_page=True)
        tables = parse_market(data)
        found = pick_core(tables, data["leaves"], prev_prices)
        print("  جدول‌ها:", [(t["title"], len(t["items"])) for t in tables], flush=True)
        if "g18" in found:
            return b, pg, data, tables, found
        print("  قیمت طلای ۱۸ عیار پیدا نشد؛ سایت بعدی", flush=True)
    except Exception as e:
        print("  خطا:", repr(e)[:200], flush=True)
    b.close()
    return None


def main():
    os.makedirs("debug", exist_ok=True)
    prev_prices = {k: v for k, v in jload("prices.json", {}).items() if isinstance(v, dict) and "toman" in v}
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
        try:
            analyses = grab_analyses(pg)
        except Exception as e:
            print("خطا در تحلیل:", repr(e)[:200], flush=True)
            analyses = []
        b.close()

    tehran = datetime.now(ZoneInfo("Asia/Tehran"))
    now = time.time()
    print("قیمت‌های اصلی:", {k: v["toman"] for k, v in found.items()}, flush=True)
    print("تحلیل‌ها:", [(a["id"], a["overall"].get("verdict")) for a in analyses], flush=True)

    if analyses:
        json.dump({"fetched_at": now, "updated": tehran.strftime("%Y-%m-%d %H:%M"), "list": analyses},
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
