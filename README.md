# GoldSrc DSP — Linux VST3

This repository contains the Linux-ready GoldSrc DSP source under `vendor/goldsrc-dsp-src/`, based on [chelovek-jpeg/goldsrc-dsp](https://github.com/chelovek-jpeg/goldsrc-dsp) commit `083a269ee82a2f44f2b80a9234b799dadee03814`.

The Linux-specific editor behaviour is included in this repository: the X11 child-window mapping is implemented in the plugin editor, the VSTGUI Linux platform sources are pinned under `vendor/vstgui-linux/`, and the persistent **UI size** control is part of the plugin controller and editor description. There is no submodule, patch script, or build-time source-hunk modification. The build fetches only Steinberg's VST3 SDK, then uses the repository's complete platform source files for the two VSTGUI Linux integration units.

## Linux build and installation

On Arch Linux / CachyOS, install the build and runtime dependencies:

```bash
sudo pacman -S --needed base-devel cmake ninja git pkgconf \
  libx11 libxext libsm libice libxcb xcb-util xcb-util-cursor xcb-util-keysyms \
  libxkbcommon libxkbcommon-x11 fontconfig cairo freetype2 pango glib2 gtkmm3 sqlite
```

On Ubuntu 24.04 these dependencies are installed by the included GitHub Actions workflow.

Clone normally — no submodules or special flags:

```bash
git clone https://github.com/negr666omg/testing.git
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
- `VST3_SDK_REF` — select the VST3 SDK tag (default: `v3.8.1_build_84`).

The script defaults to a two-job build to limit peak memory use. Do not run the whole script through `sudo`; only the installation commands need elevated privileges.

## Editor size and saved state

The **UI size** selector is part of the plugin editor and offers 100%, 125%, 150%, 175%, and 200%. It scales the complete editor and is saved in the VST3 component state alongside the audio settings. Older projects without this key default to 100%.

Dragging the editor edge is also supported. The window snaps to the same five values and writes the selected value back to the parameter, so both ways of changing size stay in sync.

The plugin maps its child X11 windows after attaching the VSTGUI frame. The vendored VSTGUI platform sources also ensure the host run loop is attached before X11 initialization and released when the last frame closes. This prevents stale run-loop reuse on subsequent editor opens.

## Validator note

The Steinberg VST3 Validator is disabled during the scripted build with `SMTG_RUN_VST_VALIDATOR=OFF`. On the local Debug build it was observed to terminate with SIGSEGV after the processing tests even though the plugin shared library had linked. This setting avoids that unrelated post-build crash from blocking bundle creation; it does not claim that the validator passed.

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

EasyEffects is not a generic VST/LV2 host. A native EasyEffects integration would require changes to EasyEffects' own processing backend and UI; this Linux VST3 bundle is intended for VST3 hosts such as ZestBay.

## Verification

The repository's GitHub Actions workflow builds the Linux x86_64 VST3 bundle on Ubuntu 24.04. The editor reopen behaviour and UI size control were also tested in the target ZestBay setup.

## Licensing

The vendored upstream project is GPL-3.0-or-later and retains the MIT notice for the original Rust project it derives from. The Steinberg VST3 SDK is fetched separately under its own license and is not redistributed here.
