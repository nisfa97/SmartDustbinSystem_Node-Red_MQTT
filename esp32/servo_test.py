"""Standalone servo lid test using the safe tested pulse limits."""

from time import sleep

import config
from servo import LidServo


def main():
    servo = LidServo()
    try:
        print("Safe tested pulse limits:")
        print("  OPEN  ({} deg) -> {} us".format(
            servo.open_angle, servo.angle_to_pulse_us(servo.open_angle)
        ))
        print("  CLOSE ({} deg) -> {} us".format(
            servo.close_angle, servo.angle_to_pulse_us(servo.close_angle)
        ))

        print("Moving to OPEN...")
        servo.open_lid(force=True)
        sleep(3)

        print("Moving to CLOSED...")
        servo.close_lid(force=True)
        sleep(3)

        print("Done.")
    finally:
        servo.deinit()


if __name__ == "__main__":
    main()
