/* راه‌اندازی صفحه‌ی نمودار: دروازه‌ی ورود، بارگذاری داده، به‌روزرسانی زنده‌ی آخرین کندل */
(function(){
  var $=function(id){return document.getElementById(id)};
  var DAYS=30*86400000,KEY="kc-unlock";
  function unlocked(){try{var t=parseInt(localStorage.getItem(KEY)||"0",10);return t&&Date.now()-t<DAYS}catch(e){return false}}
  var seen={ig:false,tg:false};
  function check(){$("gEnter").disabled=!(seen.ig&&seen.tg);$("gIg").classList.toggle("done",seen.ig);$("gTg").classList.toggle("done",seen.tg)}
  $("gIg").addEventListener("click",function(){setTimeout(function(){seen.ig=true;check()},1500)});
  $("gTg").addEventListener("click",function(){setTimeout(function(){seen.tg=true;check()},1500)});
  function open(){try{localStorage.setItem(KEY,String(Date.now()))}catch(e){}$("gate").hidden=true;start()}
  $("gEnter").addEventListener("click",open);
  if(unlocked()){$("gate").hidden=true;start()}
  var started=false;
  function start(){
    if(started)return;started=true;
    fetch("/charts/index.json?_="+Math.floor(Date.now()/300000),{cache:"no-store"}).then(function(r){if(!r.ok)throw 0;return r.json()}).then(function(idx){
      var syms=(idx.symbols||[]);if(!syms.length)throw 0;
      var ch=KChart.mount($("chart"),{symbols:syms,initial:syms[0].key,
        load:function(key){
          var q="?_="+Math.floor(Date.now()/300000);
          var J=function(u){return fetch(u).then(function(r){return r.ok?r.json():{}}).catch(function(){return{}})};
          return Promise.all([J("/charts/"+key+".json"+q),J("/charts/m5-"+key+".json"+q),J("/charts/own-"+key+".json"+q),
            fetch("/prices.json"+q).then(function(r){return r.json()}).catch(function(){return{}})
          ]).then(function(a){
            var ref=a[3][key]&&a[3][key].toman;
            var okv=function(b){if(!b||!b.length)return false;if(!ref)return true;var c=b[b.length-1][4],r=c/ref;return r>0.6&&r<1.6};
            var src={},h=a[0].tf||{},own=a[2].tf||{};
            ["h1","d1","w1"].forEach(function(k){
              if(okv(h[k]))src[k]=h[k];            /* داده‌ی منبع فقط وقتی با قیمت امروزِ همین نماد بخواند */
              else if(okv(own[k]))src[k]=own[k];   /* وگرنه کندلی که خود سایت ساخته */
            });
            src.m5=(a[1].m5||[]);
            return src})}});
      function live(){fetch("/prices.json?_="+Date.now(),{cache:"no-store"}).then(function(r){return r.json()}).then(function(j){
        var k=ch.state.key,p=j[k];if(p&&p.toman&&p.ts&&Date.now()/1000-p.ts<1200)ch.setLive(p.toman,Date.now())}).catch(function(){})}
      live();setInterval(function(){if(!document.hidden)live()},10000);
    }).catch(function(){$("chart").innerHTML='<div class="callout">نمودار پس از اولین جمع‌آوری داده فعال می‌شود. چند ساعت بعد از راه‌اندازی دوباره سر بزنید.</div>'});
  }
})();
