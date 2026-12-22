#!/usr/bin/env python3
"""Apply reproducible Linux VSTGUI lifecycle and editor-state patches."""

from pathlib import Path
import sys


def replace_once(path: Path, old: str, new: str, label: str) -> None:
    source = path.read_text(encoding="utf-8")
    if new in source:
        print(f"[skip] {label}: already applied")
        return
    count = source.count(old)
    if count != 1:
        raise SystemExit(
            f"cannot patch {path}: expected exactly one original {label} block, found {count}"
        )
    path.write_text(source.replace(old, new, 1), encoding="utf-8")
    print(f"[ok] {label}")


def patch_x11_runloop(upstream: Path) -> None:
    path = upstream / "vst3sdk/vstgui4/vstgui/lib/platform/linux/x11frame.cpp"
    old = """\tif (cfg && cfg->runLoop)
\t{
\t\tRunLoop::init ();
\t\tif (auto f = getPlatformFactory ().asLinuxFactory ())
\t\t{
\t\t\tif (f->getRunLoop () == nullptr)
\t\t\t\tf->setRunLoop (cfg->runLoop);
\t\t}
\t}"""
    new = """\tif (cfg && cfg->runLoop)
\t{
\t\tif (auto f = getPlatformFactory ().asLinuxFactory ())
\t\t{
\t\t\tif (f->getRunLoop () == nullptr)
\t\t\t\tf->setRunLoop (cfg->runLoop);
\t\t}
\t\tRunLoop::init ();
\t}"""
    replace_once(path, old, new, "VSTGUI X11 RunLoop initialization order")


def patch_x11_runloop_cleanup(upstream: Path) -> None:
    path = upstream / "vst3sdk/vstgui4/vstgui/lib/platform/linux/x11platform.cpp"
    old = """\t\tRunLoop::get ()->unregisterEventHandler (this);
\t}"""
    new = """\t\tRunLoop::get ()->unregisterEventHandler (this);
\t\t// Drop the host IRunLoop after the last X11 frame closes. Keeping it in LinuxFactory
\t\t// makes a later editor open reuse the previous view's PlugFrame event loop.
\t\tif (auto f = getPlatformFactory ().asLinuxFactory ())
\t\t\tf->setRunLoop ({});
\t}"""
    replace_once(path, old, new, "VSTGUI X11 RunLoop cleanup after the last frame")


def patch_x11_child_map(upstream: Path) -> None:
    # VSTGUI normally maps its X11 child after receiving XEmbed notifications. Some hosts
    # do not deliver those notifications reliably, leaving a valid child window unmapped.
    # Map the child from the plug-in side as soon as its frame is created.
    path = upstream / "vst3sdk/vstgui4/vstgui/lib/platform/linux/x11frame.cpp"
    old = """\tImpl (::Window parent, CPoint size, IPlatformFrameCallback* frame)
\t: window (parent, size), drawHandler (window), frame (frame), dndHandler (&window, frame)
\t{
\t\tRunLoop::instance ().registerWindowEventHandler (window.getID (), this);
\t}"""
    new = """\tImpl (::Window parent, CPoint size, IPlatformFrameCallback* frame)
\t: window (parent, size), drawHandler (window), frame (frame), dndHandler (&window, frame)
\t{
\t\tRunLoop::instance ().registerWindowEventHandler (window.getID (), this);
\t\tauto xcb = RunLoop::instance ().getXcbConnection ();
\t\txcb_map_window (xcb, window.getID ());
\t\txcb_flush (xcb);
\t}"""
    replace_once(path, old, new, "map VSTGUI X11 child on frame creation")


