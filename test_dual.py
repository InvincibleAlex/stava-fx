"""Opt-in live 48 kHz test. Two quiet sources, no edits to user profiles."""
import re
import shutil
import subprocess
import time
from pathlib import Path
from controls import devices
from routing import Router

def run():
    guid,outputs=devices()
    assert outputs[guid][2:4]==('Connected',48000)
    profiles={'sourcea.exe':[1,50,0,0]+[0]*10,'sourceb.exe':[0,80,40,20]+[0]*10}
    router=Router()
    children=[]
    try:
        for name in profiles:
            exe=Path('build')/name
            shutil.copyfile('build/measure.exe',exe)
            children.append(subprocess.Popen([exe,name[6]],stdout=subprocess.PIPE,text=True))
        last=None
        while any(p.poll() is None for p in children):
            router.poll({guid:outputs[guid]},profiles)
            if last!=router.status:
                print(router.status,flush=True)
                last=router.status
            time.sleep(.16)
        gains=[]
        for p in children:
            out=p.communicate()[0]
            print(out)
            assert p.returncode==0
            gains.append([float(x) for x in re.findall(r'Hz ([-.0-9]+) dB',out)])
        a,b=gains
        assert len(a)==len(b)==3 and 5<a[0]<5.5 and max(map(abs,a[1:]+b))<.1
        print('PASS simultaneous bass and bypass')
    finally:
        router.close()
        for p in children:
            if p.poll() is None:p.terminate()
            p.wait()

if __name__=='__main__':run()
