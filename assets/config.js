/* ===== تنظیمات فروشگاه (برای همه‌ی صفحه‌ها) ===== */
const C={
  shop:"جواهری کورش | طلای پنجه‌باشی",
  ig:"panjehbashi_gold", tgChannel:"kouroshjewelery",
  live:"",   /* آدرس Worker قیمت زنده، مثل https://koroshpbi-live.نام‌شما.workers.dev ؛ خالی = فقط prices.json */
  buyCut:150000,
  notice:"توجه: قیمت‌های این سایت تقریبی‌اند و ممکن است در لحظه‌ی خرید اندکی تفاوت داشته باشند. برای اطلاع از قیمت دقیق و نهایی، همین حالا در تلگرام به ما پیام بدهید: @koroshpbi",
  phone:"+989181617968", phoneShow:"۰۹۱۸ ۱۶۱ ۷۹۶۸",
  tg:"koroshpbi", wa:"",
  address:"ساوه، بازار سرپوشیده، نبش گذر البرز",
  mapUrl:"https://maps.app.goo.gl/9rnz3SUziRxynszt9?g_st=it",
  hours:"هر روز، ۹ صبح تا ۹ شب",
  /* (قدیمی، استفاده نمی‌شود) فرمول موقت: نو = وزن × قیمت گرم × (۱+اجرت٪) × (۱+سود٪) ، دست‌دوم = وزن × قیمت گرم × (۱−کسر٪) */
  /* فرمول: قیمت = طلای خام × وزن × (۱ + پایه٪ + اجرت٪) ؛ اجرت فقط برای طلای نو است */
  f:{base:7},
  cats:[
    {id:"ring",n:"انگشتر",extra:11,e:"ring"},{id:"bracelet",n:"دستبند",extra:11,e:"gem"},{id:"halfset",n:"نیم‌ست",extra:11,e:"gem"},{id:"earring",n:"گوشواره",extra:11,e:"gem"},{id:"chain",n:"زنجیر",extra:11,e:"chain"},{id:"plaque",n:"پلاک",extra:11,e:"tag"},{id:"bangle",n:"النگو",extra:4,e:"ring"},
    {id:"parsian",n:"سکه پارسیان",fixed:7,e:"coin"},{id:"abshodeh",n:"آبشده",fixed:2,karat:true,e:"bar"},
    {id:"emami",n:"سکه امامی",key:"sekkeh",e:"coin"},{id:"bahar",n:"سکه بهار آزادی",key:"bahar",e:"coin"},{id:"nim",n:"نیم‌سکه",key:"nim",e:"coin"},{id:"rob",n:"ربع‌سکه",key:"rob",e:"coin"},{id:"gerami",n:"سکه گرمی",key:"gerami",e:"coin"}
  ],
  samples:[ /* نمونه‌های اولیه؛ استفاده نمی‌شود */
    {n:"انگشتر ساده",c:"ring",t:"new",w:4.5},
    {n:"دستبند زنجیری",c:"bracelet",t:"new",w:8},
    {n:"نیم‌ست طرح قلب",c:"halfset",t:"new",w:14},
    {n:"النگوی ساده",c:"bangle",t:"new",w:15},
    {n:"انگشتر مردانه",c:"ring",t:"used",w:5.2},
    {n:"دستبند ایتالیایی",c:"bracelet",t:"used",w:7},
    {n:"نیم‌ست کلاسیک",c:"halfset",t:"used",w:12},
    {n:"النگوی ساده",c:"bangle",t:"used",w:16}
  ]
};
