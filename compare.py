"""Compare native PCM blocks against the player's actual effect setters."""
import ctypes as c
import math
from pathlib import Path
import random
import sys


root = Path(__file__).resolve().parent
player = Path(sys.argv[1]).resolve() if len(sys.argv)>1 else root.parent / "stava-player"
sys.path.insert(0, str(player))
from audio.audio_engine import AudioEngine

bass = c.WinDLL(str(player / "libs/bass.dll"))
fx = c.WinDLL(str(player / "libs/bass_fx.dll"))
native = c.CDLL(str(root / "build/stava.dll"))
print("BASS", hex(bass.BASS_GetVersion()), "FX", hex(fx.BASS_FX_GetVersion()))
assert bass.BASS_Init(0,48000,0,None,None)
# The player resolves the parameter setter from either library.
fx.BASS_FXSetParameters = bass.BASS_FXSetParameters
u, ptr = c.c_uint, c.c_void_p
bass.BASS_StreamCreate.argtypes = [u,u,u,ptr,ptr]
bass.BASS_StreamCreate.restype = u
bass.BASS_ChannelGetData.argtypes = [u,ptr,u]
bass.BASS_StreamPutData.argtypes = [u,ptr,u]
native.create.argtypes = [u,ptr]
native.create.restype = ptr
native.process.argtypes = [ptr,ptr,ptr,u]
native.process.restype = c.c_bool
native.destroy.argtypes = [ptr]

class Preset(c.Structure):
    _fields_ = [('bass',c.c_float),('treble',c.c_float),('low',c.c_float),
                ('high',c.c_float),('eq',c.c_float*10),('limit',u),('preamp',c.c_float)]

class Connection(c.Structure):
    _fields_ = [('data',ptr),('frames',u),('flags',u),('signature',u)]

native.render.argtypes = [ptr,ptr,ptr,ptr,u]
native.render.restype = c.c_bool

def check_adapter():
    p = Preset(0,0,90,10000)
    p.preamp = -6
    e = native.create(48000,c.byref(p))
    assert e
    samples = (c.c_float*128)(*([.5]*128))
    scratch = (c.c_float*128)()
    buf = Connection(c.addressof(samples),64,1,0)
    def run():
        return native.render(e,c.byref(buf),c.byref(buf),scratch,64)
    assert run() and buf.flags==1 and all(abs(x-.5*10**(-6/20))<1e-7 for x in samples)
    buf.flags = 2
    assert run() and buf.flags==2 and not any(samples)
    buf.frames = 65
    assert not run() and buf.flags==0 and buf.frames==0
    native.destroy(e)
    print("Adapter: preamp, in-place, silent and oversized blocks passed")

check_adapter()

def reference(rate,p,pcm):
    e = AudioEngine.__new__(AudioEngine)
    e.bass,e.bass_fx = bass,fx
    e.stream = bass.BASS_StreamCreate(rate,2,0x200100,ptr(-1),None)
    assert e.stream
    e.master_dsp_enabled = True
    e._fx_type_ids,e._applied_eq,e._eq_bands_gains = {},{},{}
    e.fx_eq_handle = e.fx_limit_handle = 0
    e._limiter_applied = e._eq_unavailable_logged = False
    e.limiter_on = p.limit
    e.bass_shelf_freq,e.treble_shelf_freq = p.low,p.high
    e._apply_limiter_internal()
    freq = 31.
    for i,db in enumerate(p.eq):
        e.set_parametric_eq(i+2,freq,db)
        freq *= (16000/31)**(1/9)
    e.set_bass_knob(p.bass)
    e.set_treble_knob(p.treble)
    output = (c.c_float*len(pcm))()
    size = c.sizeof(output)
    assert bass.BASS_StreamPutData(e.stream,pcm,size)==size
    assert bass.BASS_ChannelGetData(e.stream,output,size)==size
    bass.BASS_StreamFree(e.stream)
    return output

def compare(rate):
    rng = random.Random(37)
    n = rate//2
    pcm = (c.c_float*(2*n))()
    for i in range(n):
        pcm[i*2] = .45*math.sin(2*math.pi*53*i/rate)
        pcm[i*2+1] = rng.uniform(-.45,.45)
    p = Preset(0,0,90,10000)
    assert not native.create(32000,c.byref(p))
    dry = (c.c_float*len(pcm))()
    assert not native.process(None,pcm,dry,n)
    assert bytes(dry)==bytes(pcm)
    for case in ('flat','knobs','graphic','combined','limited'):
        if case in ('knobs','combined'):
            p.bass,p.treble = 40,20
        if case=='graphic':
            p.bass,p.treble = 0,0
            p.eq[:] = [2,-2,3,-4,1,-1,1,2,-1,1]
        p.limit = case=='limited'
        ref = reference(rate,p,pcm)
        assert (bytes(ref)==bytes(pcm)) == (case=='flat')
        for block in (64,480,1024):
            engine = native.create(rate,c.byref(p))
            assert engine, bass.BASS_ErrorGetCode()
            out = (c.c_float*len(pcm))()
            scratch = (c.c_float*(block*2))()
            for pos in range(0,n,block):
                frames = min(block,n-pos)
                src = Connection(c.addressof(pcm)+pos*8,frames,1,0)
                dst = Connection(c.addressof(out)+pos*8,0,0,0)
                assert native.render(engine,c.byref(src),c.byref(dst),scratch,block)
                assert dst.frames==frames and dst.flags==1
            native.destroy(engine)
            error=max(abs(a-b) for a,b in zip(out,ref))
            assert all(map(math.isfinite,out)) and error<1e-6,(rate,case,block,error)
            print(rate,case,block,error)

for rate in (44100,48000,96000):
    compare(rate)
bass.BASS_Free()
