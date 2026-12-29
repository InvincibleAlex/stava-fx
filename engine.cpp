#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <AudioAPOTypes.h>
#include <cmath>
#include <cstring>
#include <new>
#include "engine.h"

namespace {
using Callback = DWORD (WINAPI*)(DWORD,void*,DWORD,void*);
struct Peak { int band; float width, q, center, gain; int channels = -1; };
struct Compressor { float gain, threshold, ratio, attack, release; int channels; };
constexpr DWORD decodeFloat = 0x200000 | 256;
constexpr DWORD peakEq = 0x10004, compressor2 = 0x10011;

template<class T> T symbol(HMODULE lib, const char* name) {
    auto ptr = GetProcAddress(lib, name);
    T result;
    static_assert(sizeof(result) == sizeof(ptr));
    std::memcpy(&result, &ptr, sizeof(ptr));
    return result;
}
bool within(float x, float lo, float hi) { return x >= lo && x <= hi; }
}

struct Engine {
    DWORD stream = 0;
    float gain = 1;
    const unsigned char* cursor = nullptr;
    DWORD remaining = 0;
    DWORD (WINAPI* read)(DWORD,void*,DWORD) = nullptr;
    BOOL (WINAPI* release)(DWORD) = nullptr;
    ~Engine() { if (stream) release(stream); }

    static DWORD WINAPI supply(DWORD, void* dst, DWORD bytes, void* context) {
        auto& self = *static_cast<Engine*>(context);
        if (bytes > self.remaining) bytes = self.remaining;
        if (!bytes) return 0;
        std::memcpy(dst, self.cursor, bytes);
        self.cursor += bytes;
        self.remaining -= bytes;
        return bytes;
    }

    bool init(unsigned rate, const Preset& p) {
        auto bass = GetModuleHandleW(L"bass.dll");
        if (!bass || !GetModuleHandleW(L"bass_fx.dll")) return false;
        auto make = symbol<DWORD(WINAPI*)(DWORD,DWORD,DWORD,Callback,void*)>(bass,"BASS_StreamCreate");
        auto attach = symbol<DWORD(WINAPI*)(DWORD,DWORD,int)>(bass,"BASS_ChannelSetFX");
        auto set = symbol<BOOL(WINAPI*)(DWORD,const void*)>(bass,"BASS_FXSetParameters");
        release = symbol<decltype(release)>(bass,"BASS_StreamFree");
        read = symbol<decltype(read)>(bass,"BASS_ChannelGetData");
        if (!make || !attach || !set || !read || !release) return false;
        if (!within(p.bass,0,100) || !within(p.treble,0,100) ||
            !within(p.bassEdge,21,20000) || !within(p.trebleEdge,20,19999)) return false;
        if (!within(p.preampDb,-12,12)) return false;
        gain = float(std::pow(10.0,p.preampDb/20.0));
        stream = make(rate,2,decodeFloat,supply,this);
        if (!stream) return false;
        if (p.limiter) {
            Compressor c{0,-12,10,10,200,-1};
            auto fx = attach(stream,compressor2,1);
            if (!fx || !set(fx,&c)) return false;
        }
        DWORD eq = 0;
        auto band = [&](int id,double center,double gain,double width) {
            if (std::abs(gain)<0.001) return true;
            if (!eq) eq = attach(stream,peakEq,0);
            Peak params{id,float(width),0,float(center),float(gain)};
            return eq && set(eq,&params);
        };
        double freq = 31;
        for (int i=0; i<10; ++i) {
            if (!within(p.eq[i],-15,15) || !band(i+2,freq,p.eq[i],2.5)) return false;
            freq *= std::pow(16000.0/31,1.0/9);
        }
        return band(0,20,p.bass*0.15,2*std::log2(p.bassEdge/20.0)) &&
               band(1,20000,p.treble*0.15,2*std::log2(20000.0/p.trebleEdge));
    }
};

Engine* create(unsigned rate,const Preset* preset) {
    if (!preset || (rate!=44100 && rate!=48000 && rate!=96000)) return nullptr;
    auto e = new(std::nothrow) Engine;
    if (e && e->init(rate,*preset)) return e;
    delete e;
    return nullptr;
}
void destroy(Engine* e) { delete e; }

// Separate buffers allow dry fallback on short reads. No output device is opened.
bool process(Engine* e,const float* input,float* output,unsigned frames) {
    if (!input || !output || input==output || frames>65536) return false;
    const DWORD bytes = frames*8;
    if (e && frames) {
        e->cursor = reinterpret_cast<const unsigned char*>(input);
        e->remaining = bytes;
        auto got = e->read(e->stream,output,bytes);
        e->cursor = nullptr;
        bool ok = got==bytes && !e->remaining;
        e->remaining = 0;
        if (ok) {
            if (e->gain != 1) {
                for (unsigned i=0; i<frames*2; ++i) output[i] *= e->gain;
            }
            return true;
        }
    }
    std::memcpy(output,input,bytes);
    return false;
}


// Offline adapter for the Windows SDK connection format. The host owns scratch
// (capacity * 2 floats) and must never alias it with either endpoint buffer.
extern "C" __declspec(dllexport) bool render(Engine* e, APO_CONNECTION_PROPERTY* in,
        APO_CONNECTION_PROPERTY* out, float* scratch, unsigned capacity) {
    if (!in || !out || !scratch) return false;
    const auto flags = in->u32BufferFlags;
    const auto n = in->u32ValidFrameCount;
    auto src = reinterpret_cast<const float*>(in->pBuffer);
    auto dst = reinterpret_cast<float*>(out->pBuffer);
    out->u32BufferFlags = BUFFER_INVALID;
    out->u32ValidFrameCount = 0;
    if (n>capacity || n>65536 || !dst || !n) return false;
    if (flags == BUFFER_SILENT) {
        // Drain filter state even when Windows leaves stale samples in memory.
        std::memset(scratch,0,n*8);
        src = scratch;
    } else if (flags != BUFFER_VALID || !src) return false;
    if (src==dst) {
        std::memcpy(scratch,src,n*8);
        src = scratch;
    }
    const bool wet = process(e,src,dst,n);
    out->u32ValidFrameCount = n;
    out->u32BufferFlags = BUFFER_SILENT;
    for (unsigned i=0; i<n*2; ++i) {
        if (dst[i]!=0) { out->u32BufferFlags = BUFFER_VALID; break; }
    }
    return wet;
}
