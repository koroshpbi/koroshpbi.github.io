"""
ساخت «اسنپ‌شات ثابت قیمت‌ها» داخل HTML برای موتورهای جست‌وجو و بارگذاری سریع.
هر ۳۰ دقیقه حداکثر یک بار؛ فقط اگر قیمت‌ها تازه باشند. بدون اینترنت اجرا می‌شود.
بخش‌های SNAPSHOT_START … SNAPSHOT_END در index.html و gold-price/index.html را پر می‌کند و
lastmod صفحه‌ی اصلی و قیمت روز را در sitemap.xml به‌روز می‌کند.
"""
import json, os, re, time
from datetime import datetime
from zoneinfo import ZoneInfo

ROWS = [("g18", "طلای ۱۸ عیار (هر گرم)"), ("abshodeh", "آب‌شده (هر مثقال)"), ("sekkeh", "سکه امامی"),
        ("bahar", "سکه بهار آزادی"), ("nim", "نیم‌سکه"), ("rob", "ربع‌سکه"), ("gerami", "سکه گرمی"),
        ("usd", "دلار آمریکا"), ("herat", "دلار هرات"), ("usdt", "تتر"), ("aed", "درهم امارات"),
        ("ounce", "اونس جهانی طلا ($)")]
FILES = ["index.html", "gold-price/index.html"]
MIN_GAP = 30 * 60
MAX_AGE = 30 * 60
FA = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
MONTHS = ["فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور", "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند"]


def fa(n):
    return str(n).translate(FA)


def num(v, k):
    if k == "ounce":
        s = f"{v:,.1f}".rstrip("0").rstrip(".")
    else:
        s = f"{round(v):,}"
    return s.translate(FA).replace(",", "٬")


def to_jalali(gy, gm, gd):
    g_d_m = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    gy2 = gy + 1 if gm > 2 else gy
    days = 355666 + 365 * gy + (gy2 + 3) // 4 - (gy2 + 99) // 100 + (gy2 + 399) // 400 + gd + g_d_m[gm - 1]
    jy = -1595 + 33 * (days // 12053)
    days %= 12053
    jy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        jy += (days - 1) // 365
        days = (days - 1) % 365
    if days < 186:
        jm, jd = 1 + days // 31, 1 + days % 31
    else:
        jm, jd = 7 + (days - 186) // 30, 1 + (days - 186) % 30
    return jy, jm, jd


def main():
    try:
        prices = json.load(open("prices.json", encoding="utf-8"))
    except Exception:
        print("prices.json نیست"); return
    ts = max((p.get("ts", 0) for p in prices.values() if isinstance(p, dict)), default=0)
    now = time.time()
    if not ts or now - ts > MAX_AGE or not prices.get("g18"):
        print("قیمت‌ها تازه نیستند؛ اسنپ‌شات تغییر نکرد"); return
    last = 0
    try:
        m = re.search(r"SNAPSHOT_START ts=(\d+)", open("gold-price/index.html", encoding="utf-8").read())
        last = int(m.group(1)) if m else 0
    except Exception:
        pass
    if now - last < MIN_GAP:
        print("اسنپ‌شات قبلی هنوز تازه است"); return
    t = datetime.fromtimestamp(ts, ZoneInfo("Asia/Tehran"))
    jy, jm, jd = to_jalali(t.year, t.month, t.day)
    label = f"{fa(jd)} {MONTHS[jm - 1]} {fa(jy)}، ساعت {fa(t.strftime('%H:%M'))}"
    rows = "".join(f"<tr><td>{l}</td><td class=\"num\">{num(prices[k]['toman'], k)}</td></tr>"
                   for k, l in ROWS if isinstance(prices.get(k), dict) and prices[k].get("toman"))
    gold = (f'<table><tr><th>عنوان</th><th>قیمت (تومان)</th></tr>{rows}</table>'
            f'<p class="note" style="padding:8px 18px;margin:0">قیمت‌های ثبت‌شده در <time datetime="{t.isoformat()}">{label}</time>؛ نسخه‌ی زنده بعد از بارگذاری صفحه جایگزین می‌شود.</p>')
    home = (f'<div class="tw"><h3>قیمت‌های ثبت‌شده در <time datetime="{t.isoformat()}">{label}</time></h3><div class="sc">'
            f'<table class="pt"><tbody>{rows.replace("class=\"num\"", "class=\"p\"")}</tbody></table></div></div>')
    for f, body in (("index.html", home), ("gold-price/index.html", gold)):
        if not os.path.exists(f):
            continue
        s = open(f, encoding="utf-8").read()
        new = re.sub(r"<!--SNAPSHOT_START[^>]*-->.*?<!--SNAPSHOT_END-->",
                     lambda m: f"<!--SNAPSHOT_START ts={int(ts)}-->{body}<!--SNAPSHOT_END-->", s, flags=re.S)
        if new != s:
            open(f, "w", encoding="utf-8").write(new)
    try:
        sm = open("sitemap.xml", encoding="utf-8").read()
        today = t.strftime("%Y-%m-%d")
        for loc in ("https://koroshpbi.github.io/", "https://koroshpbi.github.io/gold-price/"):
            sm = re.sub(rf"(<loc>{re.escape(loc)}</loc><lastmod>)[^<]*", rf"\g<1>{today}", sm)
        open("sitemap.xml", "w", encoding="utf-8").write(sm)
    except Exception:
        pass
    print("اسنپ‌شات ساخته شد:", label)


main()
