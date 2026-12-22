#!/usr/bin/env bash
set -Eeuo pipefail

readonly VST3_SDK_URL="https://github.com/steinbergmedia/vst3sdk.git"
readonly DEFAULT_SDK_REF="v3.8.1_build_84"

repo_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
work_root="${BUILD_DIR:-"$repo_root/.build-linux"}"
vendor_src="$repo_root/vendor/goldsrc-dsp-src"
sdk_ref="${VST3_SDK_REF:-$DEFAULT_SDK_REF}"
build_jobs="${BUILD_JOBS:-2}"
install_enabled="${INSTALL:-1}"

src_dir="$work_root/source"
build_dir="$work_root/build"

fail() {
    printf 'ERROR: %s\n' "$*" >&2
    exit 1
}

command -v git >/dev/null 2>&1 || fail "git is required"
command -v cmake >/dev/null 2>&1 || fail "cmake is required"
command -v ninja >/dev/null 2>&1 || fail "ninja is required"
command -v c++ >/dev/null 2>&1 || fail "a C++ compiler is required"
command -v readelf >/dev/null 2>&1 || fail "readelf is required"
command -v file >/dev/null 2>&1 || fail "file is required"

[[ -d "$vendor_src/cpp" && -f "$vendor_src/cpp/CMakeLists.txt" ]] ||
    fail "vendored GoldSrc DSP source is missing at $vendor_src"
[[ "$build_jobs" =~ ^[1-9][0-9]*$ ]] || fail "BUILD_JOBS must be a positive integer"
[[ "$install_enabled" == "0" || "$install_enabled" == "1" ]] ||
    fail "INSTALL must be 0 or 1"

mkdir -p "$work_root"
rm -rf "$src_dir" "$build_dir"
mkdir -p "$src_dir"

printf '[1/5] Preparing the self-contained GoldSrc DSP source...\n'
cp -a "$vendor_src/." "$src_dir/"

printf '[2/5] Fetching Steinberg VST3 SDK %s...\n' "$sdk_ref"
git clone --recursive --branch "$sdk_ref" "$VST3_SDK_URL" "$src_dir/vst3sdk"

printf '[3/5] Using the repository-pinned VSTGUI Linux platform sources...\n'
vstgui_linux_dir="$src_dir/vst3sdk/vstgui4/vstgui/lib/platform/linux"
[[ -d "$vstgui_linux_dir" ]] || fail "VSTGUI Linux source directory is missing in the SDK"
cp "$repo_root/vendor/vstgui-linux/x11frame.cpp" "$vstgui_linux_dir/x11frame.cpp"
cp "$repo_root/vendor/vstgui-linux/x11platform.cpp" "$vstgui_linux_dir/x11platform.cpp"

printf '[4/5] Configuring the Linux VST3 target...\n'
cmake -S "$src_dir/cpp" -B "$build_dir" -G Ninja \
    -DCMAKE_BUILD_TYPE=Release \
    -DSMTG_ENABLE_VST3_PLUGIN_EXAMPLES=OFF \
    -DSMTG_ENABLE_VST3_HOSTING_EXAMPLES=OFF \
    -DSMTG_ENABLE_VSTGUI_SUPPORT=ON \
    -DSMTG_RUN_VST_VALIDATOR=OFF

printf '[5/5] Compiling GoldSrc DSP...\n'
cmake --build "$build_dir" --parallel "$build_jobs"

printf '[6/6] Verifying and packaging the Linux VST3 bundle...\n'
bundle="$(find "$build_dir" -name 'goldsrc_dsp.vst3' -print -quit)"
[[ -n "$bundle" ]] || {
    printf 'Build tree contents:\n' >&2
    find "$build_dir" -maxdepth 5 -print >&2
    fail "CMake completed but the goldsrc_dsp.vst3 bundle was not found"
}

resources="$bundle/Contents/Resources"
mkdir -p "$resources"
cp "$src_dir/LICENSE" "$resources/LICENSE"
cp "$src_dir/LICENSE-MIT" "$resources/LICENSE-MIT"

plugin_so="$(find "$bundle/Contents" -type f -name 'goldsrc_dsp.so' -print -quit)"
[[ -n "$plugin_so" ]] || {
    find "$bundle/Contents" -maxdepth 4 -type f -print >&2
    fail "VST3 bundle exists but its goldsrc_dsp.so binary was not found"
}

file "$plugin_so"
readelf -h "$plugin_so" >/dev/null || fail "the plugin binary is not a valid ELF shared object"
ldd "$plugin_so"

archive="$repo_root/goldsrc_dsp-linux-x86_64.vst3.tar.gz"
tar -C "$(dirname "$bundle")" -czf "$archive" "$(basename "$bundle")"

printf '\nBuilt bundle: %s\n' "$bundle"
printf 'Plugin binary: %s\n' "$plugin_so"
printf 'Archive: %s\n' "$archive"

if [[ "$install_enabled" == "1" ]]; then
    install_dir="${VST3_INSTALL_DIR:-/usr/lib/vst3}"
    staging_dir="$install_dir/.goldsrc_dsp.vst3.new"

    command -v sudo >/dev/null 2>&1 || fail "sudo is required for system installation"
    sudo -v
    sudo install -d "$install_dir"
    sudo rm -rf "$staging_dir"
    sudo cp -a "$bundle" "$staging_dir"
    sudo rm -rf "$install_dir/goldsrc_dsp.vst3"
    sudo mv "$staging_dir" "$install_dir/goldsrc_dsp.vst3"

    rm -rf "$HOME/.vst3/goldsrc_dsp.vst3"

    printf 'Installed to: %s/goldsrc_dsp.vst3\n' "$install_dir"
    printf 'Removed user-local duplicate, if it existed: %s\n' "$HOME/.vst3/goldsrc_dsp.vst3"
else
    printf 'Installation skipped (INSTALL=0).\n'
fi
