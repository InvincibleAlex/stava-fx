"""Bind Windows sessions to pre-mix APO streams. No PCM is stored."""
import ctypes as c
from concurrent.futures import ThreadPoolExecutor
from functools import cache
from pathlib import Path
from struct import pack_into, unpack_from

import comtypes
from sessions import sessions

kernel=c.WinDLL('kernel32',use_last_error=True)
kernel.OpenFileMappingW.restype=kernel.MapViewOfFile.restype=c.c_void_p
clock=kernel.GetTickCount64
clock.restype=c.c_uint64

# Keep in sync with binding.h. Audio readers ignore stale tokens and leases.
SIZE=21520
ROWS=range(16,SIZE,672)
LEASE=1800

@cache
def matcher():
    lib=c.CDLL(str(Path(__file__).resolve().parent/'build'/'AppMatch.dll'))
    lib.Collect.argtypes=(c.c_uint,c.c_uint,c.POINTER(c.c_uint),c.c_uint,c.POINTER(c.c_uint))
    return lib.Collect

def collect(pid,rate):
    comtypes.CoInitializeEx(0)
    try:
        run=matcher()
        count=c.c_uint()
        hashes=(c.c_uint*65536)()
        if run(pid,rate,hashes,len(hashes),c.byref(count))!=0:
            return set()
        return set(hashes[:count.value])
    finally:
        comtypes.CoUninitialize()

def winner(matches):
    ranked=sorted(matches,key=matches.get,reverse=True)
    if not ranked or matches[ranked[0]]<5:return None
    if len(ranked)>1 and matches[ranked[1]]>=3:return None
    return ranked[0]

class Table:
    def __init__(self,key):
        h=kernel.OpenFileMappingW(6,False,'Global\\StavaFX.Apps.'+key)
        if not h:raise c.WinError(c.get_last_error())
        address=kernel.MapViewOfFile(c.c_void_p(h),6,0,0,SIZE)
        err=c.get_last_error()
        kernel.CloseHandle(c.c_void_p(h))
        if not address:raise c.WinError(err)
        self.mem=(c.c_char*SIZE).from_address(address)
        self.key=key
        self.assigned={}
        self.published=set()

    def close(self):
        if self.published:self.publish({},clock())
        kernel.UnmapViewOfFile(c.c_void_p(c.addressof(self.mem)))

    def streams(self,now):
        rows={}
        for i in ROWS:
            token,seen,cursor,rate=unpack_from('<QQII',self.mem,i)
            if token and now-800<seen<=now+50:
                rows[(i,token)]=(cursor,rate)
        return rows

    def scores(self,start,hashes):
        scores={}
        for row,(cursor,_) in self.streams(clock()).items():
            if row not in start:continue
            n=min(64,(cursor-start[row][0])&0xffffffff)
            history=unpack_from('<128I',self.mem,row[0]+24)
            values={history[2*((cursor-j-1)%64)+k] for j in range(n) for k in (0,1)}
            scores[row]=len(values & hashes)
        return scores

    def publish(self,profiles,now):
        active=set()
        for row,identity in self.assigned.items():
            i,token=row
            if identity[0] not in profiles or unpack_from('<Q',self.mem,i)[0]!=token:continue
            before=unpack_from('<I',self.mem,i+552)[0]
            seq=(before+1)&0xffffffff or 2
            pack_into('<14i',self.mem,i+556+(seq&1)*56,*profiles[identity[0]])
            pack_into('<I',self.mem,i+552,seq)
            pack_into('<Q',self.mem,i+536,token)
            pack_into('<Q',self.mem,i+544,now+LEASE)
            active.add(row)
        for i,token in self.published-active:
            if unpack_from('<Q',self.mem,i+536)[0]==token:
                pack_into('<Q',self.mem,i+544,0)
        if active or self.published:
            pack_into('<Q',self.mem,8,now+LEASE if active else 0)
        self.published=active

class Router:
    def __init__(self):
        self.tables={}
        self.pool=ThreadPoolExecutor(1)
        self.pending=None
        self.retry={}
        self.attempted={}
        self.snapshot={}
        self.status={}

    def close(self):
        for table in self.tables.values():table.close()
        self.tables.clear()
        self.pool.shutdown(wait=False,cancel_futures=True)

    def publish(self,profiles):
        for table in self.tables.values():table.publish(profiles,clock())

    def poll(self,outputs,profiles,visible=False):
        now=clock()
        self.snapshot=sessions(outputs) if profiles or visible else {}
        self.status={}
        for guid,table in list(self.tables.items()):
            if not profiles or guid not in outputs or outputs[guid][1:3]!=(table.key,'Connected'):
                table.close()
                del self.tables[guid]
        jobs=[]
        live=set()
        for guid,apps in self.snapshot.items():
            key=outputs[guid][1]
            active={(name,pid,session) for name,app in apps.items() if name in profiles
                    for pid,session in app.instances}
            if active and guid not in self.tables and key and outputs[guid][2]=='Connected':
                try:self.tables[guid]=Table(key)
                except OSError:pass
            for name,_,_ in active:
                self.status[guid,name]='Matching audio' if guid in self.tables else 'Stream effect unavailable'
        for guid,table in self.tables.items():
            apps=self.snapshot.get(guid,{})
            identities={(name,pid,session) for name,app in apps.items() if name in profiles
                        for pid,session in app.instances}
            live.update((guid,x) for x in identities)
            streams=table.streams(now)
            table.assigned={r:x for r,x in table.assigned.items() if r in streams and x in identities}
            if self.pending and self.pending[0] is table and self.pending[-1].done():
                _,ident,start,future=self.pending
                self.pending=None
                try:hashes=future.result()
                except (OSError,comtypes.COMError):hashes=set()
                row=winner(table.scores(start,hashes))
                if row in streams and ident in identities and row not in table.assigned:
                    table.assigned[row]=ident
                else:self.retry[guid,ident]=now+1100
            for ident in identities:
                if now-self.attempted.get((guid,ident),now)>3500:
                    self.status[guid,ident[0]]='No unique match'
            for ident in identities-set(table.assigned.values()):
                if ident[1]==0:
                    # Windows system sounds have no PID. Only use an isolated session.
                    if len(streams)==1 and sum(a.active for a in apps.values())==1:
                        table.assigned[next(iter(streams))]=ident
                    else:self.status[guid,ident[0]]='Waiting for isolated system audio'
                elif streams and self.retry.get((guid,ident),0)<=now:
                    jobs.append((guid,table,ident,streams))
                elif not streams:self.status[guid,ident[0]]='Waiting for a compatible stream'
            table.publish(profiles,now)
            for identity in table.assigned.values():
                self.status[guid,identity[0]]='Active' if profiles[identity[0]][0] else 'Bypassed'
        self.retry={k:t for k,t in self.retry.items() if t>now}
        self.attempted={k:t for k,t in self.attempted.items() if k in live}
        if self.pending and self.pending[0] not in self.tables.values() and self.pending[-1].done():
            self.pending=None
        if not self.pending and jobs:
            guid,table,ident,streams=jobs[0]
            self.attempted.setdefault((guid,ident),now)
            pack_into('<Q',table.mem,0,now+600)
            self.pending=(table,ident,streams,self.pool.submit(collect,ident[1],outputs[guid][3]))
