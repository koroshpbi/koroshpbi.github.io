/* lux3.js — لینک «مشاهده جزئیات» روی کارت محصولات صفحه‌ی اصلی (بدون دست‌زدن به منطق کارت‌ها و قیمت‌ها) */
(function(){
  var grid=document.getElementById("grid");if(!grid)return;
  var ICON='<svg class="lc" aria-hidden="true" focusable="false"><use href="/assets/lucide.svg#arrow-left"/></svg>';
  function add(){
    try{
      var cs=grid.querySelectorAll(".card");
      for(var i=0;i<cs.length;i++){
        var c=cs[i];if(c.querySelector("a.det"))continue;
        var o=c.querySelector(".ord[data-id]"),id=o&&o.getAttribute("data-id"),cb=c.querySelector(".cb");
        if(!id||!cb)continue;
        var a=document.createElement("a");a.className="det";a.href="/product/?id="+encodeURIComponent(id);a.innerHTML="مشاهده جزئیات "+ICON;
        cb.appendChild(a);
      }
    }catch(e){}
  }
  new MutationObserver(add).observe(grid,{childList:true,subtree:true});add();
  /* روی نسخه‌ی تکراری ویترین، کلیک روی لینک نباید کلیک کارت را راه بیندازد */
  var vit=document.getElementById("vitrine");
  if(vit)vit.addEventListener("click",function(e){if(e.target.closest&&e.target.closest("a.det"))e.stopPropagation()},true);
})();
