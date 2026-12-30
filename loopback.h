#pragma once
#include <audioclientactivationparams.h>
#include <wrl.h>
using namespace Microsoft::WRL;
struct Handler:RuntimeClass<RuntimeClassFlags<ClassicCom>,IActivateAudioInterfaceCompletionHandler,FtmBase>{
 HANDLE ready=CreateEventW(NULL,TRUE,FALSE,NULL);
 ~Handler(){CloseHandle(ready);}
 STDMETHOD(ActivateCompleted)(IActivateAudioInterfaceAsyncOperation*) override {SetEvent(ready);return S_OK;}
};
inline HRESULT openProcess(DWORD pid,ComPtr<IAudioClient>& loop){
 AUDIOCLIENT_ACTIVATION_PARAMS a={AUDIOCLIENT_ACTIVATION_TYPE_PROCESS_LOOPBACK};
 a.ProcessLoopbackParams.TargetProcessId=pid;
 a.ProcessLoopbackParams.ProcessLoopbackMode=PROCESS_LOOPBACK_MODE_INCLUDE_TARGET_PROCESS_TREE;
 PROPVARIANT v{};v.vt=VT_BLOB;v.blob={sizeof(a),(BYTE*)&a};
 auto cb=Make<Handler>();ComPtr<IActivateAudioInterfaceAsyncOperation> op;
 OK(ActivateAudioInterfaceAsync(VIRTUAL_AUDIO_DEVICE_PROCESS_LOOPBACK,__uuidof(IAudioClient),&v,cb.Get(),&op));
 if(WaitForSingleObject(cb->ready,3000)!=WAIT_OBJECT_0)return E_ABORT;
 HRESULT result;ComPtr<IUnknown> obj;OK(op->GetActivateResult(&result,&obj)); OK(result);OK(obj.As(&loop));
 return S_OK;
}
