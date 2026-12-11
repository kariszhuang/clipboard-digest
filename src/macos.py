"""
Optional macOS integration through PyObjC (pyobjc-framework-Cocoa).

Everything here degrades to "unknown" when PyObjC is missing or on other
platforms, so the monitor keeps working with plain pyperclip.
"""

try:
    from AppKit import NSPasteboard, NSWorkspace  # type: ignore[import-not-found,import-untyped]

    AVAILABLE = True
except Exception:  # ImportError, or a non-macOS platform
    AVAILABLE = False


def pasteboard_change_count() -> int | None:
    """Counter that increases on every copy (even of identical text)."""
    if not AVAILABLE:
        return None
    return int(NSPasteboard.generalPasteboard().changeCount())


def pasteboard_types() -> set[str]:
    """Type identifiers of the current pasteboard item(s)."""
    if not AVAILABLE:
        return set()
    types = NSPasteboard.generalPasteboard().types() or []
    return {str(t) for t in types}


def frontmost_app() -> str | None:
    """Name of the app in front, i.e. the app the user most likely copied from."""
    if not AVAILABLE:
        return None
    app = NSWorkspace.sharedWorkspace().frontmostApplication()
    return str(app.localizedName()) if app is not None else None
