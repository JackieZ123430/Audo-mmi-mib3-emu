"""Desktop-only media library for the MPR3 simulation."""
from pathlib import Path
from PySide6.QtCore import QObject,QUrl,Slot,Signal,QFile,QIODevice
from PySide6.QtMultimedia import QMediaPlayer,QAudioOutput,QAudioBufferOutput,QMediaDevices
from PySide6.QtWebChannel import QWebChannel
import json,ctypes,os,secrets
from .preferences import Store

here=Path(__file__).resolve().parent.parent
exts={'.wav','.mp3','.ogg','.flac','.m4a','.aac','.opus','.wma'}
def library(folder=None):
    folder=Path(folder or here/'.local'/'media').absolute()
    if not folder.is_dir():return []
    if os.name=='nt' and ctypes.windll.kernel32.GetDriveTypeW(str(folder.anchor)) not in (2,3):return []
    tracks=[]
    for f in sorted(folder.iterdir(),key=lambda s:s.name.casefold()):
        if f.suffix.lower() not in exts or f.is_symlink() or not f.is_file() or f.resolve().parent!=folder.resolve():continue
        tracks.append((f,dict(name=f.stem,artist='本机文件',album=folder.name,duration=0)))
    return tracks
class Media(QObject):
    status=Signal(str)
    def __init__(self,page,log,qa=False):
        super().__init__(page)
        self.page=page;self.log=log;self.qa=qa
        self.folder=None;self.store=None;self.revision=None
        self.index=-1;self.tracks=[];self.last=None;self.start_time=0;self.peak=0
        self.player=QMediaPlayer(self)
        self.output=QAudioOutput(self)
        self.output.setVolume(.32)
        if qa:self.output.setMuted(True)
        self.player.setAudioOutput(self.output)
        self.player.positionChanged.connect(self.broadcast)
        self.player.playbackStateChanged.connect(self.broadcast)
        self.player.durationChanged.connect(self.broadcast)
        self.player.mediaStatusChanged.connect(self.state)
        self.player.errorOccurred.connect(self.error)
        self.channel=QWebChannel(page)
        self.channel.registerObject('player',self)
        page.setWebChannel(self.channel)
        self.frames=0
        if qa:
            self.sink=QAudioBufferOutput(self)
            self.player.setAudioBufferOutput(self.sink)
            self.sink.audioBufferReceived.connect(self.samples)
        f=QFile(':/qtwebchannel/qwebchannel.js')
        if not f.open(QIODevice.ReadOnly):raise FileNotFoundError('Qt WebChannel')
        self.webchannel=bytes(f.readAll()).decode('utf8')
        f.close()
    @Slot(str)
    def saveSetting(self,raw):
        if not self.store or len(raw)>510:return
        try:
            m=json.loads(raw)
            if not isinstance(m,dict) or m.get('page')!=self.revision:return
            if self.store.put(m.get('k'),m.get('v')) and self.qa:
                self.log('QA saved setting',m.get('k'),m.get('v'))
        except (ValueError,TypeError,RecursionError):return
        except OSError:self.log('Local preference write failed')
    def prepare(self,model='53600',qa_folder=None):
        if model not in ('53600','58100'):raise ValueError('model')
        self.revision=secrets.token_hex(8)
        folder=qa_folder if self.qa else here/'.local'/'profile'
        self.store=Store(folder,model) if folder else None
        settings=json.dumps({'page':self.revision,'values':self.store.values if self.store else {}},ensure_ascii=True)
        self.player.stop()
        self.player.setSource(QUrl())
        self.index=-1;self.last=None
        self.tracks=library(self.folder)
        self.log('Audio library',len(self.tracks),'output',bool(QMediaDevices.audioOutputs()),'test muted',self.qa)
        items=json.dumps([v for f,v in self.tracks],ensure_ascii=True)
        return self.webchannel+'\n;window.mmiPlaylist='+items+';window.mmiSaved='+settings+';\n'+(here/'mmi_link'/'audio.js').read_text('utf8')
    def samples(self,b):
        if b.frameCount()<1:return
        import numpy as np
        buf=b.constData()
        if hasattr(buf,'setsize'):buf.setsize(b.byteCount())
        size=b.format().bytesPerSample()
        kind=b.format().sampleFormat().name
        fmt={'Int16':'<i2','Int32':'<i4','Float':'<f4','UInt8':'u1'}.get(kind)
        self.frames+=b.frameCount()
        if fmt:
            q=np.frombuffer(buf,dtype=fmt,count=b.byteCount()//size)
            if q.size:self.peak=max(self.peak,float(max(abs(float(q.max())),abs(float(q.min())))))
    def error(self,code,_message):
        self.log('Audio decoder error',code.name,self.index)
        self.broadcast()
    def state(self,status):
        if status==QMediaPlayer.EndOfMedia:
            self.status.emit(json.dumps({'ended':True,'index':self.index}))
        elif status in (QMediaPlayer.LoadedMedia,QMediaPlayer.InvalidMedia):self.broadcast()
    def broadcast(self,*_):
        if self.index<0:return
        payload=dict(index=self.index,position=int(self.player.position()/1000),duration=round(self.player.duration()/1000),
            playing=self.player.playbackState()==QMediaPlayer.PlayingState,failed=self.player.error()!=QMediaPlayer.NoError)
        if payload!=self.last:
            self.last=payload
            self.status.emit(json.dumps(payload))
    @Slot(str)
    def transport(self,raw):
        if len(raw)>192:return
        try:m=json.loads(raw)
        except (ValueError,TypeError):return
        if not isinstance(m,dict):return
        idx=m.get('index')
        if type(idx)!=int or not 0<=idx<len(self.tracks):return
        if self.index!=idx:
            self.index=-1;self.player.stop()
            self.index=idx
            self.player.setSource(QUrl.fromLocalFile(str(self.tracks[idx][0])))
        sec=m.get('seek')
        if type(sec) in (int,float) and 0<=sec<=max(0,self.player.duration()/1000):
            self.player.setPosition(round(sec*1000))
        if m.get('state')=='PLAYING':self.player.play()
        elif m.get('state') in ('PAUSED','STOPPED'):self.player.pause()
        self.log('Audio transport',idx,m.get('state','seek'),self.player.position())
        self.broadcast()
