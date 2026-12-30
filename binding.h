#pragma once
#include "fingerprint.h"
constexpr unsigned streamCode=0x8ac5e686;
struct Assignment {
    volatile LONG64 owner;
    volatile LONG64 deadline;
    Page page;
};
struct StreamRow {
    volatile LONG64 token;
    volatile LONG64 seen;
    volatile unsigned cursor;
    unsigned hz;
    volatile unsigned history[64][2];
    Assignment rule;
};
struct Routes {
    volatile LONG64 observe,enable;
    StreamRow rows[32];
};
static_assert(sizeof(StreamRow)==672 && sizeof(Routes)==21520);
struct Binding {
    Routes* mem=nullptr;
    StreamRow* row=nullptr;
    LONG64 token=0;
    bool stream=false;
    unsigned cursor=0;
    static bool fresh(LONG64 expiry,LONG64 now){return expiry>now && expiry<=now+4000;}
    void open(CLSID key){
        stream=key.Data1==streamCode;
        key.Data1=0x8ac5e685;
        wchar_t guid[40],name[96];
        StringFromGUID2(key,guid,40);
        StringCchPrintfW(name,96,LR"(Global\StavaFX.Apps.%s)",guid);
        auto h=OpenFileMappingW(FILE_MAP_WRITE,FALSE,name);
        if(!h)return;
        auto p=static_cast<Routes*>(MapViewOfFile(h,FILE_MAP_WRITE,0,0,sizeof(Routes)));
        CloseHandle(h);
        if(!p)return;
        if(!VirtualLock(p,sizeof(Routes))){UnmapViewOfFile(p);return;}
        mem=p;
    }
    void release(){
        if(row && row->token==token){
            ZeroMemory((void*)row->history,sizeof(row->history));
            row->seen=0;
            InterlockedExchange64(&row->token,0);
        }
        row=nullptr;
    }
    ~Binding(){
        release();
        if(mem){VirtualUnlock(mem,sizeof(Routes));UnmapViewOfFile(mem);}
    }
    void begin(unsigned hz){
        release();
        if(!mem||!stream)return;
        LARGE_INTEGER q; QueryPerformanceCounter(&q);
        token=q.QuadPart;
        for(auto& r:mem->rows){
            auto old=r.token;
            if(old && (r.seen==0 || LONG64(GetTickCount64())-r.seen<15000))continue;
            if(InterlockedCompareExchange64(&r.token,token,old)!=old)continue;
            row=&r;r.hz=hz;r.seen=GetTickCount64();r.cursor=cursor=0;
            ZeroMemory((void*)r.history,sizeof(r.history));
            break;
        }
    }
    bool overrideFor(Settings& dst,LONG64 now)const {
        if(!row || row->token!=token)return false;
        auto& control=row->rule;
        if(control.owner!=token || !fresh(control.deadline,now))return false;
        const auto n=control.page.seq;
        MemoryBarrier();
        auto v=control.page.slot[n&1];
        MemoryBarrier();
        if(n==0||n!=control.page.seq||control.owner!=token||!v.valid())return false;
        dst=v;return true;
    }
    void log(unsigned a,unsigned b){
        if(!row || row->token!=token || (!a&&!b))return;
        row->history[cursor%64][0]=a;
        row->history[cursor%64][1]=b;
        MemoryBarrier();
        row->cursor=++cursor;
    }
};
