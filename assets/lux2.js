/* lux2.js — مرحله‌ی ۲: جلوه‌های Motion، اسلایدر تبلیغاتی (Swiper)، ویترین، «مغازه را پیدا کنید».
   فقط ظاهر و تجربه‌ی کاربری؛ به قیمت‌ها، APIها و منطق داده دست نمی‌زند.
   اگر Motion یا Swiper بارگذاری نشود، همه‌چیز با CSS ساده‌تر کار می‌کند. هر بخش جدا در try است. */
(function(){
  var d=document,root=d.documentElement;
  var rm=false,fine=false;
  try{rm=matchMedia("(prefers-reduced-motion: reduce)").matches;fine=matchMedia("(hover: hover) and (pointer: fine)").matches}catch(e){}
  var $=function(s,c){return (c||d).querySelector(s)},$$=function(s,c){return Array.prototype.slice.call((c||d).querySelectorAll(s))};
  var M=window.Motion||null;
  var PHONE="tel:+989181617968",MAP="https://maps.app.goo.gl/9rnz3SUziRxynszt9?g_st=it";
  function lc(n){return '<svg class="lc" aria-hidden="true" focusable="false"><use href="/assets/lucide.svg#'+n+'"/></svg>'}
  function el(html){var t=d.createElement("template");t.innerHTML=html.trim();return t.content.firstChild}
  var SLOGANS=["<b>بالاترین قیمت،</b> طلای شما را می‌خریم","فروش طلای دست‌دوم","قیمت لحظه‌ای طلا و سکه","ساوه، بازار سرپوشیده، نبش گذر البرز","هر روز، ۹ صبح تا ۹ شب"];

  var isChart=location.pathname.indexOf("/charts")===0;           /* محیط نمودار تمیز می‌ماند */
  /* ---- بلوک‌های مشترک؛ روی صفحه‌ی اصلی در HTML هست، روی صفحه‌های داخلی تزریق می‌شود ---- */
  try{
    if(isChart)throw 0;
    if(!$(".lx-marq")){
      var mq=el('<div class="lx-marq" aria-label="پیشنهادهای جواهری کورش"><div class="lx-marq-track"><div class="lx-marq-grp">'+SLOGANS.map(function(s){return "<span>"+s+"</span>"}).join("")+'</div></div></div>');
      var ph=$(".phead"),mn=$("main");
      if(ph&&ph.parentNode)ph.parentNode.insertBefore(mq,ph.nextSibling);else if(mn&&mn.parentNode)mn.parentNode.insertBefore(mq,mn);
    }
    if(!$(".lx-find")){
      var ft=$("footer.footer-x");
      if(ft){
        ft.parentNode.insertBefore(el('<section class="lx-find" id="findus" aria-labelledby="findH"><div class="find-box"><div class="find-txt"><span class="find-k">'+lc("store")+' جواهری کورش · طلای پنجه‌باشی</span>'+
          '<h2 id="findH">مغازه را پیدا کنید</h2><p>طلای نو و دست‌دوم، سکه و آب‌شده؛ برای فروش طلای خود یا دیدن محصولات، به مغازه سر بزنید.</p>'+
          '<div class="find-meta"><span>'+lc("map-pin")+' ساوه، بازار سرپوشیده، نبش گذر البرز</span><span>'+lc("clock")+' هر روز، ۹ صبح تا ۹ شب</span></div>'+
          '<div class="find-cta"><a class="btn b1" href="'+MAP+'" target="_blank" rel="noopener noreferrer" data-track="map">'+lc("navigation")+' مسیریابی</a><a class="btn b2" href="'+PHONE+'" data-track="call">'+lc("phone")+' تماس</a></div></div>'+
          '<div class="find-art" aria-hidden="true"><i class="find-radar"></i><i class="find-radar b"></i><i class="find-radar c"></i><span class="find-shadow"></span><span class="find-pin">'+lc("map-pin")+'</span></div></div></section>'),ft);
      }
    }
    if(!$(".lx-sell")){
      var sl=el('<a class="lx-sell" href="'+PHONE+'" data-track="call" aria-label="تماس برای فروش طلا">'+lc("hand-coins")+' طلای خود را بفروشید</a>');
      d.body.appendChild(sl);
      var tk=false,upd=function(){if(tk)return;tk=true;requestAnimationFrame(function(){sl.classList.toggle("on",(window.pageYOffset||root.scrollTop)>520);tk=false})};
      addEventListener("scroll",upd,{passive:true});upd();
    }
  }catch(e){}

  /* ---- نوار شعار: آنقدر تکرار می‌شود که عرض صفحه را بپوشاند؛ سپس دو نسخه‌ی یکسان برای حلقه‌ی بی‌درز ---- */
  try{
    $$(".lx-marq").forEach(function(m){
      var tr=$(".lx-marq-track",m),g=$(".lx-marq-grp",m);if(!tr||!g)return;
      var base=g.innerHTML,guard=0;
      while(g.scrollWidth<innerWidth*1.2&&guard++<8)g.insertAdjacentHTML("beforeend",base);
      var c=g.cloneNode(true);c.setAttribute("aria-hidden","true");tr.appendChild(c);
    });
  }catch(e){}

  /* ---- اسلایدر تبلیغاتی ---- */
  var promoSw=null;
  try{
    var pe=$("#promoSw");
    if(pe&&window.Swiper){
      var prev=$(".pr-prev"),next=$(".pr-next"),bar=$(".pr-bar i");
      promoSw=new Swiper(pe,{loop:true,speed:rm?0:900,grabCursor:true,effect:"creative",creativeEffect:{prev:{translate:["-24%",0,-1],opacity:0},next:{translate:["100%",0,0]}},
        autoplay:rm?false:{delay:5600,disableOnInteraction:false,pauseOnMouseEnter:true},keyboard:{enabled:true},a11y:{enabled:true,prevSlideMessage:"اسلاید قبلی",nextSlideMessage:"اسلاید بعدی"},
        pagination:{el:pe.querySelector(".swiper-pagination"),clickable:true},navigation:{prevEl:prev,nextEl:next}});
      var introIn=function(){
        if(!M||rm)return;
        var act=$(".swiper-slide-active",pe);if(!act)return;
        var parts=$$("[data-m]",act);
        M.animate(parts,{opacity:[0,1],transform:["translateY(26px)","translateY(0px)"],filter:["blur(6px)","blur(0px)"]},{delay:M.stagger(.09),duration:.8,ease:[.22,.61,.36,1]});
        var orb=$(".pr-orb",act);if(orb)M.animate(orb,{transform:["scale(.6) rotate(-25deg)","scale(1) rotate(0deg)"]},{type:"spring",stiffness:140,damping:13});
        if(bar&&promoSw.autoplay&&promoSw.autoplay.running){M.animate(bar,{transform:["scaleX(0)","scaleX(1)"]},{duration:5.6,ease:"linear"})}
      };
      promoSw.on("slideChangeTransitionStart",introIn);
      promoSw.on("autoplayResume",introIn);
      promoSw.on("touchStart",function(){if(bar&&M)M.animate(bar,{transform:"scaleX(0)"},{duration:.01})});
      introIn();
    }
  }catch(e){}

  /* ---- ویترین: کپی نمایشی از کارت‌های همان فروشگاه (قیمت و منطق دست‌نخورده؛ کلیک به کارت اصلی می‌رسد) ---- */
  try{
    var vit=$("#vitrine"),grid=$("#grid");
    if(vit&&grid&&window.Swiper){
      var wrap=$(".swiper-wrapper",vit),vsw=null,sig="",t0=null;
      var build=function(){
        var cards=$$(".card",grid).slice(0,12);
        var s=cards.map(function(c){return c.getAttribute("data-id")||c.textContent.length}).join("|")+"#"+cards.map(function(c){return (c.querySelector(".price")||{}).textContent}).join("|");
        if(s===sig)return;sig=s;
        if(vsw){vsw.destroy(true,true);vsw=null}
        wrap.innerHTML="";
        if(cards.length<2){vit.hidden=true;return}
        cards.forEach(function(c,i){
          var sl=d.createElement("div");sl.className="swiper-slide";var cl=c.cloneNode(true);
          $$("[id]",cl).forEach(function(n){n.removeAttribute("id")});
          cl.setAttribute("aria-hidden","true");cl.setAttribute("tabindex","-1");sl.appendChild(cl);
          sl.addEventListener("click",function(){
            var o=grid.querySelectorAll(".card")[i];if(!o)return;
            var pic=o.querySelector(".pic");
            if(pic&&o.querySelector(".pic img")){pic.click()}
            else{o.scrollIntoView({behavior:rm?"auto":"smooth",block:"center"});if(M&&!rm)M.animate(o,{boxShadow:["0 0 0 0 rgba(217,180,90,0)","0 0 0 6px rgba(217,180,90,.55)","0 0 0 0 rgba(217,180,90,0)"]},{duration:1.2})}
          });
          wrap.appendChild(sl);
        });
        vit.hidden=false;
        vsw=new Swiper($(".swiper",vit),{slidesPerView:"auto",spaceBetween:14,freeMode:{enabled:true,momentum:true},grabCursor:true,
          navigation:{prevEl:$(".vit-prev",vit),nextEl:$(".vit-next",vit)},a11y:{enabled:false}});
        if(M&&!rm&&"IntersectionObserver" in window){
          var io=new IntersectionObserver(function(es){if(es[0].isIntersecting){io.disconnect();M.animate($$(".swiper-slide",vit),{opacity:[0,1],transform:["translateY(30px) scale(.96)","translateY(0px) scale(1)"]},{delay:M.stagger(.06),duration:.7,ease:[.22,.61,.36,1]})}},{threshold:.15});
          io.observe(vit);
        }
      };
      var sched=function(){clearTimeout(t0);t0=setTimeout(build,250)};
      new MutationObserver(sched).observe(grid,{childList:true,subtree:true,characterData:true});
      sched();
    }
  }catch(e){}

  if(!M||rm)return;
  var A=M.animate;

  /* ---- هیرو: پارالاکس و محو‌شدن همراه اسکرول ---- */
  try{
    var hi=$(".hero .hero-in"),hero=$(".hero");
    if(hi&&hero&&M.scroll){
      M.scroll(A(hi,{transform:["translateY(0px)","translateY(70px)"],opacity:[1,.25]},{ease:"linear"}),{target:hero,offset:["start start","end start"]});
    }
  }catch(e){}

  /* ---- دکمه‌های مغناطیسی (فقط ماوس) ---- */
  try{
    if(fine){
      $$(".hero .cta .btn,.pr-cta .btn,.find-cta .btn,.lx-sell").forEach(function(b){
        b.classList.add("lx-mag");
        b.addEventListener("pointermove",function(e){
          var r=b.getBoundingClientRect(),x=(e.clientX-(r.left+r.width/2))/r.width,y=(e.clientY-(r.top+r.height/2))/r.height;
          A(b,{transform:"translate("+(x*10).toFixed(1)+"px,"+(y*8).toFixed(1)+"px)"},{duration:.25});
        });
        b.addEventListener("pointerleave",function(){A(b,{transform:"translate(0px,0px)"},{type:"spring",stiffness:260,damping:14})});
      });
    }
  }catch(e){}

  /* ---- «مغازه را پیدا کنید»: پین شناور و ورود نرم ---- */
  try{
    var pin=$(".find-pin"),shd=$(".find-shadow");
    if(pin){
      A(pin,{transform:["rotate(-45deg) translate(0px,0px)","rotate(-45deg) translate(-7px,7px)","rotate(-45deg) translate(0px,0px)"]},{duration:2.4,repeat:Infinity,ease:"easeInOut"});
      if(shd)A(shd,{transform:["scale(1)","scale(.7)","scale(1)"],opacity:[1,.6,1]},{duration:2.4,repeat:Infinity,ease:"easeInOut"});
    }
    $$(".find-box").forEach(function(b){
      M.inView(b,function(){A($$(".find-txt>*",b),{opacity:[0,1],transform:["translateY(22px)","translateY(0px)"]},{delay:M.stagger(.08),duration:.7,ease:[.22,.61,.36,1]})},{amount:.3});
    });
  }catch(e){}

  /* ---- آیکن اصلی اسلایدر: شناور ---- */
  try{
    $$(".pr-orb").forEach(function(o,i){A(o.parentNode,{transform:["translateY(0px)","translateY(-10px)","translateY(0px)"]},{duration:3.6+i*.3,repeat:Infinity,ease:"easeInOut"})});
  }catch(e){}
})();
