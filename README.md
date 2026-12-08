# آپلود (نسخه‌ی v7: نمودار کندلی + تم جدید + سئو + صفحه‌های داخلی)
همه‌ی فایل‌ها و پوشه‌های این بسته را در ریشه‌ی مخزن آپلود کنید (پوشه‌ها: assets, charts, about, abshodeh, buy-sell-guide, coins, gold-calculator, gold-price, new-gold, used-gold و .github).
فایل works.json در بسته نیست؛ کارهای ثبت‌شده‌ی خودتان دست‌نخورده می‌ماند.
فایل post.yml قدیمی را از .github/workflows پاک کنید. سه workflow دارید: prices.yml، analysis.yml و charts.yml.
بعد از آپلود در Actions هر سه را یک بار Run workflow بزنید (اول update-charts).
اگر نمودار خالی بود، artifact «debug-charts» را بفرستید: charts_errors.json و chart_probe.json.
