# STAVA FX

## Tray controls

Open **STAVA FX** in Start or run **STAVA FX.cmd**. Click the amber and blue
tray icon for Bass and Treble. Drag vertically or use the wheel. The power
switch bypasses processing. Equalizer expands the ten bands and preamp.
Save as creates a named preset. Right-click for start at sign-in or Quit tray.

Global changes all connected STAVA outputs together. Per device restores
independent profiles. A dot marks the Windows default. Selecting an output
edits its profile without rerouting audio. New devices appear automatically.
The STAVA FX Output Manager service checks active playback devices every
four seconds. It adds STAVA to compatible outputs, including composite
endpoint chains such as Realtek with Nahimic. The original effect order
is retained. Microphones and devices with Windows enhancements disabled
are excluded. Legacy or ambiguous effect configurations can be skipped.

The first registration of a device may briefly restart Windows Audio.
Existing connections, EQ changes and profile switching do not require a
restart. If another running service depends on Windows Audio, the refresh
can be deferred until the next audio restart. New outputs inherit the last
global profile even when the tray is closed. Returning outputs keep their
own settings while Per device is enabled. A new endpoint ID is treated as
a new device. If a virtual device feeds a second processed output, use
Per device and switch off one of the stages to avoid applying EQ twice.

## Local development install

1. Build with build.cmd on Windows x64. The service uses the .NET Framework
   4.x compiler already present on Windows.
2. On a first installation, register a primary playback endpoint with a
   free EFX slot via elevated PowerShell and
   `./endpoint.ps1 -Endpoint <render-device-guid> -Action Install`.
3. Run `./auto-setup.ps1` from elevated PowerShell under the desktop account.
   This installs the APO and the automatic LocalSystem service in Program Files.
   The service has no user command interface. Registration metadata is kept
   in HKLM under Software\STAVA FX\AutoOutputs. See outputs.log in the
   installation folder for new registrations.
4. Run setup-tray.ps1 with uv installed as the desktop user. Keep the
   checkout in place for the Start shortcut.

To stop automatic pairing and restore the previous APO, use
`./auto-setup.ps1 -Action Remove` as administrator. This restores the
service-managed chains while keeping pre-existing manual registrations.
Legacy output.ps1 can then detach older manual secondary outputs before
removing the primary. Prefer the tray power switch for ordinary bypass.

This development APO is unsigned. The current build expects C:\Program Files.
It processes float output at 8–192 kHz with 1–8 channels. Filters above
46% of sample rate are skipped. Exclusive streams may bypass the effect.
Driver updates can reset device associations.
The tray saves profiles in %LOCALAPPDATA%\STAVA FX\profiles.json. The APO
reads numeric settings from two alternating slots in a mapped file per
registered device. Each device retains its last settings after the tray
exits. The renderer crossfades filter banks over 12 ms after each change.
Default tone uses the offline calibrated BASS coefficients at 48 kHz. Other
settings use parametric filters. Positive boosts can clip at the peak clamp.
Avoid applying the same EQ a second time in a player.

## Verification

Run test-outputs.cmd to test setup, repeat scans and rollback in an isolated
registry fixture. Run test_ui.py in the tray environment for simulated
device changes and preset checks. With a 48 kHz stereo default output,
build\probe.exe checks the reference curve and 24 synthetic mix formats. build\measure.exe plays
three quiet tones and measures the shared mix. Pass a full Windows endpoint
ID to test a specific output. Pause other playback for measurement.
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
