"""
اخبار مهم اقتصاد جهان که روی طلا و دلار اثر دارند (فقط عنوان + لینک + نام منبع).
منبع: RSS رایگان Google News با جستجوهای فارسی. هیچ متن خبر کپی نمی‌شود؛ فقط عنوان با لینک به منبع.
اگر اینترنت یا RSS در دسترس نباشد، بی‌صدا چیزی برنمی‌گرداند و ارسال قیمت‌ها را مختل نمی‌کند.
"""
import hashlib, html, re, time
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from urllib.parse import quote

import requests

QUERIES = ["فدرال رزرو نرخ بهره", "قیمت جهانی طلا اونس", "شاخص دلار آمریکا", "قیمت نفت برنت اوپک",
           "تورم آمریکا", "تحریم ایران اقتصاد", "مذاکرات هسته‌ای ایران", "بانک مرکزی ارز"]
# کلمه‌ی کلیدی: وزن اثر روی طلا و دلار
WEIGHTS = {"فدرال رزرو": 4, "نرخ بهره": 4, "اونس": 4, "قیمت طلا": 3, "طلا": 2, "شاخص دلار": 4, "دلار": 2,
           "نفت": 2, "برنت": 3, "اوپک": 3, "تورم": 3, "تحریم": 3, "برجام": 3, "مذاکرات": 2, "بانک مرکزی": 2,
           "رکود": 3, "اشتغال": 2, "ترامپ": 1, "پاول": 3, "اوراق خزانه": 3, "یورو": 1, "بازار جهانی": 2,
           "جنگ": 2, "آتش‌بس": 2, "کاهش نرخ": 3, "افزایش نرخ": 3, "بیت‌کوین": 1, "اسکناس": 1}
BAD = ["سریال", "فوتبال", "بازیگر", "آشپزی", "فیلم", "جشنواره", "ورزش", "لیگ", "هواشناسی", "تصادف", "فال"]
MAX_AGE = 18 * 3600


def _clean(t):
    return re.sub(r"\s+", " ", html.unescape(t or "")).strip()


def norm_title(t):
    t = re.sub(r"[^\w\s]", " ", t.replace("‌", " "))
    return " ".join(t.split())


def parse_rss(xml_text, now=None):
    now = now or time.time()
    out = []
    try:
        root = ET.fromstring(xml_text)
    except Exception:
        return out
    for it in root.iter("item"):
        title = _clean(it.findtext("title"))
        link = _clean(it.findtext("link"))
        src_el = it.find("source")
        source = _clean(src_el.text) if src_el is not None else ""
        if " - " in title:                                   # «عنوان - منبع»
            head, tail = title.rsplit(" - ", 1)
            if not source or tail == source:
                title, source = head.strip(), (source or tail.strip())
        try:
            ts = parsedate_to_datetime(it.findtext("pubDate")).timestamp()
        except Exception:
            continue
        if not title or not link or now - ts > MAX_AGE or ts - now > 3600:
            continue
        out.append({"title": title, "link": link, "source": source, "ts": ts})
    return out


def score(item):
    t = item["title"]
    if any(b in t for b in BAD):
        return 0
    s = sum(w for k, w in WEIGHTS.items() if k in t)
    age_h = max(0.0, (time.time() - item["ts"]) / 3600)
    return s + (1.5 if age_h < 3 else 0.5 if age_h < 8 else 0)


def _tokens(t):
    return {w for w in norm_title(t).split() if len(w) > 2}


def similar(a, b):
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return False
    return len(ta & tb) / len(ta | tb) >= 0.55


def key_of(item):
    return hashlib.sha1(norm_title(item["title"]).encode("utf-8")).hexdigest()[:12]


def fetch_all(timeout=8, budget=35):
    items, t0 = [], time.time()
    for q in QUERIES:
        if time.time() - t0 > budget:
            break
        url = f"https://news.google.com/rss/search?q={quote(q + ' when:1d')}&hl=fa&gl=IR&ceid=IR:fa"
        try:
            r = requests.get(url, timeout=timeout, headers={"User-Agent": "Mozilla/5.0"})
            if r.ok:
                items += parse_rss(r.text)
        except Exception:
            continue
    return items


def pick_news(items, seen, limit=3, min_score=4):
    """مهم‌ترین خبرهای تازه را برمی‌گرداند (بدون تکرار و بدون خبری که قبلاً فرستاده شده)."""
    scored = sorted(((score(i), i) for i in items), key=lambda x: (-x[0], -x[1]["ts"]))
    chosen, used_sources = [], {}
    for s, it in scored:
        if s < min_score or key_of(it) in seen:
            continue
        if any(similar(it["title"], c["title"]) for c in chosen):
            continue
        if used_sources.get(it["source"], 0) >= 2:           # از یک منبع بیش از ۲ خبر نه
            continue
        used_sources[it["source"]] = used_sources.get(it["source"], 0) + 1
        chosen.append(it)
        if len(chosen) >= limit:
            break
    return chosen


def news_message(chosen):
    lines = ["📰 <b>اخبار مهم اقتصاد جهان (اثرگذار بر طلا و دلار)</b>", ""]
    for it in chosen:
        src = f" — {html.escape(it['source'])}" if it["source"] else ""
        lines.append(f"▫️ <a href=\"{html.escape(it['link'], quote=True)}\">{html.escape(it['title'])}</a>{src}")
    lines += ["", "<i>عنوان‌ها از منابع خبری گرفته می‌شود؛ تحلیل یا توصیه‌ی مالی نیست.</i>"]
    return "\n".join(lines)
