import json
import sys
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "app"))
from dashboard import Store, alerts_active, make_handler, parse_csv_line


class Dashboard(unittest.TestCase):
    def test_csv(self):
        self.assertEqual(parse_csv_line(["a", "b"], "1,2.5\r\n"), {"a": 1.0, "b": 2.5})
        self.assertIsNone(parse_csv_line(["a", "b"], "1,2,3"))
        self.assertIsNone(parse_csv_line(["a", "b"], "1,garbage"))

    def test_store_api_and_alerts(self):
        store = Store(":memory:")
        store.add("W", {"temperature": 20, "outlook": "steady", "humidity": None, "bad": float("nan")})
        store.add("W", {"temperature": 41})
        rules = [{"device": "W", "field": "temperature", "above": 40}, {"device": "X", "field": "v", "below": 1}]
        self.assertEqual(len(alerts_active(rules, store.latest())), 1)
        server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(store, {"alerts": rules}))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}"
        with urllib.request.urlopen(base + "/api/latest") as r:
            data = json.load(r)
        self.assertEqual(data["devices"]["W"]["temperature"]["value"], 41)
        self.assertNotIn("bad", data["devices"]["W"])
        with urllib.request.urlopen(base + "/api/history?device=W&field=temperature") as r:
            self.assertEqual([v for _, v in json.load(r)], [20, 41])
        with urllib.request.urlopen(base + "/") as r:
            self.assertIn(b"Project dashboard", r.read())
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    unittest.main()
