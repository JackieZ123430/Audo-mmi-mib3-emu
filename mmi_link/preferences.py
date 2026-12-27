"""Per-car local settings. Never persist handset, call, trip or pairing data here."""
from pathlib import Path
import json, os, re

switches={
    'wiper':{'rainSensorCtrl'},
    'lighting':{'doorContact', 'dayTimeRunningLight', 'comingLeavingHomeLight','headLightAssistant'},
    'parking':{'autoActivation','soundFront','soundRear','apsMute','rcta','maneuverAssist'},
    'havc':{'airCirculationAutomatic','row1AuxiliaryHeating','airCleaningIonisation','sync'},
    'time':{'automaticTime','timeZoneAutomatic'},
    'units':{'pressureUnit','distanceUnit','liquidConsumptionUnit','electricalConsumptionUnit','volumeUnit',
             'temperatureUnit','speedUnit','dateFormat','timeFormat'}
}
tones={'TREBLE','BASS','BALANCE','GALA','SUBWOOFER','SURROUND'}
def valid(k,v):
    if not isinstance(k,str) or len(k)>72:return False
    if k=='local-mmi-favorites':
        return isinstance(v,list) and len(v)<=13 and len({str(x)for x in v})==len(v) and all(
            isinstance(x,str) and re.fullmatch(r'(?:FM-[1-8]|AM-[1-5])',x)for x in v)
    if k=='lighting.activeProfile':return isinstance(v,str) and bool(re.fullmatch(r'profile[1-8]',v))
    if k=='media.volume':return type(v) is int and 0<=v<=100
    domain,_,name=k.partition('.')
    if domain=='sound' and name in tones:return type(v) is int and -32<=v<=100
    if domain=='lighting' and re.fullmatch(r'profile[1-8]_brightness',name):return type(v) is int and 0<=v<=100
    return name in switches.get(domain,set()) and isinstance(v,str) and bool(re.fullmatch(r'[a-zA-Z0-9_ /()]{1,20}',v))

class Store:
    def __init__(self,folder,model):
        assert model in ('53600','58100')
        self.path=Path(folder)/('settings-'+model+'.json')
        self.values={}
        try:
            if self.path.stat().st_size>16384:return
            raw=json.loads(self.path.read_text('utf8'))
            if isinstance(raw,dict):self.values={k:v for k,v in raw.items() if valid(k,v)}
        except (OSError,ValueError,RecursionError):pass
    def put(self,k,v):
        if not valid(k,v) or self.values.get(k)==v:return False
        new=dict(self.values);new[k]=v
        self.path.parent.mkdir(exist_ok=True,parents=True)
        tmp=self.path.with_suffix('.part')
        tmp.write_text(json.dumps(new,ensure_ascii=True,indent=1),'utf8')
        os.replace(tmp,self.path)
        self.values=new
        return True
