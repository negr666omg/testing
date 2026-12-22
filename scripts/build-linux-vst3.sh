#!/usr/bin/env bash
set -Eeuo pipefail

readonly VST3_SDK_URL="https://github.com/steinbergmedia/vst3sdk.git"
readonly DEFAULT_UPSTREAM_REF="083a269ee82a2f44f2b80a9234b799dadee03814"
readonly DEFAULT_SDK_REF="v3.8.1_build_84"

repo_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
work_root="${BUILD_DIR:-"$repo_root/.build-linux"}"
upstream_ref="${UPSTREAM_REF:-$DEFAULT_UPSTREAM_REF}"
upstream_checkout="$repo_root/vendor/goldsrc-dsp"
sdk_ref="${VST3_SDK_REF:-$DEFAULT_SDK_REF}"
build_jobs="${BUILD_JOBS:-2}"
install_enabled="${INSTALL:-1}"

src_dir="$work_root/upstream"
build_dir="$work_root/build"

fail() {
    printf 'ERROR: %s\n' "$*" >&2
    exit 1
}

command -v git >/dev/null 2>&1 || fail "git is required"
command -v cmake >/dev/null 2>&1 || fail "cmake is required"
command -v ninja >/dev/null 2>&1 || fail "ninja is required"
command -v c++ >/dev/null 2>&1 || fail "a C++ compiler is required"
command -v python3 >/dev/null 2>&1 || fail "python3 is required"

[[ "$build_jobs" =~ ^[1-9][0-9]*$ ]] || fail "BUILD_JOBS must be a positive integer"
[[ "$install_enabled" == "0" || "$install_enabled" == "1" ]] ||
    fail "INSTALL must be 0 or 1"

mkdir -p "$work_root"
rm -rf "$src_dir" "$build_dir"

printf '[1/6] Resolving the pinned upstream source submodule...\n'
git -C "$repo_root" submodule sync --recursive
git -C "$repo_root" submodule update --init --recursive
[[ -f "$upstream_checkout/cpp/CMakeLists.txt" ]] ||
    fail "upstream source submodule is unavailable at $upstream_checkout"
git -C "$upstream_checkout" checkout --detach "$upstream_ref"
mkdir -p "$src_dir"
tar -C "$upstream_checkout" --exclude=.git -cf - . | tar -C "$src_dir" -xf -

printf '[2/6] Fetching Steinberg VST3 SDK %s...\n' "$sdk_ref"
git clone --recursive --branch "$sdk_ref" "$VST3_SDK_URL" "$src_dir/vst3sdk"

printf '[3/6] Applying the Linux-only resource and link-order adjustments...\n'
cmake_file="$src_dir/cpp/CMakeLists.txt"
grep -q 'resource/info.rc' "$cmake_file" ||
    fail "expected Windows resource entry was not found; inspect the upstream CMakeLists.txt"
sed -i '/resource\/info\.rc/d' "$cmake_file"

python3 - "$cmake_file" <<'PY'
from pathlib import Path
import sys

path = Path(sys.argv[1])
source = path.read_text()
old = """target_link_libraries(goldsrc_dsp
    PRIVATE
        sdk
        vstgui_support
)"""
new = """target_link_libraries(goldsrc_dsp
    PRIVATE
        vstgui_support
        sdk
)"""
if source.count(old) != 1:
    raise SystemExit("expected upstream target_link_libraries block was not found exactly once")
path.write_text(source.replace(old, new, 1))
PY

printf '[4/6] Applying the Linux VSTGUI X11 RunLoop fix...\n'
python3 "$repo_root/scripts/patch-linux.py" "$src_dir"

printf '[5/6] Configuring and compiling the VST3 target...\n'
cmake -S "$src_dir/cpp" -B "$build_dir" -G Ninja \
    -DCMAKE_BUILD_TYPE=Release \
    -DSMTG_ENABLE_VST3_PLUGIN_EXAMPLES=OFF \
    -DSMTG_ENABLE_VST3_HOSTING_EXAMPLES=OFF \
    -DSMTG_ENABLE_VSTGUI_SUPPORT=ON \
    -DSMTG_RUN_VST_VALIDATOR=OFF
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

    # The Steinberg CMake helper also creates a user-local link. Keep only the
    # requested system installation so hosts do not list the same plug-in twice.
    rm -rf "$HOME/.vst3/goldsrc_dsp.vst3"

    printf 'Installed to: %s/goldsrc_dsp.vst3\n' "$install_dir"
    printf 'Removed user-local duplicate, if it existed: %s\n' "$HOME/.vst3/goldsrc_dsp.vst3"
else
    printf 'Installation skipped (INSTALL=0).\n'
fi
