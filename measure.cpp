#include <windows.h>
#include <mmdeviceapi.h>
#include <audioclient.h>
#include <wrl/client.h>
#include <cmath>
#include <cstdio>
#include <complex>
using Microsoft::WRL::ComPtr;
#define OK(call) do { HRESULT hr=(call); if(FAILED(hr)){printf("line %d %lx\n",__LINE__,hr);return 1;} }while(0)
int wmain(int argc,wchar_t** argv){
    OK(CoInitializeEx(nullptr,COINIT_MULTITHREADED));
    ComPtr<IMMDeviceEnumerator> en;
    OK(CoCreateInstance(__uuidof(MMDeviceEnumerator),nullptr,CLSCTX_ALL,IID_PPV_ARGS(&en)));
    ComPtr<IMMDevice> dev;
    bool specific=argc>1 && argv[1][0]==L'{';
    if(specific){OK(en->GetDevice(argv[1],&dev));}
    else{OK(en->GetDefaultAudioEndpoint(eRender,eMultimedia,&dev));}
    ComPtr<IAudioClient> play,loop;
    OK(dev->Activate(__uuidof(IAudioClient),CLSCTX_ALL,nullptr,&play));
    OK(dev->Activate(__uuidof(IAudioClient),CLSCTX_ALL,nullptr,&loop));
    WAVEFORMATEX* wf=nullptr; OK(play->GetMixFormat(&wf));
    if(wf->nChannels<1 || wf->nChannels>8 || wf->nSamplesPerSec!=48000 || wf->wBitsPerSample!=32) return 2;
    const auto channels=wf->nChannels;
    OK(play->Initialize(AUDCLNT_SHAREMODE_SHARED,0,20000000,0,wf,nullptr));
    if(argc>1 && !specific){
        ComPtr<IAudioClient2> post; OK(loop.As(&post));
        AudioClientProperties p{sizeof(AudioClientProperties),FALSE,AudioCategory_Other,AUDCLNT_STREAMOPTIONS_POST_VOLUME_LOOPBACK};
        OK(post->SetClientProperties(&p));
    }
    OK(loop->Initialize(AUDCLNT_SHAREMODE_SHARED,AUDCLNT_STREAMFLAGS_LOOPBACK,20000000,0,wf,nullptr));
    ComPtr<IAudioRenderClient> sink;OK(play->GetService(IID_PPV_ARGS(&sink)));
    ComPtr<IAudioCaptureClient> tap;OK(loop->GetService(IID_PPV_ARGS(&tap)));
    BYTE* buf;OK(sink->GetBuffer(72000,&buf));
    constexpr double omega=6.283185307179586/48000;
    int hz[]={60,1000,12000};
    for(int i=0;i<72000;i++){
        double x=0;
        for(int f:hz)x+=sin(omega*i*f);
        double fade=min(1.,min(i,71999-i)/4800.);
        for(int ch=0;ch<channels;++ch)((float*)buf)[channels*i+ch]=ch<2?float(0.001*x*fade):0;
    }
    OK(sink->ReleaseBuffer(72000,0));OK(loop->Start());OK(play->Start());
    Sleep(1600);
    OK(play->Stop());OK(loop->Stop());
    std::complex<double> sum[3]{};
    unsigned n=0,frames=0;
    DWORD flags;
    while(true){
        OK(tap->GetNextPacketSize(&frames));if(!frames) break;
        OK(tap->GetBuffer(&buf,&frames,&flags,nullptr,nullptr));
        for(unsigned j=0;j<frames;j++,n++){
            if(n<14400 || n>=62400 || (flags&AUDCLNT_BUFFERFLAGS_SILENT)) continue;
            for(int k=0;k<3;k++)sum[k]+=double(((float*)buf)[channels*j])*std::polar(1.,omega*n*hz[k]);
        }
        OK(tap->ReleaseBuffer(frames));
    }
    for(int k=0;k<3;k++)printf("%d Hz %.4f dB\n",hz[k],20*log10(abs(sum[k])/24));
    printf("Frames %u\n",n);
}
