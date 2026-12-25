-- Smart Dustbin System - SQLite Database Schema
-- Enables WAL mode for reliability and concurrent reads during writes.

PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;
PRAGMA busy_timeout = 5000;

-- Registered devices
CREATE TABLE IF NOT EXISTS devices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id TEXT NOT NULL UNIQUE,
    device_name TEXT NOT NULL DEFAULT 'Smart Dustbin',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Persistent configuration (single authoritative row, id = 1)
CREATE TABLE IF NOT EXISTS settings (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    detection_distance REAL NOT NULL DEFAULT 20.0
        CHECK (detection_distance >= 5.0 AND detection_distance <= 100.0),
    close_delay REAL NOT NULL DEFAULT 3.0
        CHECK (close_delay >= 1.0 AND close_delay <= 30.0),
    servo_open_angle INTEGER NOT NULL DEFAULT 90
        CHECK (servo_open_angle >= 0 AND servo_open_angle <= 180),
    servo_close_angle INTEGER NOT NULL DEFAULT 0
        CHECK (servo_close_angle >= 0 AND servo_close_angle <= 180),
    config_version INTEGER NOT NULL DEFAULT 1
        CHECK (config_version >= 1),
    sync_status TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (sync_status IN ('SYNCED', 'PENDING', 'REJECTED')),
    last_error TEXT,
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    CHECK (servo_open_angle != servo_close_angle)
);

-- User and device activity history
CREATE TABLE IF NOT EXISTS activity_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_type TEXT NOT NULL,
    operating_mode TEXT NOT NULL,
    lid_state TEXT NOT NULL,
    description TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_activity_created_at
    ON activity_logs (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_activity_event_type
    ON activity_logs (event_type);

-- Connectivity and system events
CREATE TABLE IF NOT EXISTS system_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_type TEXT NOT NULL,
    description TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_system_events_created_at
    ON system_events (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_system_events_type
    ON system_events (event_type);

-- Optional throttled ultrasonic sensor history
CREATE TABLE IF NOT EXISTS sensor_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    distance REAL NOT NULL,
    detected INTEGER NOT NULL CHECK (detected IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_sensor_logs_created_at
    ON sensor_logs (created_at DESC);

-- Seed default device and settings safely (idempotent)
INSERT OR IGNORE INTO devices (device_id, device_name)
VALUES ('smartdustbin-001', 'Smart Dustbin');

INSERT OR IGNORE INTO settings (
    id, detection_distance, close_delay, servo_open_angle, servo_close_angle, config_version, sync_status
)
VALUES (1, 20.0, 3.0, 90, 0, 1, 'PENDING');
