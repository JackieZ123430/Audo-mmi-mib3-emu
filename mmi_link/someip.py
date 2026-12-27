"""Static, loopback-only SOME/IP peer for our lab. No OEM service ID is assumed."""
import asyncio,struct,time,hashlib,ssl
from .identity import service_pair

HEADER=struct.Struct('!HHIHHBBBB')
# sequence, flags, mode, layout, selector, drive position, gear, actual speed 0.1 km/h,
# rpm, ambient temperature x2 and remaining range in km.
STATE=struct.Struct('!IBBBBBbHHhH')
SERVICE=0x6d33
GET,SET_PROFILE,EVENT=1,2,0x8001
REQUEST,NOTIFY,RESPONSE,ERROR=0,2,0x80,0x81
CLIENT=0x4101
MODES={1:'舒适',2:'自动',3:'动态',4:'全路况',5:'节能',6:'越野',7:'个性化'}
PROFILES=frozenset(MODES)
SEDAN=frozenset((1,2,3,5,7))
def supported(model,mode):
    return type(mode)==int and mode in (PROFILES if model=='53600' else SEDAN)
def message(method,session,data=b'',kind=REQUEST,code=0):
    assert 0<len(data)+8<=256
    return HEADER.pack(SERVICE,method,len(data)+8,0 if kind==NOTIFY else CLIENT,session,1,1,kind,code)+data

async def receive(reader):
    first=await reader.readexactly(16)
    service,method,size,client,session,protocol,version,kind,code=HEADER.unpack(first)
    if service!=SERVICE or protocol!=1 or version!=1 or not 8<=size<=256 or session==0 or client!=(0 if kind==NOTIFY else CLIENT):
        raise ValueError('invalid SOME/IP header')
    p=await reader.readexactly(size-8)
    return method,session,kind,code,p,first+p

def advance(n):return (n%65535)+1
def pack(n,state):
    r=state.get('received') or {}
    def quant(v,maxv=65535,low=0):return min(maxv,max(low,round(float(v or 0))))
    flags=sum(1<<i for i,x in enumerate(('paired','on','ignition','engine')) if state.get(x))
    if r:flags|=16
    return STATE.pack(n,flags,quant(state.get('mode'),7),quant(state.get('layout'),6),
        quant(state.get('power'),3),quant(r.get('pos',state.get('pos')),255),
        quant(r.get('gear',state.get('gear')),127,-128),
        quant(float(r.get('speed',state.get('speed')) or 0)*10),
        quant(r.get('rpm',state.get('rpm'))),
        quant(float(state.get('air') or 0)*2,32767,-32768),quant(state.get('range')))
def unpack(data):
    seq,flags,mode,lay,power,pos,gear,kph,rpm,temp,distance=STATE.unpack(data)
    return dict(seq=seq,paired=bool(flags&1),on=bool(flags&2),ignition=bool(flags&4),engine=bool(flags&8),
        readback=bool(flags&16),mode=mode,name=MODES.get(mode,'离线'),layout=lay,power=power,pos=pos,gear=gear,
        speed=kph/10,rpm=rpm,air=temp/2,range=distance)

