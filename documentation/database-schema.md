# SQLite Database Schema

See [schema.sql](../database/schema.sql) for the exact SQL DDL and [database/README.md](../database/README.md) for initialization and backup instructions.

- **Journal Mode:** `WAL` (Write-Ahead Logging)
- **Foreign Keys:** Enabled (`PRAGMA foreign_keys = ON`)
- **Busy Timeout:** `5000 ms`

## Tables

1. **`devices`** — `id`, `device_id` (unique), `device_name`, `created_at`
2. **`settings`** — Single row (`id = 1`), `detection_distance` (`5–100`), `close_delay` (`1–30`), `servo_open_angle` (`0–180`), `servo_close_angle` (`0–180`), `config_version`, `sync_status` (`SYNCED` | `PENDING` | `REJECTED`), `last_error`, `updated_at`
3. **`activity_logs`** — `id`, `event_type`, `operating_mode`, `lid_state`, `description`, `created_at` (indexed on `created_at DESC`, `event_type`)
4. **`system_events`** — `id`, `event_type`, `description`, `created_at` (indexed on `created_at DESC`, `event_type`)
5. **`sensor_logs`** — `id`, `distance`, `detected` (`0`/`1`), `created_at` (throttled: written only on detection flip or every 30 s)

## Configuration Synchronization Flow

1. Frontend sends `PUT /api/settings` to Node-RED.
2. Node-RED validates input, increments `config_version`, writes row with `sync_status = 'PENDING'`.
3. If the ESP32 is online, Node-RED publishes to `smartdustbin/config`.
4. ESP32 validates, saves locally to `/config.json`, and publishes `smartdustbin/ack`.
5. Node-RED updates `sync_status` to `SYNCED` (or `REJECTED` with error details) and pushes a WebSocket update.
6. If the ESP32 was offline, Node-RED automatically pushes the newer config when the ESP32 reconnects and publishes its older `config_version`.
