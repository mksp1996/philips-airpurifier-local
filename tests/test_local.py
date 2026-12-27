"""Tests for the independent protocol and local transport, without HA installed."""
import asyncio
import importlib
import json
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import AsyncMock

ROOT = Path(__file__).resolve().parents[1]
COMPONENT = ROOT / "custom_components" / "philips_airpurifier_local"
# Import the pure modules without executing HA's integration entry point.
package = types.ModuleType("test_component")
package.__path__ = [str(COMPONENT)]
sys.modules[package.__name__] = package
p = importlib.import_module("test_component.protocol")
t = importlib.import_module("test_component.transport")

CLASSIC = {
    "modelid": "AC2939/10", "DeviceId": "unit-test-id",
    "pwr": "1", "mode": "AG", "om": "1", "cl": False,
    "pm25": 12, "iaql": 2, "fltsts1": 1234
}
GEN2 = {"D01-05": "AC1715/11", "D03-02": "ON", "D03-12": "Sleep", "D03-33": 4}
GEN3 = {"D01S05": "AC0950/10", "D03102": 1, "D03103": 0,
        "D0310C": 19, "D0310D": 2, "D03221": 8, "D03224": 197}


class ProtocolTests(unittest.TestCase):
    def test_private_hosts(self):
        for host in ("10.0.0.1", "192.168.178.2", "172.16.0.1"):
            self.assertEqual(p.local_host(host), host)
        for host in ("8.8.8.8", "google.com", "127.0.0.1", "224.0.0.1", "fd00::1"):
            with self.assertRaises(ValueError):
                p.local_host(host)

    def test_power_encodings(self):
        for state, key, on, off in (
            (CLASSIC, "pwr", "1", "0"),
            (GEN2, "D03-02", "ON", "OFF"),
            (GEN3, "D03102", 1, 0)
        ):
            spec = p.power_for(state)
            self.assertEqual((spec.key, spec.on, spec.off), (key, on, off))
            self.assertEqual(p.validate(state), state)

    def test_invalid_non_purifier(self):
        for status in ({}, {"pwr": "unknown"}, {"pwr": "1", "modelid": "HU1000"}, {"modelid":"AC0650/10"}):
            with self.assertRaises(ValueError):
                p.validate(status)

    def test_model_presets(self):
        for status, expected in ((CLASSIC, "auto"), (GEN2, "sleep"), (GEN3, "medium")):
            modes = p.modes_for(status)
            self.assertEqual(p.current_mode(status, modes), expected)
            self.assertIn("turbo", modes)
            self.assertIn(p.power_for(status).key, modes["turbo"])

    def test_unknown_models_have_no_guessed_modes(self):
        self.assertEqual(p.modes_for({**GEN3, "D01S05": "AC0650/10"}), {})
        self.assertEqual(p.modes_for({"modelid": "AC0000", "pwr": "1", "mode": "A"}), {})

    def test_child_lock(self):
        self.assertEqual(p.child_lock_for(CLASSIC).on, True)
        self.assertEqual(p.child_lock_for(GEN3).on, 1)
        self.assertIsNone(p.child_lock_for(GEN2))

    def test_sensors(self):
        pm = next(r for r in p.READINGS if r.entity == "pm25")
        temp = next(r for r in p.READINGS if r.entity == "temperature")
        self.assertEqual([pm.value(s) for s in (CLASSIC, GEN2, GEN3)], [12, 4, 8])
        self.assertAlmostEqual(temp.value(GEN3), 19.7)
        for value in (None, "n/a", -1, float("nan"), True, float("inf")):
            self.assertIsNone(pm.value({"pm25": value}))
        self.assertIsNone(pm.key({"D03102":1}))

    def test_identity(self):
        self.assertEqual(p.identifier(CLASSIC, "10.0.0.1"), "id:unit-test-id")
        self.assertEqual(p.identifier(GEN2, "10.0.0.1"), "host:10.0.0.1")


class TransportTests(unittest.IsolatedAsyncioTestCase):
    async def test_read_write_close(self):
        async def change(data):
            state.update(data)
        state = CLASSIC.copy()
        client = types.SimpleNamespace(
            get_status=AsyncMock(side_effect=lambda **kw: (state.copy(), 60)),
            set_control_values=AsyncMock(side_effect=change),
            shutdown=AsyncMock(),
        )
        factory = AsyncMock(return_value=client)
        conn = t.LocalConnection("192.168.1.2", factory)
        conn.expected_id = p.identifier(CLASSIC, conn.host)
        self.assertEqual(await conn.read(), CLASSIC)
        client.get_status.assert_awaited_with(observe=False)
        self.assertEqual((await conn.write({"pwr":"0"}))["pwr"], "0")
        factory.assert_awaited_once_with(host="192.168.1.2")
        client.set_control_values.assert_awaited_once_with(data={"pwr":"0"})
        await conn.close()
        client.shutdown.assert_awaited_once()
        with self.assertRaises(RuntimeError):
            await conn.read()

    async def test_reconnect_after_read_failure(self):
        old = types.SimpleNamespace(get_status=AsyncMock(side_effect=OSError()), shutdown=AsyncMock())
        new = types.SimpleNamespace(get_status=AsyncMock(return_value=(GEN2, 60)), shutdown=AsyncMock())
        conn = t.LocalConnection("192.168.1.2", AsyncMock(side_effect=[old, new]))
        with self.assertRaises(OSError):
            await conn.read()
        old.shutdown.assert_awaited_once()
        self.assertEqual(await conn.read(), GEN2)
        await conn.close()

    async def test_identity_guard_prevents_write(self):
        client = types.SimpleNamespace(
            get_status=AsyncMock(return_value=({**CLASSIC, "DeviceId":"different"}, 60)),
            set_control_values=AsyncMock(), shutdown=AsyncMock()
        )
        conn = t.LocalConnection("192.168.1.2", AsyncMock(return_value=client))
        conn.expected_id = "id:unit-test-id"
        with self.assertRaises(ValueError):
            await conn.write({"pwr":"0"})
        client.set_control_values.assert_not_awaited()
        client.shutdown.assert_awaited_once()

    async def test_read_operations_are_serialized(self):
        active = 0
        async def get_status(**kwargs):
            nonlocal active
            active += 1
            self.assertEqual(active, 1)
            await asyncio.sleep(0.01)
            active -= 1
            return CLASSIC.copy(), 60
        client = types.SimpleNamespace(get_status=get_status, shutdown=AsyncMock())
        conn = t.LocalConnection("192.168.1.2", AsyncMock(return_value=client))
        await asyncio.gather(conn.read(), conn.read(), conn.read())
        await conn.close()


class ManifestTests(unittest.TestCase):
    def test_repository_structure(self):
        manifest = json.loads((COMPONENT / "manifest.json").read_text())
        self.assertEqual(manifest["domain"], COMPONENT.name)
        self.assertEqual(manifest["iot_class"], "local_polling")
        self.assertTrue(manifest["config_flow"])
        self.assertTrue(manifest["version"])
        self.assertEqual(len(list(COMPONENT.parent.iterdir())), 1)
        json.loads((ROOT / "hacs.json").read_text())
        for lang in ("en", "de"):
            translations = json.loads((COMPONENT/"translations"/f"{lang}.json").read_text())
            self.assertEqual(set(translations["entity"]["sensor"]), {r.entity for r in p.READINGS})


if __name__ == "__main__":
    unittest.main()
