import os, csv, json, sys, html, time
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import requests
try:
    import news as newslib
except Exception:          # بدون ماژول اخبار هم قیمت‌ها ارسال می‌شود
    newslib = None

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHANNEL = os.environ["CHANNEL_ID"]

# (عنوان گروه، [(کلید، نام نمایشی)])  — کلیدی که قیمتش نباشد از پیام حذف می‌شود
GROUPS = [
    ("💵 ارز", [("usd", "دلار آمریکا"), ("herat", "دلار هرات"), ("aed", "درهم امارات"), ("usdt", "تتر")]),
    ("🥇 طلا", [("ounce", "اونس جهانی"), ("g18", "طلای ۱۸ عیار (گرم)"), ("abshodeh", "آبشده (مثقال)")]),
    ("🪙 سکه", [("sekkeh", "امامی"), ("bahar", "بهار آزادی"), ("nim", "نیم‌سکه"), ("rob", "ربع‌سکه"), ("gerami", "گرمی")]),
    ("🫧 حباب", [("b_sekkeh", "امامی"), ("b_bahar", "بهار آزادی"), ("b_nim", "نیم‌سکه"),
                ("b_rob", "ربع‌سکه"), ("b_g18", "طلای ۱۸"), ("b_gerami", "گرمی")]),
]
ALWAYS = {"usd", "g18", "abshodeh", "sekkeh", "bahar", "nim", "rob", "gerami"}   # اگر نبود «نامشخص» نوشته شود
KEYS = [k for _, items in GROUPS for k, _ in items]
HISTORY = "history.csv"
LAST = "last_post.txt"
MIN_GAP = 45 * 60              # اجرا هر چند دقیقه است ولی پیام حداکثر ساعتی یک بار
ANALYSIS_MAX_AGE = 3 * 3600
PRICES_MAX_AGE = 25 * 60       # اگر آخرین دریافت موفق قدیمی‌تر از این باشد، پیام نمی‌رود
STATE = "bot_state.json"       # حافظه‌ی ربات: خبرهای فرستاده‌شده، نوبت تبلیغ، آخرین استیکر
NEWS_GAP = int(os.environ.get("NEWS_MIN_GAP") or 3 * 3600)     # فاصله‌ی دو پیام خبری
PROMO_GAP = int(os.environ.get("PROMO_MIN_GAP") or 4 * 3600)   # فاصله‌ی دو تبلیغ
WEEKDAYS = {5: "شنبه", 6: "یکشنبه", 0: "دوشنبه", 1: "سه‌شنبه", 2: "چهارشنبه", 3: "پنج‌شنبه", 4: "جمعه"}
ZEKR = {5: "یا رَبَّ العالَمین", 6: "یا ذَاالجَلالِ وَالإکرام", 0: "یا قاضِیَ الحاجات", 1: "یا اَرحَمَ الراحِمین",
        2: "یا حَیُّ یا قَیّوم", 3: "اللّهُمَّ صَلِّ عَلی مُحَمَّدٍ وَ آلِ مُحَمَّد", 4: "اللّهُمَّ عَجِّل لِوَلِیِّکَ الفَرَج"}
MONTHS = ["فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور", "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند"]
DAY_EMOJI = {5: "🌅", 6: "🌞", 0: "🌙", 1: "🔥", 2: "🌿", 3: "🌸", 4: "🕌"}
FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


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


def date_header(now=None):
    """«امروز سه‌شنبه ۱۷ آذر ۱۴۰۵» و ذکر روز."""
    now = now or datetime.now(ZoneInfo("Asia/Tehran"))
    wd = now.weekday()
    jy, jm, jd = to_jalali(now.year, now.month, now.day)
    date = f"{jd} {MONTHS[jm - 1]} {jy}".translate(FA_DIGITS)
    return [f"{DAY_EMOJI[wd]} امروز <b>{WEEKDAYS[wd]} {date}</b>", f"🤲 ذکر روز: <b>{ZEKR[wd]}</b>", ""]


def load_state():
    st = load_json(STATE)
    return st if isinstance(st, dict) else {}


def save_state(st):
    st["news_seen"] = (st.get("news_seen") or [])[-300:]
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False)


def pick_promo(st):
    """گاهی یک متن تبلیغاتی از promos.txt؛ حداکثر هر PROMO_GAP ثانیه."""
    if time.time() - st.get("promo_ts", 0) < PROMO_GAP:
        return None
    try:
        lines = [l.strip() for l in open("promos.txt", encoding="utf-8") if l.strip() and not l.lstrip().startswith("#")]
    except Exception:
        return None
    if not lines:
        return None
    i = int(st.get("promo_idx", 0)) % len(lines)
    st["promo_idx"], st["promo_ts"] = i + 1, time.time()
    return html.escape(lines[i])


