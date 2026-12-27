from pathlib import Path
import os,sys,time,json,hashlib,re,urllib.parse,gzip,mimetypes,html,traceback,atexit
os.environ['QTWEBENGINE_CHROMIUM_FLAGS']='--disable-background-networking --no-pings --disable-sync --no-proxy-server --disable-features=MediaRouter,AutofillServerCommunication --disable-extensions --force-device-scale-factor=1 --host-resolver-rules="MAP * ~NOTFOUND"'
os.environ['QT_SCALE_FACTOR']='1'
from PySide6.QtCore import QUrl,QBuffer,QByteArray,QIODevice,QTimer,QPoint,QEvent,Qt
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QColor
from PySide6.QtWebEngineCore import QWebEngineUrlScheme,QWebEngineUrlSchemeHandler,QWebEngineUrlRequestJob,QWebEngineUrlRequestInterceptor,QWebEngineProfile,QWebEnginePage,QWebEngineSettings,QWebEngineScript
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtTest import QTest

import argparse
from PySide6.QtWidgets import QWidget,QLabel
from PySide6.QtGui import QKeySequence,QShortcut
out=Path(__file__).resolve().parent
from preflight import resolve_assets
try:
 files=resolve_assets()
except ValueError as exc:
 print(str(exc),file=sys.stderr)
 sys.exit(2)
p=out/'.local'/'hmi'
(out/'.local'/'media').mkdir(exist_ok=True,parents=True)
appdir=files/'opt/hmi/ui/app'
resources=files/'ui'
parser=argparse.ArgumentParser()
parser.add_argument('--car',choices=('58100','53600'),default='58100')
parser.add_argument('--test',action='store_true')
args=parser.parse_args()
car=args.car
models={'58100':'A6 C8','53600':'Q7 4M'}
d=p/('validate-'+car if args.test else 'connected-'+car)
d.mkdir(exist_ok=True,parents=True)
from mmi_link.panel import Desk
from mmi_link.audio import Media, library
from PySide6.QtWidgets import QFileDialog,QMessageBox
from PySide6.QtNetwork import QLocalServer,QLocalSocket
t0=time.monotonic()
logfile=(d/'web.log').open('a',encoding='utf8',errors='backslashreplace')
def log(*parts):
 print(f'{time.monotonic()-t0:.3f}',*parts,file=logfile,flush=True)
class NoNetwork(QWebEngineUrlRequestInterceptor):
 def interceptRequest(self,info):
  url=info.requestUrl()
  if url.scheme() in ('data','blob','about')or (url.scheme()=='mmilab' and url.host()=='app'):return
  if not getattr(self,'noted',False):log('BLOCK',url.scheme(),url.host(),url.port());self.noted=True
  info.block(True)
class Assets(QWebEngineUrlSchemeHandler):
 def requestStarted(self,job):
  u=job.requestUrl();key=urllib.parse.unquote(u.path()).lstrip('/')or 'index.html'
  if not key or any(s in ('..','.')or ':' in s or '\\' in s for s in key.split('/')) or u.host()!='app':
   job.fail(QWebEngineUrlRequestJob.Error.RequestDenied);return
  home=resources if key.split('/')[0]in ('i18n','decorators','esel','icons') else appdir
  f=home/key
  if not f.resolve().is_relative_to(home.resolve()):
   job.fail(QWebEngineUrlRequestJob.Error.RequestDenied);return
  if not f.is_file()and str(f).endswith('.json')and Path(str(f)+'.gz').is_file():f=Path(str(f)+'.gz')
  if not f.is_file():
   log('MISS',key);job.fail(QWebEngineUrlRequestJob.Error.UrlNotFound);return
  try:
   body=f.read_bytes();mime={'.js':'text/javascript','.otf':'font/otf','.ttf':'font/ttf','.css':'text/css','.json':'application/json','.webp':'image/webp','.webm':'video/webm','.iaa':'application/octet-stream','.svg':'image/svg+xml','.png':'image/png','.html':'text/html'}.get(f.suffix,'application/octet-stream')
   if f.suffix=='.gz'and not key.endswith('.gz'):
    body=gzip.decompress(body);mime='application/json'
   log('GET',key,len(body))
   buf=QBuffer(job);buf.setData(QByteArray(body));buf.open(QIODevice.ReadOnly)
   job.reply(mime.encode(),buf)
  except Exception as e:log('exception',str(e));job.fail(QWebEngineUrlRequestJob.Error.RequestFailed)
