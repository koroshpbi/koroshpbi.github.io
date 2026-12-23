/* lux4.js — مرحله‌ی ۴: گرد و غبار طلایی هیرو، انتخاب پالت رنگی، نور دنبال‌کننده و تیلت کارت‌ها.
   فقط ظاهر؛ به قیمت‌ها و داده‌ها دست نمی‌زند. هر بخش جدا در try است. */
(function(){
  var d=document,root=d.documentElement,rm=false,fine=false;
  try{rm=matchMedia("(prefers-reduced-motion: reduce)").matches;fine=matchMedia("(hover: hover) and (pointer: fine)").matches}catch(e){}
  var $=function(s,c){return (c||d).querySelector(s)};
  var isChart=location.pathname.indexOf("/charts")===0;

  /* ---- انتخاب پالت رنگی (در منوی بالا، کنار دکمه‌ی روشن/تاریک) ---- */
  try{
    var bt=$(".topbar"),th=bt&&$(".theme",bt);
    if(bt&&th){
      var PALS=[["emerald","زمرد"],["gold","کلاسیک طلایی"],["ruby","یاقوت"],["midnight","شب آبی"]];
      var b=d.createElement("button");b.type="button";b.className="lx-pal";b.setAttribute("aria-label","انتخاب رنگ‌بندی سایت");b.setAttribute("aria-haspopup","true");b.setAttribute("aria-expanded","false");
      b.innerHTML='<svg class="lc" aria-hidden="true" focusable="false"><use href="/assets/lucide.svg#palette"/></svg>';
      bt.insertBefore(b,th);
      var pop=d.createElement("div");pop.className="lx-palpop";pop.setAttribute("role","dialog");pop.setAttribute("aria-label","رنگ‌بندی سایت");
      pop.innerHTML='<h4>رنگ‌بندی سایت</h4><div class="row">'+PALS.map(function(p){return '<button type="button" data-p="'+p[0]+'" aria-pressed="false"><i class="'+p[0]+'"></i>'+p[1]+'</button>'}).join("")+'</div><p>رنگ‌بندی در حالت تیره دیده می‌شود؛ انتخاب یکی، سایت را به حالت تیره می‌برد.</p>';
      bt.appendChild(pop);
      var cur=function(){return root.getAttribute("data-pal")||"emerald"};
      var mark=function(){[].forEach.call(pop.querySelectorAll("button"),function(x){x.setAttribute("aria-pressed",x.dataset.p===cur()?"true":"false")})};
      var close=function(){pop.classList.remove("on");b.setAttribute("aria-expanded","false")};
      b.addEventListener("click",function(e){e.stopPropagation();var on=pop.classList.toggle("on");b.setAttribute("aria-expanded",on?"true":"false");mark()});
      pop.addEventListener("click",function(e){
        var x=e.target.closest("button[data-p]");if(!x)return;
        root.setAttribute("data-pal",x.dataset.p);
        try{localStorage.setItem("lx-pal",x.dataset.p);root.dataset.theme="dark";localStorage.setItem("theme","dark")}catch(er){root.dataset.theme="dark"}
        mark();root.dispatchEvent(new Event("lx-palchange"));
      });
      d.addEventListener("click",function(e){if(!e.target.closest(".lx-palpop"))close()});
      d.addEventListener("keydown",function(e){if(e.key==="Escape")close()});
    }
  }catch(e){}

  if(isChart)return;

  /* ---- هیرو: نورهای شناور + گرد و غبار طلایی ---- */
  try{
    var hero=$(".hero");
    if(hero&&!rm){
      ["o1","o2"].forEach(function(c){var o=d.createElement("i");o.className="lx-orb "+c;o.setAttribute("aria-hidden","true");hero.insertBefore(o,hero.firstChild)});
      var cv=d.createElement("canvas");cv.className="lx-dust";cv.setAttribute("aria-hidden","true");hero.insertBefore(cv,hero.firstChild);
      var cx=cv.getContext("2d"),W=0,H=0,dpr=Math.min(window.devicePixelRatio||1,2),P=[],run=false,raf=0,col="243,214,138";
      var readCol=function(){var l=getComputedStyle(root).getPropertyValue("--bg").trim();col=(l&&parseInt(l.replace("#","").slice(0,2),16)>200)?"168,120,42":"243,214,138"};
      var size=function(){var r=hero.getBoundingClientRect();W=Math.max(1,r.width);H=Math.max(1,r.height);cv.width=W*dpr;cv.height=H*dpr;cx.setTransform(dpr,0,0,dpr,0,0)};
      var mk=function(init){return{x:Math.random()*W,y:init?Math.random()*H:H+10,r:Math.random()*1.7+.4,v:Math.random()*.28+.08,a:Math.random()*.6+.2,t:Math.random()*6.28,s:Math.random()*.02+.006,dx:(Math.random()-.5)*.18}};
      var init=function(){size();var n=W<700?30:64;P=[];for(var i=0;i<n;i++)P.push(mk(true));readCol()};
      var frame=function(){
        if(!run)return;
        cx.clearRect(0,0,W,H);
        for(var i=0;i<P.length;i++){
          var q=P[i];q.y-=q.v;q.x+=q.dx+Math.sin(q.t)*.08;q.t+=q.s;
          if(q.y<-10){P[i]=mk(false);continue}
          var al=q.a*(.55+.45*Math.sin(q.t*3));
          cx.beginPath();cx.arc(q.x,q.y,q.r,0,6.283);cx.fillStyle="rgba("+col+","+al.toFixed(3)+")";cx.shadowColor="rgba("+col+",.9)";cx.shadowBlur=q.r*5;cx.fill();
        }
        raf=requestAnimationFrame(frame);
      };
      var start=function(){if(run||d.hidden)return;run=true;raf=requestAnimationFrame(frame)},stop=function(){run=false;cancelAnimationFrame(raf)};
      init();addEventListener("resize",function(){init()});
      root.addEventListener("lx-palchange",readCol);
      new MutationObserver(readCol).observe(root,{attributes:true,attributeFilter:["data-theme"]});
      if("IntersectionObserver" in window)new IntersectionObserver(function(es){es[0].isIntersecting?start():stop()},{threshold:0}).observe(hero);else start();
      d.addEventListener("visibilitychange",function(){d.hidden?stop():start()});
    }
  }catch(e){}

  /* ---- نور دنبال‌کننده‌ی ماوس و تیلت سه‌بعدی کارت‌ها (فقط ماوس) ---- */
  try{
    if(fine&&!rm){
      var pend=null,last=null;
      d.addEventListener("pointermove",function(e){
        last=e;if(pend)return;
        pend=requestAnimationFrame(function(){
          pend=null;var e2=last,c=e2.target.closest&&e2.target.closest(".card,.fcard,.pd-rc,.box");
          if(!c)return;
          var r=c.getBoundingClientRect(),x=e2.clientX-r.left,y=e2.clientY-r.top;
          c.style.setProperty("--mx",x+"px");c.style.setProperty("--my",y+"px");
          if(c.classList.contains("card")){c.style.setProperty("--ry",((x/r.width-.5)*10).toFixed(2)+"deg");c.style.setProperty("--rx",((.5-y/r.height)*8).toFixed(2)+"deg")}
        });
      },{passive:true});
      d.addEventListener("pointerout",function(e){var c=e.target.closest&&e.target.closest(".card");if(c&&!c.contains(e.relatedTarget)){c.style.setProperty("--rx","0deg");c.style.setProperty("--ry","0deg")}});
    }
  }catch(e){}
})();
