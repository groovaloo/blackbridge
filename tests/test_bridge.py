"""Tests that run without DaVinci Resolve.

The real bridge runs inside Resolve; here a thread plays its part: it reads the
request file the client writes and answers with a JSON file, as
resolve_bridge.lua does.
"""
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "blackbridge"))

import numpy as np  # noqa: E402

from apply_cdl import apply_cdl, load_presets, parse_triplet  # noqa: E402
from bridge_client import PROTO, BridgeClient, BridgeError, BridgeTimeout, _lua  # noqa: E402


def fake_bridge(folder, answer, raw=None):
    """Wait for one request and answer it like the Lua bridge would."""
    req = os.path.join(folder, f"req.{PROTO}")
    res = os.path.join(folder, f"res.{PROTO}")
    seen = {}

    def run():
        for _ in range(500):
            if os.path.exists(req):
                with open(req) as f:
                    seen["text"] = f.read()
                os.remove(req)
                data = raw if raw is not None else json.dumps(answer).encode()
                with open(res + ".tmp", "wb") as f:
                    f.write(data)
                os.replace(res + ".tmp", res)
                return
            time.sleep(0.01)

    t = threading.Thread(target=run, daemon=True)
    t.start()
    return t, seen


class LuaSerialisation(unittest.TestCase):
    def test_values(self):
        self.assertEqual(_lua(None), "nil")
        self.assertEqual(_lua(True), "true")
        self.assertEqual(_lua([1, 2.5]), "{1,2.5}")
        self.assertEqual(_lua({"name": "A"}), '{name="A"}')
        self.assertEqual(_lua({"a b": 1}), '{["a b"]=1}')

    def test_strings_cannot_break_out(self):
        self.assertEqual(_lua('say "hi"\n'), '"say \\"hi\\"\\n"')
        self.assertEqual(_lua("back\\slash"), '"back\\\\slash"')

    def test_unknown_type(self):
        with self.assertRaises(TypeError):
            _lua(object())


class RoundTrip(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.client = BridgeClient(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_result(self):
        t, seen = fake_bridge(self.tmp.name, {"id": "x", "ok": True, "result": ["Timeline 1"]})
        self.assertEqual(self.client.call("list_timelines", timeout=5), ["Timeline 1"])
        t.join()
        self.assertTrue(seen["text"].startswith("return {"))
        self.assertIn('op="list_timelines"', seen["text"])

    def test_error_from_resolve(self):
        t, _ = fake_bridge(self.tmp.name, {"id": "x", "ok": False, "error": "no project"})
        with self.assertRaisesRegex(BridgeError, "no project"):
            self.client.call("get_info", timeout=5)
        t.join()

    def test_latin1_answer(self):
        raw = '{"id":"x","ok":true,"result":"Vídeo"}'.encode("latin-1")
        t, _ = fake_bridge(self.tmp.name, None, raw=raw)
        self.assertEqual(self.client.call("clip_type", timeout=5), "Vídeo")
        t.join()

    def test_no_bridge(self):
        with self.assertRaises(BridgeTimeout):
            self.client.call("ping", timeout=0.2)


class ColourGrade(unittest.TestCase):
    def test_neutral_grade_changes_nothing(self):
        img = np.linspace(0, 1, 30, dtype=np.float32).reshape(10, 1, 3)
        out = apply_cdl(img, [1, 1, 1], [0, 0, 0], [1, 1, 1], 1.0)
        np.testing.assert_allclose(out, img, atol=1e-6)

    def test_slope_and_clipping(self):
        img = np.full((1, 1, 3), 0.6, dtype=np.float32)
        out = apply_cdl(img, [2, 1, 0.5], [0, 0, 0], [1, 1, 1], 1.0)
        np.testing.assert_allclose(out[0, 0], [1.0, 0.6, 0.3], atol=1e-6)

    def test_presets_are_complete(self):
        presets = load_presets()
        self.assertGreater(len(presets), 10)
        for p in presets:
            for key in ("slope", "offset", "power"):
                self.assertEqual(len(parse_triplet(p["cdl"][key])), 3, p["id"])
            float(p["cdl"]["saturation"])


if __name__ == "__main__":
    unittest.main()
