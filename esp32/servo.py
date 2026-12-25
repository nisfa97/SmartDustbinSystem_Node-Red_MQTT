"""Servo motor driver with configurable angle-to-pulse calibration."""

from machine import Pin, PWM

import config


class LidServo:
    """Controls the dustbin lid servo without redundant PWM writes."""

    def __init__(
        self,
        pin=config.SERVO_PIN,
        freq=config.SERVO_FREQ_HZ,
        open_pulse_us=config.SERVO_OPEN_PULSE_US,
        closed_pulse_us=config.SERVO_CLOSED_PULSE_US,
        open_angle=config.DEFAULT_CONFIG["servo_open_angle"],
        close_angle=config.DEFAULT_CONFIG["servo_close_angle"],
    ):
        self._pwm = PWM(Pin(pin), freq=freq)
        self.open_pulse_us = open_pulse_us
        self.closed_pulse_us = closed_pulse_us
        self._safe_min_pulse_us = min(open_pulse_us, closed_pulse_us)
        self._safe_max_pulse_us = max(open_pulse_us, closed_pulse_us)
        self.open_angle = open_angle
        self.close_angle = close_angle
        self.current_angle = None
        self.current_pulse_us = None
        self.lid_state = "CLOSED"

    def set_angles(self, open_angle, close_angle):
        """Update configurable open/close angles (validated 0..180)."""
        self.open_angle = self._validate_angle(open_angle)
        self.close_angle = self._validate_angle(close_angle)

    def _validate_angle(self, angle):
        val = int(angle)
        if val < config.MIN_SERVO_ANGLE or val > config.MAX_SERVO_ANGLE:
            raise ValueError(
                "Servo angle must be between {} and {}".format(
                    config.MIN_SERVO_ANGLE, config.MAX_SERVO_ANGLE
                )
            )
        return val

    def angle_to_pulse_us(self, angle):
        """Map angle onto the tested [closed_pulse_us, open_pulse_us] range.

        Default mapping:
          0 deg  -> 2500 us (CLOSED)
          90 deg -> 1350 us (OPEN)

        Output is strictly clamped to [_safe_min_pulse_us, _safe_max_pulse_us]
        so the servo arm cannot over-travel past tested mechanical limits.
        """
        val = self._validate_angle(angle)
        ref_min = config.SERVO_REF_CLOSE_ANGLE
        ref_max = config.SERVO_REF_OPEN_ANGLE
        t = (val - ref_min) / float(ref_max - ref_min)
        if t < 0.0:
            t = 0.0
        elif t > 1.0:
            t = 1.0
        pulse = int(round(self.closed_pulse_us + t * (self.open_pulse_us - self.closed_pulse_us)))
        return max(self._safe_min_pulse_us, min(self._safe_max_pulse_us, pulse))

    def set_pulse_us(self, pulse_us):
        """Move servo directly using pulse width in microseconds (hard-clamped)."""
        pulse = int(pulse_us)
        if pulse < self._safe_min_pulse_us or pulse > self._safe_max_pulse_us:
            raise ValueError(
                "Pulse width {} us outside safe mechanical range ({}-{} us)".format(
                    pulse, self._safe_min_pulse_us, self._safe_max_pulse_us
                )
            )
        if self.current_pulse_us == pulse:
            return False
        self._pwm.duty_ns(pulse * 1000)
        self.current_pulse_us = pulse
        return True

    def set_angle(self, angle, force=False):
        """Move servo to the requested angle if not already there."""
        val = self._validate_angle(angle)
        if not force and self.current_angle == val:
            return False
        pulse = self.angle_to_pulse_us(val)
        self._pwm.duty_ns(pulse * 1000)
        self.current_angle = val
        self.current_pulse_us = pulse
        return True

    def open_lid(self, force=False):
        moved = self.set_angle(self.open_angle, force=force)
        self.lid_state = "OPEN"
        return moved

    def close_lid(self, force=False):
        moved = self.set_angle(self.close_angle, force=force)
        self.lid_state = "CLOSED"
        return moved

    def deinit(self):
        """Release PWM hardware resources."""
        self._pwm.deinit()
