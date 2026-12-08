/* اسکریپت مشترک صفحه‌ها: ذخیره‌ی تم، تغییر تم در صفحه‌های داخلی، ثبت کلیک دکمه‌ها (آمار رایگان) */
(function(){
  var root=document.documentElement;
  try{var t=localStorage.getItem("theme");if(t==="dark"||t==="light")root.dataset.theme=t}catch(e){}
  function cur(){return root.dataset.theme||(matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light")}
  document.querySelectorAll("#theme").forEach(function(b){
    b.addEventListener("click",function(){
      if(b.hasAttribute("data-site-theme"))root.dataset.theme=cur()==="dark"?"light":"dark";
      setTimeout(function(){try{localStorage.setItem("theme",root.dataset.theme||cur())}catch(e){}},0);
    });
  });
  /* ثبت کلیک روی تماس / اینستاگرام / تلگرام با شمارنده‌ی رایگان (اگر سرویس در دسترس نباشد بی‌صدا رد می‌شود) */
  var NS="site-"+(location.hostname||"local").replace(/[^a-z0-9]/gi,"-").toLowerCase();
  function hit(k){
    var urls=["https://api.counterapi.dev/v1/"+NS+"/"+k+"/up","https://abacus.jasoncameron.dev/hit/"+NS+"/"+k];
    (function next(i){if(i>=urls.length)return;
      fetch(urls[i],{keepalive:true,cache:"no-store"}).then(function(r){if(!r.ok)throw 0}).catch(function(){next(i+1)})})(0);
  }
  document.addEventListener("click",function(e){
    var a=e.target.closest&&e.target.closest("[data-track]");if(a)hit("c-"+a.getAttribute("data-track"));
  },true);
})();
