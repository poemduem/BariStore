"""Automatic mobile data toggling via Apple Shortcuts (SideStore's Cellular
Refresh pattern). Off Wi-Fi, iOS's lockdown takes no new connection over the
loopback VPN while mobile data is active; running the user's TurnOffData
shortcut before the device step and TurnOnData afterward lets BariStore
refresh, install, and enable JIT on cellular without manual Airplane Mode.

Self-contained overlay: registers settings into state.DEFAULTS and patches
App methods via patch_app() so upstream files stay untouched."""

import threading
import time
import urllib.parse

from . import state
from .log import line as log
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


def _turn_off_cellular(app_inst):
    enabled, off_name, _, off_delay, _ = config()
    if not enabled or getattr(app_inst, "did_turn_off_cellular", False):
        return False
    if netinfo.wifi_joined() is not False or netinfo.cellular_up() is False:
        return False
    url = shortcut_url(off_name, DEFAULT_OFF_SHORTCUT)
    log("network: running '%s' shortcut to disable mobile data" % off_name)
    if not app_inst.open_app(url):
        log("network: '%s' shortcut did not open" % off_name)
        return False
    app_inst.did_turn_off_cellular = True
    if off_delay > 0:
        app_inst.interruptible_sleep(off_delay)
    wait_cellular_off(app_inst.interruptible_sleep)
    return True


def _turn_on_cellular(app_inst, interruptible=True):
    if not getattr(app_inst, "did_turn_off_cellular", False):
        return False
    _, _, on_name, _, on_delay = config()
    url = shortcut_url(on_name, DEFAULT_ON_SHORTCUT)
    log("network: running '%s' shortcut to restore mobile data" % on_name)
    opened = app_inst.open_app(url)
    app_inst.did_turn_off_cellular = False
    if not opened:
        log("network: '%s' shortcut did not open" % on_name)
    sleep_fn = app_inst.interruptible_sleep if interruptible else time.sleep
    if on_delay > 0:
        sleep_fn(on_delay)
    if interruptible:
        wait_cellular_on(sleep_fn)
    return opened


def patch_app(app_ns):
    """Wraps App methods in baristore.app cleanly at import time so upstream
    changes to app.py never conflict with Cellular Refresh."""
    App = app_ns["App"]
    if getattr(App, "_cellular_patched", False):
        return
    session_mod = app_ns["session_mod"]
    TaskError = app_ns["TaskError"]

    orig_spawn = App.spawn
    orig_mobile_data = App.mobile_data
    orig_online = App.online
    orig_airplane = App.airplane

    def spawn(self, title, retry, job, renew=True):
        def wrapped_job(a):
            a.did_turn_off_cellular = False
            try:
                return job(a)
            finally:
                if getattr(a, "did_turn_off_cellular", False):
                    _turn_on_cellular(a, interruptible=False)

        return orig_spawn(self, title, retry, wrapped_job, renew=renew)

    def mobile_data(self, *args, **kwargs):
        if self.on_mobile_data is not None:
            return self.on_mobile_data
        if is_enabled() and not session_mod.override_endpoint():
            near = bool(args[0]) if args else bool(kwargs.get("near", kwargs.get("jit", False)))
            if netinfo.wifi_joined() is False:
                if near and netinfo.cellular_up() is False:
                    return False
                log("network: off Wi-Fi: cellular refresh enabled, continuing on mobile data")
                self.on_mobile_data = True
                return True
            return False
        return orig_mobile_data(self, *args, **kwargs)

    def online(self, need=False):
        if is_enabled() and not session_mod.override_endpoint():
            if not (self.on_mobile_data or need) or threading.current_thread().name != "task":
                return False
            if netinfo.wifi_joined() is not False or netinfo.cellular_up() is not False:
                return False
            self.on_mobile_data = True
            self._drop_session()
            if getattr(self, "did_turn_off_cellular", False) and _turn_on_cellular(self, interruptible=True):
                if netinfo.cellular_up() is True or bool(netinfo.wifi_joined()):
                    log("network: mobile data restored via Shortcut: the internet")
                    return True
            if not self.page_task(self.task_request):
                raise TaskError(session_mod.NO_WIFI)
        return orig_online(self, need=need)

    def airplane(self, *args, **kwargs):
        if is_enabled():
            again = bool(args[0]) if args else bool(kwargs.get("again", False))
            if not again and not session_mod.looped(0.6) and hasattr(self, "wait_vpn"):
                self.wait_vpn()
            if netinfo.wifi_joined() is False and netinfo.cellular_up() is not False:
                if _turn_off_cellular(self):
                    self.vpn_back()
                    if netinfo.cellular_up() is False or bool(netinfo.wifi_joined()):
                        return self.device(airplane=True, force=False)
            if not self.page_task(self.task_request):
                self.vpn_back()
                return self.device(airplane=True, force=False)
        return orig_airplane(self, *args, **kwargs)

    App.spawn = spawn
    App.mobile_data = mobile_data
    App.online = online
    App.airplane = airplane
    App._cellular_patched = True

    from . import web as _web
    _web.PAGE_FILES["cellular.js"] = "text/javascript; charset=utf-8"
