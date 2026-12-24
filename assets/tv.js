/* نمودار حرفه‌ای جواهری کورش — محیط شبیه TradingView برای نمادهای بازار ایران
   بدون وابستگی خارجی (Canvas). تایم‌فریم: ۱ و ۵ و ۱۵ و ۳۰ دقیقه، ۱ و ۴ ساعت، روزانه، هفتگی، ماهانه */
(function(){
"use strict";
var TFS=[
 {id:"m1",l:"1m",t:"۱ دقیقه",ms:60000,src:"m1"},
 {id:"m5",l:"5m",t:"۵ دقیقه",ms:300000,src:"m5"},
 {id:"m15",l:"15m",t:"۱۵ دقیقه",ms:900000,src:"m5",agg:3},
 {id:"m30",l:"30m",t:"۳۰ دقیقه",ms:1800000,src:"m5",agg:6},
 {id:"h1",l:"1H",t:"۱ ساعت",ms:3600000,src:"h1"},
 {id:"h4",l:"4H",t:"۴ ساعت",ms:14400000,src:"h1",agg:"h4"},
 {id:"d1",l:"1D",t:"روزانه",ms:86400000,src:"d1"},
 {id:"w1",l:"1W",t:"هفتگی",ms:604800000,src:"w1"},
 {id:"M1",l:"1M",t:"ماهانه",ms:2592000000,src:"d1",agg:"jm"}];
var TEH=12600000;
var faD=function(n){return String(n).replace(/\d/g,function(d){return "۰۱۲۳۴۵۶۷۸۹"[d]})};
var fmt=function(v,dec){if(v==null||!isFinite(v))return "—";var a=Math.abs(v);return Number(v).toLocaleString("fa-IR",{maximumFractionDigits:dec==null?(a<100?2:a<10000?1:0):dec})};
var dfDay=new Intl.DateTimeFormat("fa-IR-u-ca-persian",{day:"numeric",month:"short",timeZone:"Asia/Tehran"});
var dfMon=new Intl.DateTimeFormat("fa-IR-u-ca-persian",{month:"short",year:"numeric",timeZone:"Asia/Tehran"});
var dfFull=new Intl.DateTimeFormat("fa-IR-u-ca-persian",{year:"numeric",month:"short",day:"numeric",hour:"2-digit",minute:"2-digit",timeZone:"Asia/Tehran"});
var dfTime=new Intl.DateTimeFormat("fa-IR",{hour:"2-digit",minute:"2-digit",hour12:false,timeZone:"Asia/Tehran"});
var jparts=new Intl.DateTimeFormat("en-u-ca-persian",{year:"numeric",month:"numeric",timeZone:"Asia/Tehran"});
function jmKey(t){var y=0,m=0;jparts.formatToParts(new Date(t)).forEach(function(x){if(x.type==="year")y=parseInt(x.value,10);if(x.type==="month")m=parseInt(x.value,10)});return y*13+m}

/* ---------- اندیکاتورها ---------- */
function sma(c,n){var o=[],s=0;for(var i=0;i<c.length;i++){s+=c[i];if(i>=n)s-=c[i-n];o.push(i>=n-1?s/n:null)}return o}
function ema(c,n){var k=2/(n+1),o=[],e=null;for(var i=0;i<c.length;i++){e=e==null?c[i]:c[i]*k+e*(1-k);o.push(i>=n-1?e:null)}return o}
function wma(c,n){var o=[],d=n*(n+1)/2;for(var i=0;i<c.length;i++){if(i<n-1){o.push(null);continue}var s=0;for(var j=0;j<n;j++)s+=c[i-j]*(n-j);o.push(s/d)}return o}
function boll(c,n,m){var mid=sma(c,n),up=[],lo=[];for(var i=0;i<c.length;i++){if(mid[i]==null){up.push(null);lo.push(null);continue}var s=0;for(var j=i-n+1;j<=i;j++)s+=Math.pow(c[j]-mid[i],2);var sd=Math.sqrt(s/n);up.push(mid[i]+m*sd);lo.push(mid[i]-m*sd)}return{mid:mid,up:up,lo:lo}}
function rsi(c,n){var o=[null],g=0,l=0;for(var i=1;i<c.length;i++){var d=c[i]-c[i-1],G=Math.max(d,0),L=Math.max(-d,0);if(i<=n){g+=G;l+=L;if(i===n){g/=n;l/=n;o.push(l===0?100:100-100/(1+g/l))}else o.push(null)}else{g=(g*(n-1)+G)/n;l=(l*(n-1)+L)/n;o.push(l===0?100:100-100/(1+g/l))}}return o}
function macd(c,f,s,g){var a=ema(c,f),b=ema(c,s),m=[],i;for(i=0;i<c.length;i++)m.push(a[i]!=null&&b[i]!=null?a[i]-b[i]:null);var v=m.map(function(x){return x==null?0:x}),sg=ema(v,g),h=[];for(i=0;i<c.length;i++)h.push(m[i]!=null&&sg[i]!=null&&i>=s+g-2?m[i]-sg[i]:null);return{m:m,s:sg.map(function(x,i){return i>=s+g-2?x:null}),h:h}}
function hh(b,i,n,k){var v=-Infinity;for(var j=i-n+1;j<=i;j++)v=Math.max(v,b[j][k]);return v}
function ll(b,i,n,k){var v=Infinity;for(var j=i-n+1;j<=i;j++)v=Math.min(v,b[j][k]);return v}
function stoch(b,n,d){var k=[],i;for(i=0;i<b.length;i++){if(i<n-1){k.push(null);continue}var H=hh(b,i,n,2),L=ll(b,i,n,3);k.push(H===L?50:(b[i][4]-L)/(H-L)*100)}var ks=sma(k.map(function(x){return x==null?0:x}),d).map(function(x,i){return k[i]==null||i<n+d-2?null:x});return{k:k,d:ks}}
function cci(b,n){var tp=b.map(function(x){return(x[2]+x[3]+x[4])/3}),m=sma(tp,n),o=[];for(var i=0;i<b.length;i++){if(m[i]==null){o.push(null);continue}var s=0;for(var j=i-n+1;j<=i;j++)s+=Math.abs(tp[j]-m[i]);var md=s/n;o.push(md?(tp[i]-m[i])/(0.015*md):0)}return o}
function willr(b,n){var o=[];for(var i=0;i<b.length;i++){if(i<n-1){o.push(null);continue}var H=hh(b,i,n,2),L=ll(b,i,n,3);o.push(H===L?-50:(H-b[i][4])/(H-L)*-100)}return o}
function atr(b,n){var tr=b.map(function(x,i){return i?Math.max(x[2]-x[3],Math.abs(x[2]-b[i-1][4]),Math.abs(x[3]-b[i-1][4])):x[2]-x[3]}),o=[],a=null;for(var i=0;i<b.length;i++){if(i<n-1){o.push(null);continue}if(i===n-1){var s=0;for(var j=0;j<n;j++)s+=tr[j];a=s/n}else a=(a*(n-1)+tr[i])/n;o.push(a)}return o}
function supertrend(b,n,m){var A=atr(b,n),up=[],dn=[],fu=null,fl=null,dir=1;for(var i=0;i<b.length;i++){if(A[i]==null){up.push(null);dn.push(null);continue}var hl=(b[i][2]+b[i][3])/2,bu=hl+m*A[i],bl=hl-m*A[i];
  if(fu==null){fu=bu;fl=bl}else{fu=(bu<fu||b[i-1][4]>fu)?bu:fu;fl=(bl>fl||b[i-1][4]<fl)?bl:fl}
  if(dir===1&&b[i][4]<fl)dir=-1;else if(dir===-1&&b[i][4]>fu)dir=1;
  if(dir===1){up.push(fl);dn.push(null)}else{up.push(null);dn.push(fu)}}return{up:up,dn:dn}}
function ichi(b){var T=[],K=[],SA=[],SB=[];for(var i=0;i<b.length;i++){var t=i>=8?(hh(b,i,9,2)+ll(b,i,9,3))/2:null,k=i>=25?(hh(b,i,26,2)+ll(b,i,26,3))/2:null;T.push(t);K.push(k);SA.push(t!=null&&k!=null?(t+k)/2:null);SB.push(i>=51?(hh(b,i,52,2)+ll(b,i,52,3))/2:null)}return{t:T,k:K,a:SA,b:SB}}
function heikin(b){var o=[],pO=null,pC=null;for(var i=0;i<b.length;i++){var x=b[i],c=(x[1]+x[2]+x[3]+x[4])/4,op=pO==null?(x[1]+x[4])/2:(pO+pC)/2;o.push([x[0],op,Math.max(x[2],op,c),Math.min(x[3],op,c),c]);pO=op;pC=c}return o}

/* ---------- تجمیع کندل ---------- */
function aggregate(bars,keyFn){var out=[],cur=null,ck=null;for(var i=0;i<bars.length;i++){var b=bars[i],k=keyFn(b[0]);if(k!==ck){cur=[b[0],b[1],b[2],b[3],b[4]];out.push(cur);ck=k}else{cur[2]=Math.max(cur[2],b[2]);cur[3]=Math.min(cur[3],b[3]);cur[4]=b[4]}}return out}
function tfBars(tf,src){var b=(src&&src[tf.src])||[];
  if(!b.length&&src){ /* داده‌ی چارت منبع هنوز نیامده؟ از کندل‌های ریزتر خودمان بساز */
    var m5=src.m5||[],m1=src.m1||[],fine=m5.length?m5:m1;
    if(tf.src==="m5"&&!m5.length&&m1.length)b=aggregate(m1,function(t){return Math.floor(t/300000)});
    else if(tf.src==="h1"&&fine.length)b=aggregate(fine,function(t){return Math.floor(t/3600000)});
    else if(tf.src==="d1"&&fine.length)b=aggregate(fine,function(t){return Math.floor((t+TEH)/86400000)});
  }
  if(!b.length)return[];if(!tf.agg)return b.map(function(x){return x.slice(0,5)});
  if(tf.agg==="h4")return aggregate(b,function(t){return Math.floor((t+TEH)/14400000)});
  if(tf.agg==="jm")return aggregate(b,jmKey);
  return aggregate(b,function(t){return Math.floor(t/tf.ms)})}

var COLORS=["#d9b04f","#e5484d","#1fa971","#4a90e2","#a855c7","#f2f2f2"];
var IND={ /* id: [عنوان، نوع (ov=روی نمودار، pane=پنل جدا)، پارامتر پیش‌فرض] */
 ma:["میانگین متحرک (MA)","ov",{n:20}],ema:["میانگین متحرک نمایی (EMA)","ov",{n:20}],wma:["میانگین وزنی (WMA)","ov",{n:20}],
 boll:["باندهای بولینگر","ov",{n:20,m:2}],supertrend:["سوپرترند","ov",{n:10,m:3}],ichi:["ایچیموکو","ov",{}],
 rsi:["RSI","pane",{n:14}],macd:["MACD","pane",{f:12,s:26,g:9}],stoch:["استوکاستیک","pane",{n:14,d:3}],
 cci:["CCI","pane",{n:20}],willr:["Williams %R","pane",{n:14}],atr:["ATR","pane",{n:14}]};
var TOOLS=[
 ["cursor","اشاره‌گر","M5 3l12 8-5 1.5L9 18z"],
 ["trend","خط روند","M4 18L18 5"],["ray","پرتو","M4 18L19 6M19 6l-3 .5M19 6l-.5 3"],["ext","خط امتدادی","M3 19L21 4"],
 ["hline","خط افقی","M3 12h18"],["hray","پرتوی افقی","M6 12h15M6 9v6"],["vline","خط عمودی","M12 3v18"],
 ["channel","کانال موازی","M4 15L18 6M4 20L18 11"],["fib","فیبوناچی","M4 5h16M4 10h16M4 15h16M4 20h16"],
 ["rect","مستطیل","M5 6h14v12H5z"],["ellipse","بیضی","M12 6c5 0 8 2.7 8 6s-3 6-8 6-8-2.7-8-6 3-6 8-6z"],
 ["arrow","فلش","M5 19L19 5M19 5v8M19 5h-8"],["text","یادداشت","M6 6h12M12 6v13"],["brush","قلم آزاد","M4 18c3-8 5 2 8-6s4 0 8-5"],
 ["measure","خط‌کش قیمت و زمان","M4 18L18 4M4 18h5M4 18v-5"],["alert","هشدار قیمت","M12 4a5 5 0 0 0-5 5v4l-2 3h14l-2-3V9a5 5 0 0 0-5-5zM10 19a2 2 0 0 0 4 0"]];
var NPTS={trend:2,ray:2,ext:2,hline:1,hray:1,vline:1,channel:3,fib:2,rect:2,ellipse:2,arrow:2,text:1,brush:0,measure:2,alert:1};

function mount(root,opt){
  var S={tf:"h1",type:"candle",ind:{},tool:"cursor",magnet:false,hide:false,scale:"auto",key:null,name:"",src:{},bars:[],raw:[],
    from:0,barW:9,mouse:null,drag:null,pinch:null,draws:[],undo:[],redo:[],sel:-1,temp:null,live:null,alerts:[],dpr:window.devicePixelRatio||1,W:0,H:0,panes:[],watch:(typeof innerWidth!=="number"||innerWidth>820),last:{}};
  try{var sv=JSON.parse(localStorage.getItem("tv-settings")||"{}");if(sv.tf)S.tf=sv.tf;if(sv.type)S.type=sv.type;if(sv.ind)S.ind=sv.ind;if(sv.scale)S.scale=sv.scale;if(sv.magnet)S.magnet=true}catch(e){}
  function saveSet(){try{localStorage.setItem("tv-settings",JSON.stringify({tf:S.tf,type:S.type,ind:S.ind,scale:S.scale,magnet:S.magnet,key:S.key}))}catch(e){}}
  root.classList.add("tv");root.tabIndex=0;
  var svg=function(p){return '<svg viewBox="0 0 24 24" class="tvi"><path d="'+p+'"/></svg>'};
  root.innerHTML=
   '<div class="tv-top"><button class="tv-sym" type="button"><b class="tv-symn">—</b><span>▾</span></button>'+
   '<div class="tv-tfs"></div><select class="tv-type" aria-label="نوع نمودار"><option value="candle">کندل</option><option value="hollow">کندل توخالی</option><option value="ha">هایکن‌آشی</option><option value="bar">میله OHLC</option><option value="line">خط</option><option value="area">ناحیه</option></select>'+
   '<button class="tv-btn tv-indb" type="button">ƒx اندیکاتورها</button><span class="tv-grow"></span>'+
   '<button class="tv-btn tv-undo" type="button" title="بازگردانی (Ctrl+Z)">↶</button><button class="tv-btn tv-redo" type="button" title="تکرار (Ctrl+Y)">↷</button>'+
   '<button class="tv-btn tv-shot" type="button" title="ذخیره‌ی تصویر">📷</button><button class="tv-btn tv-wb" type="button" title="لیست نمادها">☰</button><button class="tv-btn tv-fs" type="button" title="تمام‌صفحه">⛶</button></div>'+
   '<div class="tv-body"><div class="tv-tools"></div><div class="tv-center"><div class="tv-prop" hidden></div><div class="tv-cv"><canvas></canvas><div class="tv-msg" hidden></div></div>'+
   '<div class="tv-bot"><div class="tv-ranges"></div><div class="tv-sc"></div></div></div><div class="tv-watch"></div></div>'+
   '<div class="tv-pop tv-symp" hidden><input class="tv-q" placeholder="جست‌وجوی نماد…" aria-label="جست‌وجوی نماد"><div class="tv-list"></div></div>'+
   '<div class="tv-pop tv-indp" hidden></div><div class="tv-toast" hidden></div>';
  var $=function(s){return root.querySelector(s)},cv=$("canvas"),ctx=cv.getContext("2d"),msg=$(".tv-msg");

  /* --- ساخت رابط --- */
  var tfBox=$(".tv-tfs");TFS.forEach(function(t){var b=document.createElement("button");b.type="button";b.className="tv-btn tv-tf";b.dataset.tf=t.id;b.title=t.t;b.textContent=t.l;tfBox.appendChild(b)});
  var tb=$(".tv-tools");
  TOOLS.forEach(function(t,i){var b=document.createElement("button");b.type="button";b.className="tv-tool";b.dataset.tool=t[0];b.title=t[1];b.innerHTML=svg(t[2]);tb.appendChild(b);if(t[0]==="cursor"||t[0]==="channel"||t[0]==="ellipse"||t[0]==="measure"){var s=document.createElement("i");s.className="tv-sep";tb.appendChild(s)}});
  [["magnet","آهنربا (چسبیدن به OHLC)","M6 4v8a6 6 0 0 0 12 0V4h-4v8a2 2 0 0 1-4 0V4z"],["hide","نمایش/پنهان‌کردن رسم‌ها","M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zM12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6z"],["clear","حذف همه‌ی رسم‌ها","M5 7h14M9 7V4h6v3M7 7l1 13h8l1-13"]].forEach(function(t){var b=document.createElement("button");b.type="button";b.className="tv-tool";b.dataset.tool=t[0];b.title=t[1];b.innerHTML=svg(t[2]);tb.appendChild(b)});
  var rg=[["1D",1],["5D",5],["1M",30],["3M",90],["6M",180],["1Y",365],["همه",0]],rb=$(".tv-ranges");
  rg.forEach(function(r){var b=document.createElement("button");b.type="button";b.className="tv-btn tv-rng";b.dataset.d=r[1];b.textContent=r[0];rb.appendChild(b)});
  $(".tv-sc").innerHTML='<button class="tv-btn tv-s" data-s="auto">خودکار</button><button class="tv-btn tv-s" data-s="log">لگاریتمی</button><button class="tv-btn tv-s" data-s="pct">درصدی</button><span class="tv-tz">Asia/Tehran</span>';

  function syncUI(){
    root.querySelectorAll(".tv-tf").forEach(function(b){b.classList.toggle("on",b.dataset.tf===S.tf)});
    root.querySelectorAll(".tv-tool").forEach(function(b){var t=b.dataset.tool;b.classList.toggle("on",t===S.tool||(t==="magnet"&&S.magnet)||(t==="hide"&&S.hide))});
    root.querySelectorAll(".tv-s").forEach(function(b){b.classList.toggle("on",b.dataset.s===S.scale)});
    $(".tv-type").value=S.type;$(".tv-watch").hidden=!S.watch;
    $(".tv-undo").disabled=!S.undo.length;$(".tv-redo").disabled=!S.redo.length;
  }
  function toast(t){var e=$(".tv-toast");e.textContent=t;e.hidden=false;clearTimeout(toast.t);toast.t=setTimeout(function(){e.hidden=true},3500)}
  function tfObj(){return TFS.filter(function(t){return t.id===S.tf})[0]}

  /* --- داده --- */
  function load(key){
    S.key=key;S.sel=-1;S.temp=null;S.bars=[];S.src={};
    var s=(opt.symbols||[]).filter(function(x){return x.key===key})[0];S.name=s?s.name:key;$(".tv-symn").textContent=S.name;
    msg.hidden=false;msg.textContent="در حال بارگذاری نمودار…";
    try{S.draws=JSON.parse(localStorage.getItem("tv-d-"+key)||"[]")}catch(e){S.draws=[]}
    try{S.alerts=JSON.parse(localStorage.getItem("tv-a-"+key)||"[]")}catch(e){S.alerts=[]}
    S.undo=[];S.redo=[];
    opt.load(key).then(function(src){S.src=src||{};S._first=true;rebuild(true)}).catch(function(){msg.hidden=false;msg.textContent="بارگذاری داده‌ی نمودار ممکن نشد."});
    saveSet();syncUI();renderWatch();
  }
  function rebuild(reset){
    S.raw=tfBars(tfObj(),S.src);
    if(S.live)applyLive(S.live.p,S.live.t,true);
    if(!S.raw.length&&S._first){S._first=false;
      var ord=["h1","m5","m1","m15","m30","h4","d1","w1","M1"];
      for(var q=0;q<ord.length;q++){var tt=TFS.filter(function(x){return x.id===ord[q]})[0];
        if(tt&&tfBars(tt,S.src).length){S.tf=tt.id;syncUI();toast("برای این نماد فعلاً کندل «"+tt.l+"» موجود است");return rebuild(true)}}}
    S._first=false;
    if(!S.raw.length){msg.hidden=false;msg.textContent="داده‌ی این نماد در این تایم‌فریم هنوز آماده نیست؛ پس از جمع‌آوری داده نمایش داده می‌شود.";S.bars=[];draw();return}
    msg.hidden=true;
    if(reset){var w=Math.max(200,cv.clientWidth-80);S.barW=Math.max(5,Math.min(14,w/Math.min(130,Math.max(S.raw.length,30))));S.from=Math.max(-3,S.raw.length-Math.floor(w/S.barW)+8)}
    draw();
  }
  function bars(){return S.type==="ha"?(S._ha&&S._haN===S.raw.length?S._ha:(S._haN=S.raw.length,S._ha=heikin(S.raw))):S.raw}
  function applyLive(p,t,quiet){
    if(!S.raw.length||!isFinite(p))return;var tf=tfObj(),b=S.raw,last=b[b.length-1];
    if(tf.agg==="jm"){if(jmKey(t)===jmKey(last[0])){last[4]=p;last[2]=Math.max(last[2],p);last[3]=Math.min(last[3],p)}}
    else{var st=last[0]+Math.floor((t-last[0])/tf.ms)*tf.ms;
      if(st<=last[0]){last[4]=p;last[2]=Math.max(last[2],p);last[3]=Math.min(last[3],p)}
      else if(st-last[0]<=tf.ms*3){b.push([st,last[4],Math.max(last[4],p),Math.min(last[4],p),p])}}
    S._haN=-1;if(!quiet)draw();
  }
  function checkAlerts(p){S.alerts.forEach(function(a){if(a.done)return;var prev=S.last.p;if(prev!=null&&((prev<a.p&&p>=a.p)||(prev>a.p&&p<=a.p))){a.done=true;toast("🔔 هشدار: "+S.name+" به "+fmt(a.p)+" رسید");try{if(window.Notification&&Notification.permission==="granted")new Notification("هشدار قیمت",{body:S.name+" به "+fmt(a.p)+" رسید"})}catch(e){}saveA()}});S.last.p=p}
  function setLive(p,t){S.live={p:p,t:t||Date.now()};checkAlerts(p);applyLive(p,t||Date.now());renderWatch()}
  function saveD(){try{localStorage.setItem("tv-d-"+S.key,JSON.stringify(S.draws))}catch(e){}}
  function saveA(){try{localStorage.setItem("tv-a-"+S.key,JSON.stringify(S.alerts))}catch(e){}}
  function pushUndo(){S.undo.push(JSON.stringify(S.draws));if(S.undo.length>60)S.undo.shift();S.redo=[]}
  function doUndo(){if(!S.undo.length)return;S.redo.push(JSON.stringify(S.draws));S.draws=JSON.parse(S.undo.pop());S.sel=-1;saveD();syncUI();draw();props()}
  function doRedo(){if(!S.redo.length)return;S.undo.push(JSON.stringify(S.draws));S.draws=JSON.parse(S.redo.pop());S.sel=-1;saveD();syncUI();draw();props()}

  /* --- نمادها / لیست‌نظارت --- */
  function renderWatch(){
    var w=$(".tv-watch"),P=(opt.prices&&opt.prices())||{},h='<div class="tv-wh">لیست نمادها</div>';
    (opt.symbols||[]).forEach(function(s){var p=P[s.key],pr=p&&p.toman,ch=p&&typeof p.change==="number"&&pr?p.change/(pr-p.change)*100:null;
      h+='<button type="button" class="tv-wi'+(s.key===S.key?" on":"")+'" data-k="'+s.key+'"><span>'+s.name+'</span><b>'+(pr?fmt(pr):"—")+'</b><i class="'+(ch>0?"up":ch<0?"dn":"")+'">'+(ch==null?"":(ch>0?"+":"")+ch.toFixed(2)+"٪")+'</i></button>'});
    w.innerHTML=h;
  }
  $(".tv-watch").addEventListener("click",function(e){var b=e.target.closest(".tv-wi");if(b)pickSym(b.dataset.k)});
  function pickSym(k){if(k&&k!==S.key){load(k);if(opt.onSymbol)opt.onSymbol(k)}$(".tv-symp").hidden=true}
  $(".tv-sym").addEventListener("click",function(){var p=$(".tv-symp");p.hidden=!p.hidden;if(!p.hidden){var q=$(".tv-q");q.value="";fillSyms("");q.focus()}});
  function fillSyms(q){var l=$(".tv-list"),h="";(opt.symbols||[]).forEach(function(s){if(!q||s.name.indexOf(q)>=0||s.key.indexOf(q.toLowerCase())>=0)h+='<button type="button" data-k="'+s.key+'">'+s.name+'<small>'+s.key.toUpperCase()+'</small></button>'});l.innerHTML=h||"<p>نمادی پیدا نشد</p>"}
  $(".tv-q").addEventListener("input",function(e){fillSyms(e.target.value.trim())});
  $(".tv-list").addEventListener("click",function(e){var b=e.target.closest("button");if(b)pickSym(b.dataset.k)});

  /* --- اندیکاتورها --- */
  function indPanel(){var p=$(".tv-indp"),h='<div class="tv-ph">اندیکاتورها</div>';
    Object.keys(IND).forEach(function(id){var d=IND[id],on=!!S.ind[id],pr=on?S.ind[id]:d[2];
      h+='<label class="tv-ir"><input type="checkbox" data-i="'+id+'"'+(on?" checked":"")+'> '+d[0]+(d[2].n!=null?' <input class="tv-n" type="number" data-n="'+id+'" min="2" max="300" value="'+(pr.n||d[2].n)+'">':'')+'</label>'});
    p.innerHTML=h}
  $(".tv-indb").addEventListener("click",function(){var p=$(".tv-indp");if(p.hidden){indPanel();p.hidden=false}else p.hidden=true});
  $(".tv-indp").addEventListener("change",function(e){var t=e.target;
    if(t.dataset.i){if(t.checked){var pr=JSON.parse(JSON.stringify(IND[t.dataset.i][2])),n=$('.tv-n[data-n="'+t.dataset.i+'"]');if(n&&pr.n)pr.n=parseInt(n.value,10)||pr.n;S.ind[t.dataset.i]=pr}else delete S.ind[t.dataset.i]}
    else if(t.dataset.n&&S.ind[t.dataset.n]){S.ind[t.dataset.n].n=Math.max(2,parseInt(t.value,10)||14)}
    saveSet();draw()});

  /* --- هندسه --- */
  var AXW=78,TOPM=6,BOTM=26;
  function layout(){
    var W=cv.clientWidth,H=cv.clientHeight,subs=Object.keys(S.ind).filter(function(k){return IND[k][1]==="pane"}),
      sh=subs.length?Math.max(70,Math.min(120,Math.floor((H-TOPM-BOTM)*0.2))):0,mh=H-TOPM-BOTM-sh*subs.length;
    S.W=W;S.H=H;S.panes=[{id:"main",y0:TOPM,y1:TOPM+mh}];
    subs.forEach(function(k,i){S.panes.push({id:k,y0:TOPM+mh+sh*i+4,y1:TOPM+mh+sh*(i+1)})});
    return{x0:0,x1:W-AXW}
  }
  function xOf(i){return S._g.x0+(i-S.from)*S.barW+S.barW/2}
  function iOf(x){return (x-S._g.x0-S.barW/2)/S.barW+S.from}
  function idxOfT(t){var b=S.raw;if(!b.length)return 0;var tf=tfObj();
    if(t>=b[b.length-1][0])return b.length-1+(t-b[b.length-1][0])/tf.ms;if(t<=b[0][0])return (t-b[0][0])/tf.ms;
    var lo=0,hi=b.length-1;while(hi-lo>1){var m=(lo+hi)>>1;if(b[m][0]<=t)lo=m;else hi=m}return lo+(t-b[lo][0])/(b[hi][0]-b[lo][0])}
  function tOfIdx(i){var b=S.raw,tf=tfObj();if(!b.length)return 0;if(i>=b.length-1)return b[b.length-1][0]+(i-(b.length-1))*tf.ms;if(i<=0)return b[0][0]+i*tf.ms;var lo=Math.floor(i);return b[lo][0]+(i-lo)*(b[lo+1][0]-b[lo][0])}
  function th(){var cs=getComputedStyle(root),g=function(n,d){return (cs.getPropertyValue(n)||"").trim()||d};return{bg:g("--tv-bg","#131722"),pane:g("--tv-pane","#131722"),grid:g("--tv-grid","#2a2e39"),ink:g("--tv-ink","#d1d4dc"),mut:g("--tv-mut","#787b86"),up:"#26a69a",dn:"#ef5350",gold:g("--gold","#d9b04f")}}

  /* --- رسم اصلی --- */
  function draw(){
    if(!cv.clientWidth)return;var g=layout();S._g=g;var W=S.W,H=S.H,c=th(),dpr=S.dpr;
    if(cv.width!==Math.round(W*dpr)||cv.height!==Math.round(H*dpr)){cv.width=Math.round(W*dpr);cv.height=Math.round(H*dpr)}
    ctx.setTransform(dpr,0,0,dpr,0,0);ctx.fillStyle=c.bg;ctx.fillRect(0,0,W,H);ctx.font="11px Vazirmatn,Tahoma,sans-serif";
    var B=bars(),R=S.raw;if(!B.length){return}
    var i0=Math.max(0,Math.floor(iOf(g.x0))-1),i1=Math.min(B.length-1,Math.ceil(iOf(g.x1))+1),i,P0=S.panes[0];
    var closes=R.map(function(x){return x[4]}),ind={};
    Object.keys(S.ind).forEach(function(k){var p=S.ind[k];
      if(k==="ma")ind.ma=sma(closes,p.n);else if(k==="ema")ind.ema=ema(closes,p.n);else if(k==="wma")ind.wma=wma(closes,p.n);
      else if(k==="boll")ind.boll=boll(closes,p.n,p.m);else if(k==="supertrend")ind.supertrend=supertrend(R,p.n,p.m);else if(k==="ichi")ind.ichi=ichi(R);
      else if(k==="rsi")ind.rsi=rsi(closes,p.n);else if(k==="macd")ind.macd=macd(closes,p.f,p.s,p.g);else if(k==="stoch")ind.stoch=stoch(R,p.n,p.d);
      else if(k==="cci")ind.cci=cci(R,p.n);else if(k==="willr")ind.willr=willr(R,p.n);else if(k==="atr")ind.atr=atr(R,p.n)});
    var lo=Infinity,hi=-Infinity;
    for(i=i0;i<=i1;i++){lo=Math.min(lo,B[i][3]);hi=Math.max(hi,B[i][2]);if(ind.boll&&ind.boll.up[i]!=null){hi=Math.max(hi,ind.boll.up[i]);lo=Math.min(lo,ind.boll.lo[i])}}
    if(!isFinite(lo))return;
    var base=B[i0][4]||1,fy,bk;
    if(S.scale==="log"&&lo>0){fy=Math.log;bk=Math.exp}else if(S.scale==="pct"){fy=function(v){return (v/base-1)*100};bk=function(v){return base*(1+v/100)}}else{fy=function(v){return v};bk=fy}
    var flo=fy(lo),fhi=fy(hi),pd=(fhi-flo||1)*0.08;flo-=pd;fhi+=pd;
    var yP=function(v){return P0.y1-(fy(v)-flo)/(fhi-flo)*(P0.y1-P0.y0)},pY=function(y){return bk(flo+(P0.y1-y)/(P0.y1-P0.y0)*(fhi-flo))};
    S._yP=yP;S._pY=pY;
    /* شبکه و محور قیمت */
    ctx.lineWidth=1;ctx.textBaseline="middle";ctx.textAlign="left";
    niceTicks(fy(bk(flo)),fy(bk(fhi)),Math.max(3,Math.floor((P0.y1-P0.y0)/55))).forEach(function(tv){var v=bk(tv),y=Math.round(yP(v))+.5;if(y<P0.y0||y>P0.y1)return;ctx.strokeStyle=c.grid;ctx.beginPath();ctx.moveTo(g.x0,y);ctx.lineTo(g.x1,y);ctx.stroke();ctx.fillStyle=c.mut;ctx.fillText(S.scale==="pct"?(tv>0?"+":"")+tv.toFixed(1)+"٪":fmt(v),g.x1+6,y)});
    /* محور زمان */
    var tf=tfObj(),step=Math.max(1,Math.round(100/S.barW));ctx.textAlign="center";ctx.textBaseline="top";
    for(i=Math.max(0,i0);i<=i1;i++){if(i%step!==0)continue;var x=xOf(i);if(x<14||x>g.x1-14)continue;var dt=new Date(R[i][0]),lab=tf.id==="M1"?dfMon.format(dt):(tf.ms<86400000?dfTime.format(dt):dfDay.format(dt));
      ctx.strokeStyle=c.grid;ctx.beginPath();ctx.moveTo(Math.round(x)+.5,P0.y0);ctx.lineTo(Math.round(x)+.5,S.panes[S.panes.length-1].y1);ctx.stroke();ctx.fillStyle=c.mut;ctx.fillText(lab,x,S.H-BOTM+7)}
    if(tf.ms<86400000){ctx.fillStyle=c.gold;for(i=Math.max(1,i0);i<=i1;i++){if(Math.floor((R[i][0]+TEH)/86400000)!==Math.floor((R[i-1][0]+TEH)/86400000)){var xx=xOf(i);ctx.fillText(dfDay.format(new Date(R[i][0])),xx,S.H-BOTM+7)}}}
    /* ایچیموکو (ابر) */
    ctx.save();ctx.beginPath();ctx.rect(g.x0,P0.y0,g.x1-g.x0,P0.y1-P0.y0);ctx.clip();
    if(ind.ichi){var I=ind.ichi;ctx.beginPath();var st=false;for(i=i0;i<=i1;i++){var j=i-26;if(j<0||I.a[j]==null||I.b[j]==null)continue;var X=xOf(i),Y=yP(I.a[j]);st?ctx.lineTo(X,Y):ctx.moveTo(X,Y);st=true}
      for(i=i1;i>=i0;i--){var j2=i-26;if(j2<0||I.a[j2]==null||I.b[j2]==null)continue;ctx.lineTo(xOf(i),yP(I.b[j2]))}ctx.closePath();ctx.fillStyle="rgba(76,175,80,.12)";ctx.fill()}
    /* قیمت */
    var bw=Math.max(1,Math.floor(S.barW*0.72));
    if(S.type==="line"||S.type==="area"){ctx.beginPath();for(i=i0;i<=i1;i++){var X1=xOf(i),Y1=yP(B[i][4]);i===i0?ctx.moveTo(X1,Y1):ctx.lineTo(X1,Y1)}ctx.strokeStyle=c.gold;ctx.lineWidth=2;ctx.stroke();
      if(S.type==="area"){ctx.lineTo(xOf(i1),P0.y1);ctx.lineTo(xOf(i0),P0.y1);ctx.closePath();var gr=ctx.createLinearGradient(0,P0.y0,0,P0.y1);gr.addColorStop(0,"rgba(217,176,79,.35)");gr.addColorStop(1,"rgba(217,176,79,0)");ctx.fillStyle=gr;ctx.fill()}}
    else for(i=i0;i<=i1;i++){var k=B[i],X2=xOf(i),up=k[4]>=k[1],col=up?c.up:c.dn;ctx.strokeStyle=col;ctx.fillStyle=col;ctx.lineWidth=1;
      ctx.beginPath();ctx.moveTo(Math.round(X2)+.5,yP(k[2]));ctx.lineTo(Math.round(X2)+.5,yP(k[3]));ctx.stroke();
      if(S.type==="bar"){ctx.beginPath();ctx.moveTo(X2-bw/2,yP(k[1]));ctx.lineTo(X2,yP(k[1]));ctx.moveTo(X2,yP(k[4]));ctx.lineTo(X2+bw/2,yP(k[4]));ctx.stroke()}
      else{var yo=yP(k[1]),yc=yP(k[4]),y0=Math.min(yo,yc),hh2=Math.max(1,Math.abs(yc-yo));if(S.type==="hollow"&&up){ctx.strokeRect(Math.round(X2-bw/2)+.5,y0,bw,hh2)}else ctx.fillRect(Math.round(X2-bw/2),y0,bw,hh2)}}
    /* اندیکاتورهای روی نمودار */
    function line(a,col,w,off){ctx.beginPath();var s=false;for(var j=i0;j<=i1;j++){var v=a[j-(off||0)];if(j-(off||0)<0||v==null){s=false;continue}var X=xOf(j),Y=yP(v);s?ctx.lineTo(X,Y):ctx.moveTo(X,Y);s=true}ctx.strokeStyle=col;ctx.lineWidth=w||1.4;ctx.stroke()}
    if(ind.ma)line(ind.ma,"#e0a030");if(ind.ema)line(ind.ema,"#a855c7");if(ind.wma)line(ind.wma,"#4fc3f7");
    if(ind.boll){line(ind.boll.mid,"#2962ff",1.2);line(ind.boll.up,"#2962ff",1);line(ind.boll.lo,"#2962ff",1)}
    if(ind.supertrend){line(ind.supertrend.up,c.up,1.8);line(ind.supertrend.dn,c.dn,1.8)}
    if(ind.ichi){line(ind.ichi.t,"#2962ff",1.2);line(ind.ichi.k,"#e5484d",1.2);line(ind.ichi.a,"#26a69a",1,26);line(ind.ichi.b,"#ef5350",1,26)}
    /* رسم‌ها */
    if(!S.hide)shapes(g);
    alertsDraw(g);
    ctx.restore();
    /* قیمت آخر */
    var lk=B[B.length-1],ly=yP(lk[4]);
    if(ly>P0.y0&&ly<P0.y1){ctx.setLineDash([2,3]);ctx.strokeStyle=lk[4]>=lk[1]?c.up:c.dn;ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(g.x0,ly);ctx.lineTo(g.x1,ly);ctx.stroke();ctx.setLineDash([]);tag(S.scale==="pct"?((lk[4]/base-1)*100).toFixed(2)+"٪":fmt(lk[4]),g.x1,ly,lk[4]>=lk[1]?c.up:c.dn,"#fff")}
    /* پنل‌های پایین */
    S.panes.slice(1).forEach(function(p){subPane(p,g,ind,i0,i1,c)});
    /* راهنما */
    legend(g,c,ind,B);
    /* ضربدر */
    if(S.mouse&&S.mouse.x>=g.x0&&S.mouse.x<=g.x1&&S.mouse.y>=P0.y0&&S.mouse.y<=S.panes[S.panes.length-1].y1&&!S.drag){
      ctx.setLineDash([4,4]);ctx.strokeStyle=c.mut;ctx.lineWidth=1;var cx=Math.round(S.mouse.x)+.5,cy=Math.round(S.mouse.y)+.5;
      ctx.beginPath();ctx.moveTo(cx,P0.y0);ctx.lineTo(cx,S.panes[S.panes.length-1].y1);ctx.stroke();
      if(S.mouse.y<=P0.y1){ctx.beginPath();ctx.moveTo(g.x0,cy);ctx.lineTo(g.x1,cy);ctx.stroke()}ctx.setLineDash([]);
      if(S.mouse.y<=P0.y1)tag(S.scale==="pct"?((pY(S.mouse.y)/base-1)*100).toFixed(2)+"٪":fmt(pY(S.mouse.y)),g.x1,S.mouse.y,"#363a45","#fff");
      var ii=Math.round(iOf(S.mouse.x));if(ii>=0&&ii<R.length){var tt=dfFull.format(new Date(R[ii][0]));ctx.textAlign="center";ctx.textBaseline="middle";var tw=ctx.measureText(tt).width+14;ctx.fillStyle="#363a45";ctx.fillRect(S.mouse.x-tw/2,S.H-BOTM+2,tw,18);ctx.fillStyle="#fff";ctx.fillText(tt,S.mouse.x,S.H-BOTM+11)}}
  }
  function tag(t,xr,y,bg,fg){ctx.textAlign="left";ctx.textBaseline="middle";var w=ctx.measureText(t).width+12;ctx.fillStyle=bg;ctx.fillRect(xr,y-9,w,18);ctx.fillStyle=fg;ctx.fillText(t,xr+6,y)}
  function niceTicks(lo,hi,n){var span=hi-lo||1,step=Math.pow(10,Math.floor(Math.log10(span/n))),e=span/n/step;step*=e<1.5?1:e<3.5?2:e<7.5?5:10;var o=[];for(var v=Math.ceil(lo/step)*step;v<=hi;v+=step)o.push(v);return o}
  function legend(g,c,ind,B){
    var hi=S.mouse&&S.mouse.x>=g.x0&&S.mouse.x<=g.x1?Math.round(iOf(S.mouse.x)):B.length-1;hi=Math.max(0,Math.min(B.length-1,hi));
    var k=B[hi],pc=hi>0?B[hi-1][4]:k[1],ch=k[4]-pc,col=ch>=0?c.up:c.dn;ctx.textAlign="left";ctx.textBaseline="top";
    ctx.fillStyle=c.ink;ctx.font="bold 13px Vazirmatn,Tahoma,sans-serif";ctx.fillText(S.name+"\u200E · \u200E"+tfObj().l,8,10);ctx.font="11px Vazirmatn,Tahoma,sans-serif";
    ctx.fillStyle=col;ctx.fillText("O "+fmt(k[1])+"   H "+fmt(k[2])+"   L "+fmt(k[3])+"   C "+fmt(k[4])+"   "+(ch>=0?"+":"")+fmt(ch)+" ("+(pc?(ch/pc*100).toFixed(2):"0")+"٪)",8,28);
    var lx=8,ly=44,items=[["ma","MA "+(S.ind.ma&&S.ind.ma.n),"#e0a030"],["ema","EMA "+(S.ind.ema&&S.ind.ema.n),"#a855c7"],["wma","WMA "+(S.ind.wma&&S.ind.wma.n),"#4fc3f7"],["boll","BB","#2962ff"],["supertrend","ST","#26a69a"],["ichi","Ichimoku","#2962ff"]];
    items.forEach(function(q){if(S.ind[q[0]]){ctx.fillStyle=q[2];ctx.fillText(q[1],lx,ly);lx+=ctx.measureText(q[1]).width+14}});
  }
  function subPane(p,g,ind,i0,i1,c){
    ctx.strokeStyle=c.grid;ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(g.x0,p.y0-2);ctx.lineTo(g.x1+AXW,p.y0-2);ctx.stroke();ctx.fillStyle=c.mut;ctx.textAlign="left";ctx.textBaseline="top";
    var names={rsi:"RSI",macd:"MACD",stoch:"Stoch",cci:"CCI",willr:"Williams %R",atr:"ATR"};ctx.fillText(names[p.id]+(S.ind[p.id].n?" ("+S.ind[p.id].n+")":""),8,p.y0+3);
    ctx.save();ctx.beginPath();ctx.rect(g.x0,p.y0,g.x1-g.x0,p.y1-p.y0);ctx.clip();
    var lines=[],bands=[],mn,mx,hist=null;
    if(p.id==="rsi"){lines=[[ind.rsi,"#b388ff"]];mn=0;mx=100;bands=[30,70]}
    else if(p.id==="stoch"){lines=[[ind.stoch.k,"#2962ff"],[ind.stoch.d,"#ff9800"]];mn=0;mx=100;bands=[20,80]}
    else if(p.id==="willr"){lines=[[ind.willr,"#b388ff"]];mn=-100;mx=0;bands=[-80,-20]}
    else if(p.id==="macd"){lines=[[ind.macd.m,"#2962ff"],[ind.macd.s,"#ff9800"]];hist=ind.macd.h}
    else{var a=p.id==="cci"?ind.cci:ind.atr;lines=[[a,"#b388ff"]];if(p.id==="cci")bands=[-100,100]}
    if(mn==null){mn=Infinity;mx=-Infinity;for(var j=i0;j<=i1;j++){lines.forEach(function(l){var v=l[0][j];if(v!=null){mn=Math.min(mn,v);mx=Math.max(mx,v)}});if(hist&&hist[j]!=null){mn=Math.min(mn,hist[j]);mx=Math.max(mx,hist[j])}}if(!isFinite(mn)){ctx.restore();return}if(p.id==="macd"){var m=Math.max(Math.abs(mn),Math.abs(mx));mn=-m;mx=m}var pd=(mx-mn||1)*.1;mn-=pd;mx+=pd}
    var y=function(v){return p.y1-(v-mn)/(mx-mn||1)*(p.y1-p.y0)};
    bands.forEach(function(b){ctx.setLineDash([3,3]);ctx.strokeStyle=c.grid;ctx.beginPath();ctx.moveTo(g.x0,y(b));ctx.lineTo(g.x1,y(b));ctx.stroke();ctx.setLineDash([]);ctx.fillStyle=c.mut;ctx.textBaseline="middle";ctx.fillText(String(b),g.x1+6,y(b))});
    if(p.id==="macd"){ctx.strokeStyle=c.grid;ctx.beginPath();ctx.moveTo(g.x0,y(0));ctx.lineTo(g.x1,y(0));ctx.stroke()}
    if(hist){var bw=Math.max(1,Math.floor(S.barW*.7));for(j=i0;j<=i1;j++){var h=hist[j];if(h==null)continue;ctx.fillStyle=h>=0?"rgba(38,166,154,.7)":"rgba(239,83,80,.7)";ctx.fillRect(xOf(j)-bw/2,Math.min(y(0),y(h)),bw,Math.abs(y(h)-y(0)))}}
    lines.forEach(function(l){ctx.beginPath();var s=false;for(var j=i0;j<=i1;j++){var v=l[0][j];if(v==null){s=false;continue}var X=xOf(j);s?ctx.lineTo(X,y(v)):ctx.moveTo(X,y(v));s=true}ctx.strokeStyle=l[1];ctx.lineWidth=1.4;ctx.stroke()});
    ctx.restore();
    var last=lines[0][0][lines[0][0].length-1];if(last!=null){ctx.textAlign="left";ctx.textBaseline="middle";ctx.fillStyle=lines[0][1];ctx.fillText(fmt(last,2),g.x1+6,Math.max(p.y0+8,Math.min(p.y1-8,y(last))))}
  }

  /* --- رسم ابزارها --- */
  function P2(p){return{x:xOf(idxOfT(p.t)),y:S._yP(p.p)}}
  function alertsDraw(g){S.alerts.forEach(function(a){var y=S._yP(a.p);ctx.setLineDash([6,4]);ctx.strokeStyle=a.done?"#787b86":"#ff9800";ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(g.x0,y);ctx.lineTo(g.x1,y);ctx.stroke();ctx.setLineDash([]);ctx.fillStyle=a.done?"#787b86":"#ff9800";ctx.textAlign="left";ctx.textBaseline="bottom";ctx.fillText("🔔 "+fmt(a.p),g.x0+8,y-2)})}
  function shapes(g){
    var list=S.draws.slice();if(S.temp)list.push(S.temp);var c=th();
    list.forEach(function(d,k){var sel=(k===S.sel&&d!==S.temp),col=d.col||c.gold;ctx.lineWidth=(d.w||1.6)+(sel?1:0);ctx.strokeStyle=col;ctx.fillStyle=col;
      var a=d.pts[0]&&P2(d.pts[0]),b=d.pts[1]&&P2(d.pts[1]),t=d.type;
      if(t==="hline"&&a){ctx.beginPath();ctx.moveTo(g.x0,a.y);ctx.lineTo(g.x1,a.y);ctx.stroke();lbl(fmt(d.pts[0].p),g.x0+6,a.y-3)}
      else if(t==="hray"&&a){ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(g.x1,a.y);ctx.stroke()}
      else if(t==="vline"&&a){ctx.beginPath();ctx.moveTo(a.x,S.panes[0].y0);ctx.lineTo(a.x,S.panes[S.panes.length-1].y1);ctx.stroke()}
      else if(t==="trend"&&a&&b){ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);ctx.stroke()}
      else if(t==="ray"&&a&&b){var e=extend(a,b,g,false);ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(e.x,e.y);ctx.stroke()}
      else if(t==="ext"&&a&&b){var e1=extend(a,b,g,true),e2=extend(b,a,g,true);ctx.beginPath();ctx.moveTo(e2.x,e2.y);ctx.lineTo(e1.x,e1.y);ctx.stroke()}
      else if(t==="arrow"&&a&&b){ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);ctx.stroke();var an=Math.atan2(b.y-a.y,b.x-a.x);ctx.beginPath();ctx.moveTo(b.x,b.y);ctx.lineTo(b.x-12*Math.cos(an-.45),b.y-12*Math.sin(an-.45));ctx.lineTo(b.x-12*Math.cos(an+.45),b.y-12*Math.sin(an+.45));ctx.closePath();ctx.fill()}
      else if(t==="rect"&&a&&b){ctx.globalAlpha=.14;ctx.fillRect(Math.min(a.x,b.x),Math.min(a.y,b.y),Math.abs(b.x-a.x),Math.abs(b.y-a.y));ctx.globalAlpha=1;ctx.strokeRect(Math.min(a.x,b.x),Math.min(a.y,b.y),Math.abs(b.x-a.x),Math.abs(b.y-a.y))}
      else if(t==="ellipse"&&a&&b){ctx.beginPath();ctx.ellipse((a.x+b.x)/2,(a.y+b.y)/2,Math.abs(b.x-a.x)/2||1,Math.abs(b.y-a.y)/2||1,0,0,6.3);ctx.globalAlpha=.1;ctx.fill();ctx.globalAlpha=1;ctx.stroke()}
      else if(t==="channel"&&a&&b){ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);ctx.stroke();if(d.pts[2]){var cc=P2(d.pts[2]),dy=cc.y-(a.y+(b.y-a.y)*(cc.x-a.x)/((b.x-a.x)||1));ctx.beginPath();ctx.moveTo(a.x,a.y+dy);ctx.lineTo(b.x,b.y+dy);ctx.stroke();ctx.globalAlpha=.08;ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);ctx.lineTo(b.x,b.y+dy);ctx.lineTo(a.x,a.y+dy);ctx.closePath();ctx.fill();ctx.globalAlpha=1}}
      else if(t==="fib"&&a&&b){var p0=d.pts[0].p,p1=d.pts[1].p,xl=Math.min(a.x,b.x),xr=Math.max(a.x,b.x,g.x1-4),LV=[0,.236,.382,.5,.618,.786,1],CL=["#787b86","#ef5350","#ff9800","#26a69a","#4fc3f7","#2962ff","#787b86"];
        LV.forEach(function(lv,ix){var pr=p1-(p1-p0)*lv,y=S._yP(pr);ctx.strokeStyle=CL[ix];ctx.fillStyle=CL[ix];ctx.lineWidth=1.2;ctx.beginPath();ctx.moveTo(xl,y);ctx.lineTo(xr,y);ctx.stroke();lbl(lv+"  ("+fmt(pr)+")",xl+4,y-3)});
        ctx.setLineDash([4,4]);ctx.strokeStyle=col;ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);ctx.stroke();ctx.setLineDash([])}
      else if(t==="measure"&&a&&b){var dp=d.pts[1].p-d.pts[0].p,pc=d.pts[0].p?dp/d.pts[0].p*100:0,nb=Math.round(idxOfT(d.pts[1].t)-idxOfT(d.pts[0].t)),cl=dp>=0?c.up:c.dn;
        ctx.globalAlpha=.16;ctx.fillStyle=cl;ctx.fillRect(Math.min(a.x,b.x),Math.min(a.y,b.y),Math.abs(b.x-a.x),Math.abs(b.y-a.y));ctx.globalAlpha=1;ctx.strokeStyle=cl;ctx.strokeRect(Math.min(a.x,b.x),Math.min(a.y,b.y),Math.abs(b.x-a.x),Math.abs(b.y-a.y));
        var txt=(dp>=0?"+":"")+fmt(dp)+" ("+pc.toFixed(2)+"٪) · "+faD(Math.abs(nb))+" کندل";ctx.font="11px Vazirmatn,Tahoma,sans-serif";var tw=ctx.measureText(txt).width+12,tx=(a.x+b.x)/2,ty=Math.min(a.y,b.y)-24;ctx.fillStyle=cl;ctx.fillRect(tx-tw/2,ty,tw,20);ctx.fillStyle="#fff";ctx.textAlign="center";ctx.textBaseline="middle";ctx.fillText(txt,tx,ty+10)}
      else if(t==="text"&&a){ctx.font="13px Vazirmatn,Tahoma,sans-serif";ctx.textAlign="left";ctx.textBaseline="middle";var tw2=ctx.measureText(d.text||"").width+14;ctx.globalAlpha=.9;ctx.fillStyle="#2a2e39";ctx.fillRect(a.x,a.y-12,tw2,24);ctx.globalAlpha=1;ctx.strokeStyle=col;ctx.strokeRect(a.x,a.y-12,tw2,24);ctx.fillStyle=col;ctx.fillText(d.text||"",a.x+7,a.y)}
      else if(t==="brush"&&d.pts.length>1){ctx.beginPath();d.pts.forEach(function(p,i){var q=P2(p);i?ctx.lineTo(q.x,q.y):ctx.moveTo(q.x,q.y)});ctx.lineJoin="round";ctx.stroke()}
      if(sel||d===S.temp){ctx.fillStyle="#fff";ctx.strokeStyle=col;ctx.lineWidth=1.5;handles(d).forEach(function(h){ctx.beginPath();ctx.arc(h.x,h.y,5,0,6.3);ctx.fill();ctx.stroke()})}
    });
  }
  function lbl(t,x,y){ctx.font="11px Vazirmatn,Tahoma,sans-serif";ctx.textAlign="left";ctx.textBaseline="bottom";ctx.fillText(t,x,y)}
  function extend(a,b,g,both){var dx=b.x-a.x,dy=b.y-a.y;if(!dx&&!dy)return b;var tx=dx>0?(g.x1-a.x)/dx:dx<0?(g.x0-a.x)/dx:1e9;return{x:a.x+dx*tx,y:a.y+dy*tx}}
  function handles(d){if(d.type==="brush"||d.type==="hline"&&false)return[];return d.pts.map(P2)}

  /* --- برخورد و ویرایش --- */
  function dseg(px,py,a,b){var dx=b.x-a.x,dy=b.y-a.y,l=dx*dx+dy*dy,t=l?Math.max(0,Math.min(1,((px-a.x)*dx+(py-a.y)*dy)/l)):0;return Math.hypot(px-(a.x+t*dx),py-(a.y+t*dy))}
  function hitDraw(x,y){var g=S._g;for(var k=S.draws.length-1;k>=0;k--){var d=S.draws[k],a=d.pts[0]&&P2(d.pts[0]),b=d.pts[1]&&P2(d.pts[1]),t=d.type,ok=false;
      if(t==="hline")ok=Math.abs(y-a.y)<7;else if(t==="hray")ok=Math.abs(y-a.y)<7&&x>=a.x-6;else if(t==="vline")ok=Math.abs(x-a.x)<7;
      else if(t==="trend"||t==="arrow")ok=dseg(x,y,a,b)<7;else if(t==="ray")ok=dseg(x,y,a,extend(a,b,g,false))<7;else if(t==="ext")ok=dseg(x,y,extend(b,a,g,true),extend(a,b,g,true))<7;
      else if(t==="rect"||t==="measure")ok=x>=Math.min(a.x,b.x)-5&&x<=Math.max(a.x,b.x)+5&&y>=Math.min(a.y,b.y)-5&&y<=Math.max(a.y,b.y)+5&&(t==="measure"||Math.abs(x-a.x)<7||Math.abs(x-b.x)<7||Math.abs(y-a.y)<7||Math.abs(y-b.y)<7);
      else if(t==="ellipse"){var cx=(a.x+b.x)/2,cy=(a.y+b.y)/2,rx=Math.abs(b.x-a.x)/2||1,ry=Math.abs(b.y-a.y)/2||1,v=Math.pow((x-cx)/rx,2)+Math.pow((y-cy)/ry,2);ok=Math.abs(v-1)<.25}
      else if(t==="channel"){ok=dseg(x,y,a,b)<7;if(!ok&&d.pts[2]){var cc=P2(d.pts[2]),dy=cc.y-(a.y+(b.y-a.y)*(cc.x-a.x)/((b.x-a.x)||1));ok=dseg(x,y,{x:a.x,y:a.y+dy},{x:b.x,y:b.y+dy})<7}}
      else if(t==="fib"){var p0=d.pts[0].p,p1=d.pts[1].p;[0,.236,.382,.5,.618,.786,1].forEach(function(lv){if(Math.abs(y-S._yP(p1-(p1-p0)*lv))<6&&x>=Math.min(a.x,b.x)-6)ok=true})}
      else if(t==="text")ok=x>=a.x&&x<=a.x+160&&Math.abs(y-a.y)<14;
      else if(t==="brush"){for(var i=1;i<d.pts.length;i++)if(dseg(x,y,P2(d.pts[i-1]),P2(d.pts[i]))<7){ok=true;break}}
      if(ok)return k}return -1}
  function hitHandle(x,y){if(S.sel<0)return -1;var hs=handles(S.draws[S.sel]);for(var i=0;i<hs.length;i++)if(Math.hypot(x-hs[i].x,y-hs[i].y)<9)return i;return -1}
  function pt(m,snap){var p={t:Math.round(tOfIdx(iOf(m.x))),p:S._pY(Math.min(Math.max(m.y,S.panes[0].y0),S.panes[0].y1))};
    if(S.magnet||snap){var i=Math.round(iOf(m.x));if(i>=0&&i<S.raw.length){var k=S.raw[i],best=null,bd=14;[1,2,3,4].forEach(function(j){var d=Math.abs(S._yP(k[j])-m.y);if(d<bd){bd=d;best=k[j]}});if(best!=null){p.p=best;p.t=k[0]}}}return p}

  /* --- پنل ویژگی‌های رسم انتخاب‌شده --- */
  function props(){var e=$(".tv-prop");if(S.sel<0||!S.draws[S.sel]){e.hidden=true;return}var d=S.draws[S.sel];
    e.hidden=false;e.innerHTML=COLORS.map(function(c){return '<button type="button" class="tv-c'+(d.col===c?" on":"")+'" data-c="'+c+'" style="background:'+c+'"></button>'}).join("")+
      [1,2,3,4].map(function(w){return '<button type="button" class="tv-w'+((d.w||1.6)===w?" on":"")+'" data-w="'+w+'"><i style="height:'+w+'px"></i></button>'}).join("")+
      '<button type="button" class="tv-pc" data-a="clone">کپی</button><button type="button" class="tv-pd" data-a="del">حذف</button>'}
  $(".tv-prop").addEventListener("click",function(e){var b=e.target.closest("button");if(!b||S.sel<0)return;var d=S.draws[S.sel];pushUndo();
    if(b.dataset.c)d.col=b.dataset.c;else if(b.dataset.w)d.w=+b.dataset.w;
    else if(b.dataset.a==="del"){S.draws.splice(S.sel,1);S.sel=-1}
    else if(b.dataset.a==="clone"){var n=JSON.parse(JSON.stringify(d));n.pts.forEach(function(p){p.p*=1.004});S.draws.push(n);S.sel=S.draws.length-1}
    saveD();syncUI();props();draw();root.focus({preventScroll:true})});

  /* --- رویدادهای نشانگر --- */
  var ptrs={};
  function pos(e){var r=cv.getBoundingClientRect();return{x:e.clientX-r.left,y:e.clientY-r.top}}
  function d2(){var k=Object.keys(ptrs);return k.length<2?1:Math.hypot(ptrs[k[0]].x-ptrs[k[1]].x,ptrs[k[0]].y-ptrs[k[1]].y)}
  cv.addEventListener("pointerdown",function(e){var m=pos(e);ptrs[e.pointerId]=m;try{cv.setPointerCapture(e.pointerId)}catch(x){}root.focus({preventScroll:true});
    if(Object.keys(ptrs).length===2){S.drag=null;S.pinch={d:d2(),bw:S.barW};return}
    if(!S._g)return;
    if(m.x>S._g.x1){S.drag={mode:"scale",y:m.y};return}
    if(S.tool==="cursor"||S.hide){
      var hi=hitHandle(m.x,m.y);if(hi>=0){pushUndo();S.drag={mode:"handle",i:hi};return}
      var h=hitDraw(m.x,m.y);if(h>=0&&!S.hide){S.sel=h;props();pushUndo();S.drag={mode:"move",x:m.x,y:m.y,orig:JSON.stringify(S.draws[h].pts)};draw();return}
      S.sel=-1;props();S.drag={mode:"pan",x:m.x,from:S.from};cv.style.cursor="grabbing";return}
    if(m.y>S.panes[0].y1){return}
    var p=pt(m);
    if(S.tool==="brush"){S.temp={type:"brush",pts:[p]};return}
    if(S.tool==="alert"){S.alerts.push({p:p.p});saveA();S.tool="cursor";syncUI();draw();
      try{if(window.Notification&&Notification.permission==="default")Notification.requestPermission()}catch(x){}toast("هشدار روی "+fmt(p.p)+" ثبت شد");return}
    var n=NPTS[S.tool];
    if(n===1){var o={type:S.tool,pts:[p]};if(S.tool==="text"){var t=window.prompt("متن یادداشت:","");if(!t){return}o.text=t}pushUndo();S.draws.push(o);S.sel=S.draws.length-1;S.tool="cursor";saveD();syncUI();props();draw();return}
    if(!S.temp){S.temp={type:S.tool,pts:[p,p]};if(n===3)S.temp.stage=1;draw();return}
    S.temp.pts[S.temp.pts.length-1]=p;
    if(n===3&&S.temp.stage===1){S.temp.stage=2;S.temp.pts=[S.temp.pts[0],p,p];draw();return}
    pushUndo();var d=S.temp;delete d.stage;S.temp=null;S.draws.push(d);S.sel=S.draws.length-1;S.tool="cursor";saveD();syncUI();props();draw()});
  cv.addEventListener("pointermove",function(e){var m=pos(e);S.mouse=m;if(ptrs[e.pointerId])ptrs[e.pointerId]=m;
    if(S.pinch&&Object.keys(ptrs).length>=2){S.barW=Math.max(2,Math.min(60,S.pinch.bw*d2()/S.pinch.d));draw();return}
    if(S.temp){if(S.temp.type==="brush"&&e.buttons)S.temp.pts.push(pt(m));else if(S.temp.type!=="brush")S.temp.pts[S.temp.pts.length-1]=pt(m)}
    var D=S.drag;
    if(D){if(D.mode==="pan"){S.from=D.from-(m.x-D.x)/S.barW;clampFrom()}
      else if(D.mode==="scale"){var f=Math.exp((m.y-D.y)*0.004);D.y=m.y;S.barW=Math.max(2,Math.min(60,S.barW*(1/f)))}
      else if(D.mode==="handle"){var d=S.draws[S.sel];d.pts[D.i]=pt(m)}
      else if(D.mode==="move"){var d2=S.draws[S.sel],o=JSON.parse(D.orig),dt=tOfIdx(iOf(m.x))-tOfIdx(iOf(D.x)),dp=S._pY(m.y)-S._pY(D.y);d2.pts=o.map(function(p){return{t:Math.round(p.t+dt),p:p.p+dp}})}}
    cv.style.cursor=D&&D.mode==="pan"?"grabbing":(S.tool!=="cursor"?"crosshair":(m.x>(S._g?S._g.x1:1e9)?"ns-resize":(S.sel>=0&&hitHandle(m.x,m.y)>=0?"pointer":(hitDraw(m.x,m.y)>=0?"pointer":"crosshair"))));
    draw()});
  function up(e){delete ptrs[e.pointerId];if(Object.keys(ptrs).length<2)S.pinch=null;
    if(S.temp&&S.temp.type==="brush"){if(S.temp.pts.length>2){pushUndo();S.draws.push(S.temp);S.sel=S.draws.length-1;saveD();props()}S.temp=null;S.tool="cursor";syncUI()}
    if(S.drag&&(S.drag.mode==="move"||S.drag.mode==="handle"))saveD();S.drag=null;draw()}
  cv.addEventListener("pointerup",up);cv.addEventListener("pointercancel",up);
  cv.addEventListener("pointerleave",function(){S.mouse=null;draw()});
  function clampFrom(){var w=(S._g?S._g.x1-S._g.x0:300)/S.barW;S.from=Math.max(-w*0.7,Math.min(S.raw.length-w*0.25,S.from))}
  cv.addEventListener("wheel",function(e){e.preventDefault();var m=pos(e),g=S._g||layout(),iA=iOf(m.x),f=e.deltaY<0?1.12:1/1.12;S.barW=Math.max(2,Math.min(60,S.barW*f));S.from=iA-(m.x-g.x0-S.barW/2)/S.barW;clampFrom();draw()},{passive:false});
  cv.addEventListener("dblclick",function(e){var m=pos(e);if(S._g&&m.x>S._g.x1){rebuild(true)}else if(S.sel<0)rebuild(true)});
  cv.style.touchAction="none";
  root.addEventListener("keydown",function(e){var k=e.key;
    if((k==="Delete"||k==="Backspace")&&S.sel>=0){pushUndo();S.draws.splice(S.sel,1);S.sel=-1;saveD();syncUI();props();draw()}
    else if(k==="Escape"){S.temp=null;S.tool="cursor";S.sel=-1;syncUI();props();draw()}
    else if((e.ctrlKey||e.metaKey)&&k.toLowerCase()==="z"){e.preventDefault();doUndo()}
    else if((e.ctrlKey||e.metaKey)&&k.toLowerCase()==="y"){e.preventDefault();doRedo()}
    else if(e.altKey&&{t:"trend",h:"hline",v:"vline",f:"fib",r:"rect"}[k.toLowerCase()]){S.tool={t:"trend",h:"hline",v:"vline",f:"fib",r:"rect"}[k.toLowerCase()];S.temp=null;syncUI()}});

  /* --- دکمه‌ها --- */
  tfBox.addEventListener("click",function(e){var b=e.target.closest(".tv-tf");if(!b)return;S.tf=b.dataset.tf;S._haN=-1;saveSet();syncUI();rebuild(true)});
  tb.addEventListener("click",function(e){var b=e.target.closest(".tv-tool");if(!b)return;var t=b.dataset.tool;
    if(t==="magnet"){S.magnet=!S.magnet;saveSet()}else if(t==="hide"){S.hide=!S.hide}
    else if(t==="clear"){if(S.draws.length&&window.confirm("همه‌ی رسم‌های این نماد پاک شود؟")){pushUndo();S.draws=[];S.sel=-1;saveD();props()}}
    else{S.tool=t;S.temp=null;if(t!=="cursor")S.sel=-1;props()}
    syncUI();draw()});
  $(".tv-type").addEventListener("change",function(e){S.type=e.target.value;S._haN=-1;saveSet();draw()});
  $(".tv-undo").addEventListener("click",doUndo);$(".tv-redo").addEventListener("click",doRedo);
  $(".tv-fs").addEventListener("click",function(){root.classList.toggle("tv-full");setTimeout(draw,60)});
  $(".tv-wb").addEventListener("click",function(){S.watch=!S.watch;syncUI();setTimeout(draw,30)});
  $(".tv-shot").addEventListener("click",function(){try{var a=document.createElement("a");a.download="chart-"+S.key+"-"+S.tf+".png";a.href=cv.toDataURL("image/png");document.body.appendChild(a);a.click();a.remove()}catch(e){toast("ذخیره‌ی تصویر ممکن نشد")}});
  rb.addEventListener("click",function(e){var b=e.target.closest(".tv-rng");if(!b||!S.raw.length)return;var d=+b.dataset.d,g=S._g||layout();
    if(!d){rebuild(true);var n=S.raw.length;S.barW=Math.max(2,(g.x1-g.x0-30)/n);S.from=-1;draw();return}
    var last=S.raw[S.raw.length-1][0],cut=last-d*86400000,i=0;while(i<S.raw.length-1&&S.raw[i][0]<cut)i++;var n2=Math.max(10,S.raw.length-i);
    S.barW=Math.max(2,Math.min(60,(g.x1-g.x0-30)/n2));S.from=S.raw.length-n2-1;draw()});
  $(".tv-sc").addEventListener("click",function(e){var b=e.target.closest(".tv-s");if(!b)return;S.scale=b.dataset.s;saveSet();syncUI();draw()});
  document.addEventListener("click",function(e){if(!root.contains(e.target)){$(".tv-symp").hidden=true;$(".tv-indp").hidden=true}else{if(!e.target.closest(".tv-sym,.tv-symp"))$(".tv-symp").hidden=true;if(!e.target.closest(".tv-indb,.tv-indp"))$(".tv-indp").hidden=true}});
  new ResizeObserver(function(){draw()}).observe($(".tv-cv"));
  syncUI();
  if(opt.symbols&&opt.symbols.length){var k0=opt.initial||opt.symbols[0].key;if(sv.key&&opt.symbols.some(function(s){return s.key===sv.key}))k0=sv.key;load(k0)}
  return{setLive:setLive,state:S,load:load,redraw:draw,renderWatch:renderWatch};
}
window.KTV={mount:mount,aggregate:aggregate,tfBars:tfBars,TFS:TFS,ind:{sma:sma,ema:ema,rsi:rsi,macd:macd,boll:boll,stoch:stoch,atr:atr,cci:cci,supertrend:supertrend,ichi:ichi,heikin:heikin}};
})();
