"""Persistent local JSON storage utilities for ESP32 MicroPython."""

try:
    import ujson as json
except ImportError:
    import json

try:
    import uos as os
except ImportError:
    import os

import config


def _clamp(value, min_val, max_val):
    return max(min_val, min(max_val, value))


def validate_config(data, base=None):
    """Validate and normalize a configuration dictionary.

    Returns (normalized_config, error_message). If error_message is not None,
    normalized_config is None.
    """
    if not isinstance(data, dict):
        return None, "Config must be a JSON object"

    merged = dict(base if base is not None else config.DEFAULT_CONFIG)

    try:
        if "detection_distance" in data:
            det = float(data["detection_distance"])
            if det < config.MIN_DETECTION_DISTANCE_CM or det > config.MAX_DETECTION_DISTANCE_CM:
                return None, "detection_distance must be between {} and {} cm".format(
                    config.MIN_DETECTION_DISTANCE_CM, config.MAX_DETECTION_DISTANCE_CM
                )
            merged["detection_distance"] = round(det, 1)

        if "close_delay" in data:
            delay = float(data["close_delay"])
            if delay < config.MIN_CLOSE_DELAY_S or delay > config.MAX_CLOSE_DELAY_S:
                return None, "close_delay must be between {} and {} seconds".format(
                    config.MIN_CLOSE_DELAY_S, config.MAX_CLOSE_DELAY_S
                )
            merged["close_delay"] = round(delay, 1)

        if "servo_open_angle" in data:
            open_angle = int(data["servo_open_angle"])
            if open_angle < config.MIN_SERVO_ANGLE or open_angle > config.MAX_SERVO_ANGLE:
                return None, "servo_open_angle must be between {} and {}".format(
                    config.MIN_SERVO_ANGLE, config.MAX_SERVO_ANGLE
                )
            merged["servo_open_angle"] = open_angle

        if "servo_close_angle" in data:
            close_angle = int(data["servo_close_angle"])
            if close_angle < config.MIN_SERVO_ANGLE or close_angle > config.MAX_SERVO_ANGLE:
                return None, "servo_close_angle must be between {} and {}".format(
                    config.MIN_SERVO_ANGLE, config.MAX_SERVO_ANGLE
                )
            merged["servo_close_angle"] = close_angle

        if "config_version" in data:
            ver = int(data["config_version"])
            if ver < 1:
                return None, "config_version must be >= 1"
            merged["config_version"] = ver
    except (ValueError, TypeError) as exc:
        return None, "Invalid config value type: {}".format(exc)

    if merged["servo_open_angle"] == merged["servo_close_angle"]:
        return None, "servo_open_angle and servo_close_angle must be different"

    return merged, None


def load_json(path):
    """Load a JSON object from flash. Returns None if missing or corrupt."""
    try:
        with open(path, "r") as f:
            return json.load(f)
    except OSError:
        return None
    except ValueError:
        print("[storage] Corrupt JSON in {}".format(path))
        return None


def save_json(path, data):
    """Write JSON atomically using a temporary file and rename."""
    tmp_path = path + ".tmp"
    try:
        with open(tmp_path, "w") as f:
            json.dump(data, f)
        try:
            os.remove(path)
        except OSError:
            pass
        os.rename(tmp_path, path)
        return True
    except OSError as exc:
        print("[storage] Failed to save {}: {}".format(path, exc))
        try:
            os.remove(tmp_path)
        except OSError:
            pass
        return False


def load_config(path=config.CONFIG_FILE):
    """Load persisted dustbin config, falling back safely to defaults."""
    raw = load_json(path)
    if raw is None:
        defaults = dict(config.DEFAULT_CONFIG)
        save_json(path, defaults)
        return defaults

    cfg, err = validate_config(raw, base=config.DEFAULT_CONFIG)
    if err is not None:
        print("[storage] Invalid saved config ({}); using defaults".format(err))
        return dict(config.DEFAULT_CONFIG)
    return cfg


def save_config(cfg, path=config.CONFIG_FILE):
    """Validate and persist dustbin configuration."""
    validated, err = validate_config(cfg, base=config.DEFAULT_CONFIG)
    if err is not None:
        return False, err
    if not save_json(path, validated):
        return False, "Filesystem write failed"
    return True, None


def load_wifi_credentials(path=config.WIFI_FILE):
    """Load saved Wi-Fi / MQTT provisioning settings (never log passwords)."""
    raw = load_json(path)
    if not isinstance(raw, dict):
        return None
    ssid = raw.get("ssid")
    if not ssid or not isinstance(ssid, str):
        return None
    return {
        "ssid": ssid,
        "password": raw.get("password", ""),
        "mqtt_host": raw.get("mqtt_host", ""),
        "mqtt_port": int(raw.get("mqtt_port", config.DEFAULT_MQTT_PORT)),
        "mqtt_user": raw.get("mqtt_user", ""),
        "mqtt_password": raw.get("mqtt_password", ""),
    }


def save_wifi_credentials(creds, path=config.WIFI_FILE):
    """Persist Wi-Fi / MQTT provisioning settings."""
    return save_json(path, creds)


def delete_wifi_credentials(path=config.WIFI_FILE):
    """Remove saved Wi-Fi credentials so next boot enters provisioning AP."""
    try:
        os.remove(path)
        return True
    except OSError:
        return False
