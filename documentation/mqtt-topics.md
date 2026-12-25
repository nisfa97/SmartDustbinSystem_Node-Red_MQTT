# MQTT Topics & Payloads

All payloads are UTF-8 JSON. Commands and configuration updates use `retain = false` so stale messages are never replayed after reconnect.

| Topic | Direction | QoS | Retain | Purpose |
|---|---|---:|---|---|
| `smartdustbin/availability` | ESP32 → Node-RED | 1 | `true` | Online/offline status (birth + LWT) |
| `smartdustbin/status` | ESP32 → Node-RED | 1 | `false` | Authoritative state snapshot |
| `smartdustbin/distance` | ESP32 → Node-RED | 0 | `false` | Throttled distance readings |
| `smartdustbin/command/mode` | Node-RED → ESP32 | 1 | `false` | Change mode (`AUTO` / `MANUAL`) |
| `smartdustbin/command/lid` | Node-RED → ESP32 | 1 | `false` | Open or close lid (`OPEN` / `CLOSE`) |
| `smartdustbin/command/override` | Node-RED → ESP32 | 1 | `false` | Override control (`OPEN` / `CLOSE` / `RELEASE`) |
| `smartdustbin/config` | Node-RED → ESP32 | 1 | `false` | Versioned configuration updates |
| `smartdustbin/ack` | ESP32 → Node-RED | 1 | `false` | Command & config acknowledgements |

## Sample Payloads

### `smartdustbin/availability` (Birth / LWT)
```json
{ "device_id": "smartdustbin-001", "online": true }
```

### `smartdustbin/status`
```json
{
  "device_id": "smartdustbin-001",
  "mode": "AUTO",
  "manual_override": false,
  "effective_state": "AUTO",
  "lid_state": "OPEN",
  "led_state": true,
  "distance": 12.5,
  "detected": true,
  "close_delay": 3.0,
  "detection_distance": 20.0,
  "servo_open_angle": 90,
  "servo_close_angle": 0,
  "config_version": 1,
  "wifi_connected": true,
  "mqtt_connected": true
}
```

### `smartdustbin/command/mode`
```json
{ "cmd_id": "mode-1700000001-a3f1", "mode": "MANUAL", "ts": 1700000001 }
```

### `smartdustbin/command/lid`
```json
{ "cmd_id": "lid-1700000002-b7c2", "action": "OPEN", "ts": 1700000002 }
```

### `smartdustbin/command/override`
```json
{ "cmd_id": "ovr-1700000003-c9d4", "action": "RELEASE", "ts": 1700000003 }
```

### `smartdustbin/config`
```json
{
  "cmd_id": "cfg-v2",
  "config_version": 2,
  "detection_distance": 25.0,
  "close_delay": 4.0,
  "servo_open_angle": 90,
  "servo_close_angle": 0
}
```

### `smartdustbin/ack`
```json
{
  "device_id": "smartdustbin-001",
  "cmd_id": "cfg-v2",
  "type": "CONFIG",
  "status": "APPLIED",
  "config_version": 2,
  "message": "Configuration applied"
}
```
Allowed statuses: `APPLIED`, `REJECTED`, `IGNORED_DUPLICATE`, `IGNORED_STALE`.
