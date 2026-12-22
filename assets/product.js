/* product.js — صفحه‌ی جزئیات محصول: /product/?id=...
   داده از همان works.json و قیمت از همان منبعی که صفحه‌ی اصلی می‌خواند (Worker یا prices.json) می‌آید.
   فرمول قیمت عیناً همان فرمول صفحه‌ی اصلی است (calc) و چیزی از منطق قیمت‌گذاری تغییر نکرده. */
(function(){
  var d=document,$=function(id){return d.getElementById(id)};
  var SITE="https://koroshpbi.github.io";
  if(typeof C==="undefined")return;
  var fa=function(n){return Math.round(n).toLocaleString("fa-IR")},faW=function(n){return Number(n).toLocaleString("fa-IR",{maximumFractionDigits:3})};
  function esc(s){return String(s==null?"":s).replace(/[&<>"']/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]})}
  function lc(n){return '<svg class="lc" aria-hidden="true" focusable="false"><use href="/assets/lucide.svg#'+n+'"/></svg>'}
  var okImg=function(p){return typeof p==="string"&&/^works\/[\w.\-]+$/.test(p)};
  var imgsOf=function(i){return (i.imgs&&i.imgs.length?i.imgs:(i.img?[i.img]:[])).filter(okImg)};
  var catOf=function(c){return C.cats.find(function(x){return x.id===c})||C.cats[0]};
  var isSpecial=function(c){var k=catOf(c);return k.key!=null||k.fixed!=null};
  var P={};
  /* همان calc صفحه‌ی اصلی */
  function calc(c,t,w,kr){
    var k=catOf(c);
    if(k.key){var p=P[k.key]?P[k.key].t:NaN;return{pct:0,raw:p,price:p}}
    var w18=k.karat?w*(kr>0?kr:750)/750:w;
    var raw=(P.g18?P.g18.t:NaN)*w18,pct=k.fixed!=null?k.fixed:C.f.base+(t==="new"?k.extra:0);
    return{pct:pct,raw:raw,price:Math.round(raw*(1+pct/100)/1000)*1000};
  }
  var priceOf=function(it){return calc(it.c,it.t,it.w,it.k).price};

  async function loadPrices(){
    var done=false;
    if(C.live){
      try{
        var r=await fetch(C.live.replace(/\/$/,"")+"/prices",{cache:"no-store"});
        if(r.ok){var j=await r.json();
          if(j&&j.prices&&j.ts&&Date.now()-j.ts<180000){var N={};for(var k in j.prices){var p=j.prices[k];if(p&&typeof p.toman==="number"&&isFinite(p.toman))N[k]={t:p.toman,time:p.time,stale:false}}
            if(N.g18){P=N;done=true}}}
      }catch(e){}
    }
    if(!done){
      try{
        var r2=await fetch("/prices.json?_="+Date.now(),{cache:"no-store"});if(!r2.ok)throw 0;
        var j2=await r2.json(),N2={};for(var k2 in j2){if(j2[k2]&&j2[k2].toman)N2[k2]={t:j2[k2].toman,time:j2[k2].time,stale:!!j2[k2].stale}}
        if(N2.g18)P=N2;
      }catch(e){}
    }
  }

  var id=(new URLSearchParams(location.search).get("id")||"").trim();
  var works=[],item=null,swiper=null,lbList=[],lbK=0;

  function setMeta(sel,attr,val){var m=d.querySelector(sel);if(!m){m=d.createElement("meta");var parts=sel.match(/\[(name|property)="([^"]+)"\]/);if(parts)m.setAttribute(parts[1],parts[2]);d.head.appendChild(m)}m.setAttribute(attr,val)}
  function seo(it,url){
    var k=catOf(it.c),sp=isSpecial(it.c),cond=sp?"":(it.t==="used"?" دست‌دوم":" نو");
    var title=it.n+" ("+k.n+cond+") | جواهری کورش ساوه";
    var desc=it.n+" ("+k.n+cond+")"+(it.w>0?"؛ وزن "+faW(it.w)+" گرم":"")+(k.karat?"، عیار "+fa(it.k||750):"")+" در جواهری کورش، بازار سرپوشیده ساوه. قیمت تقریبی بر اساس قیمت روز طلا؛ قیمت نهایی در مغازه اعلام می‌شود.";
    d.title=title;
    setMeta('meta[name="description"]',"content",desc);
    var cn=d.querySelector('link[rel="canonical"]');if(cn)cn.href=url;
    var al=d.querySelectorAll('link[rel="alternate"][hreflang]');for(var i=0;i<al.length;i++)al[i].href=url;
    var imgs=imgsOf(it).map(function(p){return SITE+"/"+p}),img0=imgs[0]||SITE+"/assets/og-cover.jpg";
    [["og:title",title],["og:description",desc],["og:url",url],["og:image",img0],["og:type","product"]].forEach(function(a){setMeta('meta[property="'+a[0]+'"]',"content",a[1])});
    [["twitter:title",title],["twitter:description",desc],["twitter:image",img0]].forEach(function(a){setMeta('meta[name="'+a[0]+'"]',"content",a[1])});
    setMeta('meta[name="robots"]',"content","index,follow,max-image-preview:large,max-snippet:-1");
    var prod={"@type":"Product","@id":url+"#product","name":it.n,"description":desc,"category":k.n,"url":url,"inLanguage":"fa-IR",
      "brand":{"@type":"Brand","name":"جواهری کورش"},"seller":{"@id":SITE+"/#store"},"material":"طلا"};
    if(imgs.length)prod.image=imgs;
    if(it.w>0)prod.weight={"@type":"QuantitativeValue","value":it.w,"unitCode":"GRM"};
    if(k.karat)prod.additionalProperty=[{"@type":"PropertyValue","name":"عیار","value":it.k||750}];
    if(!sp)prod.itemCondition=it.t==="used"?"https://schema.org/UsedCondition":"https://schema.org/NewCondition";
    var ld={"@context":"https://schema.org","@graph":[
      {"@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":1,"name":"خانه","item":SITE+"/"},{"@type":"ListItem","position":2,"name":"محصولات","item":SITE+"/#shop"},{"@type":"ListItem","position":3,"name":it.n,"item":url}]},prod]};
    var s=$("pdLD");if(!s){s=d.createElement("script");s.type="application/ld+json";s.id="pdLD";d.head.appendChild(s)}
    s.textContent=JSON.stringify(ld);
  }

  function orderText(it){
    var k=catOf(it.c),sp=isSpecial(it.c);
    return "سلام 👋 این کار را می‌خواهم:\n"+it.n+" ("+k.n+(sp?"":(it.t==="used"?" دست‌دوم":" نو"))+")"+(it.w>0?"\nوزن: "+faW(it.w)+" گرم":"")+(k.karat?"\nعیار: "+fa(it.k||750):"")+"\nقیمت امروز: "+fa(priceOf(it))+" تومان\n"+location.href;
  }
  function toast(msg){var t=$("pdToast");if(!t){t=d.createElement("div");t.id="pdToast";t.className="pd-toast";t.setAttribute("role","status");d.body.appendChild(t)}
    t.textContent=msg;t.hidden=false;clearTimeout(t._t);t._t=setTimeout(function(){t.hidden=true},2600)}

  function priceBlock(it){
    if(it.sold)return '<div class="pd-price"><small>وضعیت</small><b>فروخته شد</b></div>';
    var p=priceOf(it),ok=isFinite(p)&&p>0;
    return '<div class="pd-price" id="pdPrice"><small>قیمت تقریبی امروز</small><b>'+(ok?fa(p)+'<em>تومان</em>':'—')+'</b></div>'+
      '<p class="pd-note">'+esc(C.notice||"قیمت‌ها تقریبی‌اند؛ برای قیمت نهایی با فروشگاه هماهنگ کنید.")+'</p>';
  }

  function render(){
    var it=item,k=catOf(it.c),sp=isSpecial(it.c),im=imgsOf(it);
    $("pdTitle").textContent=it.n;$("pdCrumb").textContent=it.n;
    $("pdSub").textContent=k.n+(sp?"":(it.t==="used"?" · دست‌دوم":" · نو"))+(it.w>0?" · "+faW(it.w)+" گرم":"");
    var gal;
    if(im.length){
      gal='<div class="pd-main"><div class="swiper" id="pdSw" dir="rtl"><div class="swiper-wrapper">'+
        im.map(function(p,i){return '<div class="swiper-slide" data-i="'+i+'"><img src="/'+esc(p)+'" alt="'+esc(it.n+(im.length>1?" – عکس "+fa(i+1):""))+'" '+(i===0?'fetchpriority="high" decoding="async"':'loading="lazy" decoding="async"')+'></div>'}).join("")+
        '</div><div class="swiper-pagination"></div></div>'+
        (im.length>1?'<div class="pd-nav"><button type="button" class="pd-prev" aria-label="عکس بعدی">'+lc("chevron-right")+'</button><button type="button" class="pd-next" aria-label="عکس قبلی">'+lc("chevron-left")+'</button></div>':'')+
        '<button type="button" class="pd-zoom" aria-label="نمایش بزرگ">'+lc("maximize-2")+'</button></div>'+
        (im.length>1?'<div class="pd-thumbs" role="tablist" aria-label="عکس‌های محصول">'+im.map(function(p,i){var t=(it.thumbs&&it.thumbs[i]&&okImg(it.thumbs[i]))?it.thumbs[i]:p;return '<button type="button" role="tab" data-i="'+i+'" aria-label="عکس '+fa(i+1)+'"'+(i===0?' class="on"':'')+'><img src="/'+esc(t)+'" alt="" loading="lazy" decoding="async"></button>'}).join("")+'</div>':'');
    }else gal='<div class="pd-main"><div class="pd-noimg" aria-hidden="true">'+lc(({ring:"gem",coin:"coins",bar:"coins",chain:"gem",tag:"tag"})[k.e]||"gem")+'</div></div>';
    var specs='<dl class="pd-spec"><div><dt>دسته</dt><dd>'+esc(k.n)+'</dd></div>'+
      (sp?'':'<div><dt>وضعیت</dt><dd>'+(it.t==="used"?"دست‌دوم":"نو")+'</dd></div>')+
      (it.w>0?'<div><dt>وزن</dt><dd>'+faW(it.w)+' گرم</dd></div>':'')+
      (k.karat?'<div><dt>عیار</dt><dd>'+fa(it.k||750)+'</dd></div>':'')+'</dl>';
    var tags='<div class="pd-tags"><span class="pd-tag">'+lc("gem")+' '+esc(k.n)+'</span>'+(it.sold?'<span class="pd-tag sold">فروخته شد</span>':'')+(!sp&&it.t==="used"?'<span class="pd-tag">بدون اجرت</span>':'')+'</div>';
    var cta=it.sold?'<div class="pd-cta"><a class="btn b1" href="/#shop">'+lc("store")+' دیدن محصولات دیگر</a></div>':
      '<div class="pd-cta"><a class="btn b1" id="pdOrder" href="https://t.me/'+esc(C.tg)+'" target="_blank" rel="noopener noreferrer" data-track="tg">'+lc("send")+' سفارش در تلگرام</a>'+
      '<a class="btn b3" href="tel:'+esc(C.phone)+'" data-track="call">'+lc("phone")+' تماس</a>'+
      '<a class="btn b2" href="'+esc(C.mapUrl)+'" target="_blank" rel="noopener noreferrer" data-track="map">'+lc("navigation")+' مسیریابی</a></div>';
    var info='<div class="pd-info">'+tags+'<h2>'+esc(it.n)+'</h2>'+specs+priceBlock(it)+cta+
      '<div class="pd-share"><button type="button" id="pdShare">'+lc("share-2")+' اشتراک‌گذاری</button><button type="button" id="pdCopy">'+lc("copy")+' کپی لینک</button></div>'+
      '<ul class="pd-why"><li>'+lc("shield-check")+'<span>'+esc(C.address)+' — '+esc(C.hours)+'</span></li><li>'+lc("scale")+'<span>قیمت نهایی بعد از وزن‌کشی و تأیید مشخصات در مغازه اعلام می‌شود.</span></li></ul></div>';
    $("pd").innerHTML='<div class="pd-grid"><div class="pd-gal">'+gal+'</div>'+info+'</div><section class="pd-rel" id="pdRel" hidden><h2>محصولات مشابه</h2><div class="pd-relg" id="pdRelG"></div></section>';
    $("pdLoad").hidden=true;$("pd").hidden=false;
    seo(it,SITE+"/product/?id="+encodeURIComponent(it.id));
    initGallery(im);bind();related();
  }

  function initGallery(im){
    if(!im.length||!window.Swiper)return;
    var el=$("pdSw");if(!el)return;
    swiper=new Swiper(el,{speed:550,grabCursor:true,keyboard:{enabled:true},a11y:{enabled:true},
      pagination:{el:el.querySelector(".swiper-pagination"),clickable:true},navigation:{prevEl:d.querySelector(".pd-prev"),nextEl:d.querySelector(".pd-next")}});
    var th=d.querySelectorAll(".pd-thumbs button");
    swiper.on("slideChange",function(){for(var i=0;i<th.length;i++)th[i].classList.toggle("on",i===swiper.activeIndex)});
    for(var i=0;i<th.length;i++)(function(b){b.addEventListener("click",function(){swiper.slideTo(+b.dataset.i)})})(th[i]);
  }

  function lbShow(){$("pdLbI").src="/"+lbList[lbK];$("pdLbC").textContent=lbList.length>1?fa(lbK+1)+" / "+fa(lbList.length):"";$("pdLbP").hidden=$("pdLbN").hidden=lbList.length<2}
  function openLB(k){
    lbList=imgsOf(item);if(!lbList.length)return;lbK=k||0;
    var lb=$("pdLb");if(!lb){lb=d.createElement("div");lb.id="pdLb";lb.className="pd-lb";lb.setAttribute("role","dialog");lb.setAttribute("aria-modal","true");lb.setAttribute("aria-label","نمایش بزرگ عکس");
      lb.innerHTML='<button type="button" class="x" aria-label="بستن">'+lc("x")+'</button><button type="button" class="p" id="pdLbP" aria-label="قبلی">'+lc("chevron-right")+'</button><img id="pdLbI" alt=""><button type="button" class="n" id="pdLbN" aria-label="بعدی">'+lc("chevron-left")+'</button><span class="c" id="pdLbC"></span>';
      d.body.appendChild(lb);
      var close=function(){lb.classList.remove("on");d.documentElement.classList.remove("lx-lock")},mv=function(n){lbK=(lbK+n+lbList.length)%lbList.length;lbShow()};
      lb.addEventListener("click",function(e){if(e.target===lb||e.target.closest(".x"))close();else if(e.target.closest(".p"))mv(1);else if(e.target.closest(".n"))mv(-1)});
      d.addEventListener("keydown",function(e){if(!lb.classList.contains("on"))return;if(e.key==="Escape")close();else if(e.key==="ArrowLeft")mv(-1);else if(e.key==="ArrowRight")mv(1)});
    }
    lbShow();lb.classList.add("on");d.documentElement.classList.add("lx-lock");
  }

  function bind(){
    var z=d.querySelector(".pd-zoom");if(z)z.addEventListener("click",function(){openLB(swiper?swiper.activeIndex:0)});
    var main=d.querySelector(".pd-main .swiper");if(main)main.addEventListener("click",function(e){if(e.target.closest("img"))openLB(swiper?swiper.activeIndex:0)});
    var o=$("pdOrder");if(o)o.addEventListener("click",function(){try{navigator.clipboard.writeText(orderText(item))}catch(e){}toast("متن سفارش کپی شد؛ در تلگرام بچسبانید")});
    var cp=$("pdCopy");if(cp)cp.addEventListener("click",function(){try{navigator.clipboard.writeText(location.href);toast("لینک کپی شد")}catch(e){toast("کپی نشد؛ لینک را از نوار آدرس بردارید")}});
    var sh=$("pdShare");if(sh)sh.addEventListener("click",function(){
      if(navigator.share){navigator.share({title:d.title,text:item.n+" | جواهری کورش",url:location.href}).catch(function(){})}
      else if(cp)cp.click();
    });
  }

  function related(){
    var all=works.filter(function(w){return w.id!==item.id&&!w.sold}),same=all.filter(function(w){return w.c===item.c}),rest=all.filter(function(w){return w.c!==item.c});
    var list=same.concat(rest).slice(0,8);if(!list.length)return;
    $("pdRelG").innerHTML=list.map(function(w){
      var k=catOf(w.c),im=imgsOf(w),p=priceOf(w),th=(w.thumbs&&okImg(w.thumbs[0]))?w.thumbs[0]:im[0];
      return '<a class="pd-rc" href="/product/?id='+encodeURIComponent(w.id)+'"><div class="pic">'+(th?'<img src="/'+esc(th)+'" alt="'+esc(w.n)+'" loading="lazy" decoding="async">':lc("gem"))+'</div>'+
        '<div class="cb"><h3>'+esc(w.n)+'</h3><div class="meta">'+esc(k.n)+(w.w>0?" · "+faW(w.w)+" گرم":"")+'</div><div class="price">'+(isFinite(p)&&p>0?fa(p)+" تومان":"—")+'</div></div></a>';
    }).join("");
    $("pdRel").hidden=false;
  }

  function notFound(){
    $("pdLoad").hidden=true;$("pdNF").hidden=false;
    d.title="محصول پیدا نشد | جواهری کورش";
    setMeta('meta[name="robots"]',"content","noindex,follow");
    $("pdTitle").textContent="محصول پیدا نشد";$("pdCrumb").textContent="محصول پیدا نشد";$("pdSub").textContent="";
  }

  (async function(){
    try{
      var r=await fetch("/works.json?_="+Date.now(),{cache:"no-store"});
      works=r.ok?await r.json():[];if(!Array.isArray(works))works=[];
    }catch(e){works=[]}
    await loadPrices();
    item=id?works.find(function(w){return String(w.id)===id}):null;
    if(!item)return notFound();
    render();
    setInterval(async function(){
      if(d.hidden||!item||item.sold)return;
      await loadPrices();
      var pe=$("pdPrice");if(pe){var p=priceOf(item);if(isFinite(p)&&p>0)pe.querySelector("b").innerHTML=fa(p)+'<em>تومان</em>'}
    },30000);
  })();
})();
