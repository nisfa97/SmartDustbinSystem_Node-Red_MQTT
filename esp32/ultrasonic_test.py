"""Standalone HC-SR04 ultrasonic sensor test script."""

from time import sleep

from ultrasonic import UltrasonicSensor


def main():
    sensor = UltrasonicSensor()
    print("Reading HC-SR04 (raw and median-filtered). Press Ctrl+C to stop.")
    try:
        while True:
            filtered = sensor.read_filtered()
            raw = sensor.last_raw_distance
            raw_str = "{:.1f} cm".format(raw) if raw is not None else "no echo"
            flt_str = "{:.1f} cm".format(filtered) if filtered is not None else "no echo"
            print("raw={} | filtered={} | errors={}".format(raw_str, flt_str, sensor.error_count))
            sleep(0.3)
    except KeyboardInterrupt:
        print("Stopped.")


if __name__ == "__main__":
    main()
