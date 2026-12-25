# Troubleshooting & Verification Checklist

## Common Issues

| Symptom | Likely Cause | Fix |
|---|---|---|
| Lid does not move / ESP32 reboots | Weak servo power or missing common ground | Use an external 5V supply (≥1.5–2 A) for the servo and connect GND to ESP32 GND. |
| HC-SR04 always prints `no echo` | Wiring, missing voltage divider, or >400 cm target | Check `TRIG=GPIO 2`, `ECHO=GPIO 4` through 5V→3.3V divider, and test with `ultrasonic_test.py`. |
| `umqtt.simple` ImportError | Firmware image lacks `umqtt.simple` | Run `import mip; mip.install("umqtt.simple")` over REPL. |
| `SmartDustbin-Setup` AP does not appear | Existing `/wifi.json` present | Run `import main; main.reset_wifi()` in serial REPL and reboot. |
| Device stuck on `Offline` in dashboard | Mosquitto not accepting LAN connections or wrong broker IP | Verify `listener 1883` in `mosquitto.conf`, Windows Firewall port 1883, and broker IP in provisioning. |
| Frontend cannot reach Node-RED | Wrong backend URL or Node-RED stopped | Check **Settings → Node-RED Base URL** and verify `GET http://<host>:1880/api/health`. |
| Settings stuck on `PENDING` | ESP32 offline or did not ACK | Ensure ESP32 is online; it will sync automatically upon reconnect. |

## End-to-End Test Scenarios (Hardware Required)

1. Normal automatic operation (autonomous without Wi-Fi).
2. Automatic opening when an object enters `detection_distance`.
3. Automatic closing after configured `close_delay`.
4. Countdown reset when another object is detected during close delay.
5. Manual Mode operation (Open / Close holds position).
6. Manual override while in Automatic Mode (`AUTO_OVERRIDE` displayed).
7. Returning from manual override to Automatic Mode.
8. Wi-Fi disconnection during automatic operation (continues locally).
9. Wi-Fi disconnection during manual override (clears override, forces `AUTO`, does not slam shut).
10. MQTT disconnection (same fail-safe fallback to `AUTO`).
11. Wi-Fi reconnection (publishes live state, no old override restored).
12. MQTT reconnection (syncs state and newer SQLite config).
13. Configuration persistence after ESP32 restart (`/config.json`).
14. SQLite persistence after Node-RED restart (`database/smartdustbin.db`).
15. Configuration synchronization after ESP32 reconnects from offline.
16. Frontend behavior when ESP32 is offline (shows last-known-state banner, disables commands).
17. WebSocket reconnection after temporary Node-RED restart.
18. PWA installation and offline app-shell behavior (no cached API data, no queued commands).
