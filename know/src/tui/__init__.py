"""
Name: __init__.py
One line: Package marker for the know TUI navigator.

Responsibilities:
- Expose NavigatorApp without importing Textual at module-import time
- Report whether the optional Textual dependency is installed, in the same shape
  the other optional visualizers use (BaseVisualizer.check_available)
"""

from typing import Tuple

__all__ = ["NavigatorApp", "check_available"]


def check_available() -> Tuple[bool, str]:
    """Return (True, '') if Textual is importable, else (False, install message).

    Mirrors BaseVisualizer.check_available so `viz tui` fails the way `viz dot` and
    `viz fzf` already do. This matters because know/know's _venv_healthy probe does
    not test for textual, so an existing venv will not re-bootstrap when the
    requirement is added — without this guard the user gets a traceback.
    """
    try:
        import textual  # noqa: F401
    except ImportError:
        return False, "textual not installed. Install with: pip install textual"
    return True, ""


def __getattr__(name):
    # Deferred so that importing this package costs nothing when Textual is absent.
    if name == "NavigatorApp":
        from .app import NavigatorApp

        return NavigatorApp
    raise AttributeError(name)
