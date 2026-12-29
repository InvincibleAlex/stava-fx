# STAVA FX

## Windows endpoint preview

StavaTone.dll is a native x64 endpoint effect. It processes stereo float at
48 kHz and passes other negotiated float formats through. The fixed preview
uses Bass 20, Treble 10, flat EQ, -4 dB gain and a peak clamp. The real-time
path has no BASS dependency. calibrate.py fits two filters from the offline
BASS reference impulse responses. The maximum measured gain error between
20 Hz and 20 kHz was under 0.00004 dB before gain and clamping.

Build with build.cmd. Run build\probe.exe to test the DLL with the default
mix format before installing. An elevated PowerShell 7 can run
./endpoint.ps1 -Endpoint <render-device-guid> -Action Install for one device
with a free EFX slot. This is local development registration, not a signed
driver package. Driver updates may reset the association. On and Off switch
only this effect. Remove unregisters it. These actions interrupt Windows audio.
The original effect properties are exported under Program Files\STAVA FX.
The two STAVA cmd files use Windows PowerShell and request elevation for switching.

build\measure.exe plays three quiet tones for 1.5 s on the default output
and analyzes the shared mix in memory. Pause other playback before testing.
The live test with the installed effect measured -1.8380, -3.5205 and
-2.5126 dB at 60, 1000 and 12000 Hz, compared to 0 dB before activation.
This checks digital output, not acoustic response. Exclusive streams may
bypass the effect. Do not apply the same EQ twice in the player.

## Offline reference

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
