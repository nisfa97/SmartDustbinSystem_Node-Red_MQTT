# Smart Dustbin Database (SQLite)

This directory contains the persistent SQLite schema and backup script used by Node-RED.

## Files

- `schema.sql` — Idempotent schema definition (tables, constraints, indexes, WAL mode, default seed rows).
- `backup.ps1` — PowerShell backup utility using `VACUUM INTO` (with fallback copy and retention pruning).

## Tables

| Table | Purpose |
|---|---|
| `devices` | Registered ESP32 device metadata (`smartdustbin-001`). |
| `settings` | Single authoritative config row (`id = 1`) with `config_version` and `sync_status` (`SYNCED`, `PENDING`, `REJECTED`). |
| `activity_logs` | Automatic/manual lid events, mode changes, and override events. |
| `system_events` | Wi-Fi, MQTT, ESP32 online/offline, config sync, and sensor events. |
| `sensor_logs` | Throttled historical ultrasonic distance readings. |

## Initialization

Node-RED automatically creates the database file (`database/smartdustbin.db`) and runs the schema initialization on startup.

You can also initialize it manually with the `sqlite3` CLI:

```powershell
sqlite3 database\smartdustbin.db ".read database/schema.sql"
```

## Backup & Restore

Run a backup on Windows:

```powershell
.\database\backup.ps1
```

To restore, stop Node-RED, replace `database\smartdustbin.db` (and remove any stale `-wal` / `-shm` sidecar files) with your backup file, then restart Node-RED.