class Page(QWebEnginePage):
 def javaScriptConsoleMessage(self,l,msg,line,src):
  if 'UNCAUGHT' in msg:log('JS',l.name,'exception',line)
 def acceptNavigationRequest(self,url,kind,main):
  return url.scheme()=='mmilab' and url.host()=='app'
def js(src,name='lab'):
 q=QWebEngineScript()
 q.setName(name);q.setWorldId(QWebEngineScript.MainWorld)
 q.setInjectionPoint(QWebEngineScript.DocumentCreation)
 q.setRunsOnSubFrames(False);q.setSourceCode(src);page.scripts().insert(q)
def evaljs(src,cb=None):
 if cb is not None:page.runJavaScript(src,cb)
 else:page.runJavaScript(src)
scheme=QWebEngineUrlScheme(b'mmilab')
scheme.setSyntax(QWebEngineUrlScheme.Syntax.HostAndPort);scheme.setDefaultPort(80)
Flag=QWebEngineUrlScheme.Flag
scheme.setFlags(Flag.SecureScheme|Flag.CorsEnabled|Flag.FetchApiAllowed)
QWebEngineUrlScheme.registerScheme(scheme)
app=QApplication([]);app.setApplicationName('MPR3 Lab')
server=QLocalServer(app)
instance='MIB3-Bench-'+hashlib.sha256(str(out).encode()).hexdigest()[:20]
if not args.test:
 server.setSocketOptions(QLocalServer.UserAccessOption)
 def focus_running():
  contact=QLocalSocket();contact.connectToServer(instance)
  if not contact.waitForConnected(250):return False
  contact.write(car.encode('ascii'));contact.flush();contact.waitForBytesWritten(180);contact.disconnectFromServer()
  return True
 if focus_running():sys.exit(0)
 if not server.listen(instance):
  if focus_running():sys.exit(0)
  raise SystemExit('MMI already open')
profile=QWebEngineProfile(app)
profile.setHttpCacheType(QWebEngineProfile.HttpCacheType.MemoryHttpCache)
guard=NoNetwork(profile);assets=Assets(profile)
profile.setUrlRequestInterceptor(guard)
profile.installUrlSchemeHandler(b'mmilab',assets)

