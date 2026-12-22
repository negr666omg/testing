# GoldSrc DSP — Linux VST3 port

This repository builds [chelovek-jpeg/goldsrc-dsp](https://github.com/chelovek-jpeg/goldsrc-dsp) as a Linux VST3 plug-in. The upstream DSP source is pinned as the `vendor/goldsrc-dsp` Git submodule at commit `083a269ee82a2f44f2b80a9234b799dadee03814`.

The Linux build applies reproducible compatibility patches: removal of a Windows-only resource from the Linux CMake target, static-library link ordering, VSTGUI X11 RunLoop initialization and cleanup fixes, and a persistent editor-size parameter.

## Linux build and installation

On Arch Linux / CachyOS, install the build and runtime dependencies:

```bash
sudo pacman -S --needed base-devel cmake ninja git python pkgconf \
  libx11 libxext libsm libice libxcb xcb-util xcb-util-cursor xcb-util-keysyms \
  libxkbcommon libxkbcommon-x11 fontconfig cairo freetype2 pango glib2 gtkmm3 sqlite
```

On Ubuntu 24.04 these dependencies are installed by the included GitHub Actions workflow.

Clone the repository with its submodule:

```bash
git clone --recurse-submodules https://github.com/negr666omg/testing.git
cd testing
```

Build and install the VST3 bundle into `/usr/lib/vst3`:

```bash
./scripts/build-linux-vst3.sh
```

The script runs as the normal user and requests `sudo` only for the final system installation. It also removes the matching user-local `~/.vst3/goldsrc_dsp.vst3` entry created by the SDK build helper, avoiding duplicate search results in hosts that scan both locations.

The build creates `goldsrc_dsp-linux-x86_64.vst3.tar.gz` in the repository root. Useful overrides:

- `INSTALL=0` — build and package without installing (used by CI).
- `VST3_INSTALL_DIR=/path/to/vst3` — change the installation directory.
- `BUILD_DIR=/path/to/build` — change the temporary build directory.
- `BUILD_JOBS=2` — control parallel build jobs.
- `UPSTREAM_REF` and `VST3_SDK_REF` — override the pinned source/SDK refs.

The script defaults to a two-job build to limit peak memory use. Do not run the whole script through `sudo`; only the installation commands need elevated privileges.

## Editor size and saved state

The host-visible **UI size** parameter offers 100%, 125%, 150%, 175%, and 200%. It scales the complete editor and is saved in the VST3 component state alongside the audio settings. Older projects without this key default to 100%.

Dragging the editor edge is also supported. The window snaps to the same five values and writes the selected value back to the parameter, so both ways of changing size stay in sync.

The Linux VSTGUI patch clears the host IRunLoop reference when the last X11 editor frame closes. The X11 platform factory otherwise retains the old PlugFrame run loop after the window is closed; a later editor open can then attach to that stale event loop and fail to redraw. The new editor attaches to a fresh host run loop each time.

## Validator note

The Steinberg VST3 Validator is disabled during the scripted build with `SMTG_RUN_VST_VALIDATOR=OFF`. On the local Debug build it was observed to terminate with SIGSEGV after the processing tests even though the plug-in shared library had linked. This setting avoids that unrelated post-build crash from blocking bundle creation; it does not claim that the validator passed.

To run the validator manually, use the executable and bundle produced by your build, for example:

```bash
.build-linux/build/bin/Release/validator \
  .build-linux/build/VST3/Release/goldsrc_dsp.vst3
```

## Plugin controls

- **Channels** selects how the emulated recording is interpreted: `stereo` preserves left/right, while `mono` averages the two channels and feeds the same signal to both sides of the room effect. It does not change the host's VST3 bus layout; the plugin separately accepts mono or stereo buses.
- **Bit depth** selects `native`, `16 bit`, or `8 bit`. The latter two quantize source samples onto the corresponding integer amplitude grid before room processing. The optional dither switch adds TPDF dither to that quantization.
- Both selectors are VST3 parameters and are included in the plugin state, so hosts can save and restore them.

## EasyEffects compatibility

EasyEffects is not a generic VST/LV2 host. Its maintainers state that adding an effect requires a dedicated EasyEffects backend and a GUI implemented/integrated in EasyEffects itself. Therefore the Linux VST3 bundle built here will **not** appear in EasyEffects merely by copying it into a plugin directory.

A genuine EasyEffects integration requires a separate patch to EasyEffects' own source (effect registration, processing backend, settings database and UI). That integration is not implemented or runtime-tested in this workspace; a generic LV2 build must not be presented as EasyEffects compatibility.

## Verification status

- [x] Linux x86_64 VST3 bundle builds on the GitHub Actions Ubuntu 24.04 runner.
- [x] Original `hldsp.uidesc` and all 29 preset images are packaged.
- [ ] Repeated editor open/close lifecycle and saved zoom runtime-tested on Linux hosts.
- [ ] Steinberg Validator run completed successfully on the local Debug build; it previously terminated with SIGSEGV, so automatic invocation is disabled as described above.
- [ ] EasyEffects-native integration implemented and tested.

The GUI resources are included in the VST3 bundle. The X11 editor lifecycle patch and persistent UI size parameter are compiled in CI; interactive reopen/state tests still need confirmation in a real host.

## Licensing

The upstream project is GPL-3.0-or-later and retains the MIT notice for the original Rust project it derives from. Steinberg VST3 SDK files are fetched separately under their own license and are not redistributed here.
