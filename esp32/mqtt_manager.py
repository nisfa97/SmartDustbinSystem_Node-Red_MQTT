"""Non-blocking MQTT manager for ESP32 Smart Dustbin.

Features:
- Mosquitto client via MicroPython umqtt.simple
- Last Will and Testament (LWT) on smartdustbin/availability
- Periodic and on-change status & throttled distance publishing
- Duplicate command suppression (cmd_id ring buffer)
- Stale config protection (config_version comparison)
- Command & config acknowledgements on smartdustbin/ack
- Immediate fail-safe callback on MQTT disconnection
"""

from time import ticks_ms, ticks_diff

try:
    import ujson as json
except ImportError:
    import json

try:
    from umqtt.simple import MQTTClient
except ImportError:
    MQTTClient = None

import config


TOPIC_AVAILABILITY = b"smartdustbin/availability"
TOPIC_STATUS = b"smartdustbin/status"
TOPIC_DISTANCE = b"smartdustbin/distance"
TOPIC_CMD_MODE = b"smartdustbin/command/mode"
TOPIC_CMD_LID = b"smartdustbin/command/lid"
TOPIC_CMD_OVERRIDE = b"smartdustbin/command/override"
TOPIC_CONFIG = b"smartdustbin/config"
TOPIC_ACK = b"smartdustbin/ack"

_BACKOFF_SCHEDULE_MS = (2000, 5000, 10000, 20000, 30000)
_MAX_SEEN_CMDS = 20


