import os, csv, time
from datetime import datetime, timezone
import requests

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHANNEL = os.environ["CHANNEL_ID"]

BASE = "https://raw.githubusercontent.com/HosseinOdd/Navasan-API/main/data/"

# هر آیتم: (کلید تاریخچه، اسم نمایشی، فایل، کلید داخل JSON)
GROUPS = [
    ("💵 ارز", [
        ("usd", "دلار", "fiat.json", "usd"),
    ]),
    ("🥇 طلا", [
        ("abshodeh", "آبشده (مثقال)", "gold.json", "abshodeh"),
        ("g18", "طلای ۱۸ عیار (گرم)", "gold.json", "18ayar"),
    ]),
    ("🪙 سکه", [
        ("sekkeh", "امامی", "gold.json", "sekkeh"),
        ("bahar", "بهار آزادی", "gold.json", "bahar"),
        ("nim", "نیم‌سکه", "gold.json", "nim"),
        ("rob", "ربع‌سکه", "gold.json", "rob"),
        ("gerami", "گرمی", "gold.json", "gerami"),
    ]),
]
ALL = [it for _, items in GROUPS for it in items]
KEYS = [it[0] for it in ALL]
STALE_HOURS = 12      # اگر قیمت بیش از این مدت تغییر نکرده باشد، ⚠️ می‌خورد
HISTORY = "history.csv"


def _ts(item):
    ts = float(item.get("date") or 0)
    return ts / 1000 if ts > 1e11 else ts


def fetch_prices():
    files = {}
    for _, _, fname, _ in ALL:
        if fname not in files:
            r = requests.get(BASE + fname, timeout=30)
            r.raise_for_status()
            files[fname] = r.json()
    out = {}
    for key, _, fname, jkey in ALL:
        item = files[fname].get(jkey)
        if not item or item.get("value") is None:
            continue
        out[key] = (float(item["value"]), _ts(item))
    return out


def age_text(ts):
    if not ts:
        return "زمان نامشخص"
    hours = (time.time() - ts) / 3600
    if hours < 1:
        return "کمتر از ۱ ساعت پیش"
    if hours < 48:
        return f"{int(hours)} ساعت پیش"
    return f"{int(hours // 24)} روز پیش"


def save_history(prices):
    """تاریخچه را بی‌صدا ذخیره می‌کنیم تا بعداً اگر خواستید تحلیل اضافه شود."""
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
                    *[prices[k][0] if k in prices else None for k in KEYS]])


def build_message(prices):
    lines = ["📊 <b>قیمت‌های بازار ایران (تومان)</b>", ""]
    for title, items in GROUPS:
        present = [prices[it[0]] for it in items if it[0] in prices]
        header = f"<b>{title}</b>"
        if present:
            newest = max(p[1] for p in present)
            stale = newest and (time.time() - newest) / 3600 > STALE_HOURS
            header += f"  ⏱ {age_text(newest)}" + (" ⚠️" if stale else "")
        lines.append(header)
        for key, label, _, _ in items:
            if key in prices:
                lines.append(f"{label}: {prices[key][0]:,.0f}")
            else:
                lines.append(f"{label}: نامشخص")
        lines.append("")
    lines.append("منبع: Navasan")
    return "\n".join(lines)


def send(text):
    r = requests.post(
        f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
        data={"chat_id": CHANNEL, "text": text, "parse_mode": "HTML"},
        timeout=30,
    )
    r.raise_for_status()


if __name__ == "__main__":
    prices = fetch_prices()
    if not prices:
        raise SystemExit("هیچ قیمتی از منبع خوانده نشد؛ پیامی ارسال نشد.")
    save_history(prices)
    send(build_message(prices))
