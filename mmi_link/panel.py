"""Desktop controls and capture. Only the owned MMI view is streamed."""
from pathlib import Path
from PySide6.QtCore import Qt,QPoint,QTimer,QEvent,QObject,QBuffer,QIODevice
from PySide6.QtWidgets import QWidget,QPushButton,QHBoxLayout,QVBoxLayout,QDialog,QLabel,QApplication
from PySide6.QtGui import QImage,QPixmap
from PySide6.QtTest import QTest
import time,threading,queue,os,math,json,hashlib
from .gateway import Gateway
from .someip import supported

def button(label,slot):
    b=QPushButton(label);b.setCursor(Qt.PointingHandCursor)
    b.setStyleSheet("QPushButton{font:13px 'Microsoft YaHei UI'; padding:5px 14px; border-radius:5px; color:#eee; background:#242931;}QPushButton:hover{background:#38414d}QPushButton:pressed{background:#6a2533}")
    b.clicked.connect(lambda:slot())
    return b

class Encoder:
    def __init__(self,gateway):
        self.gateway=gateway;self.buffer=queue.Queue(1)
        self.cost=0;self.n=0
        self.proc=threading.Thread(target=self.encode,daemon=True)
        self.proc.start()
    def encode(self):
        import cv2,numpy as np
        cv2.setNumThreads(2)
        while not self.gateway.closed.is_set():
            try:generation,im=self.buffer.get(timeout=.5)
            except queue.Empty:continue
            try:
                st=time.monotonic()
                if im.format() not in (QImage.Format_ARGB32_Premultiplied,QImage.Format_ARGB32,QImage.Format_RGB32):
                    im=im.convertToFormat(QImage.Format_RGB32)
                pixels=np.frombuffer(im.constBits(),np.uint8).reshape(im.height(),im.bytesPerLine()//4,4)[:,:im.width(),:]
                if im.width()>1540:pixels=cv2.resize(pixels,(1540,720),interpolation=cv2.INTER_LINEAR)
                ok,data=cv2.imencode('.jpg',pixels,[cv2.IMWRITE_JPEG_QUALITY,84])
                if ok and generation==self.gateway.reload:
                    self.gateway.submit(data.tobytes())
                    self.n+=1;self.cost+=time.monotonic()-st
            except Exception as err:self.gateway.log('Encoding',type(err).__name__)
            finally:self.buffer.task_done()

def qr_image(text):
    # Encode locally. No pairing material goes into the web server's static files.
    import cv2
    arr=cv2.QRCodeEncoder_create().encode(text)
    h,w=arr.shape
    image=QImage(arr.data,w,h,int(arr.strides[0]),QImage.Format_Grayscale8).copy()
    return QPixmap.fromImage(image.scaled(w*6,h*6,Qt.KeepAspectRatio,Qt.FastTransformation))

class Pairing(QDialog):
    def __init__(self,panel):
        super().__init__(panel.window)
        self.panel=panel;self.g=panel.gateway;self.old=None
        self.setWindowTitle('MMI · 手机连接')
        self.setStyleSheet("QDialog{background:#101319;} QLabel{background:transparent;color:#ebeef4;font:14px 'Microsoft YaHei UI';}")
        self.setFixedWidth(482)
        lay=QVBoxLayout(self);lay.setContentsMargins(23,19,23,20);lay.setSpacing(11)
        def label(s,style=''):
            lab=QLabel(s);lab.setAlignment(Qt.AlignCenter);lab.setWordWrap(True)
            if style:lab.setStyleSheet(style)
            lay.addWidget(lab);return lab
        self.title=label('手机控制','font:600 20px "Microsoft YaHei UI";')
        self.address=label('正在启动…','color:#b7c0cd;font:16px Consolas;')
        self.address.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.qr=label('','background:#fff;color:black;padding:14px;')
        self.qr.setFixedSize(305,305);lay.setAlignment(self.qr,Qt.AlignHCenter)
        self.pin=label('','font: 600 25px Consolas;')
        self.until=label('')
        self.progress=label('','font:13px "Microsoft YaHei UI";color:#90e4c4;')
        self.notice=label('手机与电脑连接同一 Wi-Fi。下方为本机根证书的 SHA-256 指纹。首次信任说明见交付目录。','font:13px "Microsoft YaHei UI";color:#c2c9d1;')
        self.fingerprint=label('','font:12px Consolas;color:#aab4be;')
        self.fingerprint.setTextInteractionFlags(Qt.TextSelectableByMouse)
        row=QHBoxLayout()
        row.addWidget(button('生成新码',self.refresh));row.addWidget(button('撤销配对',self.revoke));row.addWidget(button('关闭',self.close));lay.addLayout(row)
        self.timer=QTimer(self);self.timer.timeout.connect(self.sync);self.timer.start(500)
    def refresh(self):
        self.g.access.open();self.sync()
    def revoke(self):
        self.g.revoke();self.sync()
    def sync(self):
        if not self.isVisible():return
        g=self.g;token,code,left=g.access.card()
        self.title.setText(('手机已连接' if g.mobile_name=='LAN' else '本机浏览器已连接') if g.phone else '扫码连接 MMI')
        if g.phone:
            progress='已配对'
            if g.first_frame:progress+='   ·   已收帧   ·   回执 %.0f ms'%(1000*g.send_rtt)
            if g.report.get('drawn'):progress+='   ·   已显示 %d 帧'%g.report['drawn']
            if g.mobile_name=='LAN':progress+='   ·   触控 %d 次'%g.lan_touches
        elif g.last_open>g.last_success and time.monotonic()-g.last_open<300:
            progress='手机已打开网页，尚未配对'
        else:progress='本次启动    局域网页面 %d    配对 %d    回执 %d    触控 %d'%(g.lan_visits,g.lan_auth,g.lan_acks,g.lan_touches)
        self.progress.setText(progress)
        self.address.setText(g.url or g.error or '正在启动…')
        if g.url:
            self.fingerprint.setText('\n'.join(' '.join(g.anchor_sha[k:k+4] for k in range(i,i+32,4)) for i in (0,32)))
        if not token or not left or not g.url:
            self.pin.setText('');self.qr.clear();self.qr.hide()
            self.until.setText('已建立加密连接，关闭此窗口不影响控制。' if g.phone else '请点“生成新码”重新配对。' if g.url else '本地车机仍可使用。')
            self.old=None;self.adjustSize();return
        self.until.setText('扫码或在网页输入上方配对码，剩余 %d 分 %02d 秒'%(left//60,left%60))
        if token!=self.old:
            self.old=token
            try:self.qr.setPixmap(qr_image(g.url+'/#'+token));self.qr.show()
            except Exception:self.qr.hide()
            self.pin.setText(code[:4]+'  '+code[4:]);self.adjustSize()

class Desk(QObject):
    def __init__(self,window,view,page,model,log,folder,port=8743):
        super().__init__(window)
        self.window=window;self.view=view;self.page=page;self.folder=folder;self.log=log
        self.gateway=g=Gateway(model,log,port)
        self.encoder=Encoder(g)
        self.bar=QWidget(window);self.bar.setStyleSheet("QWidget{background:#101216}QLabel{color:#dce1e8;font:13px 'Microsoft YaHei UI'}")
        row=QHBoxLayout(self.bar);row.setContentsMargins(12,4,12,4)
        self.left=QLabel('连接本机服务…');self.telemetry=QLabel('')
        self.indicator=button('手机连接  F2',self.pairing)
        self.tools=button('全屏  F11',lambda:window.showFullScreen())
        row.addWidget(self.left);row.addStretch(1);row.addWidget(self.telemetry);row.addSpacing(8);row.addWidget(self.indicator);row.addWidget(self.tools)
        self.dialog=None;self.started=False;self.busy=False;self.dirty=True;self.last_snap=0.;self.last_sample=0.
        self.grab_time=0;self.snapshots=0;self.paint=0;self.last_command=0;self.lastmode=0;self.reported=None
        self.last_status=0;self.last_telemetry=0;self.discarded=0;self.last_tried=0;self.resolution=(0,0)
        self.input_timer=QTimer(self);self.input_timer.setTimerType(Qt.PreciseTimer);self.input_timer.setInterval(8)
        self.input_timer.timeout.connect(self.tick);self.input_timer.start()
        self.last_read=0;self.reads=0
        self.route=''
        page.urlChanged.connect(self.changed)
        QApplication.instance().installEventFilter(self);g.start()
    def changed(self,url):
        self.route='#'+url.fragment()
        self.dirty=True
    def height(self):return 0 if self.window.isFullScreen() else 44
    def resize(self):
        height=self.height();self.bar.setVisible(height>0)
        self.bar.setGeometry(0,self.window.height()-height,self.window.width(),height)
        self.bar.raise_()
        self.telemetry.setVisible(self.window.width()>810)
        self.dirty=True
    def eventFilter(self,obj,event):
        if event.type()==QEvent.Paint and obj is self.view.focusProxy():
            self.dirty=True;self.paint+=1
        return False
    def pairing(self):
        if self.dialog is None:self.dialog=Pairing(self)
        if not self.gateway.phone and self.gateway.access.card()[2]<40:self.gateway.access.open()
        self.dialog.show();self.dialog.sync();self.dialog.raise_();self.dialog.activateWindow()
    def start(self):
        self.started=True;self.dirty=True;self.lastmode=0
    def halt(self):
        self.started=False;self.lastmode=0;self.busy=False;self.gateway.frame=(0,None)
        self.gateway.reload+=1;self.gateway.status['ready']=False;self.reported=None
    def point(self,x,y):return QPoint(round(x*self.view.width()/1540),round(y*self.view.height()/720))
    def touch(self,op,values):
        widget=self.view.focusProxy() or self.view
        self.dirty=True
        if op=='tap':
            QTest.mouseClick(widget,Qt.LeftButton,Qt.NoModifier,self.point(*values[:2]));return
        if op!='drag':return
        if len(values)!=4 or not all(type(k)==int and 0<=k<(720 if i%2 else 1540) for i,k in enumerate(values)):return
        self.page.runJavaScript('window.mmiGesture?.(...'+json.dumps(values)+')',lambda answer:self.log('MMI gesture',answer))
    def poll(self,now):
        if self.busy or not self.started:return
        g=self.gateway;latest=g.state.get('mode')
        # Consume genuine UI selections before reflecting the cluster's state.
        generation=g.reload
        apply=latest if supported(g.model,latest) and not g.active_mode and latest!=self.lastmode and now-self.last_command>.45 else 0
        self.busy=True
        def done(data):
            if generation!=g.reload:return
            self.busy=False
            if not data or not self.started:return
            row=json.loads(data);changes=row[0]
            if changes:
                v=changes[-1]
                if supported(g.model,v):
                    self.log('P3695 touch profile',v,'->',row[1])
                    self.last_command=time.monotonic();self.lastmode=0
                    g.mode(v)
            elif apply and row[1]:
                self.lastmode=apply;self.log('P3695 received mode',apply,row[1])
            if self.reported!=row[1]:self.reported=row[1];self.dirty=True
            self.reads+=1
        code="""(()=>{const d=window.mmiDriver;if(!d)return;
          const q=d.read(),v=%d;
          if(!q.length&&v){
            const main=document.querySelector('au3-main'),z=main&&ng.probe(main)?.injector.get(ng.coreTokens.NgZone);
            if(z)z.run(()=>d.apply(v));else d.apply(v);
          }
          return JSON.stringify([q,d.state()]);})()"""%apply
        self.page.runJavaScript(code,done)
    def update_status(self,now):
        g=self.gateway;s=g.state;paired=s.get('paired')
        self.left.setText('●  AU651 0262     /     SOME/IP · TLS' if paired and g.online else '○   仪表未连接    ·    本地模式')
        self.left.setStyleSheet('color:#83e0bd' if paired else 'color:#b9bfc8')
        self.indicator.setText(('手机已连  F2' if g.mobile_name=='LAN' else '本机浏览器  F2') if g.phone else '手机连接  F2')
        speed=s.get('speed',0);rpm=s.get('rpm',0)
        self.telemetry.setText(('%.0f km/h     %d rpm     %s'%(speed,rpm,s.get('name',''))) if paired and s.get('on') else ('仪表已连接，屏幕关闭' if paired else ''))
        if paired and s.get('on') and s.get('mode') and not supported(g.model,s['mode']):
            self.telemetry.setText(self.telemetry.text()+'  ·  仅仪表')
        g.status={'ready':self.started,'route':self.route,'fps':g.report.get('fps',0) if g.phone else 0,'revision':g.reload}
        if now-self.last_status>3:
            self.last_status=now
            if g.frame[1] and not g.phone:g.frame=(0,None)
            payload=dict(g.report_status(),**g.info,profile=self.reported,url=g.url,app_pid=os.getpid(),error=g.error,updated=time.time(),
                paint=self.paint,discarded=self.discarded,grabs=self.snapshots,grab_ms=round(1000*self.grab_time/max(1,self.snapshots),2),
                encode_ms=round(1000*self.encoder.cost/max(1,self.encoder.n),2))
            f=self.folder/'status.json';tmp=self.folder/'status.part'
            try:
                tmp.write_text(json.dumps(payload,ensure_ascii=False,indent=1),'utf8')
                os.replace(tmp,f)
            except OSError:pass
    def tick(self):
        now=time.monotonic();g=self.gateway
        if now-self.last_telemetry>=.22:
            self.last_telemetry=now;self.update_status(now)
        if not self.started:return
        if now-self.last_read>=(.046 if 'drive-select'in self.route else .265):
            self.last_read=now;self.poll(now)
        if not g.input.empty():
            epoch,serial,generation,stamp,op,values=g.input.get_nowait()
            if self.started and g.phone and g.watching and g.source=='mmi' and generation==g.reload and g.session_stream==serial and g.access.valid(epoch) and now-stamp<.48:
                self.touch(op,values)
            else:self.discarded+=1
        if not (g.phone and g.source=='mmi' and g.need_frame.is_set()) or self.encoder.buffer.full():return
        if not self.dirty and now-self.last_snap<1.1 and g.frame[1]:return
        if now-self.last_snap<(.015 if g.send_rtt<.048 else .028):return
        g.need_frame.clear();self.last_snap=now
        im=self.view.grab().toImage()
        self.dirty=False
        if not im.isNull():
            try:self.encoder.buffer.put_nowait((g.reload,im))
            except queue.Full:pass
            self.snapshots+=1;self.grab_time+=time.monotonic()-now
    def close(self):
        self.input_timer.stop();self.gateway.stop()
