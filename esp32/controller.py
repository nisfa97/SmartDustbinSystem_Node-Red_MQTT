"""Non-blocking Smart Dustbin state machine and control logic.

Supports:
- AUTO: Local ultrasonic sensing + configurable close delay
- AUTO_OVERRIDE: Temporary manual lid control while staying in AUTO mode
- MANUAL: Exclusive manual lid control (automatic sensing paused)

Network layers (Wi-Fi/MQTT) interact through public command methods and
enter_failsafe(). Automatic operation never depends on the network.
"""

from time import ticks_ms, ticks_diff

import config
import storage


MODE_AUTO = "AUTO"
MODE_MANUAL = "MANUAL"
VALID_MODES = (MODE_AUTO, MODE_MANUAL)
VALID_LID_ACTIONS = ("OPEN", "CLOSE")
VALID_OVERRIDE_ACTIONS = ("OPEN", "CLOSE", "RELEASE")


class DustbinController:
    """Authoritative local controller for lid, LED, mode, and config."""

    def __init__(self, sensor, servo, led, cfg=None, event_callback=None):
        self.sensor = sensor
        self.servo = servo
        self.led = led
        self.event_callback = event_callback

        self.cfg = dict(cfg if cfg is not None else config.DEFAULT_CONFIG)
        self.servo.set_angles(
            self.cfg["servo_open_angle"],
            self.cfg["servo_close_angle"],
        )

        # Operating state (always boots safely in AUTO, lid closed)
        self.mode = MODE_AUTO
        self.manual_override = False
        self.lid_state = "CLOSED"
        self.detected = False
        self.distance = None

        # Non-blocking timers
        self._last_sample_ms = ticks_ms() - config.ULTRASONIC_SAMPLE_INTERVAL_MS
        self._close_timer_start_ms = None

        # Ensure physical outputs match initial state
        self.servo.close_lid(force=True)
        self.led.off()

    @property
    def effective_state(self):
        if self.mode == MODE_MANUAL:
            return "MANUAL"
        if self.manual_override:
            return "AUTO_OVERRIDE"
        return "AUTO"

    def _emit_event(self, event_type, description):
        if self.event_callback is not None:
            try:
                self.event_callback(event_type, self.mode, self.lid_state, description)
            except Exception as exc:
                print("[controller] event callback error: {}".format(exc))

    def _set_lid(self, target_state, reason):
        if target_state == "OPEN":
            if self.lid_state != "OPEN":
                self.servo.open_lid()
                self.led.on()
                self.lid_state = "OPEN"
                self._emit_event("LID_OPEN", reason)
                return True
        elif target_state == "CLOSED":
            if self.lid_state != "CLOSED":
                self.servo.close_lid()
                self.led.off()
                self.lid_state = "CLOSED"
                self._emit_event("LID_CLOSE", reason)
                return True
        return False

    def update(self, now_ms=None):
        """Run one non-blocking control tick. Call frequently from main loop."""
        if now_ms is None:
            now_ms = ticks_ms()

        # 1. Sample ultrasonic sensor at configured interval
        if ticks_diff(now_ms, self._last_sample_ms) >= config.ULTRASONIC_SAMPLE_INTERVAL_MS:
            self._last_sample_ms = now_ms
            dist = self.sensor.read_filtered()
            self.distance = dist
            if dist is not None:
                self.detected = dist <= self.cfg["detection_distance"]
            else:
                self.detected = False

        # 2. Automatic decision logic only runs in AUTO without active override
        if self.mode != MODE_AUTO or self.manual_override:
            self._close_timer_start_ms = None
            return

        if self.detected:
            # Object present: open lid if closed and cancel/reset close countdown
            self._close_timer_start_ms = None
            self._set_lid("OPEN", "Automatic lid opening (object detected)")
        else:
            # Clear area: start close delay if lid is currently open
            if self.lid_state == "OPEN":
                if self._close_timer_start_ms is None:
                    self._close_timer_start_ms = now_ms
                else:
                    delay_ms = int(self.cfg["close_delay"] * 1000)
                    if ticks_diff(now_ms, self._close_timer_start_ms) >= delay_ms:
                        self._close_timer_start_ms = None
                        self._set_lid("CLOSED", "Automatic lid closing (delay elapsed)")
            else:
                self._close_timer_start_ms = None

    def set_mode(self, new_mode):
        """Switch between AUTO and MANUAL modes cleanly."""
        if not isinstance(new_mode, str):
            return False, "Mode must be a string"
        mode = new_mode.upper()
        if mode not in VALID_MODES:
            return False, "Invalid mode: {}".format(new_mode)

        prev_mode = self.mode
        prev_override = self.manual_override

        self.mode = mode
        # Switching modes always clears any incompatible manual override
        self.manual_override = False
        self._close_timer_start_ms = None

        if mode == MODE_AUTO and self.lid_state == "OPEN" and not self.detected:
            # Smooth transition: apply close delay instead of slamming shut
            self._close_timer_start_ms = ticks_ms()

        if prev_mode != mode or prev_override:
            self._emit_event(
                "MODE_CHANGED",
                "Mode changed from {} to {}".format(prev_mode, mode),
            )
        return True, "Mode set to {}".format(mode)

    def command_lid(self, action):
        """Handle manual Open/Close command.

        - In MANUAL mode: moves lid directly and holds position.
        - In AUTO mode: activates temporary AUTO_OVERRIDE without changing mode.
        """
        if not isinstance(action, str):
            return False, "Action must be a string"
        act = action.upper()
        if act not in VALID_LID_ACTIONS:
            return False, "Invalid lid action: {}".format(action)

        target_state = "OPEN" if act == "OPEN" else "CLOSED"
        self._close_timer_start_ms = None

        if self.mode == MODE_AUTO:
            was_override = self.manual_override
            self.manual_override = True
            if not was_override:
                self._emit_event(
                    "OVERRIDE_ACTIVATED",
                    "Manual override activated ({})".format(target_state),
                )
            self._set_lid(target_state, "Manual override lid {}".format(target_state.lower()))
            return True, "AUTO_OVERRIDE set to {}".format(target_state)

        # MANUAL mode
        self._set_lid(target_state, "Manual lid {}".format(target_state.lower()))
        return True, "Manual lid {}".format(target_state)

    def command_override(self, action):
        """Handle override commands: OPEN, CLOSE, or RELEASE."""
        if not isinstance(action, str):
            return False, "Override action must be a string"
        act = action.upper()
        if act not in VALID_OVERRIDE_ACTIONS:
            return False, "Invalid override action: {}".format(action)

        if act == "RELEASE":
            if self.mode != MODE_AUTO:
                # Safely return to AUTO without slamming lid shut
                return self.set_mode(MODE_AUTO)
            if self.manual_override:
                self.manual_override = False
                self._close_timer_start_ms = None
                if self.lid_state == "OPEN" and not self.detected:
                    self._close_timer_start_ms = ticks_ms()
                self._emit_event(
                    "OVERRIDE_RELEASED",
                    "Returned to automatic sensor control",
                )
            return True, "Returned to AUTO control"

        if self.mode != MODE_AUTO:
            return False, "Override is only valid in AUTO mode"

        return self.command_lid(act)

    def enter_failsafe(self, reason="Network disconnected"):
        """Fail-safe fallback on Wi-Fi or MQTT disconnection.

        Clears override and forces AUTO mode without immediately closing the lid.
        """
        changed = self.mode != MODE_AUTO or self.manual_override
        self.mode = MODE_AUTO
        self.manual_override = False

        if self.lid_state == "OPEN" and not self.detected:
            # Keep lid open for the remaining close delay instead of slamming shut
            if self._close_timer_start_ms is None:
                self._close_timer_start_ms = ticks_ms()
        else:
            self._close_timer_start_ms = None

        if changed:
            self._emit_event("FAILSAFE_AUTO", "Forced AUTO mode: {}".format(reason))
        return changed

    def apply_config(self, new_cfg, persist=True, require_newer_version=False):
        """Validate, apply, and optionally save configuration without reboot."""
        if not isinstance(new_cfg, dict):
            return False, "Config payload must be an object"

        if require_newer_version and "config_version" in new_cfg:
            try:
                incoming_ver = int(new_cfg["config_version"])
            except (ValueError, TypeError):
                return False, "Invalid config_version"
            if incoming_ver <= int(self.cfg.get("config_version", 0)):
                return False, "IGNORED_STALE"

        validated, err = storage.validate_config(new_cfg, base=self.cfg)
        if err is not None:
            return False, err

        self.cfg = validated
        self.servo.set_angles(
            validated["servo_open_angle"],
            validated["servo_close_angle"],
        )

        # Re-apply current physical lid position to updated angle calibration
        if self.lid_state == "OPEN":
            self.servo.open_lid(force=True)
        else:
            self.servo.close_lid(force=True)

        if persist:
            ok, save_err = storage.save_config(validated)
            if not ok:
                return False, save_err

        self._emit_event(
            "CONFIG_UPDATED",
            "Config v{} applied (dist={}cm, delay={}s)".format(
                validated["config_version"],
                validated["detection_distance"],
                validated["close_delay"],
            ),
        )
        return True, "Configuration applied"

    def get_status(self, wifi_connected=False, mqtt_connected=False):
        """Build authoritative status payload dictionary."""
        return {
            "device_id": config.DEVICE_ID,
            "mode": self.mode,
            "manual_override": self.manual_override,
            "effective_state": self.effective_state,
            "lid_state": self.lid_state,
            "led_state": self.led.is_on,
            "distance": self.distance,
            "detected": self.detected,
            "close_delay": self.cfg["close_delay"],
            "detection_distance": self.cfg["detection_distance"],
            "servo_open_angle": self.cfg["servo_open_angle"],
            "servo_close_angle": self.cfg["servo_close_angle"],
            "config_version": self.cfg["config_version"],
            "wifi_connected": bool(wifi_connected),
            "mqtt_connected": bool(mqtt_connected),
        }
