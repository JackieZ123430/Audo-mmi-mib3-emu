  // Local VIWI data sources for the unmodified MPR3 user interface.
  const viwi=(()=>{
    const data=Object.create(null),events=new Map(),actions={},filters={},methods={};
    function put(key,items){
      data[key]=items.map((x,i)=>{
        const id=String(x.id??i+1);
        return {id,name:id,uri:'/'+key+'/'+id,...x};
      });
      notify(key);return data[key];
    }
    function notify(key){for(const send of [...(events.get(key)||[])])send()}
    function ref(item){return item?{id:item.id,name:item.name,uri:item.uri}:undefined}
    function by(key,id){return data[key]?.find(x=>x.id===id||x.uri===id||x.id===id?.id)}
    function patch(key,id,changes){
      const old=by(key,id);if(!old)return;
      const item={...old,...changes};data[key]=data[key].map(x=>x===old?item:x);notify(key);return item;
    }
    function watch(key,sample,follow=true){
      return new Observable(sub=>{
        let open=true,prior;
        const send=()=>{
          if(!open||sub.closed)return;
          try{
            const obj=sample();
            const serial=JSON.stringify(obj);
            if(prior===serial&&serial!==undefined)return;
            prior=serial;sub.next(serial===undefined?obj:JSON.parse(serial));
            if(!follow)sub.complete();
          }catch(err){console.warn('LOCAL data',key,err.message);sub.error(err)}
        };
        if(!events.has(key))events.set(key,new Set());
        const bag=events.get(key);if(follow)bag.add(send);
        const handle=setTimeout(send,5);
        return ()=>{open=false;clearTimeout(handle);bag.delete(send)};
      });
    }
    function page(key,q={}){
      const search=q?.search||{},skip=Math.max(0,Number(q?.offset)||0),limit=Number(q?.limit)||0;
      let rows=data[key]||[];
      if(filters[key])rows=filters[key](rows,search,q);
      else for(const [k,v] of Object.entries(search)){
        if(v==null||k==='disableReasonFree')continue;
        if(rows.some(r=>Object.hasOwn(r,k)))rows=rows.filter(r=>Array.isArray(v)?v.includes(r[k]):r[k]===v||r[k]?.id===v||r[k]?.uri===v);
      }
      const total=rows.length;
      return {data:rows.slice(skip,limit>0?skip+limit:undefined),total,totalPages:limit>0?Math.ceil(total/limit):1,paging:{startIndex:skip,total}};
    }
    const resources=new Map();
    function resource(key){
      if(resources.has(key))return resources.get(key);
      const api=new Proxy({isPresent:()=>of(Object.hasOwn(data,key))},{get(obj,op){
        if(op in obj)return obj[op];
        if(typeof op!=='string'||op==='then'||op==='toJSON'||op.startsWith('_'))return;
        return (...args)=>{
          const a=args[0],b=args[1];
          if(methods[key]?.[op])return methods[key][op](...args);
          if(/^retrieve.*Objects$/.test(op))return watch(key,()=>page(key,a),a?.autosubscribe!==false);
          if(/^retrieve.*Object$/.test(op))return watch(key,()=>by(key,a),b?.autosubscribe!==false);
          if(/^retrieve.*Count/.test(op))return watch(key,()=>page(key,a).total);
          if(/^(update|insert|delete|create|replace)/.test(op)){
            return watch(key,()=>{
              if(actions[key])return actions[key](op,a,b);
              if(/^update|^replace/.test(op))return patch(key,a,b);
              if(/^delete/.test(op)){const old=by(key,a);put(key,(data[key]||[]).filter(x=>x!==old));return old}
              const newrow={...a,id:a.id||String(Date.now())};
              return put(key,[...data[key],newrow]).at(-1);
            },false);
          }
          return of(undefined);
        }
      }});
      resources.set(key,api);return api;
    }
    function bind(mod,name,base,initial){
      const type=load(mod)[name],proto=type.prototype;
      for(const [path,rows] of Object.entries(initial))put(base+'/'+path,rows);
      for(const field of Object.getOwnPropertyNames(proto)){
        const descriptor=Object.getOwnPropertyDescriptor(proto,field);
        if(!descriptor.get)continue;
        const key=base+'/'+field;
        Object.defineProperty(proto,field,{...descriptor,get(){return resource(key)}});
      }
      proto.start=()=>{};proto.stop=()=>{};proto.isConnected=()=>of(true);
    }
    return {data,put,patch,by,ref,bind,methods,actions,notify,watch,filters,resource};
  })();

  {
    const {data,put,patch,ref,by,bind,actions}=viwi;
    const ec='entertainmentcontrol/',radio='radio/';
    const bands=['FM','AM'];
    let stations=[];
    for(const [i,list] of bands.entries()){
      (i?[540,630,774,882,990]:[87.9,90.0,93.4,96.8,99.5,102.6,105.7,107.3]).forEach((value,j)=>{
        const frequency=Math.round(value*(i?1000:1000000));
        const title=list+' '+(i?value:value.toFixed(1));
        stations.push({id:list+'-'+(j+1),list,name:title,nameShort:title,nameLong:title,frequencyKhz:frequency/1000,
          frequency,band:list,stationBand:list,stationType:list,isSelected:j===0,disableReasons:[],disableReasonFree:true,
          isAvailable:true,available:true,description:'本地调谐模拟',metadata:{title:'本地调谐模拟',artist:title}});
      });
    }
    bind('5vJn','j','radio',{
      stations,tuners:bands.map(id=>({id,name:id,list:id,band:id,muted:false,genericDynamicFunctions:[],playbackState:'PLAYING'})),
      favorites:[],recents:[],layouthints:[{name:'Layout',displayPreference:'LIST'}],frequencytuners:[],dynamicfunctions:[],announcements:[]
    });
    for(const t of data[radio+'tuners'])t.selectedStation=ref(data[radio+'stations'].find(x=>x.list===t.list&&x.isSelected));
    bind('1V+j','h','entertainmentcontrol',{
      targets:[{id:'MAIN',type:'MAIN'}],groups:['TUNER','MEDIA'].map(type=>({id:type,type,relatedTargetType:'MAIN'})),
      sources:[...bands,'USB'].map((type,i)=>({id:type,type,name:type==='USB'?'本机媒体':type,
        deviceName:type==='USB'?'本机媒体':type,relatedTargetType:'MAIN',relatedGroupType:type==='USB'?'MEDIA':'TUNER',
        sourceState:i?'READY_FOR_ACTIVATION':'ACTIVE',activationState:i?'NOT_ACTIVE':'ACTIVE',
        player:i<2?ref(by(radio+'tuners',type)):{id:'usb',uri:'/media/players/usb',name:'Player'},
        supportedFeatures:type==='USB'?['CONTENT_BROWSER','PLAYBACK_MODES']:[],errorStates:[],disableReasons:[]})),
      activemediagroups:[{id:'MEDIA',type:'MEDIA',name:'MEDIA'}]
    });
    for(const group of data[ec+'groups'])group.activeSource=ref(data[ec+'sources'].find(x=>x.relatedGroupType===group.type));
    data[ec+'targets'][0].activeGroup=ref(data[ec+'groups'][0]);
    function play(source){
      if(!source)return;
      if(source.type!=='USB')window.mmiPlayback?.pause();
      const group=by(ec+'groups',source.relatedGroupType);
      data[ec+'sources']=data[ec+'sources'].map(x=>({...x,activationState:x.id===source.id?'ACTIVE':'NOT_ACTIVE',sourceState:x.id===source.id?'ACTIVE':'READY_FOR_ACTIVATION'}));
      patch(ec+'groups',group.id,{activeSource:ref(source)});
      patch(ec+'targets','MAIN',{activeGroup:ref(group)});
      viwi.notify(ec+'sources');return by(ec+'sources',source.id);
    }
    actions[ec+'targets']=(op,a,b)=>{const group=by(ec+'groups',b.activeGroup);if(group)play(by(ec+'sources',group.activeSource));return by(ec+'targets',a)};
    actions[ec+'sources']=(op,a,b)=>play(by(ec+'sources',a));
    actions[radio+'tuners']=(op,a,b)=>{
      const s=by(radio+'stations',b.selectedStation);
      if(!s)return patch(radio+'tuners',a,b);
      put(radio+'stations',data[radio+'stations'].map(x=>x.list===s.list?{...x,isSelected:x.id===s.id}:x));
      return patch(radio+'tuners',a,{...b,selectedStation:ref(s)});
    };
  }
  {
    const {data,put,patch,by,bind,actions}=viwi;
    const marker='KEY_NOT_INTERNATIONALIZED';
    const files=window.mmiPlaylist;
    if(!files.length)files.push({name:'按 F7 选择本机音频目录',artist:'无本地音频',duration:0,empty:true});
    const entries=files.map((file,i)=>({id:'song'+i,playerId:'usb',name:file.name,fileName:file.name,filename:file.name,type:'AUDIO',
       titleInternationalKey:marker,artistInternationalKey:marker,albumInternationalKey:marker,titleOriginalText:file.name,
       albumOriginalText:file.album||'本机媒体',artistOriginalText:file.artist||'语音测试',duration:file.duration,index:i}));
    function meta(i){
      const item=entries[i];
      return {...item,id:'usb',name:'本地播放器',currentPlayviewListEntryId:item.id,playviewListEntryIndex:i,
      currentPlaytime:0,totalPlayTime:item.duration,numberOfPlayviewListEntries:entries.length};
    }
    const player={...meta(0),playbackState:'PAUSED',repeatMode:'OFF',shuffleMode:'OFF',
      capabilities:['PAUSE_AND_RESUME','DETAIL_INFOS','PLAY_VIEW','PLAYTIME','TOTAL_PLAYTIME','SET_PLAYLIST_ENTRY_INDEX','SET_ENTRY','SET_CURRENT_PLAYTIME','SHUFFLE','REPEAT']};
    bind('GKS6','j','media',{players:[player],playviewentries:entries,browsers:[],browserlistentries:entries,playertimes:[]});
    window.mmiPlayback={
      current:()=>by('media/players','usb'),
      pause(){
        const row=this.current();
        if(row.playbackState==='PLAYING')actions['media/players']('update','usb',{playbackState:'PAUSED'});
      },
      sync(status){
        const row=this.current();
        if(!row||row.playviewListEntryIndex!==status.index)return;
        if(status.ended){
          const next=row.repeatMode==='REPEAT_TRACK'?status.index:status.index+1;
          if(next>=entries.length&&row.repeatMode==='OFF'){
            patch('media/players','usb',{playbackState:'PAUSED',currentPlaytime:0});
          }else actions['media/players']('update','usb',{playviewListEntryIndex:next});
          return;
        }
        patch('media/players','usb',{currentPlaytime:status.position,totalPlayTime:status.duration||row.totalPlayTime,playbackState:status.failed?'STOPPED_WITH_ERROR':status.playing?'PLAYING':'PAUSED'});
      }
    };
    actions['media/players']=(op,id,input)=>{
      if(files[0].empty)return by('media/players',id);
      const request={...input};
      let i=request.playviewListEntryIndex;
      if(request.currentPlayviewListEntryId)i=entries.findIndex(song=>song.id===request.currentPlayviewListEntryId);
      if(Number.isFinite(i)){
         const index=((i%entries.length)+entries.length)%entries.length;
         Object.assign(request,meta(index),{playbackState:'PLAYING'});
      }
      const current=patch('media/players',id,request);
      if(window.mmiAudioControl)window.mmiAudioControl(request);
      return current;
    };
  }
  viwi.bind('e1XN','d','navi',{appstates:[{state:'DB_NOT_AVAILABLE',initializationProgress:0}],lastdestinations:[],favoritedestinations:[]});
  viwi.bind('0Zlr','k','phone',{calls:[],devices:[],groupedrecentcalls:[],participants:[],recentcalls:[],ringtonepreviews:[],settings:[],volumesettings:[]});
  viwi.bind('wYfD','g','messaging',{accounts:[],contents:[],folders:[],messages:[],readouttexts:[],settings:[],templateLists:[],updateEvents:[]});
  // Select only the local vehicle-data providers that ship in this build.
  const supportedProviders=['drMi','snoW','bLM1','Wz6n','zhB9','O6gt','LChb','plGo','5mz2','t6Tn','2Bq0','4LcL','hvk+','nxQb','6huu','ccy0','P9Br','Ah7q','Sdm/','n6mX','dBBW','Co6G','8nQW','TV5q','WgTd'];
  const available=load('TpwV').a.forRoot().providers.filter(x=>x.useFactory);
  const initialized=new Map();
  for(const id of supportedProviders){
    const mod=load(id);
    const entry=available.find(x=>Object.values(mod).includes(x.provide));
    if(!entry||initialized.has(entry.provide))continue;
    const proto=entry.provide.prototype,base=proto.start;
    proto.start=function(...args){
      if(!initialized.has(entry.provide)){const item=entry.useFactory();persistDemo(item);initialized.set(entry.provide,item)}
      this.proxy=initialized.get(entry.provide);
      return base.apply(this,args);
    };
  }

  {
    const {data,put,ref,by,patch,bind,actions}=viwi;
    const logger={getLogger(){return {info(){},warn(){},debug(){},trace(){},error(){}}}};
    const popups=new (load('KZp9').a)(logger);
    const p=load('jTHl').b.prototype;
    Object.defineProperty(p,'defaultResource',{get(){return popups.defaultResource}});
    p.start=()=>{};p.stop=()=>{};p.isConnected=()=>of(true);
    const phone={id:'labphone',name:'本机电话 · 模拟',connectionState:'ATTACHED',isCallPossible:true,signalStrength:4,device:{id:'lab',uri:'/connectivity/devices/lab',name:'本机电话 · 模拟'}};
    put('phone/devices',[phone]);
    bind('VZ/F','d','addressbook',{contacts:[],operations:[],profiles:[
       {id:'book',profileId:1,name:'本机联系人',device:phone.device,usedContacts:0,state:'NO_CONTACTS'},
       {id:'public',profileId:0,name:'本机公共',usedContacts:0,state:'NO_CONTACTS'}
    ]});
    bind('30UB','b','textinput',{
      inputproviders:[{id:'local',state:'IDLE',inputMode:'KEYBOARD',capitalization:'LOWER_CASE'}],
      inputfields:[],inputlanguages:[{name:'English',languageCode:'en_US',activated:true,availableInQuickAccess:true,style:'QWERTY'}],
      status:[],userdictionaries:[]
    });
    let serial=0;
    const fields='textinput/inputfields',providers='textinput/inputproviders';
    actions[providers]=(op,id,opts)=>{
      const changes={...opts};
      if(Object.hasOwn(changes,'connectedInputField')){
        const target=String(changes.connectedInputField||'').split('/').pop();
        changes.connectedInputField=ref(by(fields,target))||null;
      }
      patch(providers,id,changes);return by(providers,id).uri;
    };
    actions[fields]=(op,id,opts)=>{
      if(op.startsWith('insert')){
        const row={...id,id:'input'+(++serial),transliterations:[],alternativeCandidates:[],inputContent:{text:'',cursorPosition:0}};
        return put(fields,[...data[fields].slice(-32),row]).at(-1).uri;
      }
      const old=by(fields,id);
      if(!old)return '';
      if(op.startsWith('delete')){put(fields,data[fields].filter(x=>x!==old));return old.uri}
      const act=opts.inputAction||{},content=opts.inputContent||old.inputContent;
      let text=String(content.text??''),pos=content.cursorPosition??text.length;
      let inserted=act.inputString||'';
      switch(act.inputType){
        case 'REPLACE':text=inserted;pos=text.length;break;
        case 'INSERT':text=text.slice(0,pos)+inserted+text.slice(pos);pos+=inserted.length;break;
        case 'DELETE':if(pos>0){text=text.slice(0,pos-1)+text.slice(pos);pos--}break;
        case 'CLEAR':case 'DELETE_STRING':text='';pos=0;break;
      }
      text=text.slice(0,old.maxLength||250);
      if(opts.cursorPosition!=null)pos=opts.cursorPosition;
      const inputContent={text,cursorPosition:Math.max(0,Math.min(text.length,pos))};
      patch(fields,id,{inputContent});return old.uri;
    };
  }

  {
    const displays=[{id:'1',name:'Display1',state:'On'}];
    viwi.bind('KHBK','g','displaybehaviour',{displaystates:displays,warnings:[]});
    viwi.bind('oKPk','i','power',{displays,clamps:[{id:'15',name:'Clamp_15',isActive:true},{id:'s',name:'Clamp_S',isActive:true}],mmistates:[{state:'On'}],ethernetconnections:[],warnings:[]});
  }
  (function phoneSimulation({data,put,patch,ref,by,actions}){
    const phone=data['phone/devices'][0];
    const id='localCall';
    let pulse=null;
    function clearCall(){
       const party=data['phone/participants'][0];
       const call=data['phone/calls'][0];
       clearInterval(pulse);
       if(party&&call){
          const recent={id:'out'+Date.now(),name:'本机模拟',number:party.number,phoneDevice:ref(phone),callType:'NORMAL',type:'OUTGOING',direction:'OUTGOING',timestamp:new Date().toISOString(),duration:call.duration};
          put('phone/recentcalls',[recent,...data['phone/recentcalls']].slice(0,20));
       }
       put('phone/calls',[]);put('phone/participants',[]);
    }
    actions['phone/participants']=(op,value,changes)=>{
       if(changes?.activeTransition?.includes('HANG')){clearCall();return ''}
       if(!op.startsWith('insert'))return '';
       clearCall();
       const [participant]=put('phone/participants',[{name:'本机模拟',id:'target',number:String(value.number||'').slice(0,50),call:{id,uri:'/phone/calls/'+id},phoneDevice:ref(phone)}]);
       const call={id,name:'本机模拟',duration:0,callState:'DIALING',callType:'NORMAL',isVisible:true,phoneDevice:phone,
          audioEndpoint:'SPEAKER',isMicrophoneMuted:false,availableTransitions:['HANG_UP','HOLD'],participants:[ref(participant)]};
       put('phone/calls',[call]);
       pulse=setInterval(()=>{
          const c=by('phone/calls',id);
          if(!c){clearInterval(pulse);return}
          if(c.callState==='DIALING')patch('phone/calls',id,{callState:'ACTIVE'});
          else if(c.callState==='ACTIVE')patch('phone/calls',id,{duration:c.duration+1});
       },1000);
       return participant.uri;
    };
    actions['phone/calls']=(op,key,changes)=>{
       if(!changes||changes.activeTransition==='HANG_UP'||op.startsWith('delete')){clearCall();return ''}
       if(changes.activeTransition==='HOLD')changes={callState:'HOLD',availableTransitions:['RESUME','HANG_UP']};
       if(changes.activeTransition==='RESUME')changes={callState:'ACTIVE',availableTransitions:['HOLD','HANG_UP']};
       return patch('phone/calls',key,changes)?.uri;
    };
  })(viwi);

  let one=setInterval(()=>{const o=window.debuggingService?.config;if(o){clearInterval(one);o.setDisplayVariant(true)}},100);

  (function inbox(v){
    const {put,data,ref,by,patch}=v;
    const [account]=put('messaging/accounts',[{id:'system',name:'本机通知',type:'SMS',accountType:'SMS',available:true,phoneDevice:ref(data['phone/devices'][0])}]);
    const base={id:'root',name:'本机通知',uri:'/messaging/folders/root',folderType:'ROOT',account:ref(account)};
    const [,folder]=put('messaging/folders',[base,{parentFolder:ref(base),id:'inbox',name:'收件箱',type:'INBOX',folderType:'INBOX',account:ref(account),subfolders:false,messageCount:0}]);
    let serial=0;
    const notify=(label,text)=>{
      const id='msg'+(++serial),stamp=new Date().toISOString();
      const [body]=put('messaging/contents',[{id,name:label,text,content:text,body:text,plainText:text,contacts:[],extractedItems:[],dateTime:stamp,folder:ref(folder),subject:label,type:'SMS',status:'UNREAD'},...data['messaging/contents']].slice(0,24));
      const row={id,name:label,folder:ref(folder),account:ref(account),content:ref(body),type:'SMS',messageType:'SMS',
         subject:label,priority:'NORMAL',status:'UNREAD',state:'UNREAD',timestamp:stamp,dateTime:stamp,receivedTime:stamp,sender:{name:'本机通知',address:'MMI'},from:{name:'本机通知',address:'MMI'},recipients:[],isRead:false,preview:text};
      const rows=put('messaging/messages',[row,...data['messaging/messages']].slice(0,24));
      patch('messaging/folders',folder.id,{messageCount:rows.length,unreadCount:rows.filter(x=>x.status==='UNREAD').length});
    };
    notify('车机已启动','此收件箱仅显示本机车机的运行通知，不读取手机短信。');
    notify('媒体库','已载入 '+(window.mmiPlaylist?.length||0)+' 个本地音频文件。按 F7 选择媒体目录。');
    v.actions['messaging/contents']=(op,id,b)=>{
      if(!b||b.status!=='READ')return '';
      const row=patch('messaging/contents',id,{status:'READ'});
      patch('messaging/messages',id,{status:'READ',state:'READ',isRead:true});
      patch('messaging/folders',folder.id,{unreadCount:data['messaging/messages'].filter(x=>!x.isRead).length});
      return row?.uri;
    };
  })(viwi);
  // Supplementary local devices
  // The MPR3 popups terminal starts one full screen below the driver display.
  // Compose only popups owned by the active display using its own target rectangles.
  {
    const src=load('sFzg').a.prototype,target=load('mYyF').a.prototype;
    for(const name of Object.getOwnPropertyNames(src)){
      if(name==='constructor'||name==='ngOnDestroy')continue;
      if(typeof src[name]==='function')target[name]=src[name];
    }
    const proto=load('sg2e').a.prototype,display=load('I5OF').b.DRIVER;
    const drawn=new Set();
    let shade;
    function refresh(svc){
      const current=svc.getVisualPopupsForDisplay(display);
      let dim=false;
      for(const el of [...drawn]){
        if(current.some(x=>x.popupId===el.id)&&el.isConnected)continue;
        for(const prop of ['left','top','position','zIndex','pointerEvents'])el.style[prop]='';
        drawn.delete(el);
      }
      for(const [index,item] of current.entries()){
        const el=document.getElementById(item.popupId);
        if(!el||!el.closest('.context__popups'))continue;
        const r=item.targetRectProvider.getRect(),s=item.sourceRectProvider.getRect();
        if(!r?.w||!s?.w)continue;
        const v=el.getBoundingClientRect();
        const dx=Math.round(Math.max(0,Math.min(1540-v.width,r.x+v.x-s.x)));
        const dy=Math.round(Math.max(0,Math.min(720-v.height,r.y+v.y-s.y)));
        Object.assign(el.style,{position:'fixed',left:dx+'px',top:dy+'px',zIndex:String(105+index),pointerEvents:item.ignoreInput?'none':'auto'});
        drawn.add(el);
        if(!item.ignoreInput&&(item.popupBackground?.inputRegionRect?.w>=1450||item.exclusive))dim=true;
      }
      if(!shade){
        shade=document.createElement('div');
        Object.assign(shade.style,{position:'fixed',inset:'0',background:'rgba(0,0,0,.52)',zIndex:'104',touchAction:'none'});
        document.body.appendChild(shade);
      }
      shade.style.display=dim?'block':'none';
    }
    for(const key of ['addVisiblePopup','removeVisiblePopup']){
      const call=proto[key];
      proto[key]=function(...args){
        const result=call.apply(this,args);
        requestAnimationFrame(()=>refresh(this));
        setTimeout(()=>refresh(this),310);
        return result;
      };
    }
  }
  {
    const choices=load('7wo0').b.forMocking().providers;
    for(const id of ['F5Gd','OTsU','Cq4A','E+9B']){
      const entry=choices.find(x=>x.useFactory&&Object.values(load(id)).includes(x.provide));
      if(!entry)continue;
      const proto=entry.provide.prototype,orig=proto.start;
      proto.start=function(...args){
        if(!initialized.has(entry.provide)){
          const instance=entry.useFactory();
          if(id==='F5Gd'){
             const cap=instance.capabilities.list$$;
             cap.next(cap.value.map(row=>({...row,bass:true,balance:true,fader:true,treble:true,subwoofer:true})));
          }
          persistDemo(instance);initialized.set(entry.provide,instance);
        }
        this.proxy=initialized.get(entry.provide);return orig.apply(this,args);
      };
    }
  }

  function persistDemo(instance){
    const prefs=window.mmiPrefs;if(!prefs)return;
    const group=instance.name||(instance.units?'units':'');
    if(!['units','time','wiper','lighting','havc','parking','sound'].includes(group))return;
    function persist(list,select){
      if(!list?.list$$)return;
      const field=list.list$$;
      const saved=new Map();
      const restored=field.value.map(row=>{
        const rule=select(row);if(!rule)return row;
        const [id,key,valid]=rule;
        const v=prefs.read(group+'.'+id,row[key]);
        const value=valid(v)?v:row[key];
        saved.set(id,value);
        return value===row[key]?row:{...row,[key]:value};
      });
      if(restored.some((row,i)=>row!==field.value[i]))field.next(restored);
      field.subscribe(rows=>{
        for(const row of rows){
          const rule=select(row);if(!rule)continue;
          const [id,key,valid]=rule;
          if(!valid(row[key])||saved.get(id)===row[key])continue;
          saved.set(id,row[key]);prefs.write(group+'.'+id,row[key]);
        }
      });
    }
    persist(instance.switchControls,row=>{
      const cfg=Object.keys(row).find(k=>/switchValueConfiguration$/i.test(k));
      if(cfg&&Array.isArray(row[cfg]))return [row.name,cfg.slice(0,-13),v=>row[cfg].includes(v)];
    });
    if(group==='sound')persist(instance.settings,row=>{
      if(Number.isFinite(row.minValueX)&&Number.isFinite(row.maxValueX))
        return [row.purpose,'valueX',v=>Number.isInteger(v)&&v>=row.minValueX&&v<=row.maxValueX];
    });
    if(group==='lighting'){
      persist(instance.valueControls,row=>{
        if(/^profile[1-8]_brightness$/.test(row.name))
          return [row.name,'currentValue',v=>Number.isInteger(v)&&v>=row.minValue&&v<=row.maxValue];
      });
      const light=instance.interiorLightSettings.list$$;
      const name=prefs.read('lighting.activeProfile','');
      const item=instance.illuminationProfiles.list$$.value.find(x=>x.name===name);
      if(item)light.next(light.value.map(row=>({...row,activeIlluminationProfile:item})));
      let last=light.value[0]?.activeIlluminationProfile?.name;
      light.subscribe(rows=>{
        const current=rows[0]?.activeIlluminationProfile?.name;
        if(current&&current!==last){last=current;prefs.write('lighting.activeProfile',current)}
      });
    }
  }


  {
    const {put,data,ref,by,patch,actions}=viwi;
    const favorites='radio/favorites',stations='radio/stations',tuners='radio/tuners',sources='entertainmentcontrol/sources';
    const base=data[tuners][0];
    const fav={...base,id:'fav',uri:'/radio/tuners/fav',list:'FAVORITES',name:'收藏'};
    put(tuners,[...data[tuners],fav]);
    put(sources,[...data[sources],{...data[sources][1],name:'收藏',type:'TUNER_FAVORITES',id:'fav',uri:'/entertainmentcontrol/sources/fav',player:ref(fav)}]);
    const key='local-mmi-favorites';
    let items=window.mmiPrefs?.read(key,['FM-1','FM-3'])||['FM-1','FM-3'];
    const update=()=>{
      put(stations,data[stations].map(s=>({...s,favoritePosition:items.includes(s.id)?items.indexOf(s.id)+1:undefined})));
      const favs=put(favorites,items.map((id,index)=>({id:'fav-'+id,index,station:by(stations,id),name:by(stations,id).name})));
      const chosen=by(tuners,'fav')?.selectedStation;
      if(!chosen||!items.includes(chosen.id))patch(tuners,'fav',{selectedStation:ref(favs[0]?.station)});
      patch(sources,'fav',{sourceState:favs.length?'READY_FOR_ACTIVATION':'EMPTY'});
    };
    items=Array.isArray(items)?[...new Set(items.filter(s=>typeof s==='string'&&by(stations,s)?.id===s))]:[];
    update();
    actions[favorites]=(op,a,b)=>{
      const row=by(favorites,a),s=by(stations,a?.station);
      if(op.startsWith('insert')&&s&&!items.includes(s.id))items.push(s.id);
      if(op.startsWith('delete'))items=row?items.filter(i=>i!==row.station.id):[];
      if(op.startsWith('update')&&row&&Number.isInteger(b?.index)){
        items.splice(items.indexOf(row.station.id),1);
        items.splice(b.index,0,row.station.id);
      }
      update();
      window.mmiPrefs?.write(key,items);
      return by(favorites,'fav-'+s?.id)?.uri||row?.uri||'';
    };
    let ticketId=0;
    actions['radio/activationtickets']=(op,a)=>{
      const [row]=put('radio/activationtickets',[{...a,id:'ticket'+(++ticketId)}]);
      return row.uri;
    };
    const act=actions[sources],tune=actions[tuners];
    actions[sources]=(op,a,b)=>{
      const ticket=by('radio/activationtickets',b?.playerUpdateHandle);
      if(ticket?.station)actions[tuners]('update',by(sources,a).player.id,{selectedStation:ticket.station});
      return act(op,a,b);
    };
    actions[tuners]=(op,a,b)=>{
      const f=by(favorites,b?.selectedStation);
      const station=f?.station||by(stations,b?.selectedStation);
      if(!station)return tune(op,a,b);
      if(a==='fav')tune(op,station.list,{selectedStation:station.uri});
      return tune(op,a,{...b,selectedStation:station.uri});
    };
  }
