# STAVA FX

Windows system-wide EQ with bass, treble and ten bands. Includes a tray
panel, automatic output setup and experimental per-app effects.

## Windows preview

For Windows 11 x64. Download STAVA-FX-Setup.exe and SHA256SUMS.txt from
[Releases](https://github.com/InvincibleAlex/stava-fx/releases).
Check the SHA-256 with Get-FileHash before running setup. This unsigned
preview requires administrator access and restarts Windows Audio.
Install from your own administrator account. Use Start → STAVA FX to
launch the tray. Enable Start at sign-in from its context menu if desired.

Setup requires a fresh installation. Do not install over a developer
checkout already registered with the audio engine. For packaged versions
choose Quit tray and uninstall via Windows Installed apps before upgrading.
The uninstaller restores managed effect chains and retains user presets.
Windows security policies and audio drivers can prevent an unsigned APO
from loading. Keep your system protections enabled.

## Build the installer

Use Windows x64, Visual Studio 2022 C++ tools with Windows SDK 26100,
PowerShell 7, NSIS 3 on PATH and Python 3.12 x64. From the project root run

    python -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt pyinstaller==6.22.3
    pwsh -File package.ps1

The installer and checksum appear in dist. GitHub Actions builds on main,
pull requests and manual runs. Pushing a v-prefixed tag publishes a preview
with both files. Run the installer only on a test PC or VM before promoting
a build. Confirm a fresh install, reboot, shared audio, app overrides,
tray exit and restoration of existing effects after uninstall.

## License and contributions

STAVA FX is distributed under GPL-3.0-only. See LICENSE. The knob and icon
licenses remain in LICENSE-knobs.txt and icons/LICENSE. The installer uses
PyQt6, Qt, Python, comtypes, pycaw and psutil. It does not bundle BASS,
BASS_FX or STAVA Player. The optional offline reference tests require
separate access to the upstream libraries under their respective licenses.

Pull requests are welcome. Include relevant tests and the Windows version
and audio device used. Exclude local profiles, registry exports, recordings,
credentials and proprietary binaries from issues and commits.

## Tray controls

Open **STAVA FX** in Start or run **STAVA FX.cmd**. Click the amber and blue
tray icon for Bass and Treble. Drag vertically or use the wheel. The power
switch bypasses processing. Equalizer expands the ten bands and preamp.
Hover over the globe, headphones, grid or slider icon to see its label.
The page and pen icon opens Save as in Global and Per device. In Apps,
hover over the disk to preview the next preset name. The curved arrow
restores the default settings for that app. Right-click for start at sign-in or Quit tray.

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

## Apps (experimental)

Select a playback device and choose a session in **Apps**. Active apps appear
first. If a saved Main preset exists, its tone settings initialize the global
base once. Subsequent Global and Per device edits still apply to apps without
overrides. Save in Apps creates a numbered snapshot using the display name,
such as Google Chrome 1 or Discord 1. Each app has its own sequence.
Adjust EQ, Bass, Treble or power to create a saved override. **Off**
bypasses STAVA for that app, even with Global enabled. **Use default** removes
the override. Rules follow the executable name across devices. A saved rule
can be enabled even when the base profile is off. External player effects
still run, including any local EQ in STAVA Player.

The tray uses Windows playback sessions and short process loopback comparisons
to identify the corresponding pre-mix streams. Matching runs locally, with
no audio files or microphone capture. Only short fingerprints and control
values are shared in memory. An unambiguous match activates per-stream
processing for the device and bypasses the endpoint stage. Other normal
streams then use the base profile. The first fraction of a second can use
the base settings while the tray matches a new stream. Closing the window
keeps rules active. Quit tray returns to the base profile. Stale assignments
expire after 1.8 seconds.

This depends on Windows supporting process loopback and loading the stream
APO. Identical audio, silence, protection, short sounds, multiple streams
from a single app or some driver modes can prevent identification. Check
for **Active** or **Bypassed**. A pending match keeps the base profile.
System sounds have no process ID and can only be identified in isolation.
Raw and exclusive playback may skip effects. Up to 32 stream slots are
available per endpoint.

For an opt-in live test on a 48 kHz shared default device, run
.venv\Scripts\python.exe test_dual.py after installation. Two temporary
test processes generate quiet tones and measure their own outputs. The
test uses temporary rules in memory. Run without other app overrides active.

## Local development install

1. Build with build.cmd on Windows x64. The service uses the .NET Framework
   4.x compiler already present on Windows.
2. On a first installation, register a primary playback endpoint with a
   free EFX slot via elevated PowerShell and
   `./endpoint.ps1 -Endpoint <render-device-guid> -Action Install`.
3. Run `./auto-setup.ps1` from elevated PowerShell under the desktop account.
   This installs the APO and the automatic LocalSystem service in Program Files.
   The service has no user command interface. Registration metadata is kept
   in HKLM under Software\STAVA FX\AutoOutputs and Software\STAVA FX\Streams. See outputs.log in the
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

The tray uses SVG icons from [Lucide](https://lucide.dev/) under the [included license](icons/LICENSE).
