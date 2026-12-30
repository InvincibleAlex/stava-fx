"""Read-only Windows playback session discovery. No audio or mixer edits."""
from dataclasses import dataclass
from pathlib import Path
import comtypes
import psutil
from pycaw.pycaw import AudioUtilities, IAudioSessionControl2, AudioSession
from pycaw.api.audiopolicy import IAudioSessionManager2

@dataclass(frozen=True)
class App:
    name: str
    exe: str
    active: bool
    instances: tuple=()

NAMES={'system':'System sounds','stava-player':'STAVA Player','chrome.exe':'Google Chrome','msedge.exe':'Microsoft Edge',
       'firefox.exe':'Firefox','spotify.exe':'Spotify','discord.exe':'Discord',
       'brave.exe':'Brave','vlc.exe':'VLC','msedgewebview2.exe':'Edge WebView2'}

def identify(session):
    pid=session.ProcessId
    if not pid:
        return 'system','System sounds',''
    try:
        proc=psutil.Process(pid)
        exe=proc.exe()
        key=Path(exe).name.casefold()
        if key in ('python.exe','pythonw.exe') and any(
                Path(p).name.casefold()=='main.py' and 'stava-player' in p.casefold()
                for p in proc.cmdline()[1:]):
            return 'stava-player','STAVA Player',exe
        return key,NAMES.get(key,Path(exe).stem),exe
    except (OSError,psutil.Error):
        return None

def sessions(outputs):
    result={}
    try:enum=AudioUtilities.GetDeviceEnumerator()
    except (comtypes.COMError,OSError):return result
    for guid in outputs:
        apps={}
        try:
            dev=enum.GetDevice('{0.0.0.00000000}.'+guid)
            interface=dev.Activate(IAudioSessionManager2._iid_,comtypes.CLSCTX_ALL,None)
            manager=interface.QueryInterface(IAudioSessionManager2)
            items=manager.GetSessionEnumerator()
            for i in range(items.GetCount()):
                ctl=items.GetSession(i).QueryInterface(IAudioSessionControl2)
                session=AudioSession(ctl)
                state=session.State
                if state==2:continue
                info=identify(session)
                if info is None:
                    if state==1:apps['?']=App('Unknown session','',True)
                    continue
                key,title,path=info
                previous=apps.get(key)
                active=state==1 and not session.SimpleAudioVolume.GetMute()
                instances=previous.instances if previous else ()
                if active:instances+=((session.ProcessId,session.InstanceIdentifier),)
                apps[key]=App(title,path,bool(instances),instances)
            result[guid]=apps
        except (comtypes.COMError,OSError,AttributeError,ValueError):
            # Incomplete snapshots must never be treated as isolated apps.
            continue
    return result
