# System Architecture

The Smart Dustbin System follows an **edge-autonomous IoT architecture**. The ESP32 owns all real-time ultrasonic sensing, servo actuation, LED indication, close-delay timing, and fail-safe logic. Wi-Fi, MQTT, Node-RED, SQLite, and the web application act strictly as supervisory and monitoring layers.

## Component Layers

1. **Edge Layer (`esp32/`)**
   - `config.py` — Hardware pin assignments (`TRIG=2`, `ECHO=4`, `SERVO=13`, `LED=26`), safe servo pulse limits (`1350 µs` open / `2500 µs` closed), and validation bounds. No hardcoded Wi-Fi secrets.
   - `storage.py` — Atomic JSON persistence for `/config.json` and `/wifi.json`.
   - `ultrasonic.py` — HC-SR04 driver with timeout handling, `2–400 cm` range bounds, and 5-sample median filter.
   - `servo.py` — PWM driver hard-clamped to `[1350, 2500] µs` to protect the mounted servo arm.
   - `led.py` — Blue LED lid-open indicator.
   - `controller.py` — Non-blocking `AUTO` / `AUTO_OVERRIDE` / `MANUAL` state machine using `ticks_ms()` / `ticks_diff()`.
   - `wifi_manager.py` — Non-blocking STA connection manager with exponential backoff.
   - `provisioning.py` — Non-blocking SoftAP setup portal (`SmartDustbin-Setup` at `http://192.168.4.1/`).
   - `mqtt_manager.py` — Mosquitto client with LWT, birth messages, duplicate `cmd_id` suppression, stale config rejection, and ACKs.

2. **Broker Layer (Mosquitto)**
   - Runs locally on the LAN (`port 1883`).

3. **Backend Layer (`node-red/`)**
   - `flows.json` — Bridges MQTT ↔ SQLite ↔ HTTP REST API ↔ WebSocket (`/ws/dustbin`).
   - Uses **no** Node-RED Dashboard or Dashboard 2.0 nodes.

4. **Database Layer (`database/`)**
   - SQLite in `WAL` mode storing `devices`, `settings`, `activity_logs`, `system_events`, and throttled `sensor_logs`.

5. **Presentation Layer (`website/`)**
   - Custom HTML/CSS/JS Progressive Web App communicating exclusively via HTTP REST and WebSocket.

## Offline Fail-Safe Principle

- On Wi-Fi or MQTT loss, the ESP32 clears `manual_override`, forces `mode = AUTO`, and continues operating locally.
- It **never** slams the lid shut solely because the network dropped; if no object is present, the normal close delay runs.
- On reconnect, the ESP32 publishes its **actual** live state and `config_version`; stale retained commands are never executed.
