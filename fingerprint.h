#pragma once
#include <cmath>
// A short, gain-independent fingerprint. No PCM leaves either audio callback.
inline unsigned fingerprint(const float* x,unsigned step) {
    double peak=0;
    for(unsigned i=0;i<32;++i) {
        double v=fabs(x[i*step]);
        if(v>peak)peak=v;
    }
    if(peak<1.e-7 || !std::isfinite(peak))return 0;
    unsigned h=2166136261u;
    for(unsigned i=0;i<32;i+=2){
        double v=x[i*step]/peak;
        if(!std::isfinite(v))return 0;
        h=(h^unsigned(16.5+15*v))*16777619u;
    }
    return h;
}
