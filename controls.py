import mmap,struct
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
        seq=(struct.unpack_from('<I',mem)[0]+1)&0xffffffff or 2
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
                    key=None
                    status='Unavailable'
                    try:
                        with reg.OpenKey(device,'FxProperties') as fx:
                            efx=read(fx,SLOT+'7','').upper()
                            if efx.startswith('{8AC5E685-') and (DIR/(efx+'.bin')).is_file():
                                key=efx
                                status='Connected'
                            elif efx or read(fx,SLOT+'15') or read(fx,MODE):
                                status='Manufacturer effects in use'
                            else:status='Available'
                            if read(fx,'{1da5d803-d492-4edd-8c23-e0c0ffee7f0e},5')==1:
                                status='Windows enhancements off'
                    except OSError:pass
                    if channels!=2 or not 44100<=rate<=192000:
                        status='Requires stereo at 44.1–192 kHz'
                    result[guid]=(name or label,key,status,rate,label)
            except (OSError,ValueError,struct.error):continue
    return current,result

class Store:
    def __init__(self,path=HOME/'profiles.json'):
        self.path=path
        self.data={'global':DEFAULT.copy(),'per':False,'outputs':{},'presets':{}}
        if path.is_file():
            self.data.update(json.loads(path.read_text(encoding='utf8')))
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
        for guid,(_,key,*_) in entries.items():
            if key:publish(key,self.get(guid))
