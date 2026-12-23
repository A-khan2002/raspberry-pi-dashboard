# Raspberry Pi Project Dashboard

One web page for all projects: it collects data from Wi-Fi devices (JSON) and USB devices (CSV), stores it and raises alerts.

![Dashboard web page with weather station values and a temperature graph](docs/dashboard.png)

*Screenshot of the dashboard with simulated data.*

**[Project page](https://a-khan2002.github.io/raspberry-pi-dashboard/)** · Part of the [embedded projects collection](https://github.com/A-khan2002/projects)

> **Status:** The project notes say the app was tested on a PC with simulated devices. Test run on Windows, 23 December 2026: **1 of 2 tests passed**. The other fails on Windows because two readings are stored in the same clock tick (see [Limitations](#limitations)).

## Contents

- [Overview](#overview)
- [Features](#features)
- [How it works](#how-it-works)
- [Hardware](#hardware)
- [Software and architecture](#software-and-architecture)
- [Installation, setup and running](#installation-setup-and-running)
- [Drawings and images](#drawings-and-images)
- [Tests](#tests)
- [Applications](#applications)
- [Limitations](#limitations)
- [Future improvements and variants](#future-improvements-and-variants)
- [Safety](#safety)
- [License](#license)

## Overview

Several small projects can share one web page. The dashboard polls Wi-Fi devices that offer JSON and reads CSV lines from USB devices. It stores the numbers in SQLite, draws the last 24 hours and can switch an LED and buzzer when a value crosses a limit.

## Features

- Python standard library only; optional packages for USB and GPIO
- SQLite history with a 24-hour graph
- Alert rules in a JSON file, with LED and buzzer
- Also runs on a normal PC

## How it works

1. `devices.json` lists each device with a URL or a serial port, and the alert rules.
2. One background thread per device reads new values. The default interval is 10 seconds.
3. Numeric values are stored in a SQLite table with time, device and field.
4. The page asks `/api/latest` every 5 seconds and shows a card for each value.
5. Click a card to load its last 24 hours from `/api/history`.
6. On a Raspberry Pi, an active alert lights the LED on GPIO17 and beeps the buzzer on GPIO27.

## Hardware

| Part | Qty |
|---|---|
| Raspberry Pi 3, 4, 5 or Zero 2 W | 1 |
| microSD card and power supply | 1 |
| LED and 330 ohm resistor | 1 |
| Active buzzer, 3.3 V | 1 |

### Signal connections

| Part | Pin | Connect to | Name in code |
|---|---|---|---|
| Alert LED | + (330 ohm) | 11 GPIO17 | `LED_PIN` |
| Active buzzer 3.3 V | + | 13 GPIO27 | `BUZZER_PIN` |

All connections, including power and ground: [pinout.csv](hardware/pinout.csv).

## Software and architecture

![Block diagram of inputs, controller and outputs](assets/images/raspberry-pi-dashboard-architecture.svg)

The program is plain Python 3. `pyserial` is needed only for USB devices and `gpiozero` only for the LED and buzzer.

| File | Job |
|---|---|
| `app/dashboard.py` | Device readers, storage, alerts and web server |
| `app/page.html` | Dashboard page |
| `devices.example.json` | Example devices and alert rules |
| `dashboard.service` | Automatic start with systemd |

## Installation, setup and running

1. On the Pi: `sudo apt install python3-serial python3-gpiozero`
2. `cp devices.example.json devices.json` and enter your devices.
3. `python3 app/dashboard.py`, then open `http://<pi-address>:8080`.
4. Automatic start: `sudo cp dashboard.service /etc/systemd/system/ && sudo systemctl enable --now dashboard` (edit user and folder first).

## Drawings and images

### Optional alert wiring

![Wiring of alert LED and buzzer on the Raspberry Pi header](docs/wiring.png)

SVG versions of the drawings are in `docs/`.

## Tests

The tests run on a PC without any hardware:

```bash
python3 -m unittest discover -s tests
```

The web page and API test can fail on Windows. See [Limitations](#limitations).

## Applications

- One overview page for home electronics projects
- Logging sensor data without a cloud account
- Learning small web servers and SQLite

## Limitations

- The page has no login. Use it only in your home network.
- Old readings are never deleted, so the database keeps growing.
- Text values are not stored, only numbers and true / false.
- On Windows, two readings stored within the same clock tick can show the older value. This is why one test fails there.

## Future improvements and variants

- **MQTT:** Use Mosquitto when many devices report
- **Camera:** Add a Pi camera page for the fountain or the dryer
- **Grafana:** Read the same data from InfluxDB

## Safety

- The page has no login. Use it only in your home network.

## License

MIT, see [LICENSE](LICENSE). Libraries keep their own licenses.
