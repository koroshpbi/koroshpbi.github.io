/* luxe.js — رفتارهای ظاهری و تجربه‌ی کاربری (مرحله‌ی ۱). به قیمت‌ها و داده‌ها دست نمی‌زند.
   اگر خطایی رخ دهد، سایت مثل قبل کار می‌کند (هر بخش جدا در try است). */
(function(){
  var d=document,root=d.documentElement,rm=false;
  try{rm=matchMedia("(prefers-reduced-motion: reduce)").matches}catch(e){}
  var $=function(s,c){return (c||d).querySelector(s)},$$=function(s,c){return Array.prototype.slice.call((c||d).querySelectorAll(s))};
  function svg(path){return '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="'+path+'"/></svg>'}
  var ICON_MENU='M4 7h16M4 12h16M4 17h16',ICON_UP='M12 19V5M5 12l7-7 7 7';
  root.classList.add("lx");

  /* ۱) نوار پیشرفت اسکرول + دکمه‌ی بازگشت به بالا */
  try{
    var bar=d.createElement("div");bar.className="lx-prog";bar.setAttribute("aria-hidden","true");bar.innerHTML="<i></i>";d.body.appendChild(bar);
    var fill=bar.firstChild,top=d.createElement("button");top.type="button";top.className="lx-top";top.setAttribute("aria-label","بازگشت به بالای صفحه");
    top.innerHTML=svg(ICON_UP);d.body.appendChild(top);
    top.addEventListener("click",function(){window.scrollTo({top:0,behavior:rm?"auto":"smooth"})});
    var tick=false;
    var onScroll=function(){
      if(tick)return;tick=true;
      requestAnimationFrame(function(){
        var h=Math.max(1,root.scrollHeight-innerHeight),y=window.pageYOffset||root.scrollTop||0;
        fill.style.transform="scaleX("+Math.min(1,y/h)+")";
        top.classList.toggle("on",y>700);tick=false;
      });
    };
    addEventListener("scroll",onScroll,{passive:true});onScroll();
  }catch(e){}

  /* ۲) کشوی منوی موبایل (از لینک‌های همان منوی اصلی ساخته می‌شود) */
  try{
    var bt=$(".topbar"),menu=bt&&$(".menu",bt),theme=bt&&$(".theme",bt),brand=bt&&$(".brand",bt);
    if(bt&&menu){
      var burger=d.createElement("button");burger.type="button";burger.className="lx-burger";burger.setAttribute("aria-label","باز کردن منو");
      burger.setAttribute("aria-expanded","false");burger.innerHTML=svg(ICON_MENU);
      bt.insertBefore(burger,theme||null);
      var dr=d.createElement("div");dr.className="lx-drawer";dr.setAttribute("aria-hidden","true");
      var links=$$("a",menu).map(function(a){var c=d.createElement("a");c.href=a.getAttribute("href");c.textContent=a.textContent;if(a.getAttribute("aria-current"))c.setAttribute("aria-current","page");return c.outerHTML}).join("");
      var sp=brand&&$("span",brand),name=(sp&&sp.childNodes[0]&&sp.childNodes[0].textContent)||"جواهری کورش";
      dr.innerHTML='<div class="bg"></div><div class="pn" role="dialog" aria-modal="true" aria-label="منوی سایت"><div class="hd"><div>'+name+'<small>طلای پنجه‌باشی · ساوه</small></div><button type="button" class="x" aria-label="بستن منو">✕</button></div><nav aria-label="منوی موبایل">'+links+'</nav><div class="ft">ساوه، بازار سرپوشیده<br>هر روز، ۹ صبح تا ۹ شب</div></div>';
      d.body.appendChild(dr);
      var last=null;
      var open=function(){last=d.activeElement;dr.classList.add("on");dr.removeAttribute("aria-hidden");root.classList.add("lx-lock");burger.setAttribute("aria-expanded","true");setTimeout(function(){var x=$(".x",dr);x&&x.focus()},60)};
      var close=function(){dr.classList.remove("on");dr.setAttribute("aria-hidden","true");root.classList.remove("lx-lock");burger.setAttribute("aria-expanded","false");last&&last.focus&&last.focus()};
      burger.addEventListener("click",open);
      dr.addEventListener("click",function(e){if(e.target.classList.contains("bg")||e.target.closest(".x")||e.target.closest("nav a"))close()});
      d.addEventListener("keydown",function(e){
        if(!dr.classList.contains("on"))return;
        if(e.key==="Escape"){close();return}
        if(e.key==="Tab"){var f=$$("a,button",dr);if(!f.length)return;var a=f[0],z=f[f.length-1];
          if(e.shiftKey&&d.activeElement===a){e.preventDefault();z.focus()}else if(!e.shiftKey&&d.activeElement===z){e.preventDefault();a.focus()}}
      });
      var mq=matchMedia("(min-width: 761px)");
      if(mq.addEventListener)mq.addEventListener("change",function(m){if(m.matches&&dr.classList.contains("on"))close()});
    }
  }catch(e){}

  /* ۳) ظاهرشدن نرم بخش‌های ثابت هنگام اسکرول (کارت‌های پویا مثل قیمت و محصول دست نمی‌خورند) */
  try{
    var targets=$$("main>section>h2,main>section>.sub,#services .fcard,#why .fcard,#social .scard,#contact .box,#faq details,#calc .box");
    if("IntersectionObserver" in window&&!rm){
      var io=new IntersectionObserver(function(es){es.forEach(function(en){if(en.isIntersecting){en.target.classList.add("in");io.unobserve(en.target)}})},{rootMargin:"0px 0px -8% 0px",threshold:.05});
      targets.forEach(function(el,i){
        if(el.getBoundingClientRect().top<innerHeight)return;            /* آنچه از اول دیده می‌شود پنهان نشود */
        el.classList.add("lx-r");el.style.setProperty("--lx-d",((i%4)*0.07)+"s");io.observe(el);
      });
      /* شبکه‌ی اطمینان: اگر به هر دلیل (مثلاً تب پس‌زمینه یا ربات) مشاهده‌گر کار نکرد، بعد از مدتی همه‌چیز دیده شود */
      setTimeout(function(){$$(".lx-r:not(.in)").forEach(function(el){el.classList.add("in")})},12000);
    }
  }catch(e){}

  /* ۴) نقطه‌های کاروسل لمسی موبایل (services و why) */
  try{
    $$("#services .fgrid,#why .fgrid").forEach(function(g){
      var items=$$(".fcard",g);if(items.length<2)return;
      var dots=d.createElement("div");dots.className="lx-dots";dots.setAttribute("aria-hidden","true");
      items.forEach(function(_,i){var b=d.createElement("button");b.type="button";b.tabIndex=-1;b.addEventListener("click",function(){items[i].scrollIntoView({behavior:rm?"auto":"smooth",inline:"start",block:"nearest"})});dots.appendChild(b)});
      g.parentNode.insertBefore(dots,g.nextSibling);
      var bs=$$("button",dots),t2=false;
      var upd=function(){
        if(t2)return;t2=true;
        requestAnimationFrame(function(){
          var gr=g.getBoundingClientRect(),best=0,bd=1e9;
          items.forEach(function(it,i){var r=it.getBoundingClientRect(),dd=Math.abs(r.right-gr.right);if(dd<bd){bd=dd;best=i}});
          bs.forEach(function(b,i){b.classList.toggle("on",i===best)});t2=false;
        });
      };
      g.addEventListener("scroll",upd,{passive:true});addEventListener("resize",upd);upd();
    });
  }catch(e){}
})();
