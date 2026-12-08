/* نمودار کندلی سبک و بدون وابستگی (Canvas) برای سایت جواهری کورش
   تایم‌فریم‌ها: ۱۵ دقیقه، ۳۰ دقیقه، ۱ ساعت، ۴ ساعت، روزانه، هفتگی، ماهانه
   ابزارها: کندل/میله/خط/ناحیه، MA/EMA/بولینگر/RSI/MACD، خط روند، خط افقی، پرتو، مستطیل، فیبوناچی، ضربدر/خطکش
   نکته: این نمودار «شبیه TradingView» است، نسخه‌ی خود TradingView نیست. */
(function(){
"use strict";
var TFS=[
 {id:"m15",l:"۱۵ دقیقه",ms:900000,src:"m5",agg:3},
 {id:"m30",l:"۳۰ دقیقه",ms:1800000,src:"m5",agg:6},
 {id:"h1",l:"۱ ساعت",ms:3600000,src:"h1"},
 {id:"h4",l:"۴ ساعت",ms:14400000,src:"h1",agg:"h4"},
 {id:"d1",l:"روزانه",ms:86400000,src:"d1"},
 {id:"w1",l:"هفتگی",ms:604800000,src:"w1"},
 {id:"M1",l:"ماهانه",ms:2592000000,src:"d1",agg:"jm"}];
var TEHRAN=12600000; /* +۰۳:۳۰ */
var fa=function(n){return String(n).replace(/\d/g,function(d){return "۰۱۲۳۴۵۶۷۸۹"[d]})};
var fmtNum=function(v,dec){return Number(v).toLocaleString("fa-IR",{maximumFractionDigits:dec==null?(Math.abs(v)<100?2:Math.abs(v)<10000?1:0):dec})};
var dfDay=new Intl.DateTimeFormat("fa-IR-u-ca-persian",{day:"numeric",month:"short",timeZone:"Asia/Tehran"});
var dfMon=new Intl.DateTimeFormat("fa-IR-u-ca-persian",{month:"short",year:"numeric",timeZone:"Asia/Tehran"});
var dfFull=new Intl.DateTimeFormat("fa-IR-u-ca-persian",{year:"numeric",month:"short",day:"numeric",hour:"2-digit",minute:"2-digit",timeZone:"Asia/Tehran"});
var dfTime=new Intl.DateTimeFormat("fa-IR",{hour:"2-digit",minute:"2-digit",hour12:false,timeZone:"Asia/Tehran"});
var jparts=new Intl.DateTimeFormat("en-u-ca-persian",{year:"numeric",month:"numeric",timeZone:"Asia/Tehran"});
function jmKey(t){var p=jparts.formatToParts(new Date(t)),y=0,m=0;p.forEach(function(x){if(x.type==="year")y=parseInt(x.value,10);if(x.type==="month")m=parseInt(x.value,10)});return y*13+m}

/* ---------- محاسبه‌ی اندیکاتورها ---------- */
function sma(c,n){var o=[],s=0;for(var i=0;i<c.length;i++){s+=c[i];if(i>=n)s-=c[i-n];o.push(i>=n-1?s/n:null)}return o}
function ema(c,n){var k=2/(n+1),o=[],e=null;for(var i=0;i<c.length;i++){e=e==null?c[i]:c[i]*k+e*(1-k);o.push(i>=n-1?e:null)}return o}
function boll(c,n,m){var mid=sma(c,n),up=[],lo=[];for(var i=0;i<c.length;i++){if(mid[i]==null){up.push(null);lo.push(null);continue}var s=0;for(var j=i-n+1;j<=i;j++)s+=Math.pow(c[j]-mid[i],2);var sd=Math.sqrt(s/n);up.push(mid[i]+m*sd);lo.push(mid[i]-m*sd)}return{mid:mid,up:up,lo:lo}}
function rsi(c,n){var o=[null],g=0,l=0;for(var i=1;i<c.length;i++){var d=c[i]-c[i-1],G=Math.max(d,0),L=Math.max(-d,0);if(i<=n){g+=G;l+=L;o.push(i===n?(l===0?100:100-100/(1+g/l)):null);if(i===n){g/=n;l/=n}}else{g=(g*(n-1)+G)/n;l=(l*(n-1)+L)/n;o.push(l===0?100:100-100/(1+g/l))}}return o}
function macd(c){var a=ema(c,12),b=ema(c,26),m=[],i;for(i=0;i<c.length;i++)m.push(a[i]!=null&&b[i]!=null?a[i]-b[i]:null);var v=m.map(function(x){return x==null?0:x}),sg=ema(v,9),h=[];for(i=0;i<c.length;i++)h.push(m[i]!=null&&sg[i]!=null&&i>=33?m[i]-sg[i]:null);return{m:m,s:sg.map(function(x,i){return i>=33?x:null}),h:h}}

/* ---------- تجمیع کندل‌ها ---------- */
function aggregate(bars,keyFn){var out=[],cur=null,ck=null;for(var i=0;i<bars.length;i++){var b=bars[i],k=keyFn(b[0]);if(k!==ck){cur=[b[0],b[1],b[2],b[3],b[4]];out.push(cur);ck=k}else{cur[2]=Math.max(cur[2],b[2]);cur[3]=Math.min(cur[3],b[3]);cur[4]=b[4]}}return out}
function tfBars(tf,src){
  var b=src[tf.src]||[];if(!b.length)return[];
  if(!tf.agg)return b.slice();
  if(tf.agg==="h4")return aggregate(b,function(t){return Math.floor((t+TEHRAN)/14400000)});
  if(tf.agg==="jm")return aggregate(b,jmKey);
  return aggregate(b,function(t){return Math.floor(t/tf.ms)});
}

/* ---------- ساخت نمودار ---------- */
function mount(root,opt){
  var S={tf:"h1",type:"candle",ind:{ma20:true,ma50:false,ema20:false,boll:false,rsi:false,macd:false},tool:"cursor",
    key:null,src:{},bars:[],from:0,barW:9,mouse:null,drag:null,draw:[],sel:-1,temp:null,live:null,dpr:window.devicePixelRatio||1,log:false};
  root.classList.add("kc");
  root.innerHTML='<div class="kc-top"><select class="kc-sym" aria-label="نماد"></select><div class="kc-tfs"></div>'+
   '<select class="kc-type" aria-label="نوع نمودار"><option value="candle">کندل</option><option value="bar">میله (OHLC)</option><option value="line">خط</option><option value="area">ناحیه</option></select>'+
   '<div class="kc-ind"><button class="kc-btn kc-indbtn" type="button">اندیکاتورها ▾</button><div class="kc-indm" hidden></div></div>'+
   '<button class="kc-btn kc-log" type="button" title="مقیاس لگاریتمی">Log</button>'+
   '<button class="kc-btn kc-fs" type="button" title="تمام‌صفحه">⛶</button></div>'+
   '<div class="kc-main"><div class="kc-tools"></div><div class="kc-cv"><canvas></canvas><div class="kc-msg" hidden></div></div></div>'+
   '<div class="kc-foot">اسکرول: بزرگ‌نمایی · کشیدن: جابه‌جایی · دابل‌کلیک: بازنشانی · Delete: حذف رسم انتخاب‌شده</div>';
  var $=function(s){return root.querySelector(s)};
  var cv=$("canvas"),ctx=cv.getContext("2d"),msg=$(".kc-msg");

  /* --- نوار ابزار --- */
  var tfBox=$(".kc-tfs");
  TFS.forEach(function(t){var b=document.createElement("button");b.type="button";b.className="kc-btn kc-tf";b.dataset.tf=t.id;b.textContent=t.l;tfBox.appendChild(b)});
  var tools=[["cursor","🖱️","اشاره‌گر / جابه‌جایی"],["hline","─","خط افقی"],["trend","╱","خط روند"],["ray","➚","پرتو"],["rect","▭","مستطیل"],["fib","≣","فیبوناچی"],["measure","📏","خطکش"],["del","🗑️","حذف انتخاب‌شده"],["clear","✖","پاک کردن همه"]];
  var tb=$(".kc-tools");
  tools.forEach(function(t){var b=document.createElement("button");b.type="button";b.className="kc-btn kc-tool";b.dataset.tool=t[0];b.title=t[2];b.textContent=t[1];tb.appendChild(b)});
  var indDefs=[["ma20","MA ۲۰"],["ma50","MA ۵۰"],["ema20","EMA ۲۰"],["boll","بولینگر (۲۰,۲)"],["rsi","RSI (۱۴)"],["macd","MACD (۱۲,۲۶,۹)"]];
  var indm=$(".kc-indm");
  indDefs.forEach(function(d){var l=document.createElement("label");l.innerHTML='<input type="checkbox" data-i="'+d[0]+'"> '+d[1];indm.appendChild(l)});
  var sel=$(".kc-sym");
  (opt.symbols||[]).forEach(function(s){var o=document.createElement("option");o.value=s.key;o.textContent=s.name;sel.appendChild(o)});

  function syncUI(){
    root.querySelectorAll(".kc-tf").forEach(function(b){b.classList.toggle("on",b.dataset.tf===S.tf)});
    root.querySelectorAll(".kc-tool").forEach(function(b){b.classList.toggle("on",b.dataset.tool===S.tool)});
    indm.querySelectorAll("input").forEach(function(i){i.checked=!!S.ind[i.dataset.i]});
    $(".kc-log").classList.toggle("on",S.log);
  }
  function tfObj(){return TFS.filter(function(t){return t.id===S.tf})[0]}

  /* --- داده --- */
  function load(key){
    S.key=key;S.sel=-1;S.temp=null;S.bars=[];msg.hidden=false;msg.textContent="در حال بارگذاری نمودار…";
    var done=function(src,err){
      S.src=src||{};rebuild(true);
      if(!S.bars.length){msg.hidden=false;msg.textContent=err||"داده‌ی این نماد/تایم‌فریم هنوز آماده نیست؛ پس از جمع‌آوری داده نمایش داده می‌شود."}
    };
    opt.load(key).then(function(src){done(src)}).catch(function(){done(null,"بارگذاری داده‌ی نمودار ممکن نشد.")});
    try{S.draw=JSON.parse(localStorage.getItem("kc-draw-"+key)||"[]")}catch(e){S.draw=[]}
  }
  function saveDraw(){try{localStorage.setItem("kc-draw-"+S.key,JSON.stringify(S.draw))}catch(e){}}
  function rebuild(reset){
    var tf=tfObj();S.bars=tfBars(tf,S.src);
    if(S.live)applyLive(S.live.p,S.live.t,true);
    if(S.bars.length)msg.hidden=true;
    if(reset){var w=cv.clientWidth-80;S.barW=Math.max(5,Math.min(14,w/Math.min(120,Math.max(S.bars.length,30))));
      var vis=Math.floor(w/S.barW);S.from=Math.max(-3,S.bars.length-vis+8)}
    draw();
  }
  function bucketStart(t,last,tf){if(tf.agg==="jm"){return null}return last[0]+Math.floor((t-last[0])/tf.ms)*tf.ms}
  function applyLive(p,t,quiet){
    if(!S.bars.length||!isFinite(p))return;var tf=tfObj(),last=S.bars[S.bars.length-1];if(last[4]>0&&(p/last[4]>1.6||p/last[4]<0.6))return;
    if(tf.agg==="jm"){if(jmKey(t)===jmKey(last[0])){last[4]=p;last[2]=Math.max(last[2],p);last[3]=Math.min(last[3],p)}}
    else{var st=bucketStart(t,last,tf);
      if(st<=last[0]){last[4]=p;last[2]=Math.max(last[2],p);last[3]=Math.min(last[3],p)}
      else if(st-last[0]<=tf.ms*3){S.bars.push([st,last[4],Math.max(last[4],p),Math.min(last[4],p),p])}}
    if(!quiet)draw();
  }
  function setLive(p,t){S.live={p:p,t:t||Date.now()};applyLive(p,t||Date.now())}

  /* --- مختصات --- */
  var L=6,R=72,T=30,B=24,panes=[];
  function layout(){
    var W=cv.clientWidth,H=cv.clientHeight,subs=[];
    if(S.ind.rsi)subs.push("rsi");if(S.ind.macd)subs.push("macd");
    var subH=subs.length?Math.min(120,Math.floor((H-T-B)*0.22)):0,mainH=H-T-B-subH*subs.length;
    panes=[{id:"main",y0:T,y1:T+mainH}];
    subs.forEach(function(s,i){panes.push({id:s,y0:T+mainH+subH*i+4,y1:T+mainH+subH*(i+1)})});
    return{W:W,H:H,x0:L,x1:W-R}
  }
  function xOf(i,g){return g.x0+(i-S.from)*S.barW+S.barW/2}
  function iOf(x,g){return (x-g.x0-S.barW/2)/S.barW+S.from}
  function idxOfTime(t){var b=S.bars;if(!b.length)return 0;var tf=tfObj();
    if(t>=b[b.length-1][0])return b.length-1+(t-b[b.length-1][0])/tf.ms;
    if(t<=b[0][0])return (t-b[0][0])/tf.ms;
    var lo=0,hi=b.length-1;while(hi-lo>1){var m=(lo+hi)>>1;if(b[m][0]<=t)lo=m;else hi=m}
    return lo+(t-b[lo][0])/(b[hi][0]-b[lo][0])}
  function timeOfIdx(i){var b=S.bars,tf=tfObj();if(!b.length)return 0;
    if(i>=b.length-1)return b[b.length-1][0]+(i-(b.length-1))*tf.ms;
    if(i<=0)return b[0][0]+i*tf.ms;var lo=Math.floor(i);return b[lo][0]+(i-lo)*(b[lo+1][0]-b[lo][0])}

  /* --- رنگ‌ها --- */
  function theme(){var cs=getComputedStyle(root);var g=function(n,d){return (cs.getPropertyValue(n)||"").trim()||d};
    return{ink:g("--ink","#222"),mut:g("--mut","#777"),line:g("--line","#ddd"),bg:g("--card","#fff"),gold:g("--gold","#b8892b"),up:"#1fa971",dn:"#e5484d"}}

  /* --- رسم --- */
  function pad(n){return (n<10?"0":"")+n}
  function niceTicks(lo,hi,n){var span=hi-lo||1,step=Math.pow(10,Math.floor(Math.log10(span/n))),e=span/n/step;step*=e<1.5?1:e<3.5?2:e<7.5?5:10;var o=[];for(var v=Math.ceil(lo/step)*step;v<=hi;v+=step)o.push(v);return o}
  function yMap(p,lo,hi){return S.log&&lo>0?{f:function(v){return Math.log(v)}}.f:null}
  function draw(){
    var g=layout(),W=g.W,H=g.H,c=theme(),dpr=S.dpr;
    if(cv.width!==Math.round(W*dpr)||cv.height!==Math.round(H*dpr)){cv.width=Math.round(W*dpr);cv.height=Math.round(H*dpr)}
    ctx.setTransform(dpr,0,0,dpr,0,0);ctx.clearRect(0,0,W,H);ctx.font="11px Vazirmatn,Tahoma,sans-serif";
    var b=S.bars;if(!b.length){return}
    var i0=Math.max(0,Math.floor(iOf(g.x0,g))-1),i1=Math.min(b.length-1,Math.ceil(iOf(g.x1,g))+1);
    var closes=b.map(function(x){return x[4]}),ind={};
    if(S.ind.ma20)ind.ma20=sma(closes,20);if(S.ind.ma50)ind.ma50=sma(closes,50);if(S.ind.ema20)ind.ema20=ema(closes,20);
    if(S.ind.boll)ind.boll=boll(closes,20,2);if(S.ind.rsi)ind.rsi=rsi(closes,14);if(S.ind.macd)ind.macd=macd(closes);
    var P0=panes[0],lo=Infinity,hi=-Infinity,i;
    for(i=i0;i<=i1;i++){lo=Math.min(lo,b[i][3]);hi=Math.max(hi,b[i][2]);
      if(ind.boll&&ind.boll.up[i]!=null){hi=Math.max(hi,ind.boll.up[i]);lo=Math.min(lo,ind.boll.lo[i])}}
    if(!isFinite(lo)){return}
    var fy=S.log&&lo>0?Math.log:function(v){return v},bk=S.log&&lo>0?Math.exp:function(v){return v};
    var flo=fy(lo),fhi=fy(hi),pd=(fhi-flo||1)*0.08;flo-=pd;fhi+=pd;
    var yP=function(v){return P0.y1-(fy(v)-flo)/(fhi-flo)*(P0.y1-P0.y0)};
    var pY=function(y){return bk(flo+(P0.y1-y)/(P0.y1-P0.y0)*(fhi-flo))};
    S._yP=yP;S._pY=pY;S._g=g;
    /* شبکه و محور قیمت */
    ctx.strokeStyle=c.line;ctx.fillStyle=c.mut;ctx.lineWidth=1;ctx.textAlign="left";ctx.textBaseline="middle";
    var tk=niceTicks(bk(flo),bk(fhi),6);
    tk.forEach(function(v){var y=Math.round(yP(v))+.5;ctx.beginPath();ctx.moveTo(g.x0,y);ctx.lineTo(g.x1,y);ctx.stroke();ctx.fillText(fmtNum(v),g.x1+6,y)});
    /* محور زمان */
    ctx.textAlign="center";ctx.textBaseline="top";var tf=tfObj(),step=Math.max(1,Math.round(90/S.barW)),lastLab=-99;
    for(i=Math.max(0,i0);i<=i1;i++){if(i%step!==0)continue;var x=xOf(i,g);if(x<g.x0+10||x>g.x1-10)continue;
      var dt=new Date(b[i][0]),lab=tf.id==="M1"?dfMon.format(dt):(tf.ms<86400000?(dfTime.format(dt)):dfDay.format(dt));
      ctx.strokeStyle=c.line;ctx.beginPath();ctx.moveTo(Math.round(x)+.5,P0.y0);ctx.lineTo(Math.round(x)+.5,panes[panes.length-1].y1);ctx.stroke();
      ctx.fillStyle=c.mut;ctx.fillText(lab,x,H-B+6)}
    /* روز جدید در نمودار درون‌روزی */
    if(tf.ms<86400000){ctx.fillStyle=c.gold;for(i=Math.max(1,i0);i<=i1;i++){var d1=Math.floor((b[i][0]+TEHRAN)/86400000),d0=Math.floor((b[i-1][0]+TEHRAN)/86400000);if(d1!==d0){var xx=xOf(i,g);ctx.fillText(dfDay.format(new Date(b[i][0])),xx,H-B+16>H-2?H-12:H-B+16)}}}
    /* قیمت */
    ctx.save();ctx.beginPath();ctx.rect(g.x0,P0.y0,g.x1-g.x0,P0.y1-P0.y0);ctx.clip();
    var bw=Math.max(1,Math.floor(S.barW*0.72));
    if(S.type==="line"||S.type==="area"){
      ctx.beginPath();for(i=i0;i<=i1;i++){var X=xOf(i,g),Y=yP(b[i][4]);i===i0?ctx.moveTo(X,Y):ctx.lineTo(X,Y)}
      ctx.strokeStyle=c.gold;ctx.lineWidth=2;ctx.stroke();
      if(S.type==="area"){ctx.lineTo(xOf(i1,g),P0.y1);ctx.lineTo(xOf(i0,g),P0.y1);ctx.closePath();var gr=ctx.createLinearGradient(0,P0.y0,0,P0.y1);gr.addColorStop(0,"rgba(217,176,79,.35)");gr.addColorStop(1,"rgba(217,176,79,0)");ctx.fillStyle=gr;ctx.fill()}
    }else for(i=i0;i<=i1;i++){var k=b[i],X2=xOf(i,g),up=k[4]>=k[1],col=up?c.up:c.dn;
      ctx.strokeStyle=col;ctx.fillStyle=col;ctx.lineWidth=1;
      ctx.beginPath();ctx.moveTo(Math.round(X2)+.5,yP(k[2]));ctx.lineTo(Math.round(X2)+.5,yP(k[3]));ctx.stroke();
      if(S.type==="bar"){ctx.beginPath();ctx.moveTo(X2-bw/2,yP(k[1]));ctx.lineTo(X2,yP(k[1]));ctx.moveTo(X2,yP(k[4]));ctx.lineTo(X2+bw/2,yP(k[4]));ctx.stroke()}
      else{var yo=yP(k[1]),yc=yP(k[4]);ctx.fillRect(Math.round(X2-bw/2),Math.min(yo,yc),bw,Math.max(1,Math.abs(yc-yo)))}}
    /* اندیکاتورهای روی نمودار */
    function lineOf(arr,col,w){ctx.beginPath();var st=false;for(var j=i0;j<=i1;j++){if(arr[j]==null){st=false;continue}var X=xOf(j,g),Y=yP(arr[j]);st?ctx.lineTo(X,Y):ctx.moveTo(X,Y);st=true}ctx.strokeStyle=col;ctx.lineWidth=w||1.3;ctx.stroke()}
    if(ind.ma20)lineOf(ind.ma20,"#e0a030");if(ind.ma50)lineOf(ind.ma50,"#4a90e2");if(ind.ema20)lineOf(ind.ema20,"#a855c7");
    if(ind.boll){lineOf(ind.boll.mid,"#8892a6",1);lineOf(ind.boll.up,"#8892a6",1);lineOf(ind.boll.lo,"#8892a6",1)}
    /* رسم‌ها */
    drawShapes(g,yP);
    ctx.restore();
    /* خط قیمت آخر */
    var lastK=b[b.length-1],ly=yP(lastK[4]);
    if(ly>P0.y0&&ly<P0.y1){ctx.setLineDash([3,3]);ctx.strokeStyle=lastK[4]>=lastK[1]?c.up:c.dn;ctx.beginPath();ctx.moveTo(g.x0,ly);ctx.lineTo(g.x1,ly);ctx.stroke();ctx.setLineDash([]);
      label(fmtNum(lastK[4]),g.x1,ly,lastK[4]>=lastK[1]?c.up:c.dn,"#fff")}
    /* پنل‌های RSI و MACD */
    panes.slice(1).forEach(function(p){
      ctx.strokeStyle=c.line;ctx.beginPath();ctx.moveTo(g.x0,p.y0-2);ctx.lineTo(g.x1,p.y0-2);ctx.stroke();ctx.fillStyle=c.mut;ctx.textAlign="left";ctx.textBaseline="top";
      if(p.id==="rsi"){ctx.fillText("RSI(14)",g.x0+4,p.y0+2);var ry=function(v){return p.y1-v/100*(p.y1-p.y0)};
        [30,70].forEach(function(v){ctx.setLineDash([3,3]);ctx.beginPath();ctx.moveTo(g.x0,ry(v));ctx.lineTo(g.x1,ry(v));ctx.stroke();ctx.setLineDash([]);ctx.textBaseline="middle";ctx.fillText(String(v),g.x1+6,ry(v))});
        ctx.save();ctx.beginPath();ctx.rect(g.x0,p.y0,g.x1-g.x0,p.y1-p.y0);ctx.clip();ctx.beginPath();var st=false;
        for(var j=i0;j<=i1;j++){var v=ind.rsi[j];if(v==null){st=false;continue}var X=xOf(j,g);st?ctx.lineTo(X,ry(v)):ctx.moveTo(X,ry(v));st=true}ctx.strokeStyle="#a855c7";ctx.lineWidth=1.3;ctx.stroke();ctx.restore()}
      else{ctx.fillText("MACD(12,26,9)",g.x0+4,p.y0+2);var mx=0;for(var j=i0;j<=i1;j++){["m","s","h"].forEach(function(k){var v=ind.macd[k][j];if(v!=null)mx=Math.max(mx,Math.abs(v))})}mx=mx||1;
        var my=function(v){return (p.y0+p.y1)/2-v/mx*((p.y1-p.y0)/2-4)};
        ctx.save();ctx.beginPath();ctx.rect(g.x0,p.y0,g.x1-g.x0,p.y1-p.y0);ctx.clip();
        for(j=i0;j<=i1;j++){var h=ind.macd.h[j];if(h==null)continue;ctx.fillStyle=h>=0?"rgba(31,169,113,.6)":"rgba(229,72,77,.6)";var X=xOf(j,g);ctx.fillRect(X-bw/2,Math.min(my(0),my(h)),bw,Math.abs(my(h)-my(0)))}
        [["m","#4a90e2"],["s","#e0a030"]].forEach(function(q){ctx.beginPath();var st=false;for(var j=i0;j<=i1;j++){var v=ind.macd[q[0]][j];if(v==null){st=false;continue}var X=xOf(j,g);st?ctx.lineTo(X,my(v)):ctx.moveTo(X,my(v));st=true}ctx.strokeStyle=q[1];ctx.lineWidth=1.3;ctx.stroke()});ctx.restore()}
    });
    /* راهنمای بالا */
    var hi2=S.mouse&&S.mouse.x>=g.x0&&S.mouse.x<=g.x1?Math.round(iOf(S.mouse.x,g)):b.length-1;hi2=Math.max(0,Math.min(b.length-1,hi2));
    var k2=b[hi2],pc=hi2>0?b[hi2-1][4]:k2[1],chg=k2[4]-pc;
    ctx.textAlign="left";ctx.textBaseline="top";ctx.fillStyle=c.ink;
    var legend=dfFull.format(new Date(k2[0]))+"   O "+fmtNum(k2[1])+"  H "+fmtNum(k2[2])+"  L "+fmtNum(k2[3])+"  C "+fmtNum(k2[4])+"  ("+(chg>=0?"+":"")+fmtNum(chg)+" | "+(pc?(chg/pc*100).toFixed(2):"0")+"٪)";
    ctx.fillStyle=chg>=0?c.up:c.dn;ctx.fillText(legend,g.x0+4,6);
    var lx=g.x0+4,ly2=18;[["ma20","MA20","#e0a030"],["ma50","MA50","#4a90e2"],["ema20","EMA20","#a855c7"],["boll","BB","#8892a6"]].forEach(function(q){if(ind[q[0]]){ctx.fillStyle=q[2];ctx.fillText(q[1],lx,ly2);lx+=48}});
    /* ضربدر */
    if(S.mouse&&S.mouse.x>=g.x0&&S.mouse.x<=g.x1&&S.mouse.y>=P0.y0&&S.mouse.y<=panes[panes.length-1].y1&&!S.drag){
      ctx.setLineDash([4,4]);ctx.strokeStyle=c.mut;ctx.lineWidth=1;ctx.beginPath();var cx=Math.round(S.mouse.x)+.5,cy=Math.round(S.mouse.y)+.5;ctx.moveTo(cx,P0.y0);ctx.lineTo(cx,panes[panes.length-1].y1);ctx.stroke();
      if(S.mouse.y<=P0.y1){ctx.beginPath();ctx.moveTo(g.x0,cy);ctx.lineTo(g.x1,cy);ctx.stroke()}ctx.setLineDash([]);
      if(S.mouse.y<=P0.y1)label(fmtNum(pY(S.mouse.y)),g.x1,S.mouse.y,c.ink,c.bg);
      var ii=Math.round(iOf(S.mouse.x,g));if(ii>=0&&ii<b.length){var tt=tf.ms<86400000?dfFull.format(new Date(b[ii][0])):dfDay.format(new Date(b[ii][0]));ctx.textAlign="center";ctx.textBaseline="middle";var tw=ctx.measureText(tt).width+12;ctx.fillStyle=c.ink;ctx.fillRect(S.mouse.x-tw/2,H-B+2,tw,17);ctx.fillStyle=c.bg;ctx.fillText(tt,S.mouse.x,H-B+11)}}
  }
  function label(txt,xR,y,bg,fg){ctx.textAlign="left";ctx.textBaseline="middle";var w=ctx.measureText(txt).width+10;ctx.fillStyle=bg;ctx.fillRect(xR,y-9,w,18);ctx.fillStyle=fg;ctx.fillText(txt,xR+5,y)}

  /* --- رسم‌ها (خط روند، فیبوناچی، …) --- */
  function pt2xy(p,g,yP){return{x:xOf(idxOfTime(p.t),g),y:yP(p.p)}}
  function drawShapes(g,yP){
    var c=theme(),list=S.draw.slice();if(S.temp)list.push(S.temp);
    list.forEach(function(d,k){var sel=(k===S.sel&&d!==S.temp);ctx.lineWidth=sel?2.5:1.5;ctx.strokeStyle=d.col||c.gold;ctx.fillStyle=d.col||c.gold;
      var a=d.pts[0]&&pt2xy(d.pts[0],g,yP),b=d.pts[1]&&pt2xy(d.pts[1],g,yP);
      if(d.type==="hline"&&a){ctx.beginPath();ctx.moveTo(g.x0,a.y);ctx.lineTo(g.x1,a.y);ctx.stroke();ctx.textAlign="left";ctx.textBaseline="bottom";ctx.fillText(fmtNum(d.pts[0].p),g.x0+4,a.y-2)}
      else if(d.type==="trend"&&a&&b){ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);ctx.stroke();dot(a);dot(b)}
      else if(d.type==="ray"&&a&&b){var dx=b.x-a.x,dy=b.y-a.y,m=dx===0?1e6:(g.x1-a.x)/(dx||1);ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(dx>=0?g.x1:g.x0,dx>=0?a.y+dy*(g.x1-a.x)/(dx||1):a.y+dy*(g.x0-a.x)/(dx||1));ctx.stroke();dot(a);dot(b)}
      else if(d.type==="rect"&&a&&b){ctx.globalAlpha=.12;ctx.fillRect(Math.min(a.x,b.x),Math.min(a.y,b.y),Math.abs(b.x-a.x),Math.abs(b.y-a.y));ctx.globalAlpha=1;ctx.strokeRect(Math.min(a.x,b.x),Math.min(a.y,b.y),Math.abs(b.x-a.x),Math.abs(b.y-a.y))}
      else if(d.type==="fib"&&a&&b){var p0=d.pts[0].p,p1=d.pts[1].p,xl=Math.min(a.x,b.x),xr=Math.max(a.x,b.x,g.x1-2);
        [0,.236,.382,.5,.618,.786,1].forEach(function(lv){var pr=p1-(p1-p0)*lv,y=yP(pr);ctx.globalAlpha=.9;ctx.beginPath();ctx.moveTo(xl,y);ctx.lineTo(xr,y);ctx.stroke();ctx.globalAlpha=1;ctx.textAlign="left";ctx.textBaseline="bottom";ctx.fillText(lv+"  ("+fmtNum(pr)+")",xl+4,y-2)});
        ctx.setLineDash([4,4]);ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);ctx.stroke();ctx.setLineDash([])}
      else if(d.type==="measure"&&a&&b){var dp=d.pts[1].p-d.pts[0].p,pc=d.pts[0].p?dp/d.pts[0].p*100:0,nb=Math.round(idxOfTime(d.pts[1].t)-idxOfTime(d.pts[0].t));
        ctx.globalAlpha=.15;ctx.fillStyle=dp>=0?c.up:c.dn;ctx.fillRect(Math.min(a.x,b.x),Math.min(a.y,b.y),Math.abs(b.x-a.x),Math.abs(b.y-a.y));ctx.globalAlpha=1;
        ctx.fillStyle=c.ink;ctx.textAlign="center";ctx.textBaseline="bottom";ctx.fillText((dp>=0?"+":"")+fmtNum(dp)+" ("+pc.toFixed(2)+"٪) · "+fa(Math.abs(nb))+" کندل",(a.x+b.x)/2,Math.min(a.y,b.y)-4)}});
  }
  function dot(p){ctx.beginPath();ctx.arc(p.x,p.y,3,0,6.3);ctx.fill()}
  function distSeg(px,py,a,b){var dx=b.x-a.x,dy=b.y-a.y,l=dx*dx+dy*dy,t=l?Math.max(0,Math.min(1,((px-a.x)*dx+(py-a.y)*dy)/l)):0,x=a.x+t*dx,y=a.y+t*dy;return Math.hypot(px-x,py-y)}
  function hit(x,y){var g=S._g;if(!g)return -1;for(var k=S.draw.length-1;k>=0;k--){var d=S.draw[k],a=d.pts[0]&&pt2xy(d.pts[0],g,S._yP),b=d.pts[1]&&pt2xy(d.pts[1],g,S._yP),ok=false;
      if(d.type==="hline")ok=Math.abs(y-a.y)<6;
      else if(d.type==="trend"||d.type==="ray")ok=distSeg(x,y,a,b)<6;
      else if(d.type==="rect"||d.type==="measure"){ok=x>=Math.min(a.x,b.x)-4&&x<=Math.max(a.x,b.x)+4&&y>=Math.min(a.y,b.y)-4&&y<=Math.max(a.y,b.y)+4}
      else if(d.type==="fib"){var p0=d.pts[0].p,p1=d.pts[1].p;[0,.236,.382,.5,.618,.786,1].forEach(function(lv){if(Math.abs(y-S._yP(p1-(p1-p0)*lv))<5&&x>=Math.min(a.x,b.x)-4)ok=true})}
      if(ok)return k}return -1}

  /* --- تعامل --- */
  var ptrs={};
  function pos(e){var r=cv.getBoundingClientRect();return{x:e.clientX-r.left,y:e.clientY-r.top}}
  function pricePt(m){var g=S._g;if(!S._pY)return null;return{t:Math.round(timeOfIdx(iOf(m.x,g))),p:S._pY(Math.min(Math.max(m.y,panes[0].y0),panes[0].y1))}}
  cv.addEventListener("pointerdown",function(e){var m=pos(e);ptrs[e.pointerId]=m;cv.setPointerCapture(e.pointerId);
    if(Object.keys(ptrs).length===2){S.drag=null;S.pinch={d:dist2(),bw:S.barW};return}
    if(S.tool!=="cursor"&&m.y<panes[0].y1&&m.x<S._g.x1){var p=pricePt(m);
      if(S.tool==="hline"){S.draw.push({type:"hline",pts:[p]});saveDraw();S.tool="cursor";syncUI();draw();return}
      if(!S.temp){S.temp={type:S.tool,pts:[p,p]};draw();return}
      S.temp.pts[1]=p;S.draw.push(S.temp);S.temp=null;saveDraw();S.tool="cursor";syncUI();draw();return}
    var h=hit(m.x,m.y);if(h>=0){S.sel=h;draw();return}S.sel=-1;
    S.drag={x:m.x,from:S.from};cv.style.cursor="grabbing"});
  function dist2(){var k=Object.keys(ptrs);if(k.length<2)return 1;return Math.hypot(ptrs[k[0]].x-ptrs[k[1]].x,ptrs[k[0]].y-ptrs[k[1]].y)}
  cv.addEventListener("pointermove",function(e){var m=pos(e);S.mouse=m;if(ptrs[e.pointerId])ptrs[e.pointerId]=m;
    if(S.pinch&&Object.keys(ptrs).length>=2){S.barW=Math.max(2,Math.min(60,S.pinch.bw*dist2()/S.pinch.d));draw();return}
    if(S.temp){S.temp.pts[1]=pricePt(m)}
    else if(S.drag){S.from=S.drag.from-(m.x-S.drag.x)/S.barW;clampFrom()}
    draw()});
  function up(e){delete ptrs[e.pointerId];if(Object.keys(ptrs).length<2)S.pinch=null;S.drag=null;cv.style.cursor=S.tool==="cursor"?"crosshair":"copy"}
  cv.addEventListener("pointerup",up);cv.addEventListener("pointercancel",up);
  cv.addEventListener("pointerleave",function(){S.mouse=null;draw()});
  function clampFrom(){var w=(S._g?S._g.x1-S._g.x0:300)/S.barW;S.from=Math.max(-w*0.7,Math.min(S.bars.length-w*0.3,S.from))}
  cv.addEventListener("wheel",function(e){e.preventDefault();var m=pos(e),g=S._g||layout(),iAt=iOf(m.x,g),f=e.deltaY<0?1.12:1/1.12;
    S.barW=Math.max(2,Math.min(60,S.barW*f));S.from=iAt-(m.x-g.x0-S.barW/2)/S.barW;clampFrom();draw()},{passive:false});
  cv.addEventListener("dblclick",function(){rebuild(true)});
  cv.style.touchAction="none";cv.style.cursor="crosshair";
  root.addEventListener("keydown",function(e){if((e.key==="Delete"||e.key==="Backspace")&&S.sel>=0){S.draw.splice(S.sel,1);S.sel=-1;saveDraw();draw()}if(e.key==="Escape"){S.temp=null;S.tool="cursor";syncUI();draw()}});
  root.tabIndex=0;

  tfBox.addEventListener("click",function(e){var b=e.target.closest(".kc-tf");if(!b)return;S.tf=b.dataset.tf;rebuild(true);syncUI();
    if(!S.bars.length){msg.hidden=false;msg.textContent="داده‌ی این تایم‌فریم هنوز آماده نیست."}});
  tb.addEventListener("click",function(e){var b=e.target.closest(".kc-tool");if(!b)return;var t=b.dataset.tool;
    if(t==="del"){if(S.sel>=0){S.draw.splice(S.sel,1);S.sel=-1;saveDraw();draw()}return}
    if(t==="clear"){if(S.draw.length&&confirm("همه‌ی رسم‌های این نماد پاک شود؟")){S.draw=[];S.sel=-1;saveDraw();draw()}return}
    S.tool=t;S.temp=null;syncUI();cv.style.cursor=t==="cursor"?"crosshair":"copy"});
  $(".kc-type").addEventListener("change",function(e){S.type=e.target.value;draw()});
  $(".kc-indbtn").addEventListener("click",function(){indm.hidden=!indm.hidden});
  indm.addEventListener("change",function(e){var i=e.target.dataset.i;if(i){S.ind[i]=e.target.checked;draw()}});
  $(".kc-log").addEventListener("click",function(){S.log=!S.log;syncUI();draw()});
  $(".kc-fs").addEventListener("click",function(){root.classList.toggle("kc-full");setTimeout(function(){draw()},50)});
  sel.addEventListener("change",function(){load(sel.value);if(opt.onSymbol)opt.onSymbol(sel.value)});
  new ResizeObserver(function(){draw()}).observe(cv.parentElement);
  syncUI();
  if(opt.symbols&&opt.symbols.length){sel.value=opt.initial||opt.symbols[0].key;load(sel.value)}
  return{setLive:setLive,state:S,load:load,redraw:draw};
}
window.KChart={mount:mount,aggregate:aggregate,tfBars:tfBars,TFS:TFS,sma:sma,ema:ema,rsi:rsi,macd:macd,boll:boll};
})();
