"""Blue LED indicator driver."""

from machine import Pin

import config


class StatusLED:
    """Indicates lid state: ON when lid is open, OFF when closed."""

    def __init__(self, pin=config.LED_PIN):
        self._pin = Pin(pin, Pin.OUT)
        self._state = False
        self._pin.value(0)

    def on(self):
        if not self._state:
            self._pin.value(1)
            self._state = True

    def off(self):
        if self._state:
            self._pin.value(0)
            self._state = False

    def set(self, is_on):
        if is_on:
            self.on()
        else:
            self.off()

    @property
    def is_on(self):
        return self._state
