#!/usr/bin/env python3
"""Apply reproducible Linux compatibility and editor patches to the pinned sources."""

from pathlib import Path
import sys


def replace_once(path: Path, old: str, new: str, label: str) -> None:
    source = path.read_text(encoding="utf-8")
    if new in source:
        print(f"[skip] {label}: already applied")
        return
    if source.count(old) != 1:
        raise SystemExit(
            f"cannot patch {path}: expected exactly one original {label} block, "
            f"found {source.count(old)}"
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


def patch_editor(upstream: Path) -> None:
    path = upstream / "cpp/plugin/hldspcontroller.cpp"
    source = path.read_text(encoding="utf-8")
    include_anchor = '#include "vstgui/uidescription/iuidescription.h"'
    include_line = '#include "vstgui/uidescription/uiattributes.h"'
    if include_line not in source:
        if source.count(include_anchor) != 1:
            raise SystemExit(f"cannot patch {path}: UI description include not found exactly once")
        source = source.replace(include_anchor, include_anchor + chr(10) + include_line, 1)
        path.write_text(source, encoding="utf-8")
        print("[ok] complete UIAttributes declaration")
    else:
        print("[skip] complete UIAttributes declaration: already applied")
    old = "    using VST3Editor::VST3Editor;"
    new = """    HLRoomEditor(Steinberg::Vst::EditController* controller,
                 VSTGUI::UTF8StringPtr templateName, VSTGUI::UTF8StringPtr xmlFile)
        : VST3Editor(controller, templateName, xmlFile)
    {
        setAllowedZoomFactors({1.0, 1.25, 1.5, 1.75, 2.0});

        // Hide VSTGUI's live-edit shortcut button in Debug builds without disabling
        // the editor's context-menu command.
        if (auto attributes = getUIDescription()->getCustomAttributes("VST3Editor", true))
            attributes->setBooleanAttribute("Show Editor Button", false);
    }"""
    replace_once(path, old, new, "editor zoom levels and hidden UI-edit button")


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(f"usage: {Path(sys.argv[0]).name} UPSTREAM_SOURCE_DIR")
    upstream = Path(sys.argv[1]).resolve()
    if not upstream.is_dir():
        raise SystemExit(f"upstream source directory does not exist: {upstream}")

    patch_x11_runloop(upstream)
    patch_editor(upstream)


if __name__ == "__main__":
    main()
