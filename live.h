#pragma once
#include <algorithm>
#include <cstring>

// Two slots in one preallocated, data-only page. The writer publishes a new
// sequence after filling the inactive slot. The audio thread never waits.
struct Settings {
    int on,bass,treble,pre,eq[10]; // dB fields in half steps
    bool valid() const {
        if((on!=0 && on!=1)||bass<0||bass>100||treble<0||treble>100||pre<-24||pre>24)return false;
        for(auto g:eq) if(g<-24||g>24)return false;
        return true;
    }
};
struct Page {
    volatile unsigned seq;
    Settings slot[2];
};
static_assert(sizeof(Page)==116);
struct Profile {
    Page* page=nullptr;
    unsigned seq=0;
    ~Profile(){
        if(page){VirtualUnlock(page,sizeof(Page));UnmapViewOfFile(page);}
    }
    void open(REFCLSID key){
        wchar_t path[MAX_PATH],name[40];
        if(!StringFromGUID2(key,name,40))return;
        if(FAILED(StringCchPrintfW(path,MAX_PATH,LR"(C:\Program Files\STAVA FX\%s.bin)",name)))return;
        auto f=CreateFileW(path,GENERIC_READ,FILE_SHARE_READ|FILE_SHARE_WRITE,nullptr,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,nullptr);
        if(f==INVALID_HANDLE_VALUE)return;
        auto h=CreateFileMappingW(f,nullptr,PAGE_READONLY,0,sizeof(Page),nullptr);
        CloseHandle(f);
        if(!h)return;
        auto p=static_cast<Page*>(MapViewOfFile(h,FILE_MAP_READ,0,0,sizeof(Page)));
        CloseHandle(h);
        if(!p)return;
        if(VirtualLock(p,sizeof(Page)))page=p;
        else UnmapViewOfFile(p);
    }
    bool read(Settings& next){
        if(!page)return false;
        auto n=page->seq;
        if(!n || n==seq)return false;
        MemoryBarrier();
        auto s=page->slot[n&1];
        MemoryBarrier();
        if(n!=page->seq || !s.valid())return false;
        seq=n;next=s;return true;
    }
};
struct Bank {
    double state[8][12][2]{},k[12][5]{};
    double gain=1;
    bool enabled=false;
    void configure(const Settings& s,double rate){
        ZeroMemory(state,sizeof(state));
        enabled=s.on!=0;
        if(!enabled)return;
        gain=pow(10.,s.pre/40.);
        for(int j=0;j<12;++j){
            double hz=j==0?20.:j==1?20000.:31*pow(16000./31,(j-2)/9.);
            double width=j==0?2*log2(4.5):j==1?2.:2.5;
            double db=j==0?s.bass*.15:j==1?s.treble*.15:s.eq[j-2]*.5;
            auto& c=k[j];
            if(!db || hz>=rate*.46){c[0]=1;c[1]=c[2]=c[3]=c[4]=0;continue;}
            if(rate==48000 && ((j==0 && s.bass==20)||(j==1 && s.treble==10))){
                memcpy(c,tone[j],sizeof(c));continue;
            }
            double w=6.283185307179586*hz/rate,A=pow(10.,db/40.);
            double a=sin(w)*sinh(.34657359028*width*w/sin(w)),den=1+a/A;
            c[0]=(1+a*A)/den;c[1]=c[3]=-2*cos(w)/den;
            c[2]=(1-a*A)/den;c[4]=(1-a/A)/den;
        }
    }
    double tick(unsigned ch,double v){
        if(!enabled)return v;
        for(int j=0;j<12;++j){
            auto& c=k[j];if(c[0]==1)continue;
            auto& s=state[ch][j];
            double t=c[0]*v+s[0];
            s[0]=c[1]*v-c[3]*t+s[1];s[1]=c[2]*v-c[4]*t;
            if(fabs(s[0])+fabs(s[1])<1e-22)s[0]=s[1]=0;
            v=t;
        }
        return v*gain;
    }
};
