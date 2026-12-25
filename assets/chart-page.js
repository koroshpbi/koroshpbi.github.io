/* صفحه‌ی نمودار: ورود مدیر (رایگان)، ورود مشترک، خرید اشتراک، سپس نمودار حرفه‌ای */
(function(){
  var $=function(id){return document.getElementById(id)};
  var W=(typeof C!=="undefined"&&C.live)?C.live.replace(/\/$/,""):"";
  var fa=function(n){return Number(n).toLocaleString("fa-IR")};
  var FREE=true;   /* فعلاً نمودار برای همه رایگان است؛ برای اشتراک پولی false (و CHART_FREE=false در Worker) */
  var auth=null,prices={},app=null;
  function adminTok(){try{return sessionStorage.getItem("gt")||localStorage.getItem("gt")||""}catch(e){return""}}
  function userTok(){try{return localStorage.getItem("kt")||""}catch(e){return""}}
  function hdr(a){if(!a.token)return {};return a.admin?{"Authorization":"Bearer "+a.token,"X-Auth":"admin"}:{"Authorization":"Bearer "+a.token}}
  function api(path,o){o=o||{};var h=o.headers||{};if(o.body){h["Content-Type"]="application/json"}
    return fetch(W+path,{method:o.method||"GET",headers:h,body:o.body?JSON.stringify(o.body):undefined,cache:"no-store"}).then(function(r){return r.json().catch(function(){return{}}).then(function(j){return{s:r.status,j:j}})})}
  function show(id){["authBox","appBox","noServer"].forEach(function(x){if($(x))$(x).hidden=(x!==id)})}

  if(!W){show("noServer");return}
  /* 1) مدیر؟  2) مشترک؟  3) ورود/خرید */
  (function boot(){
    var at=adminTok();
    if(FREE){start(at?{admin:true,token:at}:{free:true,token:""});return}
    var tryUser=function(){var ut=userTok();if(!ut)return authUI();api("/access",{headers:hdr({token:ut})}).then(function(r){if(r.j.mode==="user")start({token:ut,name:r.j.name,expires:r.j.expires});else{try{localStorage.removeItem("kt")}catch(e){}authUI()}}).catch(authUI)};
    var WHY={no_push:"این توکن به مخزن اجازه‌ی نوشتن ندارد (توکن کلاسیک با دسترسی repo یا توکن جدید با Contents: Read and write لازم است).",github_401:"گیت‌هاب توکن را نپذیرفت؛ منقضی یا اشتباه است.",github_403:"گیت‌هاب توکن را رد کرد (محدودیت یا دسترسی).",github_404:"توکن به این مخزن دسترسی ندارد.",github_unreachable:"Worker به گیت‌هاب وصل نشد؛ کمی بعد دوباره امتحان کنید.",no_token:"توکن مدیر ذخیره نشده است."};
    var adminFail=function(m){window.__adminMsg=m;tryUser()};
    if(at)api("/access",{headers:hdr({admin:1,token:at})}).then(function(r){if(r.j.mode==="admin")start({admin:true,token:at});else adminFail("ورود مدیر ناموفق: "+(WHY[r.j.why]||"توکن پذیرفته نشد."))}).catch(function(){adminFail("ورود مدیر ناموفق: ارتباط با Worker برقرار نشد (سایت باید از آدرس https://koroshpbi.github.io باز شود).")});else tryUser();
  })();

  function authUI(){
    show("authBox");
    if(window.__adminMsg&&$("lMsg"))$("lMsg").textContent=window.__adminMsg;
    api("/plans").then(function(r){var P=r.j.plans||[],card=r.j.card||{},h="";
      P.forEach(function(p){h+='<button type="button" class="plan" data-p="'+p.id+'"><b>'+p.title+'</b><span class="pr">'+fa(p.price)+' تومان</span><small>'+fa(p.days)+' روز دسترسی کامل</small></button>'});
      $("plans").innerHTML=h;
      $("cardInfo").innerHTML=card.number?('مبلغ را به کارت <b dir="ltr" style="unicode-bidi:isolate">'+card.number+'</b>'+(card.owner?' به نام <b>'+card.owner+'</b>':'')+(card.bank?' ('+card.bank+')':'')+' واریز کنید؛ بعد فرم زیر را کامل کنید.'):'اطلاعات کارت به‌زودی اعلام می‌شود.';
    }).catch(function(){$("plans").textContent="دریافت پلن‌ها ممکن نشد."});
  }
  document.addEventListener("click",function(e){
    var t=e.target.closest("[data-tab]");if(t){document.querySelectorAll("[data-tab]").forEach(function(x){x.classList.toggle("on",x===t)});$("tabLogin").hidden=t.dataset.tab!=="login";$("tabBuy").hidden=t.dataset.tab!=="buy"}
    var p=e.target.closest(".plan");if(p){document.querySelectorAll(".plan").forEach(function(x){x.classList.toggle("on",x===p)});$("fPlan").value=p.dataset.p;$("buyForm").hidden=false}
  });
  $("loginBtn").addEventListener("click",function(){
    var m=$("lPhone").value,pw=$("lPass").value;$("lMsg").textContent="در حال ورود…";
    api("/auth/login",{method:"POST",body:{phone:m,password:pw}}).then(function(r){
      if(r.s===200&&r.j.token){try{localStorage.setItem("kt",r.j.token)}catch(e){}start({token:r.j.token,name:r.j.name,expires:r.j.expires})}
      else $("lMsg").textContent=r.j.error||"ورود ناموفق بود."}).catch(function(){$("lMsg").textContent="ارتباط با سرور برقرار نشد."})});
  $("sendBtn").addEventListener("click",function(){
    var b={name:$("fName").value,phone:$("fPhone").value,password:$("fPass").value,plan:$("fPlan").value,card4:$("fCard").value,paid_at:$("fTime").value,note:$("fNote").value};
    if(!b.plan){$("fMsg").textContent="ابتدا یک پلن انتخاب کنید.";return}
    $("fMsg").textContent="در حال ارسال…";
    api("/request",{method:"POST",body:b}).then(function(r){
      $("fMsg").textContent=r.j.ok?"درخواست ثبت شد. بعد از تأیید پرداخت، با همین شماره و رمز در تب «ورود» وارد شوید. برای سرعت بیشتر رسید را در تلگرام @koroshpbi بفرستید.":(r.j.error||"ثبت درخواست ناموفق بود.")}).catch(function(){$("fMsg").textContent="ارتباط با سرور برقرار نشد."})});

  function start(a){
    auth=a;show("appBox");
    var info=a.free?"نمودار رایگان":a.admin?"ورود مدیر (رایگان)":("اشتراک فعال تا "+new Date(a.expires).toLocaleDateString("fa-IR")+" · "+(a.name||""));
    $("who").textContent=info;$("logout").hidden=!!a.admin||!!a.free;
    var FB=[["usd","دلار آمریکا"],["herat","دلار هرات"],["aed","درهم امارات"],["usdt","تتر"],["g18","طلای ۱۸ عیار (هر گرم)"],["abshodeh","آب‌شده (مثقال)"],["sekkeh","سکه امامی"],["bahar","سکه بهار آزادی"],["nim","نیم‌سکه"],["rob","ربع‌سکه"],["gerami","سکه گرمی"],["ounce","اونس جهانی طلا"]].map(function(x){return{key:x[0],name:x[1]}});
    var go=function(syms,note){
      app=KTV.mount($("chart"),{symbols:syms,initial:syms[0].key,prices:function(){return prices},
        load:function(key){return api("/chart?key="+encodeURIComponent(key),{headers:hdr(a)}).then(function(r){
          if(r.s===401){auth=null;try{localStorage.removeItem("kt")}catch(e){}authUI();throw 0}
          var src=r.j.tf||{};src.m5=r.j.m5||[];src.m1=r.j.m1||[];return src})}});
      if(note)$("who").textContent+=" · "+note;
      pull();setInterval(function(){if(!document.hidden)pull()},4000)};
    /* اگر فهرست نمادها نیامد (خالی یا خطا)، با فهرست پیش‌فرض ادامه بده؛ داده‌ی هر نماد جداگانه خوانده می‌شود */
    api("/symbols").then(function(r){var syms=r.j.symbols||[];
      if(syms.length)go(syms);else go(FB,"فهرست نمادها از سرور نیامد؛ فهرست پیش‌فرض (HTTP "+r.s+")")
    }).catch(function(){go(FB,"ارتباط با سرور برقرار نشد؛ فهرست پیش‌فرض")});
  }
  function pull(){fetch(W+"/prices",{cache:"no-store"}).then(function(r){return r.json()}).then(function(j){
    if(!j||!j.prices||!app)return;prices=j.prices;var p=prices[app.state.key];
    if(p&&j.ts&&Date.now()-j.ts<180000)app.setLive(p.toman,j.ts);else app.renderWatch()}).catch(function(){})}
  $("logout").addEventListener("click",function(){var t=userTok();if(t)api("/auth/logout",{method:"POST",headers:hdr({token:t})});try{localStorage.removeItem("kt")}catch(e){}location.reload()});
})();
