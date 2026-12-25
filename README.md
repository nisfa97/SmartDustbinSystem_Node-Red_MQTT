# Smart Dustbin System

An edge-autonomous IoT **Smart Dustbin System** built with **ESP32 (MicroPython)**, **HC-SR04**, **servo motor**, **Blue LED**, **Mosquitto (MQTT)**, **Node-RED**, **SQLite (WAL)**, and a custom **HTML/CSS/JS Progressive Web App** (`website/`).

> **Core architectural guarantee:** Automatic lid opening/closing runs **100% locally on the ESP32** and never depends on Wi-Fi, MQTT, Node-RED, SQLite, or the website.

## Project Structure

```text
SmartDustbinSystem/
├── esp32/           # MicroPython firmware (autonomous control, provisioning, MQTT)
├── node-red/        # Node-RED backend flow (no Dashboard / Dashboard 2.0)
├── database/        # SQLite schema (WAL mode) and backup script
├── website/         # Custom responsive web application + PWA
└── documentation/   # Architecture, wiring, MQTT, DB, install & troubleshooting docs
```

## Key Hardware Settings (Assembled Prototype)

- `TRIG`: `GPIO 2` | `ECHO`: `GPIO 4` *(5V→3.3V divider)* | `SERVO`: `GPIO 13` | `LED`: `GPIO 26`
- Safe tested servo pulse limits (hard-clamped in firmware): **`1350 µs` (OPEN)** to **`2500 µs` (CLOSED)**.
- No physical reset button on this prototype — reset Wi-Fi via serial REPL (`import main; main.reset_wifi()`).

## Documentation

- [Architecture](documentation/architecture.md)
- [Hardware Setup & Wiring](documentation/hardware-setup.md)
- [MQTT Topics & Payloads](documentation/mqtt-topics.md)
- [SQLite Database Schema](documentation/database-schema.md)
- [Installation & Deployment Guide](documentation/installation-guide.md)
- [Troubleshooting & Test Scenarios](documentation/troubleshooting.md)
