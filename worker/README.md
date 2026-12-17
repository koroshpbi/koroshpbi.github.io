# راه‌اندازی سرور نمودار و اشتراک (Cloudflare، رایگان)

## ۱) دیتابیس
Cloudflare ← Workers & Pages ← D1 ← Create، نام korosh-live. در Console همه‌ی دستورهای فایل schema.sql را اجرا کنید.

## ۲) Worker
Create Worker با نام koroshpbi-live ← Edit code ← محتوای live.js را جایگزین کنید ← Deploy.
- Settings ← Bindings ← D1 database: نام متغیر DB، دیتابیس korosh-live.
- Settings ← Variables and Secrets:
  - Secret با نام INGEST_TOKEN = رشته‌ی تصادفی بلند (همان LIVE_TOKEN)
  - Variable با نام CARD_NUMBER = شماره کارت شما (برای نمایش به خریداران)
  - Variable با نام CARD_OWNER = نام صاحب کارت، و CARD_BANK = نام بانک (اختیاری)
  - Variable با نام GH_REPO = koroshpbi/koroshpbi.github.io (اگر نام مخزن شما فرق دارد)

## ۳) GitHub
Settings ← Secrets and variables ← Actions: LIVE_URL = آدرس Worker و LIVE_TOKEN = همان INGEST_TOKEN.
در assets/config.js مقدار live را آدرس Worker بگذارید. فایل‌های workflow (prices.yml، live.yml، charts.yml) را در .github/workflows بگذارید.
پوشه‌ی charts دیگر داده‌ی عمومی نگه نمی‌دارد: فایل‌های .json داخل charts/ را از مخزن پاک کنید (فقط index.html بماند).
اول update-charts و بعد update-prices و live-prices را یک بار Run workflow بزنید.

## ۴) چطور کار می‌کند
- مدیر: صفحه‌ی admin.html را با توکن گیت‌هاب باز کنید (گزینه‌ی «مرا به‌خاطر بسپار» برای گوشی و تبلت) و روی «رفتن به نمودار» بزنید؛ نمودار رایگان باز می‌شود. توکن باید به مخزن اجازه‌ی نوشتن داشته باشد.
- خریدار: در صفحه‌ی /charts/ پلن را انتخاب، به کارت شما واریز و فرم را ارسال می‌کند. در admin.html بخش «اشتراک نمودار» درخواست را تأیید می‌کنید و مشترک با شماره و رمزش وارد می‌شود.
- پلن‌ها: ماهانه ۲۰۰ هزار، سه‌ماهه ۵۰۰ هزار، سالانه ۱ میلیون و ۵۰۰ هزار تومان (در بالای live.js قابل تغییر).
