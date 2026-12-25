# Installation & Deployment Guide

## 1. Install MicroPython & Upload ESP32 Firmware

1. Flash MicroPython (v1.20+) onto your ESP32 using Thonny or `esptool`.
2. Ensure `umqtt.simple` is installed on the ESP32:
   ```python
   import mip
   mip.install("umqtt.simple")
   ```
3. Upload all `.py` files from `esp32/` to the root of the ESP32 filesystem:
   - `boot.py`, `main.py`, `config.py`, `storage.py`, `ultrasonic.py`, `servo.py`, `led.py`, `controller.py`, `wifi_manager.py`, `provisioning.py`, `mqtt_manager.py`
4. Optional standalone tests: run `servo_test.py` and `ultrasonic_test.py` first.

## 2. First-Time Wi-Fi Provisioning

1. Power on the ESP32 (with no `/wifi.json` present).
2. Connect your phone/PC to the Wi-Fi network **`SmartDustbin-Setup`**.
3. Open `http://192.168.4.1/`.
4. Select your home/LAN Wi-Fi SSID, enter the Wi-Fi password, and enter your **local Mosquitto broker IP** (port `1883`).
5. Click **Save & Connect**. The AP disables automatically 5 seconds after connecting.

To reset saved Wi-Fi credentials later (no physical button on this prototype):
```python
import main
main.reset_wifi()
```

## 3. Install & Start Local Mosquitto Broker

1. Install Mosquitto on your PC / LAN server.
2. Allow LAN connections in `mosquitto.conf` (e.g., `listener 1883`, `allow_anonymous true` for a private test LAN, or configure username/password).
3. Start the Mosquitto service.

## 4. Set Up Node-RED & SQLite

1. Install the SQLite node:
   ```powershell
   cd $env:USERPROFILE\.node-red
   npm install node-red-node-sqlite
   ```
2. Start `node-red` and open `http://127.0.0.1:1880/`.
3. Import `node-red/flows.json`.
4. Open the `SQLite` config node and set the absolute path to `database\smartdustbin.db`.
5. Confirm the `Local Mosquitto` broker node points to `127.0.0.1:1883` (or your broker IP).
6. Click **Deploy**. Database tables and seed rows are created automatically on startup.

## 5. Serve the Custom Web App / PWA

Serve the `website/` folder with any static HTTP server (Python, VS Code Live Server, Nginx, or Node `npx serve website`). Example using Node.js:

```powershell
npx serve website -l 8080
```

Open `http://localhost:8080` in Chrome/Edge. On mobile over your LAN, open `http://<pc-ip>:8080` and update **Settings → Node-RED Base URL** to `http://<pc-ip>:1880`.

> **PWA Installation Note:** Browsers allow PWA installation on `http://localhost` or over `https://`.
