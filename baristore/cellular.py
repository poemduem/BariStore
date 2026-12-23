"""Automatic mobile data toggling via Apple Shortcuts (SideStore's Cellular
Refresh pattern). Off Wi-Fi, iOS's lockdown takes no new connection over the
loopback VPN while mobile data is active; running the user's TurnOffData
shortcut before the device step and TurnOnData afterward lets BariStore
refresh, install, and enable JIT on cellular without manual Airplane Mode."""

import time
import urllib.parse

from . import state
from .pairing import netinfo

DEFAULT_OFF_SHORTCUT = "TurnOffData"
DEFAULT_ON_SHORTCUT = "TurnOnData"
DEFAULT_OFF_DELAY = 1.0
DEFAULT_ON_DELAY = 1.0
POLL_TIMEOUT = 2.0
POLL_INTERVAL = 0.2

SETTINGS_DEFAULTS = {
    "cellular_refresh": False,
    "cellular_off_shortcut": DEFAULT_OFF_SHORTCUT,
    "cellular_on_shortcut": DEFAULT_ON_SHORTCUT,
    "cellular_off_delay": DEFAULT_OFF_DELAY,
    "cellular_on_delay": DEFAULT_ON_DELAY,
}


def register_settings():
    """Registers cellular refresh keys into state.DEFAULTS without modifying
    baristore/state.py so upstream settings additions merge cleanly."""
    for k, v in SETTINGS_DEFAULTS.items():
        state.DEFAULTS.setdefault(k, v)
    if not getattr(state._merge, "_cellular_wrapped", False):
        orig_merge = state._merge

        def _merge_with_numeric(into, patch):
            if isinstance(patch, dict):
                coerced = dict(patch)
                for k in ("cellular_off_delay", "cellular_on_delay"):
                    v = coerced.get(k)
                    if type(v) is int:
                        coerced[k] = float(v)
                orig_merge(into, coerced)
            else:
                orig_merge(into, patch)

        _merge_with_numeric._cellular_wrapped = True
        state._merge = _merge_with_numeric


register_settings()


def sanitize_shortcut_name(name, fallback=""):
    """Strips control characters, slashes and colons, trims whitespace, caps at
    100 characters, and falls back when empty (matching SideStore)."""
    if not isinstance(name, str):
        return fallback
    cleaned = "".join(ch for ch in name if ord(ch) >= 32 and ord(ch) != 127 and ch not in "/:")
    cleaned = cleaned.strip()
    if len(cleaned) > 100:
        cleaned = cleaned[:100].strip()
    return cleaned or fallback


def clamp_delay(value, fallback):
    """Non-negative float delay in seconds."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return fallback
    return max(0.0, float(value))


def shortcut_url(name, fallback, caller="baristore"):
    sanitized = sanitize_shortcut_name(name, fallback)
    params = {"name": sanitized}
    if caller:
        params["input"] = "text"
        params["text"] = caller
    return "shortcuts://run-shortcut?" + urllib.parse.urlencode(params)


def config(settings=None):
    """Returns (enabled, off_name, on_name, off_delay, on_delay)."""
    s = state.settings() if settings is None else settings
    enabled = bool(s.get("cellular_refresh", False))
    off_name = sanitize_shortcut_name(s.get("cellular_off_shortcut", ""), DEFAULT_OFF_SHORTCUT)
    on_name = sanitize_shortcut_name(s.get("cellular_on_shortcut", ""), DEFAULT_ON_SHORTCUT)
    off_delay = clamp_delay(s.get("cellular_off_delay"), DEFAULT_OFF_DELAY)
    on_delay = clamp_delay(s.get("cellular_on_delay"), DEFAULT_ON_DELAY)
    return enabled, off_name, on_name, off_delay, on_delay


def is_enabled(settings=None):
    return config(settings)[0]


def wait_until(ready, sleep_fn, timeout=POLL_TIMEOUT):
    """Polls `ready()` every POLL_INTERVAL seconds up to `timeout`."""
    end = time.monotonic() + timeout
    while True:
        if ready():
            return True
        left = end - time.monotonic()
        if left <= 0:
            return False
        sleep_fn(min(POLL_INTERVAL, left))


def wait_cellular_off(sleep_fn, timeout=POLL_TIMEOUT):
    return wait_until(lambda: bool(netinfo.wifi_joined()) or netinfo.cellular_up() is False, sleep_fn, timeout)


def wait_cellular_on(sleep_fn, timeout=POLL_TIMEOUT):
    return wait_until(lambda: bool(netinfo.wifi_joined()) or netinfo.cellular_up() is True, sleep_fn, timeout)
