# STAVA FX

Windows x64 stereo processing prototype. This is a library and an offline test,
not a registered APO. It does not open a playback device or change Windows.

## Build and verify

Use VS 2022 Build Tools (MSVC x64 and Windows SDK 26100), PowerShell 7
and uv. Put InvincibleAlex/stava-player beside this directory (tested with
ee72a15). Run **pwsh -File test.ps1** from the repository. The command builds
build/stava.dll and runs the reference tests with Python 3.12. To compile
without the reference checkout, run **build.cmd**. No player code runs in
the native library. BASS binaries are intentionally excluded.

The test host loads x64 bass.dll and bass_fx.dll from the reference checkout,
initializes BASS device zero, and runs seeded stereo tones and noise through
two paths. The reference uses AudioEngine setters on a push stream. The C++
path reads host buffers through a callback, using the Windows SDK connection
layout with caller-owned scratch memory. Both paths use the same BASS build.

## First verification

BASS reports 0x02041203 and BASS_FX reports 0x02040c06. Both files matched
the official Windows x64 downloads by SHA-256 during development.

- 44.1, 48 and 96 kHz at 64, 480 and 1024 frames per call.
- Flat, bass/treble, ten bands, combined and combined with limiter.
- Maximum absolute sample difference was zero across the 45 cases.
- Separate checks cover dry fallback, unsupported rate, in-place rendering,
  silence, invalid frame count and -6 dB gain.

This compares DSP output before playback volume. System preamp is a separate
post-effect gain with unity default. It excludes the player's 0.8 volume
factor, file-specific gain and master volume. The player limiter is a
compressor before EQ, not a final peak ceiling. Positive boosts can clip.

## Before endpoint deployment

Implement COM lifetime, format negotiation, lock/reset, per-device control and
a reversible installer. Verify real-time safety of the third-party calls
(including locks and allocations), protected audio compatibility and licensing
before deployment. Check passthrough on failure, glitches and measured latency
in an isolated host before testing on an endpoint. Avoid double processing
when the player EQ and endpoint EQ are both enabled.
