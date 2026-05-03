"""
Global hotkey manager using the 'keyboard' library.
Supports registering/unregistering hotkeys with callbacks.
"""

import keyboard
from typing import Callable, Optional


class HotkeyManager:
    """Manages global keyboard hotkeys with callbacks."""

    def __init__(self):
        self._hotkeys: dict[str, Optional[Callable]] = {}

    def register(self, hotkey_string: str, callback: Callable) -> bool:
        """
        Register a global hotkey.
        Returns True on success, False if hotkey string is empty/invalid.
        """
        if not hotkey_string or not hotkey_string.strip():
            return False

        try:
            # Unregister if already registered
            self.unregister(hotkey_string)

            keyboard.add_hotkey(
                hotkey_string,
                callback,
                suppress=False,
            )
            self._hotkeys[hotkey_string] = callback
            return True
        except (ValueError, keyboard.InvalidCharacterError):
            return False

    def unregister(self, hotkey_string: str):
        """Unregister a previously registered hotkey."""
        if hotkey_string in self._hotkeys:
            try:
                keyboard.remove_hotkey(hotkey_string)
            except (ValueError, KeyError):
                pass
            del self._hotkeys[hotkey_string]

    def unregister_all(self):
        """Unregister all hotkeys."""
        for hotkey in list(self._hotkeys.keys()):
            self.unregister(hotkey)

    def is_registered(self, hotkey_string: str) -> bool:
        return hotkey_string in self._hotkeys

    def dispose(self):
        """Clean up all hotkeys."""
        self.unregister_all()
