import os, csv
from datetime import datetime, timezone
import requests
import pandas as pd

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHANNEL = os.environ["CHANNEL_ID"]
URL = "https://raw.githubusercontent.com/iran-market/iran-market.github.io/main/data/popular.json"

ITEMS = {
    "USD_IRR_FREE": "دلار",
    "COIN_EMAMI_IRR": "سکه امامی",
    "GOLD_18K_IRR": "طلای ۱۸ عیار (گرم)",
}
MAX_AGE_HOURS = 6
HISTORY = "history.csv"


def fetch():
    r = requests.get(URL, timeout=30)
    r.raise_for_status()
    j = r.json()
    pub = datetime.fromisoformat(j["meta"]["published_at"].replace("Z", "+00:00"))
    age = (datetime.now(timezone.utc) - pub).total_seconds() / 3600
    items = {d["symbol"]: d for d in j["data"]}
    return items, age


def save_history(items):
    new = not os.path.exists(HISTORY)
    with open(HISTORY, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["time", *ITEMS.keys()])
        w.writerow([datetime.now(timezone.utc).isoformat(),
                    *[items[k]["price"] if k in items else None for k in ITEMS]])


def analyze(series):
    s = series.dropna()
    s = s[s.diff().fillna(1) != 0]
    if len(s) < 35:
        return f"در حال جمع‌آوری داده ({len(s)}/35 تغییر قیمت)"
    d = s.diff()
    avg_loss = (-d.clip(upper=0)).rolling(14).mean().replace(0, 1e-9)
    rsi = 100 - 100 / (1 + d.clip(lower=0).rolling(14).mean() / avg_loss)
    macd = s.ewm(span=12).mean() - s.ewm(span=26).mean()
    sig = macd.ewm(span=9).mean()
    r = rsi.iloc[-1]
    rsi_txt = "اشباع خرید" if r > 70 else "اشباع فروش" if r < 30 else "خنثی"
    out = f"RSI: {r:.0f} ({rsi_txt}) | MACD: {'صعودی' if macd.iloc[-1] > sig.iloc[-1] else 'نزولی'}"
    if len(s) >= 50:
        out += f" | MA20/50: {'صعودی' if s.rolling(20).mean().iloc[-1] > s.rolling(50).mean().iloc[-1] else 'نزولی'}"
    return out


def send(text):
    r = requests.post(
        f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
        data={"chat_id": CHANNEL, "text": text, "parse_mode": "HTML"},
        timeout=30,
    )
    r.raise_for_status()


if __name__ == "__main__":
    items, age = fetch()
    if age > MAX_AGE_HOURS:
        raise SystemExit(f"داده {age:.0f} ساعت قدیمیه؛ پیامی ارسال نشد.")

    save_history(items)
    df = pd.read_csv(HISTORY)

    lines = ["📊 <b>قیمت‌ها (تومان)</b>"]
    for k, label in ITEMS.items():
        if k in items:
            it = items[k]
            line = f"{label}: {it['price']:,.0f}"
            if it.get("high") and it.get("low"):
                line += f"\n   بالا: {it['high']:,.0f} | پایین: {it['low']:,.0f}"
            lines.append(line)
        else:
            lines.append(f"{label}: نامشخص")
    lines += ["", "📈 <b>تحلیل اندیکاتور</b>"]
    for k, label in ITEMS.items():
        lines.append(f"<b>{label}</b>: {analyze(df[k])}")
    lines += ["", "⚠️ صرفاً اطلاع‌رسانی است، توصیه مالی نیست."]
    send("\n".join(lines))
