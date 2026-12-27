"""Single, paired mobile viewport and local interop for the MPR3 front end."""
from __future__ import annotations
from pathlib import Path
from collections import defaultdict,deque
import asyncio,threading,queue,contextlib,ipaddress,json,secrets,time,os,socket,winreg
from aiohttp import web,WSMsgType
from .cluster import Cluster,BASE
from .identity import lan_cert
from .someip import supported
ASSETS=Path(__file__).resolve().parent
WORK=BASE/'link'
PORT=8743
clock=time.monotonic
def wlan():
    # Opt in to one specific interface. No automatic server on a new network.
    preferred=os.environ.get('MIB3_LAN','').strip()
    if not preferred:return None
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r'SYSTEM\CurrentControlSet\Services\Tcpip\Parameters\Interfaces') as r:
        for n in range(winreg.QueryInfoKey(r)[0]):
            try:
                with winreg.OpenKey(r,winreg.EnumKey(r,n)) as x:
                    host=winreg.QueryValueEx(x,'DhcpIPAddress')[0]
                    mask=winreg.QueryValueEx(x,'DhcpSubnetMask')[0]
                    net=ipaddress.ip_interface(host+'/'+mask)
                    if str(net)!=preferred or not 24<=net.network.prefixlen<=30:continue
                    if not any(net.ip in ipaddress.ip_network(t) for t in ['172.16.0.0/12','192.168.0.0/16','10.0.0.0/8']):continue
                    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as s:s.bind((host,0))
                    return net
            except (OSError,ValueError,KeyError):pass
    return None

def same(val,expected):
    return bool(type(val)==str and val and val.isascii() and len(val)<=96 and expected and secrets.compare_digest(val,expected))
class Access:
    def __init__(self):
        self.lock=threading.RLock();self.version=0;self.reset()
    def reset(self):
        with self.lock:
            self.version+=1
            self.session='';self.until=0;self.open()
    def open(self):
        with self.lock:
            self.token=secrets.token_urlsafe(24);self.pin=f'{secrets.randbelow(100000000):08d}'
            self.expires=clock()+300
            self.fails=defaultdict(deque)
    def card(self):
        with self.lock:return self.token,self.pin,max(0,int(self.expires-clock()))
    def verify(self,addr,message):
        with self.lock:
            now=clock()
            if not isinstance(message,dict):return None
            if now<self.until and same(message.get('session'),self.session):return (self.version,self.session)
            q=self.fails[addr]
            while q and now-q[0]>60:q.popleft()
            code=message.get('code')
            tokenok=same(code,self.token)
            if (not tokenok and len(q)>=5) or now>=self.expires or (not tokenok and not same(code,self.pin)):
                if len(q)<5:q.append(now)
                return None
            self.token=self.pin='';self.expires=0
            self.version+=1;self.session=secrets.token_urlsafe(32);self.until=now+8*3600
            return (self.version,self.session)
    def valid(self,version):
        with self.lock:return version==self.version and clock()<self.until