class MQTTManager:
    """Supervises MQTT communication without blocking the dustbin control loop."""

    def __init__(self, controller, wifi_manager):
        self.controller = controller
        self.wifi_manager = wifi_manager

        self.broker_host = ""
        self.broker_port = config.DEFAULT_MQTT_PORT
        self.broker_user = ""
        self.broker_password = ""

        self.client = None
        self.connected = False

        self._backoff_idx = 0
        self._next_retry_ms = 0
        self._last_status_pub_ms = 0
        self._last_dist_pub_ms = 0
        self._last_published_dist = None
        self._last_published_detected = None
        self._status_dirty = False
        self._seen_cmd_ids = []

    def configure(self, creds):
        """Load MQTT broker details from provisioning credentials."""
        if not creds:
            self.broker_host = ""
            return
        self.broker_host = creds.get("mqtt_host", "").strip()
        self.broker_port = int(creds.get("mqtt_port", config.DEFAULT_MQTT_PORT))
        self.broker_user = creds.get("mqtt_user", "") or None
        self.broker_password = creds.get("mqtt_password", "") or None

    def mark_status_dirty(self):
        """Request immediate status publish on the next poll tick."""
        self._status_dirty = True

    def _is_duplicate_cmd(self, cmd_id):
        if not cmd_id:
            return False
        if cmd_id in self._seen_cmd_ids:
            return True
        self._seen_cmd_ids.append(cmd_id)
        if len(self._seen_cmd_ids) > _MAX_SEEN_CMDS:
            self._seen_cmd_ids.pop(0)
        return False

    def _publish_json(self, topic, payload, retain=False, qos=0):
        if not self.connected or self.client is None:
            return False
        try:
            encoded = json.dumps(payload).encode("utf-8")
            self.client.publish(topic, encoded, retain=retain, qos=qos)
            return True
        except OSError as exc:
            print("[mqtt] Publish failed: {}".format(exc))
            self._handle_disconnect("MQTT publish error")
            return False

    def _publish_ack(self, cmd_id, ack_type, status, message="", extra=None):
        payload = {
            "device_id": config.DEVICE_ID,
            "cmd_id": cmd_id or "",
            "type": ack_type,
            "status": status,
            "message": message,
        }
        if extra:
            payload.update(extra)
        self._publish_json(TOPIC_ACK, payload, retain=False, qos=1)

    def _on_message(self, topic, msg):
        try:
            data = json.loads(msg.decode("utf-8"))
        except (ValueError, UnicodeError):
            print("[mqtt] Ignored malformed JSON on {}".format(topic))
            self._publish_ack("", "UNKNOWN", "REJECTED", "Malformed JSON payload")
            return

        if not isinstance(data, dict):
            self._publish_ack("", "UNKNOWN", "REJECTED", "Payload must be a JSON object")
            return

        cmd_id = data.get("cmd_id", "")
        if self._is_duplicate_cmd(cmd_id):
            self._publish_ack(cmd_id, "DUPLICATE", "IGNORED_DUPLICATE", "Command already processed")
            return

        if topic == TOPIC_CMD_MODE:
            ok, message = self.controller.set_mode(data.get("mode"))
            self._publish_ack(
                cmd_id,
                "MODE",
                "APPLIED" if ok else "REJECTED",
                message,
                {"mode": self.controller.mode, "effective_state": self.controller.effective_state},
            )
            self.mark_status_dirty()

        elif topic == TOPIC_CMD_LID:
            ok, message = self.controller.command_lid(data.get("action"))
            self._publish_ack(
                cmd_id,
                "LID",
                "APPLIED" if ok else "REJECTED",
                message,
                {
                    "lid_state": self.controller.lid_state,
                    "manual_override": self.controller.manual_override,
                    "effective_state": self.controller.effective_state,
                },
            )
            self.mark_status_dirty()

        elif topic == TOPIC_CMD_OVERRIDE:
            ok, message = self.controller.command_override(data.get("action"))
            self._publish_ack(
                cmd_id,
                "OVERRIDE",
                "APPLIED" if ok else "REJECTED",
                message,
                {
                    "manual_override": self.controller.manual_override,
                    "effective_state": self.controller.effective_state,
                    "lid_state": self.controller.lid_state,
                },
            )
            self.mark_status_dirty()

        elif topic == TOPIC_CONFIG:
            ok, message = self.controller.apply_config(
                data,
                persist=True,
                require_newer_version=True,
            )
            if not ok and message == "IGNORED_STALE":
                ack_status = "IGNORED_STALE"
                ack_msg = "Incoming config_version is not newer than local version"
            else:
                ack_status = "APPLIED" if ok else "REJECTED"
                ack_msg = message
            self._publish_ack(
                cmd_id,
                "CONFIG",
                ack_status,
                ack_msg,
                {"config_version": self.controller.cfg["config_version"]},
            )
            self.mark_status_dirty()

    def _connect(self, now_ms):
        if MQTTClient is None:
            print("[mqtt] ERROR: umqtt.simple library not found on ESP32.")
            self._schedule_retry(now_ms)
            return False

        if not self.broker_host:
            self._schedule_retry(now_ms)
            return False

        try:
            client = MQTTClient(
                client_id=config.DEVICE_ID,
                server=self.broker_host,
                port=self.broker_port,
                user=self.broker_user,
                password=self.broker_password,
                keepalive=30,
            )
            lwt_payload = json.dumps(
                {"device_id": config.DEVICE_ID, "online": False}
            ).encode("utf-8")
            client.set_last_will(TOPIC_AVAILABILITY, lwt_payload, retain=True, qos=1)
            client.set_callback(self._on_message)
            client.connect()

            # Subscribe to command and config topics (QoS 1)
            client.subscribe(TOPIC_CMD_MODE, qos=1)
            client.subscribe(TOPIC_CMD_LID, qos=1)
            client.subscribe(TOPIC_CMD_OVERRIDE, qos=1)
            client.subscribe(TOPIC_CONFIG, qos=1)

            self.client = client
            self.connected = True
            self._backoff_idx = 0
            print("[mqtt] Connected to {}:{}".format(self.broker_host, self.broker_port))

            # Publish birth availability and authoritative live state
            self._publish_json(
                TOPIC_AVAILABILITY,
                {"device_id": config.DEVICE_ID, "online": True},
                retain=True,
                qos=1,
            )
            self.publish_status(now_ms)
            return True
        except Exception as exc:
            print("[mqtt] Connection failed: {}".format(exc))
            self._cleanup_client()
            self._schedule_retry(now_ms)
            return False

    def _cleanup_client(self):
        if self.client is not None:
            try:
                self.client.disconnect()
            except Exception:
                pass
            self.client = None
        self.connected = False

    def _schedule_retry(self, now_ms):
        delay = _BACKOFF_SCHEDULE_MS[min(self._backoff_idx, len(_BACKOFF_SCHEDULE_MS) - 1)]
        self._backoff_idx = min(self._backoff_idx + 1, len(_BACKOFF_SCHEDULE_MS) - 1)
        self._next_retry_ms = now_ms + delay

    def _handle_disconnect(self, reason):
        was_connected = self.connected
        self._cleanup_client()
        self._schedule_retry(ticks_ms())
        if was_connected:
            print("[mqtt] Disconnected: {}".format(reason))
            self.controller.enter_failsafe(reason)

    def publish_status(self, now_ms=None):
        """Publish authoritative hardware state."""
        if not self.connected:
            return False
        if now_ms is None:
            now_ms = ticks_ms()
        payload = self.controller.get_status(
            wifi_connected=self.wifi_manager.is_connected,
            mqtt_connected=self.connected,
        )
        ok = self._publish_json(TOPIC_STATUS, payload, retain=False, qos=1)
        if ok:
            self._last_status_pub_ms = now_ms
            self._status_dirty = False
        return ok

    def _maybe_publish_distance(self, now_ms):
        if ticks_diff(now_ms, self._last_dist_pub_ms) < config.DISTANCE_PUBLISH_INTERVAL_MS:
            return

        dist = self.controller.distance
        detected = self.controller.detected

        changed = False
        if detected != self._last_published_detected:
            changed = True
        elif dist is None and self._last_published_dist is not None:
            changed = True
        elif dist is not None and self._last_published_dist is None:
            changed = True
        elif dist is not None and self._last_published_dist is not None:
            if abs(dist - self._last_published_dist) >= config.DISTANCE_CHANGE_THRESHOLD_CM:
                changed = True

        if changed:
            ok = self._publish_json(
                TOPIC_DISTANCE,
                {
                    "device_id": config.DEVICE_ID,
                    "distance": dist,
                    "detected": detected,
                },
                retain=False,
                qos=0,
            )
            if ok:
                self._last_dist_pub_ms = now_ms
                self._last_published_dist = dist
                self._last_published_detected = detected

    def poll(self, now_ms=None):
        """Advance MQTT state machine and process incoming messages."""
        if now_ms is None:
            now_ms = ticks_ms()

        if not self.wifi_manager.is_connected:
            if self.connected:
                self._handle_disconnect("Wi-Fi disconnected")
            return

        if not self.connected:
            if ticks_diff(now_ms, self._next_retry_ms) >= 0:
                self._connect(now_ms)
            return

        try:
            self.client.check_msg()
        except Exception as exc:
            self._handle_disconnect("MQTT socket error: {}".format(exc))
            return

        if self._status_dirty or ticks_diff(now_ms, self._last_status_pub_ms) >= config.STATUS_PUBLISH_INTERVAL_MS:
            self.publish_status(now_ms)

        self._maybe_publish_distance(now_ms)
