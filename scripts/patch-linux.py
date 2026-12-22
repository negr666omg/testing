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


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(f"usage: {Path(sys.argv[0]).name} UPSTREAM_SOURCE_DIR")
    upstream = Path(sys.argv[1]).resolve()
    if not upstream.is_dir():
        raise SystemExit(f"upstream source directory does not exist: {upstream}")

    patch_x11_runloop(upstream)


if __name__ == "__main__":
    main()
