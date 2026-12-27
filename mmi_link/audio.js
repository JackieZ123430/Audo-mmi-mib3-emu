(() => {
 'use strict';
 let engine=null;
 const pending=new Map(),current=window.mmiSaved?.values||{};
 const save=(k,v)=>engine.saveSetting(JSON.stringify({page:window.mmiSaved?.page,k,v}));
 window.mmiPrefs={
   read:(k,alt)=>Object.hasOwn(current,k)?current[k]:alt,
   write(k,v){
     if(v===undefined||JSON.stringify(current[k])===JSON.stringify(v))return;
     current[k]=JSON.parse(JSON.stringify(v));
     if(engine)save(k,v);else pending.set(k,v);
   }
 };
 window.mmiAudioControl=command=>{
   const state=window.mmiPlayback?.current();
   if(!state||!engine)return;
   const index=command.playviewListEntryIndex??state.playviewListEntryIndex;
   const arg={index,state:command.playbackState};
   if(command.currentPlaytime!=null)arg.seek=command.currentPlaytime;
   engine.transport(JSON.stringify(arg));
 };
 new QWebChannel(qt.webChannelTransport,channel=>{
    engine=channel.objects.player;
    for(const [k,v] of pending)save(k,v);
    pending.clear();
    engine.status.connect(raw=>window.mmiPlayback?.sync(JSON.parse(raw)));
 });
})();
