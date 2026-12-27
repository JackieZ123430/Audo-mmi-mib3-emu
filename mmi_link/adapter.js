(() => {
 'use strict';
 // Inputs are normalized to the Audi driver display. Use the active OEM
 // scroll container and pager so gestures also work on a headless Qt window.
 window.mmiGesture=(x,y,ex,ey)=>{
   if(![x,y,ex,ey].every(Number.isInteger))return false;
   const dx=x-ex,dy=y-ey;
   let el=document.elementFromPoint(x,y);
   if(!el || Math.hypot(dx,dy)<28)return false;
   if(Math.abs(dx)>Math.abs(dy)){
     const host=el.closest('au3-home-screen')||el.closest('au3-view-pager,au3-tile-grid');
     const node=host&&window.ng?.probe(host),cmp=node?.componentInstance;
     const grid=cmp?.tileGrid||cmp;
     const fn=dx>0?'nextPage':'previousPage';
     if(typeof grid?.[fn]==='function'){
       node.injector.get(ng.coreTokens.NgZone).run(()=>grid[fn]());
       return 'page';
     }
   }
   const vertical=Math.abs(dx)<=Math.abs(dy);
   while(el&&el!==document.body){
     const style=getComputedStyle(el);
     const overflow=vertical?style.overflowY:style.overflowX;
     const range=vertical?el.scrollHeight-el.clientHeight:el.scrollWidth-el.clientWidth;
     if(range>1&&(/^(auto|scroll|overlay)$/.test(overflow)||el.matches('.list,.scroll-area'))){
       const shift=vertical?{top:dy}:{left:dx};
       el.scrollBy({...shift,behavior:'smooth'});
       return vertical?'vertical':'horizontal';
     }
     el=el.parentElement;
   }
   return false;
 };

 for(const key of Object.keys(localStorage)) if(/(?:^|\.)last-mode(?:-homescreen)?$/.test(key)) localStorage.removeItem(key);
 const boot = {useMockMcp:true,useMockLanguage:true,useMockUsers:true,useCarVariantMock:true,production:false};
 const values = {CAR_MOCKS_RudiCharismaService:"true",CAR_MOCKS_RudiChassisService:"true",CAR_MOCKS_CAR_VARIANT:'58100',MOCKS_ALL:'true',MOCK_TT_LANGUAGE:'Chinese',MOCK_SYS_CONFIG_DUAL_DISPLAY:'true'};
 for(const [k,v]of Object.entries(values))localStorage.setItem(k,v);
 window.webpackJsonp=window.webpackJsonp||[];
 window.webpackJsonp.push([['labOptions'],{labOptions:(module,exports,load)=>{
  const env=load('DB1y').a;
  Object.assign(env,boot);
  const of=load('ROBh').a;
  const Observable=load('IdLP').a;
  const svc=load('pgjS').h;
  const configuration={name:'Config',id:'local-1',uri:'local/Config',displayCount:'TWO',region:'EU',saleCountry:'DE',variant:'HIGH',kombiDerivate:'FPK',hudDerivate:'MOST_STREAMING',mode:'DEVELOPMENT'};
  const list=(data)=>new Observable(s=>{const handle=setTimeout(()=>{s.next({data,total:data.length,totalPages:1});s.complete()},32);return ()=>clearTimeout(handle)});
  const resources={
    configurations:{isPresent:()=>of(true),retrieveConfigurationObjects:()=>list([configuration]),retrieveConfigurationObject:()=>of(configuration)},
    components:{isPresent:()=>of(true),retrieveComponentObjects:()=>list(['MMI','Navi','Tuner','Media','Audio','Settings','Simulation'].map(name=>({name,componentName:name,state:'PRESENT',id:name,uri:'local/Component/'+name})))},
    persistenceentries:{
      isPresent:()=>of(true),
      retrievePersistenceentryObjects:q=>{
        const obj=q?.search||{};
        if(obj.key==='last-mode')return list([{...obj,valueContainer:'["main","home"]',version:'0'}]);
        if(obj.key==='last-mode-homescreen')return list([{...obj,valueContainer:'dashboard',version:'0'}]);
        return list([]);
      }
    }
  };
  for(const [name,resource] of Object.entries(resources)){
   const field=Object.getOwnPropertyDescriptor(svc.prototype,name);
   Object.defineProperty(svc.prototype,name,{...field,get(){
    const real=field.get.call(this);
    return Object.assign(Object.create(real),resource);
   }});
  }

  const vehicle=load('kg0k').a.prototype;
  const vd=Object.getOwnPropertyDescriptor(vehicle,'vehicleData');
  const baseVehicle={name:'general',id:'sim-vehicle',uri:'local/vehicle/general',steering:'leftHandDrive'};
  Object.defineProperty(vehicle,'vehicleData',{...vd,get(){return Object.assign(Object.create(vd.get.call(this)),{
   isPresent:()=>of(true),
   retrieveVehicleDataObjects:()=>list([baseVehicle]),
   retrieveVehicleDataObject:()=>of(baseVehicle)
  })}});



  // The production AoT constructor creates an unmanaged proxy. Use only the packaged
  // simulation factory for the driver-profile service in this in-memory instance.
  const client=load('orAb').f;
  const start=client.prototype.start;
  const codes={1:'comfort',2:'auto_normal',3:'dynamic_sport',5:'efficiency',7:'individual'};
  const suv = values.CAR_MOCKS_CAR_VARIANT==='53600';
  if(suv)Object.assign(codes,{4:'offroad_level_1',6:'lift'});
  let current=null, simulation,queue=[],sending=false;
  function apply(v) {
    current=Number(v);
    if(!simulation)return;
    const row=simulation.generalSettings.list$$.value[0];
    const profile=simulation.profiles.list$$.value.find(x=>x.name===codes[current]);
    if(!profile||row.activeProfile?.name===profile.name)return;
    sending=true;
    try {simulation.generalSettings.updateGeneralSettingObject(row.id,{activeProfile:profile.uri});}
    finally {sending=false;}
  }
  window.mmiDriver={apply,read:()=>queue.splice(0,queue.length),state:()=>simulation?.generalSettings.list$$.value[0].activeProfile?.name};
  client.prototype.start=function(...args) {
    if(!simulation){
     const entry=load('TpwV').a.forRoot().providers.find(x=>x.provide===client);
     if(entry?.useFactory){
      simulation=entry.useFactory();
      const table=simulation.generalSettings.list$$;
      const row=table.value[0];
      const enabled=row.profileAvailability.filter(x=>Object.values(codes).includes(x.name));
      if(suv){
        const catalog=simulation.profiles.list$$;
        const lift={name:'lift',id:'local-lift',uri:'local/charisma/profiles/lift'};
        if(!catalog.value.some(x=>x.name===lift.name))catalog.next([...catalog.value,lift]);
        if(!enabled.some(x=>x.name===lift.name))enabled.push(lift);
      }
      table.next([{...row,profileAvailability:enabled}]);
      const write=simulation.generalSettings.updateGeneralSettingObject;
      simulation.generalSettings.updateGeneralSettingObject=(id,data)=>{
        const result=write(id,data);
        if(!sending&&data?.activeProfile) {
          const mode=+Object.keys(codes).find(k=>codes[k]===table.value[0]?.activeProfile?.name);
          if(mode&&mode!==current) {queue.push(mode);if(queue.length>4)queue.shift();}
        }
        return result;
      };
      if(current)apply(current);
      console.info('LOCAL drive-select source = bundled simulation');
     }
    }
    if(simulation)this.proxy=simulation;
    return start.apply(this,args);
  };


 }},[['labOptions',84,115]]]);

  const l=setInterval(()=>{
    const node=document.querySelector("au3-main"); const probe=node&&window.ng?.probe(node);
    if(!probe)return;
    clearInterval(l);
    const m=probe.componentInstance;
    probe.injector.get(ng.coreTokens.NgZone).run(()=>{
      m.i18nService.changeLanguage('zh_CN');

    });
  },180);

})();
