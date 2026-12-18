"""Cellular refresh helper and settings tests.

    python3 -I tests/test_cellular.py"""

import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from baristore import cellular, state  # noqa: E402
from baristore.pairing import netinfo  # noqa: E402


class CellularTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._old_home = os.environ.get("BARISTORE_HOME")
        os.environ["BARISTORE_HOME"] = self._tmp.name
        state._read_cache.clear()

    def tearDown(self):
        if self._old_home is None:
            os.environ.pop("BARISTORE_HOME", None)
        else:
            os.environ["BARISTORE_HOME"] = self._old_home
        state._read_cache.clear()
        self._tmp.cleanup()

    def test_sanitize_shortcut_name(self):
        self.assertEqual(cellular.sanitize_shortcut_name("  TurnOffData\n ", "Fallback"), "TurnOffData")
        self.assertEqual(cellular.sanitize_shortcut_name("a/b:c\x00d", "Fallback"), "abcd")
        self.assertEqual(cellular.sanitize_shortcut_name("   ", "TurnOffData"), "TurnOffData")
        self.assertEqual(cellular.sanitize_shortcut_name(None, "TurnOnData"), "TurnOnData")
        self.assertEqual(len(cellular.sanitize_shortcut_name("x" * 150, "Fallback")), 100)

    def test_shortcut_url_encoding(self):
        self.assertEqual(
            cellular.shortcut_url("Turn Off Data", "TurnOffData"),
            "shortcuts://run-shortcut?name=Turn+Off+Data&input=text&text=baristore",
        )
        self.assertEqual(
            cellular.shortcut_url("", "TurnOnData"),
            "shortcuts://run-shortcut?name=TurnOnData&input=text&text=baristore",
        )

    def test_settings_persistence_and_int_delay(self):
        self.assertFalse(cellular.is_enabled())
        state.save_settings({
            "cellular_refresh": True,
            "cellular_off_shortcut": "MyOff",
            "cellular_on_shortcut": "MyOn",
            "cellular_off_delay": 2,
            "cellular_on_delay": 0.5,
        })
        enabled, off_name, on_name, off_delay, on_delay = cellular.config()
        self.assertTrue(enabled)
        self.assertEqual(off_name, "MyOff")
        self.assertEqual(on_name, "MyOn")
        self.assertEqual(off_delay, 2.0)
        self.assertEqual(on_delay, 0.5)

    def test_wait_cellular_off_and_on(self):
        orig_wifi = netinfo.wifi_joined
        orig_cell = netinfo.cellular_up
        try:
            states = [True, True, False]
            netinfo.wifi_joined = lambda: False
            netinfo.cellular_up = lambda: states.pop(0) if states else False
            sleeps = []
            self.assertTrue(cellular.wait_cellular_off(sleeps.append, timeout=1.0))
            self.assertEqual(len(sleeps), 2)

            states_on = [False, True]
            netinfo.cellular_up = lambda: states_on.pop(0) if states_on else True
            sleeps.clear()
            self.assertTrue(cellular.wait_cellular_on(sleeps.append, timeout=1.0))
            self.assertEqual(len(sleeps), 1)
        finally:
            netinfo.wifi_joined = orig_wifi
            netinfo.cellular_up = orig_cell


if __name__ == "__main__":
    unittest.main()
