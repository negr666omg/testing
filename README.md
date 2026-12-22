# GoldSrc DSP — Linux port workspace

This repository ports [chelovek-jpeg/goldsrc-dsp](https://github.com/chelovek-jpeg/goldsrc-dsp) from its Windows-only build setup to Linux while keeping the upstream DSP and VSTGUI editor sources unchanged.

The exact upstream source is pinned as the `vendor/goldsrc-dsp` Git submodule at `083a269ee82a2f44f2b80a9234b799dadee03814`.

## Linux VST3 build

The script fetches the pinned upstream tree and Steinberg VST3 SDK `v3.8.1_build_84`, applies the one platform-specific CMake adjustment (the Windows `.rc` resource is not compiled on Linux), then builds and packages the original VST3 bundle.

On an Arch-based system, install a C++17 toolchain, CMake, Ninja, Git, and the Linux development dependencies required by Steinberg VSTGUI (XCB/XKB, fontconfig, cairo, freetype, pango, gtkmm and sqlite development packages). On Ubuntu 24.04 these are installed by the included CI workflow.

Build and install into `~/.vst3`:

```bash
git clone --recurse-submodules https://github.com/negr666omg/testing.git
cd testing
INSTALL=1 bash scripts/build-linux-vst3.sh
```

The build also creates `goldsrc_dsp-linux-x86_64.vst3.tar.gz` in the repository root. Set `INSTALL=0` (the default) to build without installing. `BUILD_DIR`, `UPSTREAM_REF`, `VST3_SDK_REF`, and `VST3_INSTALL_DIR` can override the corresponding defaults.

The VST3 bundle contains the original VSTGUI editor and upstream preset artwork; the Linux build changes the platform packaging, not the DSP or the UI source.

## EasyEffects compatibility

EasyEffects is not a generic VST/LV2 host. Its maintainers state that adding an effect requires a dedicated EasyEffects backend and a GUI implemented/integrated in EasyEffects itself. Therefore the Linux VST3 bundle built here will **not** appear in EasyEffects merely by copying it into a plugin directory.

A genuine EasyEffects integration requires a separate patch to EasyEffects' own source (effect registration, processing backend, settings database and UI). That integration is not yet implemented or runtime-tested in this workspace; a generic LV2 build must not be presented as EasyEffects compatibility.

## Verification status

- [x] Linux build script and Ubuntu 24.04 CI workflow added.
- [ ] Linux VST3 CI build passed.
- [ ] VST3 validator / host scan passed.
- [ ] GUI opened and all 29 preset images/controls verified on Linux.
- [ ] EasyEffects-native integration implemented and tested.

No successful compilation or GUI runtime test is claimed until the corresponding checks pass.

## Licensing

The upstream project is GPL-3.0-or-later and retains the MIT notice for the original Rust project it derives from. Steinberg VST3 SDK files are fetched separately under their own license and are not redistributed here.