#include <windows.h>
#include <mmdeviceapi.h>
#include <audioclient.h>
#include <audioclientactivationparams.h>
#include <wrl.h>
#include <cmath>
#include "fingerprint.h"
using namespace Microsoft::WRL;
#define OK(call) do { HRESULT hr=(call); if(FAILED(hr)){return hr;} }while(0)
#include "loopback.h"
// Called on a COM-initialized worker. Only hashes leave the capture loop.
extern "C" __declspec(dllexport) HRESULT Collect(DWORD pid,DWORD rate,unsigned* out,unsigned limit,unsigned* size){
 if(!pid||rate<8000||rate>192000||!out||!size)return E_INVALIDARG;
 *size=0;
 WAVEFORMATEX wf={WAVE_FORMAT_IEEE_FLOAT,2,rate,rate*8,8,32,0};
 ComPtr<IAudioClient> loop;
 OK(openProcess(pid,loop));
 OK(loop->Initialize(AUDCLNT_SHAREMODE_SHARED,AUDCLNT_STREAMFLAGS_LOOPBACK,20000000,0,&wf,nullptr));
 ComPtr<IAudioCaptureClient> tap;
 OK(loop->GetService(IID_PPV_ARGS(&tap)));
 OK(loop->Start());
 auto end=GetTickCount64()+235;
 while(GetTickCount64()<end && *size<limit){
    Sleep(8);
    UINT32 n; DWORD flags; BYTE* buf;
    while(GetTickCount64()<end && *size<limit){
        OK(tap->GetNextPacketSize(&n));if(!n)break;
        OK(tap->GetBuffer(&buf,&n,&flags,nullptr,nullptr));
        if(!(flags&AUDCLNT_BUFFERFLAGS_SILENT)){
            for(unsigned j=0;j+32<=n && *size<limit;j++){
                unsigned hash=fingerprint(((float*)buf)+2*j,2);
                if(hash)out[(*size)++]=hash;
            }
        }
        OK(tap->ReleaseBuffer(n));
    }
 }
 return loop->Stop();
}
