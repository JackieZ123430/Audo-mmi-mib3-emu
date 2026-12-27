"""Authenticated AU651 desktop adapter. Only loopback. No physical adapter or vehicle."""
import os,asyncio,json,time,ctypes as ct,struct,socket,contextlib,ipaddress
from pathlib import Path
from aiohttp import ClientSession,ClientTimeout,WSMsgType
from .someip import PROFILES,Link
HERE=Path(__file__).resolve().parent
BASE=HERE.parent/'.local'
FOLDER=Path(os.environ['MIB3_CLUSTER_DIR']).resolve() if os.environ.get('MIB3_CLUSTER_DIR') else None
PORT=8262
TARGET='127.0.0.1:'+str(PORT)
def local_pid():
    """Verify the portal's published PID owns its loopback socket before sending the pairing code."""
    size=ct.c_ulong(0)
    table=ct.WinDLL('iphlpapi').GetExtendedTcpTable
    table(None,ct.byref(size),False,socket.AF_INET,3,0)
    buffer=ct.create_string_buffer(size.value)
    if table(buffer,ct.byref(size),False,socket.AF_INET,3,0):return 0
    for n in range(struct.unpack_from('<I',buffer)[0]):
        state,ip,port,_,_,pid=struct.unpack_from('<6I',buffer,4+n*24)
        if state==2 and ip==0x0100007f and socket.ntohs(port&65535)==PORT:return pid
    return 0

def portal():
    if not FOLDER:raise ValueError('No instrument selected')
    s=json.loads((FOLDER/'service.json').read_text('utf-8-sig'))
    pid=local_pid()
    if not pid or pid!=s.get('pid') or not s.get('running'):raise ValueError('missing portal')
    pair=json.loads((FOLDER/'pairing.json').read_text('utf-8-sig'))
    return pid,pair['key']

class Cluster:
    def __init__(self,folder,log):
        self.log=log;self.conn=None;self.latest={};self.last=0
        self.frame=None;self.frame_id=0;self.paired=False;self.proof=''
        self.desired=False;self.request_at=0;self.none_seen=False;self.received=0
        self.peer=None;self.confirmed=0;self.failed=0
        self.bus=Link(self.state,self.set_profile,folder,log)
    async def start(self):
        self.guard=asyncio.Lock()
        await self.bus.start()
        self.task=asyncio.create_task(self.watch()) if FOLDER else None
    async def stop(self):
        if self.task:
            self.task.cancel()
            await asyncio.gather(self.task,return_exceptions=True)
        await self.bus.stop()
    def state(self):
        if not self.paired or time.monotonic()-self.last>3:return {}
        return dict(self.latest,paired=True)
    async def set_profile(self,mode):
        if type(mode)!=int or mode not in PROFILES:return False
        async with self.guard:
            if not self.state().get('on') or self.conn is None:return False
            initial=self.latest.get('mode')
            counter=self.received
            try:
                await self.conn.send_json(dict(op='mode',v=mode))
                # A positive application reply is sent only after a later status update
                # from the paired desktop reports the requested mode.
                for _ in range(96):
                    await asyncio.sleep(.02)
                    if self.received>counter and self.state().get('mode')==mode:
                        self.confirmed+=1;self.log('AU651 MODE CONFIRMED',initial,'->',mode,'state',self.received)
                        return True
            except (ConnectionError,OSError,RuntimeError):pass
            self.failed+=1;self.log('AU651 MODE NOT CONFIRMED',initial,'->',mode)
            return False
    async def watch(self):
        async with ClientSession(trust_env=False,timeout=ClientTimeout(total=5)) as http:
            while True:
                try:
                    await self.attach(http)
                except (Exception,) as err:
                    if not self.none_seen:self.log('AU651 unavailable',type(err).__name__);self.none_seen=True
                finally:
                    self.conn=None;self.paired=False;self.frame=None;self.last=0;self.latest={}
                    self.bus.publish()
                await asyncio.sleep(4)
    async def attach(self,http):
        pid,credential=portal()
        async with http.ws_connect('ws://'+TARGET+'/connect',origin='http://'+TARGET,compress=0,max_msg_size=4*1024*1024,heartbeat=9)as ws:
            if ws._response.url.host!='127.0.0.1' or ws._response.url.port!=PORT or pid!=local_pid():
                raise ValueError('unexpected destination')
            await ws.send_json({'hello':credential,'version':2});del credential
            await ws.send_json({'op':'proof'})
            await ws.send_json({'op':'fps','v':24})
            welcome=False;self.proof='';self.conn=ws
            sent=0;ack=0
            while not ws.closed:
                now=time.monotonic()
                if self.desired and sent!=ack:
                    await ws.send_json({'op':'ack'});ack=sent
                m=await ws.receive(timeout=3.5)
                if m.type==WSMsgType.BINARY:
                    if m.data.startswith(b'\xff\xd8') and len(m.data)<1800000:
                        self.frame_id+=1;self.frame=m.data;sent+=1
                    continue
                if m.type!=WSMsgType.TEXT:break
                obj=m.json();t=obj.get('t')
                if t=='welcome':
                    welcome=obj.get('version')==2 and obj.get('source')=='固件直连'
                    if not welcome:raise ValueError('wrong cluster implementation')
                elif t=='check':
                    if obj.get('version')!='0262' or not welcome:raise ValueError('wrong revision')
                    self.paired=True;self.proof='0262';self.none_seen=False
                    self.log('AU651 PAIRED','loopback',pid,'version',self.proof,'direct',welcome)
                    self.bus.publish()
                elif t=='state' and welcome:
                    self.latest={k:obj.get(k) for k in ('mode','layout','speed','rpm','received','gear','pos','on','engine','ignition','air','range','power')}
                    self.last=time.monotonic();self.received+=1
                    if self.paired:self.bus.publish()
    async def video(self,visible):
        self.desired=bool(visible)
        if self.paired and self.desired and self.conn:
            with contextlib.suppress(OSError,RuntimeError):await self.conn.send_json({'op':'ack'})
