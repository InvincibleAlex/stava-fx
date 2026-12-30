#include <windows.h>
#include <mmdeviceapi.h>
#include <audioclient.h>
#include <baseaudioprocessingobject.h>
#include <cstdio>
#include <cmath>
#include <initializer_list>

#include <cassert>
#include <wrl/client.h>
using Microsoft::WRL::ComPtr;
#define OK(call) do{HRESULT hr=(call);if(FAILED(hr)){printf("%d %lx\n",__LINE__,hr);return 1;}}while(0)
int main(int argc,char**){
    OK(CoInitializeEx(nullptr,COINIT_MULTITHREADED));
    ComPtr<IMMDeviceEnumerator> devices;
    OK(CoCreateInstance(__uuidof(MMDeviceEnumerator),nullptr,CLSCTX_ALL,IID_PPV_ARGS(&devices)));
    ComPtr<IMMDevice> dev;
    OK(devices->GetDefaultAudioEndpoint(eRender,eMultimedia,&dev));
    wchar_t* name=nullptr; OK(dev->GetId(&name)); printf("Default %ls\n",name); CoTaskMemFree(name);
    ComPtr<IAudioClient> client;
    OK(dev->Activate(__uuidof(IAudioClient),CLSCTX_ALL,nullptr,&client));
    WAVEFORMATEX* wf=nullptr; OK(client->GetMixFormat(&wf));
    printf("Mix %lu Hz %d channels %d bits\n",wf->nSamplesPerSec,wf->nChannels,wf->wBitsPerSample);
    if(wf->nChannels!=2 || wf->nSamplesPerSec!=48000 || wf->wBitsPerSample!=32) return 2;
    if(argc>1){
        CLSID cid;OK(CLSIDFromString(L"{8AC5E685-2111-43F8-B79D-0B636381A222}",&cid));
        ComPtr<IAudioProcessingObject> installed;OK(CoCreateInstance(cid,nullptr,CLSCTX_INPROC_SERVER,IID_PPV_ARGS(&installed)));
        printf("COM OK\n");
        OK(client->Initialize(AUDCLNT_SHAREMODE_SHARED,0,1000000,0,wf,nullptr));
        ComPtr<IAudioRenderClient> sink;OK(client->GetService(IID_PPV_ARGS(&sink)));
        UINT32 size;OK(client->GetBufferSize(&size));
        OK(client->Start());
        ComPtr<IAudioEffectsManager> mgr;
        if(SUCCEEDED(client->GetService(IID_PPV_ARGS(&mgr)))){
            AUDIO_EFFECT* list=nullptr;UINT32 cnt=0;
            OK(mgr->GetAudioEffects(&list,&cnt));
            printf("%u effects\n",cnt);
            for(unsigned i=0;i<cnt;i++){
                wchar_t g[60]; StringFromGUID2(list[i].id,g,60);
                printf("%ls %d\n",g,list[i].state);
            }
            CoTaskMemFree(list);
        }
        for(int i=0;i<100;i++){
            UINT32 used;OK(client->GetCurrentPadding(&used));
            if(size>used){
                BYTE* data;
                OK(sink->GetBuffer(size-used,&data));
                OK(sink->ReleaseBuffer(size-used,AUDCLNT_BUFFERFLAGS_SILENT));
            }
            Sleep(20);
        }
        OK(client->Stop());CoTaskMemFree(wf);puts("Shared playback OK");return 0;
    }
    // Exercise the standalone DLL without reading an installed endpoint profile.
    ComPtr<IAudioMediaType> fmt;
    OK(CreateAudioMediaType(wf,sizeof(*wf)+wf->cbSize,&fmt));
    CoTaskMemFree(wf);
    auto dll=LoadLibraryW(L"StavaTone.dll");assert(dll);
    auto get=reinterpret_cast<decltype(&DllGetClassObject)>(GetProcAddress(dll,"DllGetClassObject"));assert(get);
    CLSID cls;OK(CLSIDFromString(L"{8AC5E685-0000-0000-0000-000000000001}",&cls));
    ComPtr<IClassFactory> f;OK(get(cls,IID_PPV_ARGS(&f)));
    ComPtr<IAudioProcessingObject> obj;OK(f->CreateInstance(nullptr,IID_PPV_ARGS(&obj)));
    ComPtr<IAudioProcessingObjectRT> rt; OK(obj.As(&rt));
    ComPtr<IAudioProcessingObjectConfiguration> cfg;OK(obj.As(&cfg));
    OK(obj->Initialize(0,nullptr));
    float buf[960]{},dst[960]{};
    APO_CONNECTION_DESCRIPTOR a{APO_CONNECTION_BUFFER_TYPE_EXTERNAL,UINT_PTR(buf),480,fmt.Get(),APO_CONNECTION_DESCRIPTOR_SIGNATURE};
    auto b=a; b.pBuffer=UINT_PTR(dst);
    auto pa=&a,pb=&b;
    OK(cfg->LockForProcess(1,&pa,1,&pb));
    APO_CONNECTION_PROPERTY x{a.pBuffer,480,BUFFER_VALID,APO_CONNECTION_PROPERTY_SIGNATURE},y=x;
    auto px=&x,py=&y;
    for(int freq:{60,1000,12000}){
        double power=0;
        for(int k=0;k<100;k++){
            for(int i=0;i<480;i++) buf[i*2]=float(0.1*sin(6.283185307179586*freq*(480*k+i)/48000));
            y.pBuffer=k%2?a.pBuffer:b.pBuffer;
            rt->APOProcess(1,&px,1,&py);
            assert(y.u32BufferFlags==BUFFER_VALID && y.u32ValidFrameCount==480);
            auto out=reinterpret_cast<float*>(y.pBuffer);
            for(int i=0;i<480;i++){
                assert(out[i*2+1]==0 && std::isfinite(out[i*2]));
                if(k>=50) power+=out[i*2]*out[i*2];
            }
        }
        double db=10*log10(power/120);
        printf("%d Hz %.4f dB\n",freq,db);
        assert(fabs(db-(freq==60?-1.838:freq==1000?-3.520:-2.513))<0.01);
    }
    x.u32BufferFlags=BUFFER_SILENT;
    for(int k=0;k<200;k++) rt->APOProcess(1,&px,1,&py);
    assert(y.u32BufferFlags==BUFFER_SILENT);
    OK(cfg->UnlockForProcess());
    for(unsigned channels:{1u,2u,6u,8u}){
        for(unsigned rate:{8000u,16000u,44100u,48000u,96000u,192000u}){
            UNCOMPRESSEDAUDIOFORMAT af{KSDATAFORMAT_SUBTYPE_IEEE_FLOAT,channels,4,32,float(rate),0};
            ComPtr<IAudioMediaType> media;
            OK(CreateAudioMediaTypeFromUncompressedAudioFormat(&af,&media));
            float input[8*480]{},output[8*480]{};
            a.pFormat=b.pFormat=media.Get();
            a.pBuffer=x.pBuffer=UINT_PTR(input);
            b.pBuffer=y.pBuffer=UINT_PTR(output);
            OK(cfg->LockForProcess(1,&pa,1,&pb));
            x.u32BufferFlags=BUFFER_VALID;
            for(int j=0;j<240;++j){
                for(unsigned i=0;i<480;i++)input[channels*i+channels-1]=.1f;
                rt->APOProcess(1,&px,1,&py);
                assert(y.u32ValidFrameCount==480 && y.u32BufferFlags==BUFFER_VALID);
                for(unsigned i=0;i<480*channels;i++){
                    assert(std::isfinite(output[i]));
                    if(i%channels!=channels-1)assert(output[i]==0);
                }
            }
            printf("%u %u %f\n",channels,rate,output[480*channels-1]);
            assert(fabs(output[480*channels-1]-.0630957)<.001);
            OK(cfg->UnlockForProcess());
        }
    }
    puts("PASS: 24 formats, channel isolation, reset, silence and reference");
}