def load_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def save_history(prices):
    header = ["time", *KEYS]
    rows = []
    if os.path.exists(HISTORY):
        with open(HISTORY, newline="", encoding="utf-8") as f:
            rd = list(csv.DictReader(f))
            old_header = list(rd[0].keys()) if rd else None
        if old_header and old_header != header:
            # ستون‌ها عوض شده: ردیف‌های قبلی را نگه می‌داریم و ستون‌های جدید را خالی می‌گذاریم
            rows = [[r.get(h, "") for h in header] for r in rd]
            with open(HISTORY, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(header)
                w.writerows(rows)
    new = not os.path.exists(HISTORY) or os.path.getsize(HISTORY) == 0
    with open(HISTORY, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(header)
        w.writerow([datetime.now(timezone.utc).isoformat(),
                    *[prices[k]["toman"] if k in prices else None for k in KEYS]])


def icon(sig):
    sig = sig or ""
    return "🟢" if "خرید" in sig else "🔴" if "فروش" in sig else "⚪️"


def num(v):
    if v is None:
        return "—"
    return f"{v:,.0f}" if abs(v) >= 1000 else f"{v:,.2f}".rstrip("0").rstrip(".")


def counts(d):
    return f"خرید {d.get('buy', '—')} | فروش {d.get('sell', '—')} | خنثی {d.get('neutral', '—')}"


def build_analysis(lst):
    if not lst:
        return []
    a = lst[int(time.time() // 3600) % len(lst)]      # هر ساعت نماد بعدی (چرخشی)
    lines = ["", f"📈 <b>تحلیل تکنیکال {html.escape(a.get('name') or a.get('label') or 'دلار')}</b>"]
    o = a.get("overall") or {}
    if o.get("verdict"):
        lines.append(f"جمع‌بندی کلی: {icon(o['verdict'])} <b>{html.escape(o['verdict'])}</b> ({counts(o)})")
    fr = a.get("frames") or {}
    names = {"weekly": "هفتگی", "daily": "روزانه", "h5": "۵ ساعته", "h1": "۱ ساعته"}
    parts = [f"{names[k]} {icon((fr[k].get('overall') or {}).get('verdict'))} {html.escape((fr[k].get('overall') or {}).get('verdict') or '—')}"
             for k in ("weekly", "daily", "h5", "h1") if k in fr]
    if len(parts) > 1:
        lines.append("تایم‌فریم‌ها: " + " | ".join(parts))
    s = a.get("ma_summary") or {}
    if s.get("result"):
        lines.append(f"میانگین‌های متحرک: {icon(s['result'])} {html.escape(s['result'])} ({counts(s)})")
    si = a.get("ind_summary") or {}
    if si.get("result"):
        lines.append(f"اندیکاتورها: {icon(si['result'])} {html.escape(si['result'])} ({counts(si)})")
    ma = a.get("ma") or []
    if ma:
        lines.append("")
        lines.append("میانگین متحرک (ساده | نمایی):")
        for r in ma:
            parts = [f"{num(c['value'])} {icon(c['signal'])}" for c in (r.get("simple"), r.get("exp")) if c]
            lines.append(f"{r['period']}: " + " | ".join(parts))
    inds = a.get("indicators") or []
    if inds:
        lines.append("")
        lines.append("اندیکاتورها:")
        for r in inds:
            lines.append(f"{html.escape(r['name'])}: {num(r['value'])} {icon(r['signal'])} {html.escape(r['signal'])}")
    pv = a.get("pivots") or []
    if pv:
        lines.append("")
        lines.append("نقاط محوری (حمایت ۲ | حمایت ۱ | محوری | مقاومت ۱ | مقاومت ۲):")
        for r in pv:
            lines.append(f"{html.escape(r.get('name', ''))}: " + " | ".join(num(r.get(k)) for k in ("s2", "s1", "p", "r1", "r2")))
    lines.append("<i>اطلاع‌رسانی است، توصیه مالی نیست.</i>")
    return lines


def build_message(prices, analysis, promo=None):
    now = datetime.now(ZoneInfo("Asia/Tehran")).strftime("%H:%M")
    lines = date_header() + [f"📊 <b>قیمت‌های بازار (تومان)</b>  ⏱ {now}", ""]
    stale = any(p.get("stale") for p in prices.values() if isinstance(p, dict))
    if stale:
        lines += ["⚠️ بعضی قیمت‌ها به‌روز نیستند", ""]
    for title, items in GROUPS:
        rows = []
        for k, label in items:
            if k in prices:
                p = prices[k]
                if p.get("unit") == "usd":
                    rows.append(f"{label}: {p['toman']:,.1f} دلار")
                else:
                    rows.append(f"{label}: {num(p['toman'])}")
            elif k in ALWAYS:
                rows.append(f"{label}: نامشخص")
        if rows:
            lines.append(f"<b>{title}</b>")
            lines += rows
            lines.append("")
    if analysis:
        lines += build_analysis(analysis.get("list") or [])
    if promo:
        lines += ["", "─────────", promo]
    return "\n".join(lines).strip()


def fit(prices, analysis, promo=None):
    msg = build_message(prices, analysis, promo)
    if len(msg) <= 3900 or not analysis:
        return msg
    slim = dict(analysis)
    slim["list"] = [{k: v for k, v in x.items() if k not in ("indicators", "ma")} for x in (analysis.get("list") or [])]
    msg = build_message(prices, slim, promo)
    return msg if len(msg) <= 3900 else build_message(prices, None, promo)


def send(text, preview=True):
    r = requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
                      data={"chat_id": CHANNEL, "text": text[:4000], "parse_mode": "HTML",
                            "disable_web_page_preview": "false" if preview else "true"}, timeout=30)
    if not r.ok:
        print("خطای تلگرام:", r.status_code, r.text, flush=True)
        print("--- متن پیام ---", flush=True)
        print(text, flush=True)
        sys.exit(1)


def send_sticker(file_id):
    try:
        requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendSticker",
                      data={"chat_id": CHANNEL, "sticker": file_id}, timeout=30)
    except Exception:
        pass


def maybe_news(st):
    """هر NEWS_GAP ثانیه، اگر خبر تازه و مهمی باشد یک پیام خبری جدا می‌فرستد."""
    if newslib is None or os.environ.get("NEWS_ENABLED", "1") == "0":
        return
    if time.time() - st.get("news_ts", 0) < NEWS_GAP:
        return
    try:
        chosen = newslib.pick_news(newslib.fetch_all(), set(st.get("news_seen") or []))
    except Exception as e:
        print("دریافت اخبار ناموفق:", repr(e)[:120], flush=True)
        return
    if not chosen:
        print("خبر تازه‌ی مهمی پیدا نشد.", flush=True)
        return
    send(newslib.news_message(chosen), preview=False)
    st["news_ts"] = time.time()
    st["news_seen"] = (st.get("news_seen") or []) + [newslib.key_of(c) for c in chosen]


if __name__ == "__main__":
    try:
        last = float(open(LAST).read().strip())
    except Exception:
        last = 0
    if time.time() - last < MIN_GAP:
        print("آخرین پیام کمتر از ۴۵ دقیقه پیش ارسال شده؛ این بار پیامی نمی‌رود.")
        sys.exit(0)
    prices = load_json("prices.json") or {}
    if not prices:
        sys.exit("قیمتی دریافت نشده؛ پیامی ارسال نشد.")
    stamps = [p.get("ts", 0) for p in prices.values() if isinstance(p, dict)]
    if not stamps or time.time() - max(stamps) > PRICES_MAX_AGE:
        sys.exit("آخرین دریافت قیمت تازه نیست؛ پیامی ارسال نشد.")
    if all(p.get("stale") for p in prices.values() if isinstance(p, dict)):
        sys.exit("همه‌ی قیمت‌ها کهنه‌اند؛ پیامی ارسال نشد.")
    analysis = load_json("analysis.json")
    if analysis and time.time() - analysis.get("fetched_at", 0) > ANALYSIS_MAX_AGE:
        analysis = None
    save_history(prices)
    st = load_state()
    today = datetime.now(ZoneInfo("Asia/Tehran")).strftime("%Y-%m-%d")
    ids = [x.strip() for x in (os.environ.get("DAILY_STICKER_IDS") or "").split(",") if x.strip()]
    if ids and st.get("sticker_day") != today:             # هر روز یک استیکر (اختیاری)
        send_sticker(ids[int(time.time() // 86400) % len(ids)])
        st["sticker_day"] = today
    send(fit(prices, analysis, pick_promo(st)))
    with open(LAST, "w") as f:
        f.write(str(time.time()))
    try:
        maybe_news(st)
    finally:
        save_state(st)
