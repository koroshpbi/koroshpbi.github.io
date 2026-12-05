import os, csv, json, sys, html, time
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import requests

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


def build_message(prices, analysis):
    now = datetime.now(ZoneInfo("Asia/Tehran")).strftime("%H:%M")
    lines = [f"📊 <b>قیمت‌های بازار (تومان)</b>  ⏱ {now}", ""]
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
    return "\n".join(lines).strip()


def fit(prices, analysis):
    msg = build_message(prices, analysis)
    if len(msg) <= 3900 or not analysis:
        return msg
    slim = dict(analysis)
    slim["list"] = [{k: v for k, v in x.items() if k not in ("indicators", "ma")} for x in (analysis.get("list") or [])]
    msg = build_message(prices, slim)
    return msg if len(msg) <= 3900 else build_message(prices, None)


def send(text):
    r = requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
                      data={"chat_id": CHANNEL, "text": text[:4000], "parse_mode": "HTML"}, timeout=30)
    if not r.ok:
        print("خطای تلگرام:", r.status_code, r.text, flush=True)
        print("--- متن پیام ---", flush=True)
        print(text, flush=True)
        sys.exit(1)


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
    send(fit(prices, analysis))
    with open(LAST, "w") as f:
        f.write(str(time.time()))