class Gateway:
    def __init__(self,model,log,port=PORT,folder=WORK):
        self.log=log;self.model=model;self.folder=folder;self.port=port
        self.folder.mkdir(exist_ok=True,parents=True)
        self.booted=threading.Event();self.closed=threading.Event()
        self.access=Access();self.mobile=None;self.cluster=None
        self.phone=False;self.watching=False;self.source='mmi';self.mobile_name=''
        self.state={};self.text='';self.net=None;self.url='';self.fingerprint='';self.error=''
        self.input=queue.Queue(60);self.commands=queue.Queue(6)
        self.need_frame=threading.Event();self.frame=(0,None);self.sequence=0
        self.frames=0;self.touches=0;self.status={'ready':False,'route':'','fps':0};self.connected_at=0
        self.live=False;self.authenticated=0;self.untrusted=0;self.displayed=0;self.report={}
        self.epoch=0;self.reject=0;self.active_mode=0;self.running=True
        self.fresh=False;self.last_touch=0;self.online=False;self.info={}
        self.sample_times=deque(maxlen=1200);self.session_stream=0;self.last_state=0;self.remote_active=False
        self.lan_visits=0;self.lan_auth=0;self.lan_acks=0;self.lan_touches=0
        self.last_open=0;self.last_success=0;self.first_frame=False
        self.send_rtt=0;self.reload=0;self.mobile_name=''
    def start(self):
        self.thread=threading.Thread(target=self.worker,name='MMI-local',daemon=True);self.thread.start()
    def worker(self):
        try:asyncio.run(self.main(),loop_factory=asyncio.SelectorEventLoop)
        except Exception as ex:
            self.error='连接服务启动失败    '+type(ex).__name__
            self.log('GATEWAY failure',repr(ex)[:150]);self.booted.set()
    def stop(self):
        self.closed.set();self.access.reset()
        if hasattr(self,'thread'):self.thread.join(3)
    def report_status(self):
        return dict(car=self.model,ready=self.status.get('ready'),route=self.status.get('route'),fps=self.status.get('fps'),revision=self.reload,
                    someip=self.online,cluster=self.state,source=self.source,frames=self.frames)
    def mode(self,value):
        if supported(self.model,value):
            try:self.commands.put_nowait((self.model,self.reload,value))
            except queue.Full:self.log('Profile queue full')
    def submit(self,jpeg):
        self.sequence=(self.sequence+1)&0xffffffff;self.frame=self.sequence,jpeg
    def revoke(self):
        self.access.reset()
        self.need_frame.clear()
        self.log('PHONE access revoked locally')
    @web.middleware
    async def guard(self,request,handler):
        try:peer=ipaddress.ip_address(request.remote or '')
        except ValueError:raise web.HTTPForbidden()
        if self.net is None or peer not in self.net.network or request.host!=self.host or not request.secure:
            raise web.HTTPForbidden()
        if request.method!='GET' or request.query_string:raise web.HTTPForbidden()
        if request.headers.get('Origin',self.url)!=self.url:raise web.HTTPForbidden()
        res=await handler(request)
        if not res.prepared:
            res.headers.update({'Cache-Control':'no-store','Referrer-Policy':'no-referrer',
                'X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Cross-Origin-Resource-Policy':'same-origin',
                'Permissions-Policy':'microphone=(), camera=(), geolocation=(), usb=()',
                'Content-Security-Policy':"default-src 'none'; style-src 'self'; script-src 'self'; connect-src wss://"+self.host+"; img-src 'self' blob: data:; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"})
        return res
    async def page(self,request):
        name,mime={'/':('phone.html','text/html'),'/mmi.css':('mmi.css','text/css'),'/mmi.js':('mmi.js','text/javascript')}[request.path]
        if name=='phone.html' and request.remote!=str(self.net.ip):
            self.lan_visits+=1;self.last_open=clock()
            self.log('LAN browser opened',self.lan_visits)
        return web.Response(body=(ASSETS/name).read_bytes(),content_type=mime,charset='utf-8')
    async def listen(self):
        self.net=wlan()
        if not self.net:
            self.error='局域网未启用或 MIB3_LAN 地址与当前网卡不匹配';return
        host=str(self.net.ip)
        sslctx,self.fingerprint=lan_cert(host,self.folder)
        self.host=host+':'+str(self.port)
        anchor=self.folder/('lan-root-'+host+'.cer')
        leaf=self.folder/('lan-host-'+host+'.cer')
        self.anchor_sha=__import__('hashlib').sha256(anchor.read_bytes()).hexdigest().upper()
        if self.port==PORT:
            for path,name in ((anchor,'MMI-局域网根证书.cer'),(leaf,'MMI-局域网公钥证书.cer')):
                dest=BASE/name
                if not dest.exists() or dest.read_bytes()!=path.read_bytes():dest.write_bytes(path.read_bytes())
        self.log('Local CA SHA256',self.anchor_sha)
        app=web.Application(middlewares=[self.guard],client_max_size=3072)
        for path in ('/','/mmi.css','/mmi.js'):app.router.add_get(path,self.page,allow_head=False)
        app.router.add_get('/screen',self.screen,allow_head=False)
        self.runner=web.AppRunner(app,access_log=None,shutdown_timeout=.45)
        await self.runner.setup()
        await web.TCPSite(self.runner,host,self.port,ssl_context=sslctx,backlog=12).start()
        self.url='https://'+self.host
        self.log('LAN TLS',str(self.net),self.port,'SHA256',self.fingerprint)
    async def drive(self):
        while True:
            try:model,generation,v=self.commands.get_nowait()
            except queue.Empty:
                await asyncio.sleep(.018);continue
            if model!=self.model or generation!=self.reload or not supported(model,v):continue
            if not self.cluster.bus.connected or not self.cluster.bus.state.get('paired'):
                self.log('OFFLINE PROFILE',v);continue
            self.active_mode=v
            try:
                if await self.cluster.bus.drive(v):
                    self.log('DRIVE applied',v)
                else:
                    self.log('DRIVE not confirmed',v);self.reject+=1
            finally:self.active_mode=0
    async def main(self):
        self.pending=0
        self.cluster=Cluster(self.folder,self.log)
        await self.cluster.start()
        try:
            try:await self.listen()
            except Exception as ex:
                self.error='手机服务未启动    '+type(ex).__name__
                self.log('LAN error',type(ex).__name__,getattr(ex,'winerror',None))
            self.booted.set()
            handler=asyncio.create_task(self.drive())
            while not self.closed.is_set():
                c=self.cluster
                self.online=c.bus.connected
                self.state=c.bus.state.copy() if clock()-c.last<3.2 and c.paired else {}
                self.live=bool(c.bus.connected and self.state.get('paired'))
                if self.phone and self.mobile and not self.access.valid(self.epoch):
                    await self.mobile.close(code=4003)
                self.info=dict(someip_port=c.bus.port,state_count=c.received,messages=c.bus.states,sets=c.bus.sends,replies=c.bus.replies,
                            confirmed=c.confirmed,failed=c.failed,portal=c.proof,auth=self.authenticated,denied=self.untrusted,
                            frames=self.frames,remote=self.phone,touches=self.touches,reported=self.report,
                            ack=self.displayed,source_kind=self.mobile_name,ack_ms=round(self.send_rtt*1000,1),
                            lan=dict(pages=self.lan_visits,paired=self.lan_auth,acks=self.lan_acks,touches=self.lan_touches))
                await asyncio.sleep(.025)
        finally:
            if self.mobile:await self.mobile.close(code=1001)
            if hasattr(self,'runner'):await self.runner.cleanup()
            if 'handler' in locals():handler.cancel();await asyncio.gather(handler,return_exceptions=True)
            await self.cluster.stop()
            self.log('GATEWAY closed',self.info)


    async def screen(self,request):
        if request.headers.get('Origin')!=self.url or self.pending>=5:raise web.HTTPForbidden()
        ws=web.WebSocketResponse(heartbeat=12,max_msg_size=1536,timeout=.5,compress=False)
        await ws.prepare(request)
        self.pending+=1
        try:
            hello=await ws.receive_json(timeout=4)
            identity=self.access.verify(request.remote,hello)
        except (ValueError,TypeError,TimeoutError,ConnectionError):identity=None
        finally:self.pending-=1
        if not identity:
            self.untrusted+=1;self.log('PHONE pairing refused',self.untrusted)
            await ws.close(code=4003,message=b'pairing');return ws
        if self.mobile is not None:await self.mobile.close(code=4001,message=b'replaced')
        epoch,new_session=identity
        if not self.access.valid(epoch):
            await ws.close(code=4003);return ws
        remote=request.remote!=str(self.net.ip)
        self.mobile_name='LAN' if remote else 'desktop'
        self.report={};self.first_frame=False;self.send_rtt=0;self.last_success=clock()
        if remote:self.lan_auth+=1
        self.epoch=epoch;self.mobile=ws;self.phone=True;self.watching=True;self.source='mmi';self.connected_at=clock()
        self.authenticated+=1;self.log('PHONE paired',self.authenticated,self.mobile_name)
        self.session_stream+=1;serial=self.session_stream
        ctrl=dict(sent={},last_ack=0)
        await ws.send_json({'t':'paired','session':new_session,'duration':max(1,int(self.access.until-clock()))})
        sender=asyncio.create_task(self.transmit(ws,epoch,ctrl))
        at=clock();count=0
        try:
            async for msg in ws:
                if self.mobile is not ws or msg.type!=WSMsgType.TEXT or not self.access.valid(epoch):break
                now=clock()
                if now-at>=1:at=now;count=0
                count+=1
                if count>180:await ws.close(code=1008);break
                try:
                    obj=msg.json()
                    if type(obj)!=dict:raise ValueError()
                    key=obj.get('op')
                    if key=='ack':
                        n=obj.get('id')
                        if type(n)!=int:raise ValueError()
                        if n in ctrl['sent']:
                            rtt=now-ctrl['sent'].pop(n)
                            self.send_rtt=rtt if not self.send_rtt else self.send_rtt*.85+rtt*.15
                            self.displayed+=1;self.sample_times.append(round(now,5));ctrl['last_ack']=now
                            if remote:self.lan_acks+=1
                            if not self.first_frame:
                                self.first_frame=True;self.log('PHONE first frame ACK',self.mobile_name,round(rtt*1000,1),'ms')
                        continue
                    if key=='screen':
                        which=obj.get('v')
                        if which not in ('mmi','cluster'):raise ValueError()
                        self.source=which;self.fresh=True;ctrl['sent'].clear()
                        await self.cluster.video(which=='cluster' and self.watching)
                        continue
                    if key=='visible' and type(obj.get('v'))==bool:
                        self.watching=obj['v'];self.fresh=True;ctrl['sent'].clear()
                        await self.cluster.video(self.watching and self.source=='cluster');continue
                    if key=='stats':
                        self.report={k:v for k,v in obj.items() if k in ('fps','width','height','drawn','lost') and type(v) in (int,float) and 0<=v<=10000000}
                        continue
                    if key=='logout':
                        self.revoke();await ws.close(code=4003);break
                    if key=='ping':await ws.send_json({'t':'pong'});continue
                    if not self.watching or self.source!='mmi' or not self.status.get('ready'):raise ValueError()
                    if key in ('tap','drag'):
                        points=obj.get('v',[])
                        if type(points)!=list or len(points)!=(2 if key=='tap' else 4):raise ValueError()
                        for index,value in enumerate(points):
                            if type(value)!=int or not 0<=value<(720 if index%2 else 1540):raise ValueError()
                        if now-self.last_touch<.055:continue
                        self.input.put_nowait((epoch,serial,self.reload,now,key,points))
                        self.last_touch=now;self.touches+=1
                        if remote:
                            self.lan_touches+=1
                            if self.lan_touches==1:self.log('LAN browser first input',key)
                    else:raise ValueError()
                except (ValueError,TypeError,queue.Full):
                    await ws.send_json({'t':'refused'})
        except (ConnectionError,TimeoutError,OSError):pass
        finally:
            sender.cancel();await asyncio.gather(sender,return_exceptions=True)
            if self.mobile is ws:
                self.phone=False;self.watching=False;self.mobile=None;self.need_frame.clear()
                await self.cluster.video(False)
                self.log('PHONE released',self.frames,self.touches)
                if self.mobile is None:self.mobile_name='';self.first_frame=False
        return ws
    async def transmit(self,ws,epoch,ctrl):
        last=None;last_push=0.;last_status=0.;last_image=0;number=0
        self.fresh=True
        try:
            while not ws.closed and self.mobile is ws and self.access.valid(epoch):
                now=clock()
                if now-last_status>=.2:
                    await asyncio.wait_for(ws.send_json(dict(t='status',**self.report_status())),2.5)
                    last_status=now
                if ctrl['sent'] and now-min(ctrl['sent'].values())>3:
                    ctrl['sent'].clear();self.fresh=True
                if self.watching and len(ctrl['sent'])<2:
                    if self.source=='mmi':
                        if now-last_push>=.006:
                            self.need_frame.set()
                        seq,data=self.frame
                    else:seq,data=self.cluster.frame_id,self.cluster.frame
                    if data and (self.fresh or last!=(seq,self.source) or now-last_image>1.4):
                        number=(number+1)&0xffffffff
                        header=(b'M' if self.source=='mmi' else b'C')+number.to_bytes(4,'big')
                        ctrl['sent'][number]=now
                        await asyncio.wait_for(ws.send_bytes(header+data),2)
                        self.frames+=1
                        last_push=last_image=now;last=seq,self.source;self.fresh=False
                await asyncio.sleep(.004 if self.watching else .1)
        except (ConnectionError,OSError,TimeoutError):
            with contextlib.suppress(Exception):await ws.close(code=1013)
