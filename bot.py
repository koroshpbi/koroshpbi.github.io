import os, csv, json, sys, html, time
from datetime import datetime, timezone
import requests

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHANNEL = os.environ["CHANNEL_ID"]

# (کلید، اسم نمایشی)
GROUPS = [
    ("💵 ارز", [("usd", "دلار")]),
    ("🥇 طلا", [("abshodeh", "آبشده (مثقال)"), ("g18", "طلای ۱۸ عیار (گرم)")]),
    ("🪙 سکه", [("sekkeh", "امامی"), ("bahar", "بهار آزادی"),
               ("nim", "نیم‌سکه"), ("rob", "ربع‌سکه"), ("gerami", "گرمی")]),
]
KEYS = [k for _, items in GROUPS for k, _ in items]
HISTORY = "history.csv"
LAST = "last_post.txt"        # زمان آخرین ارسال موفق
MIN_GAP = 50 * 60              # حداقل فاصله بین دو پیام (ثانیه)


def load_prices():
    try:
        with open("prices.json", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_history(prices):
    header = ["time", *KEYS]
    if os.path.exists(HISTORY):
        with open(HISTORY, encoding="utf-8") as f:
            first = f.readline().strip().split(",")
        if first != header:
            os.remove(HISTORY)
    new = not os.path.exists(HISTORY)
    with open(HISTORY, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(header)
        w.writerow([datetime.now(timezone.utc).isoformat(),
                    *[prices[k]["toman"] if k in prices else None for k in KEYS]])


def build_message(prices):
    lines = ["📊 <b>قیمت‌های بازار ایران (تومان)</b>", ""]
    for title, items in GROUPS:
        present = [prices[k] for k, _ in items if k in prices]
        header = f"<b>{title}</b>"
        times = [str(p["time"]) for p in present if p.get("time")]
        if times:
            header += "  ⏱ " + html.escape(times[0][:40])
        if any(p.get("stale") for p in present):
            header += " ⚠️"
        lines.append(header)
        for k, label in items:
            if k in prices:
                lines.append(f"{label}: {prices[k]['toman']:,.0f}")
            else:
                lines.append(f"{label}: نامشخص")
        lines.append("")
    lines.append("منبع: tgju.org")
    return "\n".join(lines)


def send(text):
    r = requests.post(
        f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
        data={"chat_id": CHANNEL, "text": text[:4000], "parse_mode": "HTML"},
        timeout=30,
    )
    if not r.ok:
        # دلیل دقیق خطا را از تلگرام نشان می‌دهیم (توکن در لاگ نمی‌آید)
        print("خطای تلگرام:", r.status_code, r.text, flush=True)
        print("--- متن پیام که ارسال شد ---", flush=True)
        print(text, flush=True)
        sys.exit(1)


if __name__ == "__main__":
    try:
        last = float(open(LAST).read().strip())
    except Exception:
        last = 0
    if time.time() - last < MIN_GAP:
        print("آخرین پیام کمتر از ۵۰ دقیقه پیش ارسال شده؛ این بار پیامی نمی‌رود.")
        sys.exit(0)
    prices = load_prices()
    if not prices:
        sys.exit("قیمتی دریافت نشده؛ پیامی ارسال نشد.")
    if all(p.get("stale") for p in prices.values()):
        sys.exit("همه‌ی قیمت‌ها کهنه‌اند؛ پیامی ارسال نشد.")
    save_history(prices)
    send(build_message(prices))
    with open(LAST, "w") as f:
        f.write(str(time.time()))