class Link:
    """Static endpoints. Both peers use short-lived certificates scoped to this process."""
    def __init__(self,provider,caller,folder,log):
        self.provider,self.caller,self.folder,self.log=provider,caller,folder,log
        self.states=0;self.sends=0;self.replies=0
        self.state={};self.connected=False
        self.client=None;self.peer=None;self.pending={}
        self.n=0;self.m=0;self.seqn=0
        self.server_ctx,self.client_ctx=service_pair(folder)
    async def start(self):
        self.listener=await asyncio.start_server(self.serve,'127.0.0.1',0,
            ssl=self.server_ctx,ssl_handshake_timeout=3,limit=1024)
        self.port=self.listener.sockets[0].getsockname()[1]
        self.task=asyncio.create_task(self.connect())
    async def stop(self):
        self.listener.close()
        self.task.cancel();await asyncio.gather(self.task,return_exceptions=True)
        if self.peer:self.peer.close()
        self.listener.close_clients()
        try:await asyncio.wait_for(self.listener.wait_closed(),1.5)
        except TimeoutError:self.listener.abort_clients()
    def snapshot(self):
        self.seqn=(self.seqn+1)&0xffffffff
        return pack(self.seqn,self.provider())
    def publish(self):
        if self.peer and not self.peer.is_closing() and self.peer.transport.get_write_buffer_size()<16384:
            self.m=advance(self.m)
            msg=message(EVENT,self.m,self.snapshot(),NOTIFY)
            self.peer.write(msg)
            if self.m==1:self.log('SOME/IP EVENT',msg.hex())
    async def serve(self,reader,writer):
        if self.peer or not writer.get_extra_info('peercert'):
            writer.close();return
        try:
            while True:
                method,session,kind,code,data,raw=await receive(reader)
                if kind!=REQUEST or code!=0:break
                error=0;out=b''
                if method==GET and not data:
                    self.peer=writer;out=self.snapshot()
                elif method==SET_PROFILE and self.peer==writer and len(data)==1 and data[0] in PROFILES:
                    self.log('SOME/IP REQUEST',raw.hex())
                    ok=await self.caller(data[0])
                    if ok:out=data
                    else:error=4
                else:error=3
                resp=message(method,session,out,ERROR if error else RESPONSE,error)
                writer.write(resp);await writer.drain()
        except (ConnectionError,asyncio.IncompleteReadError,ValueError,ssl.SSLError):pass
        finally:
            if writer==self.peer:self.peer=None
            writer.close()
    async def connect(self):
        while True:
            try:
                reader,self.client=await asyncio.open_connection('127.0.0.1',self.port,ssl=self.client_ctx,
                    server_hostname='127.0.0.1',ssl_handshake_timeout=3,limit=1024)
                so=self.client.get_extra_info('ssl_object')
                self.log('SOME/IP mTLS','127.0.0.1',self.port,so.version(),'required',self.server_ctx.verify_mode.name)
                self.n=advance(self.n);initial=self.n
                packet=message(GET,initial)
                self.client.write(packet);await self.client.drain()
                self.log('SOME/IP GET',packet.hex())
                while True:
                    method,session,kind,code,data,raw=await receive(reader)
                    if method==GET and kind==RESPONSE and session==initial and code==0:
                        self.log('SOME/IP RETURN',raw.hex())
                        self.connected=True
                    elif method==SET_PROFILE and kind in (RESPONSE,ERROR):
                        self.replies+=1
                        self.log('SOME/IP ACK',raw.hex())
                        future=self.pending.pop(session,None)
                        if future and not future.done():future.set_result(data[0] if not code and len(data)==1 else 0)
                        continue
                    elif method!=EVENT or kind!=NOTIFY or code or not self.connected:break
                    self.state=unpack(data);self.states+=1
            except (OSError,asyncio.IncompleteReadError,ValueError,struct.error) as err:
                self.log('SOME/IP disconnected',type(err).__name__)
            finally:
                self.connected=False;self.state={}
                if self.client:self.client.close()
                for fut in self.pending.values():
                    if not fut.done():fut.set_result(0)
                self.pending.clear()
            await asyncio.sleep(1)
    async def drive(self,value):
        if type(value)!=int or value not in PROFILES or not self.connected or not self.state.get('paired') or not self.state.get('on'):return False
        self.n=advance(self.n);ident=self.n
        future=asyncio.get_running_loop().create_future();self.pending[ident]=future
        self.sends+=1
        try:
            self.client.write(message(SET_PROFILE,ident,bytes([value])))
            await self.client.drain()
            return (await asyncio.wait_for(future,2.6))==value
        except (OSError,TimeoutError,ConnectionError):return False
        finally:self.pending.pop(ident,None)
