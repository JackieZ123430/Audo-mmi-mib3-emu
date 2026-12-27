'use strict';
(()=>{
 const $=s=>document.getElementById(s),on=(s,h)=>$(s).addEventListener('click',h);
 const note=$('note'),pin=$('code'),surface=$('screen'),ctx=surface.getContext('2d',{alpha:false}),box=$('display');
 let socket,desired='mmi',online=false,ready=false,drawing=false,next=null,resetAt=0,hasFrame=false;
 let frames=0,total=0,lost=0,second=performance.now(),attempt=0,revision=0,session='';
 const seed=location.hash.slice(1);
 history.replaceState(null,'',location.pathname);
 try {session=sessionStorage.getItem('mmi_session')||''}catch{}
 function remember(s){session=s;try{if(s)sessionStorage.setItem('mmi_session',s);else sessionStorage.removeItem('mmi_session')}catch{}}
 function send(op,v){if(online&&socket.readyState===1)socket.send(JSON.stringify({op,v}))}
 function badge(s,ok=false){$('status').textContent=s;$('status').classList.toggle('ok',ok)}
 function cover(s){$('veil').hidden=!s;if(s)$('veil').textContent=s}
 function clear(){hasFrame=false;ready=false;resetAt++;next=null;ctx.clearRect(0,0,surface.width,surface.height);cover('正在获取画面')}
 function leave(){
   document.body.classList.remove('wide');$('exit').hidden=true;
   if(document.fullscreenElement)document.exitFullscreen().catch(()=>{});
 }
 function login(msg){leave();clear();$('login').hidden=false;$('connected').hidden=true;$('join').disabled=false;note.textContent=msg;badge('未配对')}
 function choose(which){
   desired=which;clear();
   $('mmi').setAttribute('aria-pressed',String(which==='mmi'));$('cluster').setAttribute('aria-pressed',String(which==='cluster'));
   $('shortcuts').hidden=which==='cluster';
   $('hint').textContent=which==='cluster'?'仪表仅供查看。切回车机可操作驾驶模式。':'横屏操作更方便。轻触选择，左右滑动翻页。';
   send('screen',which)
 }
 function metrics(s){
   if(revision&&revision!==s.revision&&desired==='mmi')clear();
   revision=s.revision;
   const c=s.cluster||{},paired=!!c.paired;
   const ok=paired&&s.someip;
   $('link').classList.toggle('ok',ok);
   $('link').textContent=ok?(c.on?'仪表已连接':'仪表已连接 · 屏幕关闭'):'仪表未连接';
   $('model').textContent=s.car==='53600'?'Q7 4M':'A6 C8';
   $('speed').textContent=c.on?Math.round(c.speed):'—';$('rpm').textContent=c.on?c.rpm:'—';$('mode').textContent=paired?c.name:'—';
   ready=!!s.ready&&hasFrame&&desired==='mmi';
   $('home').disabled=!ready;$('back').disabled=!ready||s.route==='#/main/home';
   if(desired==='cluster'&&!c.on)cover(paired?'仪表屏幕已关闭':'仪表未连接');
   else if(desired==='mmi'&&!s.ready)cover('车机正在启动');
   else if(hasFrame)cover('');
 }
 function auth(code){
   if(socket){socket.onclose=null;socket.close()}
   $('join').disabled=true;badge('连接中');
   const ws=socket=new WebSocket('wss://'+location.host+'/screen');
   ws.binaryType='arraybuffer';
   ws.onopen=()=>ws.send(JSON.stringify(code?{code}:{session}));
   ws.onmessage=event=>{
    if(socket!==ws)return;
    if(typeof event.data!=='string'){
      if(!online)return;
      const b=new DataView(event.data);
      if(b.byteLength<8)return;
      const id=b.getUint32(1);
      if((b.getUint8(0)===77)!==(desired==='mmi')){ack(ws,id);return}
      if(next){ack(next.ws,next.id);lost++}
      next={data:event.data,id,token:resetAt,ws};render();return;
    }
    const m=JSON.parse(event.data);
    if(m.t==='paired'){
      online=true;attempt=0;remember(m.session);badge('已配对',true);
      pin.value='';$('login').hidden=true;$('connected').hidden=false;choose(desired);
      send('visible',!document.hidden);return
    }
    if(!online)return;
    if(m.t==='status')metrics(m);
    if(m.t==='refused')$('hint').textContent='车机暂未接受操作，请检查当前页面。';
   };
   ws.onclose=e=>{
     if(ws!==socket)return;
     online=false;clear();
     if(e.code===4003||e.code===4001){remember('');login(e.code===4003?'配对码无效、已用过或已到期。请在电脑按 F2 查看新码。':'已在其他页面登录。');return}
     if(session&&attempt<7){attempt++;cover('正在重新连接');badge('重连中');setTimeout(()=>{if(socket===ws&&session)auth('')},Math.min(5000,400*attempt));return}
     login('车机连接已断开。请检查无线网络和车机窗口后重连。')
   };
 }
 function ack(ws,id){if(ws.readyState===1&&ws===socket)ws.send(JSON.stringify({op:'ack',id}))}
 async function render(){
   if(drawing||!next)return;
   drawing=true;
   const job=next;next=null;
   let tex,url;
   try{
     const blob=new Blob([new Uint8Array(job.data,5)],{type:'image/jpeg'});
     if(window.createImageBitmap)tex=await createImageBitmap(blob);
     else{tex=new Image();tex.src=url=URL.createObjectURL(blob);await tex.decode()}
     if(job.token===resetAt&&online&&job.ws===socket){
       if(surface.width!==tex.width||surface.height!==tex.height){surface.width=tex.width;surface.height=tex.height}
       ctx.drawImage(tex,0,0);
       hasFrame=true;total++;frames++;
       if($('veil').textContent==='正在获取画面')cover('');
     }
   }catch{lost++}
   finally{if(tex&&tex.close)tex.close();if(url)URL.revokeObjectURL(url);ack(job.ws,job.id);drawing=false;if(next)render()}
 }
 setInterval(()=>{
   const t=performance.now();
   if(online&&!document.hidden){
    const fps=Math.min(60,Math.round(frames*1000/(t-second)));
    $('fps').textContent=hasFrame?(fps>1?fps+' 帧/秒':'画面静止'):'';
    if(socket.readyState===1)socket.send(JSON.stringify({op:'stats',fps,drawn:total,lost,width:surface.width,height:surface.height}));
   }
   second=t;frames=0;
 },1100);
 function point(e){
   const r=surface.getBoundingClientRect(),s=Math.min(r.width/1540,r.height/720);
   let x=(e.clientX-r.left-(r.width-1540*s)/2)/s,y=(e.clientY-r.top-(r.height-720*s)/2)/s;
   if(x<0||x>=1540||y<0||y>=720)return null;
   return [Math.floor(x),Math.floor(y)];
 }
 let start;
 surface.addEventListener('pointerdown',e=>{
   if(!ready||!e.isPrimary||e.button!==0)return;
   const p=point(e);if(!p)return;
   surface.setPointerCapture(e.pointerId);start={p,id:e.pointerId,t:performance.now()};
 });
 surface.addEventListener('pointerup',e=>{
   const a=start;start=null;const end=point(e);
   if(!ready||!a||a.id!==e.pointerId||!end||performance.now()-a.t>2000)return;
   if(Math.hypot(a.p[0]-end[0],a.p[1]-end[1])<32)send('tap',end);
   else send('drag',[...a.p,...end]);
 });
 surface.addEventListener('pointercancel',()=>start=null);
 surface.addEventListener('contextmenu',e=>e.preventDefault());
 $('pair').addEventListener('submit',e=>{e.preventDefault();if(/^\d{8}$/.test(pin.value))auth(pin.value)});
 on('home',()=>{if(ready)send('tap',[66,135])});
 on('back',()=>{if(ready)send('tap',[230,139])});
 on('mmi',()=>choose('mmi'));on('cluster',()=>choose('cluster'));
 on('logout',()=>{send('logout');remember('');online=false;login('已退出配对。再次连接请使用新码。')});
 on('full',async()=>{
    document.body.classList.add('wide');$('exit').hidden=false;
    try{if(box.requestFullscreen)await box.requestFullscreen()}catch{}
 });
 on('exit',leave);
 document.addEventListener('fullscreenchange',()=>{if(!document.fullscreenElement)leave()});
 document.addEventListener('visibilitychange',()=>{
    send('visible',!document.hidden);
    if(!document.hidden&&!online&&session&&(!socket||socket.readyState===3))auth('');
 });
 if(/^[A-Za-z0-9_-]{32}$/.test(seed))auth(seed);
 else if(session)auth('');
})();
