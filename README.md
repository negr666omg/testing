# GoldSrc DSP — Linux port workspace

This repository is the Linux-port workspace for [chelovek-jpeg/goldsrc-dsp](https://github.com/chelovek-jpeg/goldsrc-dsp).

Upstream snapshot: `083a269ee82a2f44f2b80a9234b799dadee03814`.

The port must preserve the original DSP tables, algorithms, parameter ranges, presets, saved-state behavior, and editor artwork/layout. No DSP or UI redesign is intended.

## Host compatibility

A native Linux VST3 build is the direct format port of the upstream project. EasyEffects is not a generic VST/LV2 host: adding an effect requires a dedicated EasyEffects backend and UI integration. The repository will keep those concerns separate so a normal Linux VST3 build is not misrepresented as an EasyEffects plugin.

## Status

Porting workspace initialized. Build and runtime compatibility are not yet verified.

## Licensing

The upstream project is GPL-3.0-or-later and retains the MIT notice for the original Rust project it derives from. Steinberg VST3 SDK files are fetched separately under their own license; they are not redistributed here.