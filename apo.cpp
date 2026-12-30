#include <windows.h>
#include <baseaudioprocessingobject.h>
#include <new>
#include <cmath>
#include "tone.h"
#include "live.h"
#include "binding.h"

static const CLSID id={0x8ac5e685,0x2111,0x43f8,{0xb7,0x9d,0x0b,0x63,0x63,0x81,0xa2,0x22}};
static const APO_REG_PROPERTIES props={id,APO_FLAG(APO_FLAG_DEFAULT|APO_FLAG_INPLACE),
    L"STAVA FX Tone",L"STAVA FX",1,0,1,1,1,1,ULONG_MAX,1,{__uuidof(IAudioProcessingObject)}};
static LONG objects;
class Effect final:public CBaseAudioProcessingObject, public IAudioSystemEffects2 {
    LONG refs=1;
    Profile profile;
    Binding binding;
    Settings applied{};
    Bank banks[2];
    Settings current{1,20,10,-8,{}};
    unsigned index=0,fade=0,span=480;
    double rate=48000;
    APO_REG_PROPERTIES registration=props;
    bool active=false;
    UINT32 capacity=0;
public:
    struct Inner final: IUnknown {
        Effect* owner;
        explicit Inner(Effect* p):owner(p){}
        HRESULT STDMETHODCALLTYPE QueryInterface(REFIID i,void** p) override {
            if(!p) return E_POINTER;
            if(i==IID_IUnknown){*p=this;AddRef();return S_OK;}
            return owner->query(i,p);
        }
        ULONG STDMETHODCALLTYPE AddRef() override {return InterlockedIncrement(&owner->refs);}
        ULONG STDMETHODCALLTYPE Release() override {
            auto n=InterlockedDecrement(&owner->refs);
            if(!n) delete owner;
            return n;
        }
    } inner{this};
    IUnknown* controlling;
    explicit Effect(IUnknown* outer,REFCLSID key):CBaseAudioProcessingObject(&props),controlling(outer?outer:&inner){registration.clsid=key;m_pRegProperties=&registration;binding.open(key);CLSID base=key;base.Data1=id.Data1;profile.open(base);InterlockedIncrement(&objects);}
    ~Effect(){InterlockedDecrement(&objects);}
    HRESULT STDMETHODCALLTYPE QueryInterface(REFIID i,void** p) override {return controlling->QueryInterface(i,p);}
    HRESULT query(REFIID i,void** p) {
        *p=nullptr;
        if(i==__uuidof(IAudioProcessingObject)) *p=static_cast<IAudioProcessingObject*>(this);
        else if(i==__uuidof(IAudioProcessingObjectRT)) *p=static_cast<IAudioProcessingObjectRT*>(this);
        else if(i==__uuidof(IAudioProcessingObjectConfiguration)) *p=static_cast<IAudioProcessingObjectConfiguration*>(this);
        else if(i==__uuidof(IAudioSystemEffects2)) *p=static_cast<IAudioSystemEffects2*>(this);
        else if(i==__uuidof(IAudioSystemEffects)) *p=static_cast<IAudioSystemEffects*>(this);
        else {return E_NOINTERFACE;}
        AddRef(); return S_OK;
    }
    ULONG STDMETHODCALLTYPE AddRef() override {return controlling->AddRef();}
    ULONG STDMETHODCALLTYPE Release() override {return controlling->Release();}
    HRESULT STDMETHODCALLTYPE GetEffectsList(GUID** ids, UINT* count,HANDLE) override {
        if(!ids || !count) return E_POINTER;
        *count=0;
        *ids=static_cast<GUID*>(CoTaskMemAlloc(sizeof(GUID)));
        if(!*ids) return E_OUTOFMEMORY;
        **ids=registration.clsid; *count=1;return S_OK;
    }
    HRESULT STDMETHODCALLTYPE Initialize(UINT32,BYTE*) override {m_bIsInitialized=true;return S_OK;}
    HRESULT STDMETHODCALLTYPE Reset() override {profile.read(current);applied=current;
        if(binding.stream)applied.on=0;
        banks[index].configure(applied,rate);fade=0;return S_OK;}
    HRESULT STDMETHODCALLTYPE LockForProcess(UINT32 n,APO_CONNECTION_DESCRIPTOR** a,UINT32 m,APO_CONNECTION_DESCRIPTOR** b) override {
        HRESULT hr=CBaseAudioProcessingObject::LockForProcess(n,a,m,b);
        if(FAILED(hr)) return hr;
        capacity=min(a[0]->u32MaxFrameCount,b[0]->u32MaxFrameCount);
        rate=GetFramesPerSecond();
        active=rate>=8000 && rate<=192000 && m_u32SamplesPerFrame>=1 && m_u32SamplesPerFrame<=8;
        span=unsigned(rate*.012);
        if(!binding.mem)binding.open(registration.clsid);
        binding.begin(unsigned(rate));
        return Reset();
    }
    void STDMETHODCALLTYPE APOProcess(UINT32 n,APO_CONNECTION_PROPERTY** a,UINT32 m,APO_CONNECTION_PROPERTY** b) override {
        if(n!=1 || m!=1 || !a || !b || !*a || !*b) return;
        auto& in=**a; auto& out=**b;
        auto count=in.u32ValidFrameCount;
        auto flags=in.u32BufferFlags;
        auto x=reinterpret_cast<const float*>(in.pBuffer);
        auto y=reinterpret_cast<float*>(out.pBuffer);
        out.u32BufferFlags=BUFFER_INVALID; out.u32ValidFrameCount=0;
        if(!m_bIsLocked || count>capacity || !y || (flags!=BUFFER_SILENT && (flags!=BUFFER_VALID || !x))) return;
        out.u32ValidFrameCount=count;
        const auto now=LONG64(GetTickCount64());
        const bool split=binding.mem && Binding::fresh(binding.mem->enable,now);
        const auto channels=m_u32SamplesPerFrame;
        if(binding.row && binding.row->token==binding.token)binding.row->seen=now;
        const bool observe=active && binding.row && flags==BUFFER_VALID && count>=32 &&
            Binding::fresh(binding.mem->observe,now);
        const auto before=observe?fingerprint(x+(count/2-16)*channels,channels):0;
        if(!active || split!=binding.stream || (binding.stream&&!binding.row)){
            if(observe)binding.log(before,before);
            if(flags==BUFFER_VALID && x!=y) memcpy(y,x,size_t(count)*m_u32SamplesPerFrame*sizeof(float));
            out.u32BufferFlags=flags; return;
        }
        profile.read(current);
        Settings wanted=current;
        if(split)binding.overrideFor(wanted,now);
        if(!fade && memcmp(&wanted,&applied,sizeof(wanted))!=0){
            applied=wanted;
            banks[index^1].configure(wanted,rate);
            fade=span;
        }
        bool sound=false;
        for(UINT32 i=0;i<count*channels;++i){
            const auto ch=i%channels;
            double v=flags==BUFFER_SILENT?0:x[i];
            if(!std::isfinite(v)) v=0;
            double wet=banks[index].tick(ch,v);
            if(fade){
                double mix=double(fade)/span;
                wet=wet*mix+banks[index^1].tick(ch,v)*(1-mix);
                if(ch+1==channels && --fade==0)index^=1;
            }
            v=wet;
            y[i]=float(max(-1.,min(1.,v)));
            sound |= y[i]!=0;
        }
        if(observe)binding.log(before,fingerprint(y+(count/2-16)*channels,channels));
        out.u32BufferFlags=sound?BUFFER_VALID:BUFFER_SILENT;
    }
};
class Factory final:public IClassFactory {
    LONG refs=1;
public:
    CLSID key;
    explicit Factory(REFCLSID c):key(c){InterlockedIncrement(&objects);}
    ~Factory(){InterlockedDecrement(&objects);}
    ULONG STDMETHODCALLTYPE AddRef() override {return InterlockedIncrement(&refs);}
    ULONG STDMETHODCALLTYPE Release() override {auto n=InterlockedDecrement(&refs);if(!n) delete this;return n;}
    HRESULT STDMETHODCALLTYPE QueryInterface(REFIID i,void** p) override {
        if(!p) return E_POINTER;
        *p=nullptr;
        if(i!=IID_IUnknown && i!=IID_IClassFactory) return E_NOINTERFACE;
        *p=this;AddRef();return S_OK;
    }
    HRESULT STDMETHODCALLTYPE CreateInstance(IUnknown* outer,REFIID i,void** p) override {
        if(outer && i!=IID_IUnknown) return CLASS_E_NOAGGREGATION;
        auto o=new(std::nothrow) Effect(outer,key);
        if(!o) return E_OUTOFMEMORY;
        auto hr=o->inner.QueryInterface(i,p);o->inner.Release();return hr;
    }
    HRESULT STDMETHODCALLTYPE LockServer(BOOL on) override {InterlockedExchangeAdd(&objects,on?1:-1);return S_OK;}
};
STDAPI DllCanUnloadNow(){return objects?S_FALSE:S_OK;}
STDAPI DllGetClassObject(REFCLSID c,REFIID i,void** p){
    if(c.Data1!=id.Data1 && c.Data1!=streamCode) return CLASS_E_CLASSNOTAVAILABLE;
    auto f=new(std::nothrow) Factory(c);
    if(!f) return E_OUTOFMEMORY;
    auto hr=f->QueryInterface(i,p); f->Release();return hr;
}
