/* pal.js — اعمال پالت رنگی انتخاب‌شده قبل از اولین رسم صفحه (جلوگیری از پرش رنگ). پیش‌فرض: زمرد. */
try{var p=localStorage.getItem("lx-pal");document.documentElement.setAttribute("data-pal",p||"emerald")}catch(e){document.documentElement.setAttribute("data-pal","emerald")}
