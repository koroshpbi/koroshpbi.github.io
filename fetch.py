"""
گرفتن قیمت‌ها از tgju با پکیج tgju-mcp (بدون دسترسی به رمزها).
خروجی در prices.json نوشته می‌شود و bot.py آن را به تلگرام می‌فرستد.
"""
import asyncio, inspect, importlib, json, re, sys, traceback

# قیمت‌هایی که نماد آن‌ها را از مستندات tgju-mcp می‌دانیم
SYMBOLS = {
    "usd": "price_dollar_rl",
    "g18": "geram18",
    "sekkeh": "sekee",
}
# قیمت‌هایی که نمادشان را با جستجو پیدا می‌کنیم: کلید: (متن جستجو، کلمه‌ی لازم در عنوان)
SEARCH = {
    "abshodeh": ("آبشده", "آبشده"),
    "bahar": ("سکه بهار آزادی", "بهار"),
    "nim": ("نیم سکه", "نیم"),
    "rob": ("ربع سکه", "ربع"),
    "gerami": ("سکه گرمی", "گرمی"),
}

FA = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩٬،", "01234567890123456789,,")


def norm(s):
    return str(s).replace("ي", "ی").replace("ك", "ک")


def to_num(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        m = re.search(r"-?\d+(\.\d+)?", v.translate(FA).replace(",", ""))
        return float(m.group()) if m else None
    return None


def walk(o):
    if isinstance(o, dict):
        yield o
        for v in o.values():
            yield from walk(v)
    elif isinstance(o, list):
        for v in o:
            yield from walk(v)


def as_data(res):
    if isinstance(res, str):
        try:
            return json.loads(res)
        except Exception:
            return res
    # بعضی نسخه‌ها شیء با فیلد content/text برمی‌گردانند
    for attr in ("structured_content", "structuredContent"):
        if getattr(res, attr, None):
            return getattr(res, attr)
    content = getattr(res, "content", None)
    if content and hasattr(content[0], "text"):
        try:
            return json.loads(content[0].text)
        except Exception:
            return content[0].text
    return res


def records(res, wanted=()):
    out = {}
    for d in walk(res):
        sym = d.get("symbol") or d.get("slug") or d.get("key")
        if isinstance(sym, str):
            out.setdefault(sym, d)
        for k, v in d.items():
            if k in wanted and isinstance(v, dict):
                out.setdefault(k, v)
    return out


def toman_of(rec):
    for k in ("price_toman", "toman", "last_toman", "current_toman"):
        if to_num(rec.get(k)) is not None:
            return to_num(rec[k])
    for k in ("price", "last", "current", "value", "p"):
        if to_num(rec.get(k)) is not None:
            return to_num(rec[k]) / 10     # ریال به تومان
    return None


async def invoke(fn, attempts):
    last = None
    for args, kwargs in attempts:
        try:
            res = fn(*args, **kwargs)
            if inspect.isawaitable(res):
                res = await res
            return as_data(res)
        except Exception as e:
            last = e
            print("  تلاش ناموفق:", repr(e)[:200], flush=True)
    raise last


def show(title, obj):
    print(f"\n=== {title} ===", flush=True)
    print(str(obj)[:3000], flush=True)


async def main():
    m = importlib.import_module("tgju_mcp.markets")

    def tool(name):
        o = getattr(m, name)
        return getattr(o, "fn", o)

    get_prices = tool("tj_get_prices")
    search = tool("tj_search_symbols")

    # ۱) جستجوی نمادهای ناشناخته
    symbols = dict(SYMBOLS)
    for key, (query, kw) in SEARCH.items():
        try:
            res = await invoke(search, [((query,), {}), ((), {"query": query}), ((), {"name": query})])
            show(f"جستجو: {query}", res)
            hits = [r for r in records(res).values()
                    if kw in norm(r.get("title") or r.get("name") or r.get("fa_title") or "")]
            if hits:
                symbols[key] = hits[0].get("symbol") or hits[0].get("slug") or hits[0].get("key")
                print(f"  → {key}: {symbols[key]}", flush=True)
            else:
                print(f"  → {key}: نماد پیدا نشد", flush=True)
        except Exception:
            traceback.print_exc()

    # ۲) گرفتن قیمت همه‌ی نمادها
    syms = [s for s in symbols.values() if s]
    res = await invoke(get_prices, [
        ((syms,), {}),
        ((",".join(syms),), {}),
        ((), {"symbols": syms}),
        ((), {"symbols": ",".join(syms)}),
    ])
    show("قیمت‌ها", res)
    recs = records(res, wanted=syms)

    out = {}
    for key, sym in symbols.items():
        rec = recs.get(sym)
        if not rec:
            continue
        val = toman_of(rec)
        if not val or val <= 0:
            continue
        out[key] = {
            "symbol": sym,
            "toman": val,
            "time": rec.get("time") or rec.get("updated") or rec.get("date"),
            "stale": bool(rec.get("stale")),
        }
    show("خروجی نهایی", json.dumps(out, ensure_ascii=False, indent=1))
    if not out:
        print("هیچ قیمتی استخراج نشد.", flush=True)
        sys.exit(1)
    with open("prices.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)


try:
    asyncio.run(main())
except SystemExit:
    raise
except Exception:
    traceback.print_exc()
    sys.exit(1)
