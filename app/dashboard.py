#!/usr/bin/env python3
"""Raspberry Pi dashboard for ESP8266 / Arduino projects.

Reads JSON over Wi-Fi and CSV over USB serial, stores numbers in SQLite and
serves one web page. Uses only the Python standard library; pyserial is needed
for USB devices and gpiozero for the alert LED and buzzer.
"""
import argparse
import csv
import json
import sqlite3
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

LED_PIN, BUZZER_PIN = 17, 27  # BCM numbers = physical pins 11 and 13
PAGE = Path(__file__).with_name("page.html")


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.lock = threading.Lock()
        with self.lock, self.db:
            self.db.execute("CREATE TABLE IF NOT EXISTS reading(time REAL, device TEXT, field TEXT, value REAL)")
            self.db.execute("CREATE INDEX IF NOT EXISTS by_field ON reading(device, field, time)")

    def add(self, device, values, now=None):
        rows = [(now or time.time(), device, k, float(v)) for k, v in values.items()
                if isinstance(v, (int, float)) and v == v]  # v == v drops NaN
        with self.lock, self.db:
            self.db.executemany("INSERT INTO reading VALUES(?,?,?,?)", rows)

    def latest(self):
        with self.lock:
            rows = self.db.execute("SELECT device, field, value, MAX(time) FROM reading GROUP BY device, field").fetchall()
        result = {}
        for device, field, value, when in rows:
            result.setdefault(device, {})[field] = {"value": value, "time": when}
        return result

    def history(self, device, field, hours):
        with self.lock:
            return self.db.execute("SELECT time, value FROM reading WHERE device=? AND field=? AND time>? ORDER BY time",
                                   (device, field, time.time() - hours * 3600)).fetchall()


def parse_csv_line(header, line):
    """Returns {field: number} or None for headers and damaged lines."""
    cells = next(csv.reader([line.strip()]), [])
    if len(cells) != len(header):
        return None
    try:
        return {k: float(v) for k, v in zip(header, cells)}
    except ValueError:
        return None


def alerts_active(rules, latest):
    active = []
    for r in rules:
        item = latest.get(r["device"], {}).get(r["field"])
        if item is None:
            continue
        v = item["value"]
        if ("above" in r and v > r["above"]) or ("below" in r and v < r["below"]):
            active.append(f'{r["device"]}: {r["field"]} = {v:g}')
    return active


def poll_http(device, store, seconds):
    while True:
        try:
            with urllib.request.urlopen(device["url"], timeout=5) as r:
                store.add(device["name"], json.load(r))
        except (OSError, ValueError) as e:
            print(f'{device["name"]}: {e}', flush=True)
        time.sleep(seconds)


def poll_serial(device, store, seconds):
    import serial
    while True:
        try:
            with serial.Serial(device["serial"], device.get("baud", 9600), timeout=5) as port:
                header, last = None, 0
                while True:
                    line = port.readline().decode("ascii", "ignore")
                    if line[:1].isalpha():
                        header = line.strip().split(",")
                    elif header and time.time() - last >= seconds:
                        values = parse_csv_line(header, line)
                        if values:
                            store.add(device["name"], values)
                            last = time.time()
        except (OSError, serial.SerialException) as e:
            print(f'{device["name"]}: {e}', flush=True)
            time.sleep(5)


def alert_outputs(rules, store):
    try:
        from gpiozero import LED, Buzzer
        led, buzzer = LED(LED_PIN), Buzzer(BUZZER_PIN)
    except Exception as e:  # not a Raspberry Pi: the web page still works
        print("GPIO alerts disabled:", e, flush=True)
        return
    was = False
    while True:
        now = bool(alerts_active(rules, store.latest()))
        led.value = now
        if now and not was:
            buzzer.beep(on_time=0.2, off_time=0.2, n=3)
        was = now
        time.sleep(2)


def make_handler(store, config):
    class Handler(BaseHTTPRequestHandler):
        def reply(self, body, kind):
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            url = urlparse(self.path)
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            if url.path == "/":
                self.reply(PAGE.read_bytes(), "text/html; charset=utf-8")
            elif url.path == "/api/latest":
                latest = store.latest()
                data = {"devices": latest, "alerts": alerts_active(config.get("alerts", []), latest)}
                self.reply(json.dumps(data).encode(), "application/json")
            elif url.path == "/api/history" and {"device", "field"} <= q.keys():
                try:
                    hours = float(q.get("hours", 24))
                except ValueError:
                    return self.send_error(400)
                self.reply(json.dumps(store.history(q["device"], q["field"], hours)).encode(), "application/json")
            else:
                self.send_error(404)

        def log_message(self, *args):
            pass
    return Handler


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", default="devices.json")
    p.add_argument("--database", default="readings.db")
    p.add_argument("--port", type=int, default=8080)
    a = p.parse_args()
    config = json.loads(Path(a.config).read_text())
    store = Store(a.database)
    for d in config["devices"]:
        worker = poll_serial if "serial" in d else poll_http
        threading.Thread(target=worker, args=(d, store, config.get("poll_seconds", 10)), daemon=True).start()
    threading.Thread(target=alert_outputs, args=(config.get("alerts", []), store), daemon=True).start()
    print(f"Dashboard on http://0.0.0.0:{a.port}", flush=True)
    ThreadingHTTPServer(("", a.port), make_handler(store, config)).serve_forever()


if __name__ == "__main__":
    main()