def patch_ui_zoom_parameters(upstream: Path) -> None:
    params = upstream / "cpp/params.h"
    replace_once(
        params,
        """constexpr int kDitherTag = kParamCount + 5;
constexpr int kVstParamCount = kParamCount + 6; // room_* + preset + the five switches""",
        """constexpr int kDitherTag = kParamCount + 5;
constexpr int kUiZoomTag = kParamCount + 6;
constexpr int kVstParamCount = kParamCount + 7; // room_* + emulation switches + editor zoom

// UI zoom is a host-visible VST3 parameter so hosts can save it with the plug-in state.
constexpr int kUiZoomCount = 5;
inline constexpr const char* kUiZoomNames[kUiZoomCount] = {
    "100%", "125%", "150%", "175%", "200%"};
inline constexpr double kUiZoomFactors[kUiZoomCount] = {1.0, 1.25, 1.5, 1.75, 2.0};""",
        "UI zoom parameter ID and choices",
    )
    replace_once(
        params,
        """inline constexpr const char* kDitherKey = "dither";""",
        """inline constexpr const char* kDitherKey = "dither";
inline constexpr const char* kUiZoomKey = "ui_zoom";""",
        "UI zoom state key",
    )
    replace_once(
        params,
        """constexpr int game_index(float normalized, int count) {
    const int index = static_cast<int>(normalized * static_cast<float>(count - 1) + 0.5f);
    return index < 0 ? 0 : (index >= count ? count - 1 : index);
}""",
        """constexpr int game_index(float normalized, int count) {
    const int index = static_cast<int>(normalized * static_cast<float>(count - 1) + 0.5f);
    return index < 0 ? 0 : (index >= count ? count - 1 : index);
}

inline double ui_zoom_factor(float normalized) {
    return kUiZoomFactors[static_cast<size_t>(game_index(normalized, kUiZoomCount))];
}

inline int ui_zoom_index_from_factor(double factor) {
    int best = 0;
    double best_distance = factor - kUiZoomFactors[0];
    if (best_distance < 0.0)
        best_distance = -best_distance;
    for (int i = 1; i < kUiZoomCount; ++i) {
        double distance = factor - kUiZoomFactors[i];
        if (distance < 0.0)
            distance = -distance;
        if (distance < best_distance) {
            best = i;
            best_distance = distance;
        }
    }
    return best;
}""",
        "UI zoom index helpers",
    )

    stream_h = upstream / "cpp/plugin/statestream.h"
    replace_once(
        stream_h,
        """int* hl_alpha, int* bit_depth, int* dither);""",
        """int* hl_alpha, int* bit_depth, int* dither, int* ui_zoom);""",
        "component-state reader declaration",
    )

    stream_cpp = upstream / "cpp/plugin/statestream.cpp"
    replace_once(
        stream_cpp,
        """int* hl_alpha, int* bit_depth, int* dither) {""",
        """int* hl_alpha, int* bit_depth, int* dither, int* ui_zoom) {""",
        "component-state reader definition",
    )
    replace_once(
        stream_cpp,
        """    *bit_depth = 0;
    *dither = 0;
    if (!state)""",
        """    *bit_depth = 0;
    *dither = 0;
    *ui_zoom = 0;
    if (!state)""",
        "default UI zoom for older saved states",
    )
    replace_once(
        stream_cpp,
        """    if (plugin_state_lookup(buffer.data(), static_cast<size_t>(bytes_read), kDitherKey, &value))
        *dither = static_cast<int>(value + 0.5f);
    return true;""",
        """    if (plugin_state_lookup(buffer.data(), static_cast<size_t>(bytes_read), kDitherKey, &value))
        *dither = static_cast<int>(value + 0.5f);
    value = 0.0f;
    if (plugin_state_lookup(buffer.data(), static_cast<size_t>(bytes_read), kUiZoomKey, &value))
        *ui_zoom = static_cast<int>(value + 0.5f);
    return true;""",
        "UI zoom state deserialization",
    )

    preset_h = upstream / "cpp/preset_state.h"
    replace_once(
        preset_h,
        """int hl_alpha, int bit_depth, int dither, const char* version);""",
        """int hl_alpha, int bit_depth, int dither, int ui_zoom, const char* version);""",
        "plugin state writer declaration",
    )

    preset_cpp = upstream / "cpp/preset_state.cpp"
    replace_once(
        preset_cpp,
        """int hl_alpha, int bit_depth, int dither, const char* version) {""",
        """int hl_alpha, int bit_depth, int dither, int ui_zoom, const char* version) {""",
        "plugin state writer definition",
    )
    replace_once(
        preset_cpp,
        """        {kSampleRateKey, static_cast<float>(sample_rate)},
    };""",
        """        {kSampleRateKey, static_cast<float>(sample_rate)},
        {kUiZoomKey, static_cast<float>(ui_zoom)},
    };""",
        "UI zoom state serialization",
    )

    processor_h = upstream / "cpp/plugin/hldspprocessor.h"
    replace_once(
        processor_h,
        """    int dither_ = 0;
    // Advanced continuously, so the dither is not the same sequence in every block.""",
        """    int dither_ = 0;
    // Host-visible editor zoom choice, stored in the same component state as the audio parameters.
    int ui_zoom_ = 0;
    // Advanced continuously, so the dither is not the same sequence in every block.""",
        "processor UI zoom state",
    )

    processor_cpp = upstream / "cpp/plugin/hldspprocessor.cpp"
    replace_once(
        processor_cpp,
        """            else if (id == kDitherTag)
            {
                dither_ = game_index(static_cast<float>(value), 2);
            }
            else if (id == kAlphaTag)""",
        """            else if (id == kDitherTag)
            {
                dither_ = game_index(static_cast<float>(value), 2);
            }
            else if (id == kUiZoomTag)
            {
                ui_zoom_ = game_index(static_cast<float>(value), kUiZoomCount);
            }
            else if (id == kAlphaTag)""",
        "processor UI zoom parameter handling",
    )
    replace_once(
        processor_cpp,
        """    int bit_depth = 0;
    int dither = 0;
    if (!read_component_state(state, plain, found, &preset, &sample_rate, &game_mono, &hl_alpha,
                              &bit_depth, &dither))""",
        """    int bit_depth = 0;
    int dither = 0;
    int ui_zoom = 0;
    if (!read_component_state(state, plain, found, &preset, &sample_rate, &game_mono, &hl_alpha,
                              &bit_depth, &dither, &ui_zoom))""",
        "processor UI zoom state loading",
    )
    replace_once(
        processor_cpp,
        """    if (bit_depth < 0 || bit_depth >= kBitDepthCount)
        bit_depth = 0;

    const int alpha = hl_alpha != 0 ? 1 : 0;""",
        """    if (bit_depth < 0 || bit_depth >= kBitDepthCount)
        bit_depth = 0;
    if (ui_zoom < 0 || ui_zoom >= kUiZoomCount)
        ui_zoom = 0;

    const int alpha = hl_alpha != 0 ? 1 : 0;""",
        "processor UI zoom state validation",
    )
    replace_once(
        processor_cpp,
        """    dither_ = dither != 0 ? 1 : 0;
    hl_alpha_ = alpha;""",
        """    dither_ = dither != 0 ? 1 : 0;
    ui_zoom_ = ui_zoom;
    hl_alpha_ = alpha;""",
        "processor UI zoom state assignment",
    )
    replace_once(
        processor_cpp,
        """                          bit_depth_, dither_, FULL_VERSION_STR);""",
        """                          bit_depth_, dither_, ui_zoom_, FULL_VERSION_STR);""",
        "processor UI zoom state saving",
    )

    controller_h = upstream / "cpp/plugin/hldspcontroller.h"
    replace_once(
        controller_h,
        """    Steinberg::tresult setParamNormalized(Steinberg::Vst::ParamID tag,
                                          Steinberg::Vst::ParamValue valueNormalized) override;

private:""",
        """    Steinberg::tresult setParamNormalized(Steinberg::Vst::ParamID tag,
                                          Steinberg::Vst::ParamValue valueNormalized) override;
    void didOpen(VSTGUI::VST3Editor* editor) override;
    void willClose(VSTGUI::VST3Editor* editor) override;

    double get_ui_zoom_factor();
    void set_ui_zoom_from_editor(double factor);

private:
    VSTGUI::VST3Editor* active_editor_ = nullptr;""",
        "controller editor lifecycle and zoom interface",
    )

    controller_cpp = upstream / "cpp/plugin/hldspcontroller.cpp"
    old_editor = """// Resizing the window scales the whole view tree instead of re-laying it out: CFrame::setZoom
// multiplies one uniform transform, so knobs, fonts and the picture grow together with it.
// iplugview.h gives the window size to the host: it asks checkSizeConstraint while the user drags and
// only then calls onSize. AspectRatioVST3Editor ignores that and lets setZoom resize our HWND from its
// own logical size, so a host that keeps the window where it is gets an oversized, clipped child
// window. Here one snapped rect drives both: its width picks the scale, its size fits the frame, so
// neither side can leave the band.
class HLRoomEditor final : public VSTGUI::VST3Editor
{
public:
    using VST3Editor::VST3Editor;

protected:
    // One path for both entry points. minSize is the size the editor was drawn for and the floor,
    // maxSize the ceiling - read out of the uidesc, so the template stays the only place the window
    // size is written down. The template speaks logical points, the host's rect physical pixels
    // (iplugview.h "Coordinates"), so the band is scaled by the DPI factor before anything is
    // compared; the height always follows the drawn ratio, and the return value is the uniform scale
    // that rect means.
    double snap(Steinberg::ViewRect* rect) const
    {
        VSTGUI::CPoint lo, hi;
        getEditorSizeConstrains(lo, hi);
        const double dpi = getContentScaleFactor();
        double width = static_cast<double>(rect->getWidth());
        if (width < lo.x * dpi)
            width = lo.x * dpi;
        else if (width > hi.x * dpi)
            width = hi.x * dpi;
        rect->right = rect->left + static_cast<Steinberg::int32>(std::llround(width));
        rect->bottom = rect->top + static_cast<Steinberg::int32>(std::llround(width * lo.y / lo.x));
        return width / (lo.x * dpi);
    }

    Steinberg::tresult PLUGIN_API checkSizeConstraint(Steinberg::ViewRect* rect) override
    {
        snap(rect);
        // Not the base VST3Editor::checkSizeConstraint: it multiplies the same min/max by the scale
        // already installed, so every step would widen the band instead of being checked against it.
        return Steinberg::kResultTrue;
    }

    Steinberg::tresult PLUGIN_API onSize(Steinberg::ViewRect* newSize) override
    {
        // The base sizes the frame from this rect and echoes it back through beforeSizeChange ->
        // IPlugFrame::resizeView, so it has to receive the snapped one. Handing it the raw drag rect
        // at the floor makes the plugin ask for a sub-minimum size while the host snaps to its
        // minimum, on every mouse move - a fight that reads as flickering. Snapped, both sides meet
        // at the limit and CFrame::setSize stops the echo by finding the size unchanged.
        Steinberg::ViewRect snapped = *newSize;
        setZoomFactor(snap(&snapped));
        return VST3Editor::onSize(&snapped);
    }
};"""
    new_editor = """// The host can still resize the editor; each accepted size is snapped to one of the
// persistent UI size parameter values so the host state and the actual window cannot diverge.
class HLRoomEditor final : public VSTGUI::VST3Editor
{
public:
    HLRoomEditor(HLRoomController* controller, VSTGUI::UTF8StringPtr templateName,
                 VSTGUI::UTF8StringPtr xmlFile)
        : VST3Editor(controller, templateName, xmlFile), controller_(controller)
    {
    }

protected:
    double snap(Steinberg::ViewRect* rect) const
    {
        VSTGUI::CPoint lo, hi;
        getEditorSizeConstrains(lo, hi);
        const double dpi = getContentScaleFactor();
        double width = static_cast<double>(rect->getWidth());
        if (width < lo.x * dpi)
            width = lo.x * dpi;
        else if (width > hi.x * dpi)
            width = hi.x * dpi;

        const double requested = width / (lo.x * dpi);
        const int index = ui_zoom_index_from_factor(requested);
        const double factor = kUiZoomFactors[index];
        width = lo.x * dpi * factor;
        rect->right = rect->left + static_cast<Steinberg::int32>(std::llround(width));
        rect->bottom = rect->top + static_cast<Steinberg::int32>(std::llround(width * lo.y / lo.x));
        return factor;
    }

    Steinberg::tresult PLUGIN_API checkSizeConstraint(Steinberg::ViewRect* rect) override
    {
        snap(rect);
        return Steinberg::kResultTrue;
    }

    Steinberg::tresult PLUGIN_API onSize(Steinberg::ViewRect* newSize) override
    {
        Steinberg::ViewRect snapped = *newSize;
        const double factor = snap(&snapped);
        setZoomFactor(factor);
        const Steinberg::tresult result = VST3Editor::onSize(&snapped);
        if (open_complete_)
            controller_->set_ui_zoom_from_editor(factor);
        return result;
    }

    bool PLUGIN_API open(void* parent, const VSTGUI::PlatformType& type) override
    {
        const bool result = VST3Editor::open(parent, type);
        if (result)
        {
            // Apply the stored parameter after the host has attached the native frame. Initial
            // onSize callbacks during open must not overwrite the saved choice.
            setZoomFactor(controller_->get_ui_zoom_factor());
            open_complete_ = true;
        }
        return result;
    }

    void PLUGIN_API close() override
    {
        open_complete_ = false;
        VST3Editor::close();
    }

private:
    HLRoomController* controller_;
    bool open_complete_ = false;
};"""
    replace_once(controller_cpp, old_editor, new_editor, "persistent and host-synchronized editor zoom")

    replace_once(
        controller_cpp,
        """        add_switch(parameters, "HL Alpha", kAlphaTag, 0.0);
        add_switch(parameters, "dither", kDitherTag, 0.0);""",
        """        add_switch(parameters, "HL Alpha", kAlphaTag, 0.0);
        add_switch(parameters, "dither", kDitherTag, 0.0);
        add_popup(parameters, "UI size", kUiZoomTag, kUiZoomNames, kUiZoomCount);""",
        "host-visible UI size parameter",
    )
    replace_once(
        controller_cpp,
        """IPlugView* PLUGIN_API HLRoomController::createView(FIDString name)
{
    if (std::string_view(name) == Vst::ViewType::kEditor)
        return new HLRoomEditor(this, "view", "hldsp.uidesc");
    return nullptr;
}""",
        """IPlugView* PLUGIN_API HLRoomController::createView(FIDString name)
{
    if (std::string_view(name) == Vst::ViewType::kEditor)
    {
        auto* editor = new HLRoomEditor(this, "view", "hldsp.uidesc");
        editor->setZoomFactor(get_ui_zoom_factor());
        return editor;
    }
    return nullptr;
}""",
        "initial editor zoom from the saved parameter",
    )
    replace_once(
        controller_cpp,
        """tresult HLRoomController::performEdit(Vst::ParamID id, Vst::ParamValue valueNormalized)
{""",
        """void HLRoomController::didOpen(VSTGUI::VST3Editor* editor)
{
    active_editor_ = editor;
}

void HLRoomController::willClose(VSTGUI::VST3Editor* editor)
{
    if (active_editor_ == editor)
        active_editor_ = nullptr;
}

double HLRoomController::get_ui_zoom_factor()
{
    return ui_zoom_factor(static_cast<float>(getParamNormalized(kUiZoomTag)));
}

void HLRoomController::set_ui_zoom_from_editor(double factor)
{
    const int index = ui_zoom_index_from_factor(factor);
    if (game_index(static_cast<float>(getParamNormalized(kUiZoomTag)), kUiZoomCount) == index)
        return;

    const Vst::ParamValue normalized = item_normalized(index, kUiZoomCount);
    beginEdit(kUiZoomTag);
    setParamNormalized(kUiZoomTag, normalized);
    performEdit(kUiZoomTag, normalized);
    endEdit(kUiZoomTag);
}

tresult HLRoomController::performEdit(Vst::ParamID id, Vst::ParamValue valueNormalized)
{""",
        "editor open/close tracking and persisted size edits",
    )
    replace_once(
        controller_cpp,
        """tresult HLRoomController::setParamNormalized(Vst::ParamID tag, Vst::ParamValue valueNormalized)
{
    // Everything that moves the row lands here:""",
        """tresult HLRoomController::setParamNormalized(Vst::ParamID tag, Vst::ParamValue valueNormalized)
{
    if (tag == kUiZoomTag)
    {
        const tresult result = EditController::setParamNormalized(tag, valueNormalized);
        if (active_editor_)
            active_editor_->setZoomFactor(get_ui_zoom_factor());
        return result;
    }

    // Everything that moves the row lands here:""",
        "apply host UI size changes to the open editor",
    )
    replace_once(
        controller_cpp,
        """    int bit_depth = 0;
    int dither = 0;
    // The room_* values below are the saved ones, so the row's hook must not re-apply its table over
    // them: a row re-applied here would drop whatever was tweaked away from it.""",
        """    int bit_depth = 0;
    int dither = 0;
    int ui_zoom = 0;
    // The room_* values below are the saved ones, so the row's hook must not re-apply its table over
    // them: a row re-applied here would drop whatever was tweaked away from it.""",
        "controller UI zoom state variable",
    )
    replace_once(
        controller_cpp,
        """    if (!read_component_state(state, plain, found, &preset, &sample_rate, &game_mono, &hl_alpha,
                              &bit_depth, &dither))""",
        """    if (!read_component_state(state, plain, found, &preset, &sample_rate, &game_mono, &hl_alpha,
                              &bit_depth, &dither, &ui_zoom))""",
        "controller UI zoom state loading",
    )
    replace_once(
        controller_cpp,
        """    setParamNormalized(kDitherTag, dither != 0 ? 1.0 : 0.0);
    hl_alpha_ = hl_alpha != 0 ? 1 : 0;""",
        """    setParamNormalized(kDitherTag, dither != 0 ? 1.0 : 0.0);
    if (ui_zoom < 0 || ui_zoom >= kUiZoomCount)
        ui_zoom = 0;
    setParamNormalized(kUiZoomTag, item_normalized(ui_zoom, kUiZoomCount));
    hl_alpha_ = hl_alpha != 0 ? 1 : 0;""",
        "controller UI zoom state restoration",
    )

    uidesc = upstream / "cpp/resource/hldsp.uidesc"
    replace_once(
        uidesc,
        """\t\t<view class="CTextLabel" font="Mono10" font-color="~ WhiteCColor" mouse-enabled="false" origin="523, 40" size="125, 12" style-no-frame="true" text-alignment="left" title="by TheEVolk &amp; JPEG" transparent="true"/>""",
        """\t\t<view class="CTextLabel" font="Mono10" font-color="~ WhiteCColor" mouse-enabled="false" origin="523, 40" size="125, 12" style-no-frame="true" text-alignment="left" title="by TheEVolk &amp; JPEG" transparent="true"/>
\t\t<view class="CTextLabel" font="Mono10" font-color="Label" mouse-enabled="false" origin="523, 55" size="125, 11" style-no-frame="true" text-alignment="left" title="UI size" transparent="true"/>
\t\t<view back-color="FieldFill" class="COptionMenu" control-tag="ui_zoom" font="Mono11" font-color="Value" frame-color="FrameStroke" frame-width="1" menu-check-style="true" menu-popup-style="true" origin="523, 68" round-rect-radius="4" size="125, 20" style-round-rect="true" text-alignment="center" transparent="false" wants-focus="true"/>""",
        "visible UI zoom selector",
    )
    replace_once(
        uidesc,
        """\t\t<control-tag name="dither" tag="14"/>""",
        """\t\t<control-tag name="dither" tag="14"/>
\t\t<control-tag name="ui_zoom" tag="15"/>""",
        "UI zoom control tag",
    )


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(f"usage: {Path(sys.argv[0]).name} UPSTREAM_SOURCE_DIR")
    upstream = Path(sys.argv[1]).resolve()
    if not upstream.is_dir():
        raise SystemExit(f"upstream source directory does not exist: {upstream}")

    patch_x11_runloop(upstream)
    patch_x11_runloop_cleanup(upstream)
    patch_x11_child_map(upstream)
    patch_ui_zoom_parameters(upstream)


if __name__ == "__main__":
    main()
