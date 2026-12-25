# Smart Dustbin Node-RED Backend

This directory contains the Node-RED backend flow (`flows.json`). It uses **no Node-RED Dashboard or Dashboard 2.0 widgets** — all UI is served by the custom web app in `website/`.

## Required Node-RED Palette Package

Install the SQLite node before importing `flows.json`:

```powershell
cd $env:USERPROFILE\.node-red
npm install node-red-node-sqlite
```

*(Alternatively: Node-RED Menu → Manage palette → Install → `node-red-node-sqlite`.)*

## Setup & Import

1. Start your local **Mosquitto** broker on `127.0.0.1:1883` (or update the `Local Mosquitto` broker config node after import).
2. Start Node-RED (`node-red`) and open `http://127.0.0.1:1880/`.
3. Import `node-red/flows.json` (**Menu → Import → select file**).
4. Verify the `SQLite` config node path points to your local `database/smartdustbin.db` file (absolute path recommended on Windows, e.g., `C:\Users\iamas\OneDrive\Desktop\SmartDustbinSystem\database\smartdustbin.db`).
5. Click **Deploy**. On startup, the flow automatically creates all tables, indexes, WAL mode, and default seed rows.

## HTTP API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Backend and device connectivity health |
| `GET` | `/api/status` | Live or last-known ESP32 device state |
| `POST` | `/api/mode` | Switch mode (`{"mode": "AUTO" \| "MANUAL"}`) |
| `POST` | `/api/lid` | Open/close lid (`{"action": "OPEN" \| "CLOSE"}`) |
| `POST` | `/api/override` | Override control (`{"action": "OPEN" \| "CLOSE" \| "RELEASE"}`) |
| `GET` | `/api/settings` | Current SQLite config + `sync_status` |
| `PUT` | `/api/settings` | Validate, save v+1, publish to ESP32 |
| `GET` | `/api/history` | Paginated `activity_logs` (`page`, `limit`, `from`, `to`, `event_type`) |
| `GET` | `/api/history/stats` | Today's openings, 7-day trend, AUTO vs MANUAL breakdown |
| `GET` | `/api/events` | Paginated `system_events` (`page`, `limit`, `from`, `to`, `event_type`) |

## WebSocket Endpoint

- `ws://<node-red-host>:1880/ws/dustbin`
- Broadcasts JSON envelopes:
  `{ "type": "status" | "distance" | "availability" | "settings" | "ack", "payload": { ... }, "timestamp": "..." }`
