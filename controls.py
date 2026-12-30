import mmap,struct,re
from pathlib import Path
import os
DIR=Path(os.environ['ProgramFiles'])/'STAVA FX'
PRIMARY='{8AC5E685-2111-43F8-B79D-0B636381A222}'
DEFAULT=[1,20,10,-8]+[0]*10
FLAT=[1,0,0,0]+[0]*10

def publish(key,values):
    if len(values)!=14 or any(type(x)!=int for x in values):
        raise ValueError('Invalid profile')
    with (DIR/(key+'.bin')).open('r+b') as f, mmap.mmap(f.fileno(),4096) as mem:
        prev=struct.unpack_from('<I',mem)[0]
        if prev and struct.unpack_from('<14i',mem,4+(prev&1)*56)==tuple(values):
            return
        seq=(prev+1)&0xffffffff or 2
        struct.pack_into('<14i',mem,4+(seq&1)*56,*values)
        struct.pack_into('<I',mem,0,seq)
import winreg as reg
from pycaw.pycaw import AudioUtilities
import json

RENDER=r'SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio\Render'
SLOT='{d04e05a6-594b-4fb6-a80d-01af5eed7d1d},'
MODE='{d3993a3f-99c2-4402-b5ec-a92a0367664b},7'
HOME=Path(os.environ['LOCALAPPDATA'])/'STAVA FX'
def read(key,name,default=None):
    try:return reg.QueryValueEx(key,name)[0]
    except OSError:return default

DISABLED='{1da5d803-d492-4edd-8c23-e0c0ffee7f0e},5'

def fx_key(single,chain):
    for value in (single,*(chain or [])):
        if isinstance(value,str) and re.fullmatch(r'\{8ac5e685-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\}',value,re.I):
            return value.upper()

def devices():
    result={}
    try: current=AudioUtilities.GetSpeakers().id.split('.')[-1].lower()
    except Exception: current=''
    with reg.OpenKey(reg.HKEY_LOCAL_MACHINE,RENDER) as render:
        for i in range(reg.QueryInfoKey(render)[0]):
            guid=reg.EnumKey(render,i).lower()
            try:
                with reg.OpenKey(render,guid) as device:
                    if read(device,'DeviceState')!=1:continue
                    with reg.OpenKey(device,'Properties') as props:
                        name=read(props,'{b3f8fa53-0004-438e-9003-51a46e139bfc},6','')
                        label=read(props,'{a45c254e-df1c-4efd-8020-67d146a850e0},2','Audio')
                        fmt=read(props,'{f19f064d-082c-4e27-bc73-6882a1bb8e4c},0',bytes(16))
                        channels,rate=struct.unpack_from('<HI',fmt,10)
                        disabled=read(props,DISABLED)==1
                    key=None
                    status='Waiting for automatic setup' if (DIR/'StavaOutputs.exe').exists() else 'Output manager not installed'
                    try:
                        with reg.OpenKey(device,'FxProperties') as fx:
                            found=fx_key(read(fx,SLOT+'7'),read(fx,SLOT+'15'))
                            if found and (DIR/(found+'.bin')).is_file():
                                key=found
                                status='Connected'
                            elif read(fx,SLOT+'1') or read(fx,SLOT+'2'):
                                status='Legacy driver effects'
                            elif read(fx,MODE) and '{C18E2F7E-933D-4965-B7D1-1EEF228D2AF3}' not in [s.upper() for s in read(fx,MODE)]:
                                status='Unsupported driver mode'
                            disabled=disabled or read(fx,DISABLED)==1
                    except OSError:pass
                    if not 1<=channels<=8 or not 8000<=rate<=192000:
                        status='Unsupported channel count or rate'
                    if disabled:status='Windows enhancements off'
                    result[guid]=(name or label,key,status,rate,label)
            except (OSError,ValueError,TypeError,struct.error):continue
    return current,result

class Store:
    def __init__(self,path=HOME/'profiles.json'):
        self.path=path
        self.known={}
        if path.parent==HOME:
            # Include registered but currently unplugged devices at startup.
            try:
                with reg.OpenKey(reg.HKEY_LOCAL_MACHINE,RENDER) as render:
                    for i in range(reg.QueryInfoKey(render)[0]):
                        guid=reg.EnumKey(render,i).lower()
                        try:
                            with reg.OpenKey(render,guid+r'\FxProperties') as fx:
                                key=fx_key(read(fx,SLOT+'7'),read(fx,SLOT+'15'))
                                if key:self.known[guid]=key
                        except OSError:continue
            except OSError:pass
        self.data={'global':DEFAULT.copy(),'per':False,'outputs':{},'presets':{}}
        if path.is_file():
            self.data.update(json.loads(path.read_text(encoding='utf8')))
    def initialize_app_default(self):
        # Seed the actual endpoint once. No process matching is needed for
        # apps that use the default, even with the tray closed.
        d=self.data
        name=next((k for k in d['presets'] if k.casefold()=='main'),None)
        if not name or 'appDefault' in d:return False
        previous=d['global']
        d['global']=[previous[0],*d['presets'][name][1:]]
        for key,rule in list(d.get('apps',{}).items()):
            if rule==previous:
                del d['apps'][key]
            elif rule[1:]==previous[1:]:
                d['apps'][key]=[rule[0],*d['global'][1:]]
        d['appDefault']=name
        return True

    def next_app_title(self,name):
        prefix=name.strip()+' '
        pattern=re.compile(re.escape(prefix)+r'([0-9]+)',re.IGNORECASE)
        numbers=(int(m[1]) for title in self.data['presets']
                 if (m:=pattern.fullmatch(title)))
        return prefix+str(max(numbers,default=0)+1)

    def get(self,guid):
        d=self.data
        return d['outputs'].get(guid,d['global']).copy() if d['per'] else d['global'].copy()
    def change(self,guid,p):
        if self.data['per']:self.data['outputs'][guid]=p.copy()
        else:self.data['global']=p.copy()
    def save(self):
        self.path.parent.mkdir(exist_ok=True,parents=True)
        tmp=self.path.with_suffix('.tmp')
        tmp.write_text(json.dumps(self.data,indent=2),encoding='utf8')
        tmp.replace(self.path)
    def sync(self,entries):
        # Keep previously paired devices in sync while they are unplugged.
        self.known.update({guid:row[1] for guid,row in entries.items() if row[1]})
        failed=[]
        if self.path.parent==HOME and (DIR/'global.bin').exists():
            try:publish('global',self.data['global'])
            except OSError as err:failed.append(str(err))
        for guid,key in self.known.copy().items():
            try:publish(key,self.get(guid))
            except FileNotFoundError:self.known.pop(guid,None)
            except OSError as err:failed.append(str(err))
        if failed:raise OSError(failed[0])
