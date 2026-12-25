"""HC-SR04 ultrasonic distance sensor driver with median filtering."""

from machine import Pin, time_pulse_us
from time import sleep_us

import config


class UltrasonicSensor:
    """Non-blocking-friendly HC-SR04 wrapper with noise/spike filtering."""

    def __init__(
        self,
        trig_pin=config.TRIG_PIN,
        echo_pin=config.ECHO_PIN,
        timeout_us=config.ULTRASONIC_TIMEOUT_US,
        min_cm=config.ULTRASONIC_MIN_CM,
        max_cm=config.ULTRASONIC_MAX_CM,
        window_size=config.ULTRASONIC_FILTER_WINDOW,
    ):
        self.trig = Pin(trig_pin, Pin.OUT)
        self.echo = Pin(echo_pin, Pin.IN)
        self.trig.value(0)

        self.timeout_us = timeout_us
        self.min_cm = min_cm
        self.max_cm = max_cm
        self.window_size = max(1, window_size)

        self._samples = []
        self._consecutive_errors = 0
        self.last_raw_distance = None
        self.last_filtered_distance = None

    def read_raw(self):
        """Take one HC-SR04 measurement in cm. Returns None on timeout/invalid."""
        self.trig.value(0)
        sleep_us(2)
        self.trig.value(1)
        sleep_us(10)
        self.trig.value(0)

        try:
            duration = time_pulse_us(self.echo, 1, self.timeout_us)
        except OSError:
            self._consecutive_errors += 1
            self.last_raw_distance = None
            return None

        if duration <= 0:
            self._consecutive_errors += 1
            self.last_raw_distance = None
            return None

        distance = (duration * 0.0343) / 2.0
        if distance < self.min_cm or distance > self.max_cm:
            self._consecutive_errors += 1
            self.last_raw_distance = None
            return None

        self._consecutive_errors = 0
        self.last_raw_distance = round(distance, 1)
        return self.last_raw_distance

    def read_filtered(self):
        """Take a reading and return the rolling median distance in cm."""
        raw = self.read_raw()
        if raw is not None:
            self._samples.append(raw)
            if len(self._samples) > self.window_size:
                self._samples.pop(0)
        elif self._consecutive_errors >= self.window_size:
            # Clear stale samples only after sustained timeouts/out-of-range reads
            self._samples = []
            self.last_filtered_distance = None
            return None

        if not self._samples:
            return None

        ordered = sorted(self._samples)
        mid = len(ordered) // 2
        if len(ordered) % 2 == 1:
            median = ordered[mid]
        else:
            median = (ordered[mid - 1] + ordered[mid]) / 2.0

        self.last_filtered_distance = round(median, 1)
        return self.last_filtered_distance

    @property
    def error_count(self):
        return self._consecutive_errors