profile.downloadRequested.connect(lambda request:request.cancel())
log('START',car,models[car],os.getpid(),'private',profile.isOffTheRecord())
class Window(QWidget):
 def resizeEvent(self,e):
  super().resizeEvent(e)
  if hasattr(self,'panel'):
   pad=self.desk.height() if hasattr(self,'desk') else 44
   n=max(1,min(self.width()//77,(self.height()-pad)//36))
   w,h=77*n,36*n
   self.panel.setGeometry((self.width()-w)//2,(self.height()-pad-h)//2,w,h)
   self.panel.setZoomFactor(n/20)
   self.cover.setGeometry(0,0,self.width(),self.height()-pad)
   if hasattr(self,'desk'):self.desk.resize()
 def key(self,key,fn):
  sc=QShortcut(QKeySequence(key),self);sc.activated.connect(fn)
window=Window();window.setMinimumSize(616,332)
window.setStyleSheet('QWidget { background: black; }')
window.setWindowTitle('Audi MMI   ·   '+models[car]+'   |   MPR3 P3695   本机模拟     ·     F2 手机     F6 车型     F7 媒体目录')
view=QWebEngineView(window);window.panel=view
view.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
page=Page(profile,view);view.setPage(page);page.setBackgroundColor(QColor('black'))
window.cover=QLabel(window)
window.cover.setAlignment(Qt.AlignCenter)
window.cover.setStyleSheet('background: #080b0e;color: #e8edf0; font: 17px "Microsoft YaHei UI"')
window.cover.setText('Audi  MMI    /    '+models[car]+'     ·     正在载入本地车机程序')
window.cover.raise_()
setting=QWebEngineSettings.WebAttribute
for attr in ('JavascriptCanOpenWindows','JavascriptCanAccessClipboard','LocalContentCanAccessRemoteUrls','LocalContentCanAccessFileUrls','AllowRunningInsecureContent','FullScreenSupportEnabled','ScreenCaptureEnabled','HyperlinkAuditingEnabled','DnsPrefetchEnabled','NavigateOnDropEnabled'):
 if hasattr(setting,attr):page.settings().setAttribute(getattr(setting,attr),False)
page.permissionRequested.connect(lambda permission:permission.deny())
page.loadFinished.connect(lambda success:log('LOAD',success))
page.urlChanged.connect(lambda url:log('ROUTE',url.path(),url.fragment()))
def failure(reason):
 timer.stop();desk.halt()
 if args.test:app.exit(2)
 log('FAILED',reason);window.setWindowOpacity(1.0)
 window.cover.setText('MMI 启动未完成    ·    '+reason+'    ·    按 F5 重新载入')
 window.cover.show();window.cover.raise_()
page.renderProcessTerminated.connect(lambda code,n:failure('渲染进程已退出 '+str(n)))
a=app.primaryScreen().availableGeometry()
n=max(8,min(20,int(a.width()*.86/77),int(a.height()*.86/36)))
desk=Desk(window,view,page,car,log,d,8744 if args.test else 8743)
window.desk=desk
window.resize(n*77,n*36+44)
if args.test:window.setAttribute(Qt.WA_DontShowOnScreen,True)
window.show()
audio=Media(page,log,args.test)
def adapt():
 page.scripts().clear()
 source=(out/'mmi_link/adapter.js').read_text(encoding='utf8')
 local=(out/'mmi_link/services.js').read_text(encoding='utf8')
 anchor=" }},[['labOptions'"
 if source.count(anchor)!=1:raise RuntimeError('missing local services slot')
 source=source.replace(anchor,local+'\n'+anchor)
 js(audio.prepare(car,d)+'\n'+source.replace("'58100'","'"+car+"'"),'local-data')
readiness="""(()=>{
  const el=document.querySelector('au3-home-screen');
  const node=el&&window.ng?.probe(el);
  const h=node?.componentInstance;
  const count=h?.tiles?.length??0;
  const imageCount=[...document.images].filter(i=>i.src.includes('/W523_Homescreen/')&&i.complete&&i.naturalWidth>0).length;
  if(count>=8&&h?.tileGrid?.activePage===0&&!window.localGridOpened){
     window.localGridOpened=true;
     node.injector.get(ng.coreTokens.NgZone).run(()=>h.tileGrid.moveToPage(1));
  }
  return JSON.stringify({hash:location.hash,model:window.debuggingService?.car?.getCarVariant?.(),tiles:count,
     first:[...document.images].find(i=>i.src.endsWith('/W523_Homescreen/radio.webp'))?.getBoundingClientRect().left,loaded:imageCount,grid:h?.tileGrid?.activePage,lang:document.body.innerText.includes('车辆'),
     resolution:[innerWidth,innerHeight],ids:h?.tiles?.map(t=>t.id)});
})()"""
timer=QTimer(window)
t=time.monotonic()
pending=False
def capture(name):
 if not args.test:return
 f=d/(name+'.png')
 image=view.grab()
 if image.save(str(f)):log('SNAP',name,image.width(),image.height(),hashlib.sha256(f.read_bytes()).hexdigest())
def ready(generation):
 if generation!=desk.gateway.reload:return
 desk.start()
 window.cover.hide();view.setFocus()
 QTimer.singleShot(600,lambda:capture('home') if generation==desk.gateway.reload and desk.route=='#/main/home' else None)
 if args.test:QTimer.singleShot(1200,tests)
def result(r,generation):
 global pending
 if generation!=desk.gateway.reload:return
 pending=False
 if not r or not timer.isActive():return
 state=json.loads(r)
 if time.monotonic()-t>7 and state.get('hash','').startswith('#/main/') and state.get('hash')!='#/main/home':
  log('RECOVER last mode',state.get('hash'))
  target=view.focusProxy() or view
  QTest.mouseClick(target,Qt.LeftButton,Qt.NoModifier,QPoint(round(66*view.zoomFactor()),round(135*view.zoomFactor())))
  return
 if state['loaded']>=8 and 165<(state.get('first') or 0)<330 and state.get('grid')==1 and state['lang'] and str((state.get('model') or {}).get('id'))==car:
  log('READY',r)
  (d/'home.json').write_text(r,encoding='utf8')
  timer.stop()
  QTimer.singleShot(650,lambda:ready(generation))
def tick():
 global pending
 spent=int(time.monotonic()-t)
 if spent>32:
  timer.stop();failure('载入超时');return
 phase='载入主程序' if spent<2 else '初始化本地服务' if spent<3 else '载入中文资源' if spent<5 else '载入主菜单'
 window.cover.setText('Audi  MMI    /    '+models[car]+'     ·     '+phase+'     '+str(spent)+' s')
 if not pending:
  pending=True;generation=desk.gateway.reload
  evaljs(readiness,lambda r:result(r,generation))
timer.timeout.connect(tick)
def launch():
 global t,pending
 desk.halt()
 adapt()
 t=time.monotonic();pending=False
 window.cover.show();window.cover.raise_()
 view.setUrl(QUrl(f'mmilab://app/index.html?boot={desk.gateway.reload}#/main'))
 timer.start(480)
def tests():
 # A route change can precede the lazy view. Check both the route and visible content.
 sequence=iter([
  ('car',350,505,'#/main/car/main','车辆数据'),
  ('carsettings',665,345,'#/main/car/main/vehicle-monitor','短期统计'),
  ('back',66,135,'#/main/home','收藏'),
  ('setup',990,485,'#/main/settings/main','显示和亮度'),
  ('general',350,300,'#/main/settings/main/general','日期和时间'),
  ('home2',66,135,'#/main/home','收藏')])
 def go():
  try:name,x,y,route,label=next(sequence)
  except StopIteration:
   log('PASS','UI navigation',car);app.quit();return
  target=view.focusProxy() or view
  before=time.monotonic()
  def poll_view():
   def observed(raw):
    value=json.loads(raw) if raw else {}
    if value.get('path')==route and value.get('visible'):
     def settled():
      capture(name)
      log('CHECK',name,raw)
      QTimer.singleShot(180,go)
     QTimer.singleShot(640,settled)
    elif time.monotonic()-before<8:
     QTimer.singleShot(120,poll_view)
    else:
     log('FAILED',name,'expected',route,label,'got',value.get('path'))
     app.exit(4)
   code="""(()=>{
    const label=%s;
    const visible=[...document.querySelectorAll('body *')].some(e=>{
     if(e.childElementCount||!e.textContent.includes(label))return false;
     const r=e.getBoundingClientRect();
     return r.width>0&&r.height>0&&r.left<1540&&r.right>0&&r.top<720&&r.bottom>0&&getComputedStyle(e).visibility==='visible';
    });
    return JSON.stringify({path:location.hash,visible,label})
   })()"""%json.dumps(label)
   evaljs(code,observed)
  QTest.mouseClick(target,Qt.LeftButton,Qt.NoModifier,QPoint(round(x*view.zoomFactor()),round(y*view.zoomFactor())))
  QTimer.singleShot(230,poll_view)
 go()

def switch(model):
 global car
 if model not in models:return
 if model!=car:
  car=model
  window.setWindowTitle('Audi MMI   ·   '+models[car]+'   |   MPR3 P3695   本机模拟     ·     F2 手机     F6 车型     F7 媒体目录')
  desk.gateway.model=car
  launch()
 window.showNormal() if window.isMinimized() else None
 window.raise_();window.activateWindow()
def requested():
 while server.hasPendingConnections():
  c=server.nextPendingConnection()
  if not c.bytesAvailable():c.waitForReadyRead(160)
  m=bytes(c.read(6)).decode('ascii',errors='ignore');c.close();c.deleteLater()
  if m in models:switch(m)
server.newConnection.connect(requested)
def media_folder():
 path=QFileDialog.getExistingDirectory(window,'选择本地音频目录',str(audio.folder or out/'.local'/'media'))
 if not path:return
 if not library(path) and Path(path).resolve()!=(out/'.local'/'media').resolve():
  QMessageBox.information(window,'本机媒体','这个目录里没有可用的本地音频文件。');return
 audio.folder=path
 launch()
window.key('F2',desk.pairing)
window.key('F7',media_folder)
window.key('F6',lambda:switch('53600' if car=='58100' else '58100'))
window.key('F5',launch)
window.key('F11',lambda:window.showNormal() if window.isFullScreen() else window.showFullScreen())
window.key('Escape',lambda:window.showNormal() if window.isFullScreen() else None)
if args.test:QTimer.singleShot(80000,lambda:app.exit(3))
launch()
exit_code=app.exec()
audio.player.stop();desk.close();server.close();log('CLOSED');window.close();page.deleteLater();profile.deleteLater()

raise SystemExit(exit_code)
