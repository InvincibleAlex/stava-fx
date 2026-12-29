#pragma once
#include <cstdint>

// The host initializes BASS on device 0 and loads bass_fx before creating a stream.
// One instance per stereo endpoint. Use a single processing thread per instance.
struct Preset {
    float bass, treble, bassEdge, trebleEdge;
    float eq[10];
    uint32_t limiter;
    float preampDb; // 0 dB means unity. Windows handles master volume.
};
struct Engine;
extern "C" {
__declspec(dllexport) Engine* create(unsigned rate, const Preset* preset);
__declspec(dllexport) bool process(Engine*, const float* input, float* output, unsigned frames);
__declspec(dllexport) void destroy(Engine*);
}

