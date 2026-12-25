"""Non-blocking Wi-Fi station manager with automatic reconnection.

Never hardcodes or logs Wi-Fi passwords.
"""

import network
from time import ticks_ms, ticks_diff


_BACKOFF_SCHEDULE_MS = (2000, 5000, 10000, 20000, 30000)


class WiFiManager:
    """Manages ESP32 STA connection without blocking the control loop."""

    def __init__(self, creds=None, on_connect=None, on_disconnect=None):
        self.wlan = network.WLAN(network.STA_IF)
        self.creds = creds
        self.on_connect = on_connect
        self.on_disconnect = on_disconnect

        self._was_connected = False
        self._attempt_active = False
        self._attempt_start_ms = 0
        self._next_retry_ms = 0
        self._backoff_idx = 0
        self._connect_timeout_ms = 15000

    def set_credentials(self, creds):
        """Update credentials and trigger a fresh connection attempt."""
        self.creds = creds
        self._backoff_idx = 0
        self._next_retry_ms = 0
        self._attempt_active = False

    def clear_credentials(self):
        """Disconnect and clear in-memory credentials."""
        self.creds = None
        self._attempt_active = False
        if self._was_connected:
            self._was_connected = False
            if self.on_disconnect is not None:
                self.on_disconnect("Wi-Fi credentials cleared")
        try:
            self.wlan.disconnect()
        except OSError:
            pass

    @property
    def is_connected(self):
        try:
            return bool(self.wlan.active() and self.wlan.isconnected())
        except OSError:
            return False

    @property
    def ip_address(self):
        if not self.is_connected:
            return None
        try:
            return self.wlan.ifconfig()[0]
        except OSError:
            return None

    def get_status_code(self):
        """Return MicroPython WLAN status constant if available."""
        try:
            return self.wlan.status()
        except OSError:
            return -1

    def get_error_message(self):
        """Map ESP32 MicroPython WLAN status codes to readable messages."""
        status = self.get_status_code()
        if status == getattr(network, "STAT_WRONG_PASSWORD", 202):
            return "Incorrect Wi-Fi password"
        if status == getattr(network, "STAT_NO_AP_FOUND", 201):
            return "Wi-Fi network not found"
        if status == getattr(network, "STAT_CONNECT_FAIL", 203):
            return "Connection failed"
        if status == getattr(network, "STAT_ASSOC_FAIL", 204):
            return "Association failed"
        return "Could not connect to Wi-Fi network (status {})".format(status)

    def start_connect(self, now_ms=None):
        """Initiate a non-blocking Wi-Fi STA connection attempt."""
        if not self.creds or not self.creds.get("ssid"):
            return False

        if now_ms is None:
            now_ms = ticks_ms()

        try:
            self.wlan.active(True)
            if self.wlan.isconnected():
                return True
            print("[wifi] Connecting to SSID '{}'...".format(self.creds["ssid"]))
            self.wlan.connect(self.creds["ssid"], self.creds.get("password", ""))
            self._attempt_active = True
            self._attempt_start_ms = now_ms
            return True
        except OSError as exc:
            print("[wifi] Connect error: {}".format(exc))
            self._schedule_retry(now_ms)
            return False

    def _schedule_retry(self, now_ms):
        delay = _BACKOFF_SCHEDULE_MS[min(self._backoff_idx, len(_BACKOFF_SCHEDULE_MS) - 1)]
        self._backoff_idx = min(self._backoff_idx + 1, len(_BACKOFF_SCHEDULE_MS) - 1)
        self._next_retry_ms = now_ms + delay
        self._attempt_active = False

    def poll(self, now_ms=None):
        """Advance Wi-Fi state machine. Must be called frequently from main loop."""
        if now_ms is None:
            now_ms = ticks_ms()

        connected = self.is_connected

        if connected:
            self._attempt_active = False
            self._backoff_idx = 0
            if not self._was_connected:
                self._was_connected = True
                print("[wifi] Connected. IP: {}".format(self.ip_address))
                if self.on_connect is not None:
                    self.on_connect(self.ip_address)
            return True

        # Detect loss of existing connection
        if self._was_connected:
            self._was_connected = False
            print("[wifi] Disconnected.")
            self._schedule_retry(now_ms)
            if self.on_disconnect is not None:
                self.on_disconnect("Wi-Fi disconnected")

        if not self.creds or not self.creds.get("ssid"):
            return False

        # Handle active attempt timeout
        if self._attempt_active:
            if ticks_diff(now_ms, self._attempt_start_ms) >= self._connect_timeout_ms:
                print("[wifi] Connection attempt timed out: {}".format(self.get_error_message()))
                try:
                    self.wlan.disconnect()
                except OSError:
                    pass
                self._schedule_retry(now_ms)
            return False

        # Retry after backoff delay
        if ticks_diff(now_ms, self._next_retry_ms) >= 0:
            self.start_connect(now_ms)

        return False
