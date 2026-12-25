"""Smart Dustbin System - ESP32 main entry point (Phase 3: Autonomous + Wi-Fi + MQTT).

Core guarantee:
  Automatic ultrasonic lid control ALWAYS runs locally in the non-blocking
  loop — even during Wi-Fi provisioning, Wi-Fi loss, or MQTT loss.

To clear saved Wi-Fi credentials from the serial REPL (since this prototype
has no physical reset button), run:
    import main; main.reset_wifi()
and reset the ESP32.
"""

import machine
from time import sleep_ms, ticks_ms, ticks_diff

import config
import storage
from ultrasonic import UltrasonicSensor
from servo import LidServo
from led import StatusLED
from controller import DustbinController
from wifi_manager import WiFiManager
from provisioning import ProvisioningPortal
from mqtt_manager import MQTTManager


def reset_wifi(reboot=True):
    """Clear saved Wi-Fi/MQTT credentials so next boot starts SmartDustbin-Setup AP."""
    deleted = storage.delete_wifi_credentials()
    print("[setup] Saved Wi-Fi credentials cleared ({}).".format(deleted))
    if reboot:
        machine.reset()


def main():
    print("Starting {} ({})...".format(config.DEVICE_NAME, config.DEVICE_ID))

    cfg = storage.load_config()
    print(
        "Loaded config v{}: distance={}cm, delay={}s, open={}deg, close={}deg".format(
            cfg["config_version"],
            cfg["detection_distance"],
            cfg["close_delay"],
            cfg["servo_open_angle"],
            cfg["servo_close_angle"],
        )
    )

    sensor = UltrasonicSensor()
    servo = LidServo(
        open_angle=cfg["servo_open_angle"],
        close_angle=cfg["servo_close_angle"],
    )
    led = StatusLED()

    mqtt_mgr = None

    def on_event(event_type, mode, lid_state, description):
        print("[{}] mode={} lid={} | {}".format(event_type, mode, lid_state, description))
        if mqtt_mgr is not None:
            mqtt_mgr.mark_status_dirty()

    controller = DustbinController(sensor, servo, led, cfg=cfg, event_callback=on_event)

    creds = storage.load_wifi_credentials()

    def on_wifi_disconnect(reason):
        controller.enter_failsafe(reason)
        if mqtt_mgr is not None:
            mqtt_mgr.poll(ticks_ms())

    def on_wifi_connect(ip_addr):
        print("[main] Network ready at {}".format(ip_addr))
        if mqtt_mgr is not None:
            mqtt_mgr.mark_status_dirty()

    wifi_mgr = WiFiManager(
        creds=creds,
        on_connect=on_wifi_connect,
        on_disconnect=on_wifi_disconnect,
    )
    mqtt_mgr = MQTTManager(controller, wifi_mgr)
    mqtt_mgr.configure(creds)

    def on_provisioned():
        updated_creds = storage.load_wifi_credentials()
        mqtt_mgr.configure(updated_creds)
        mqtt_mgr.mark_status_dirty()

    portal = ProvisioningPortal(wifi_mgr, on_provisioned=on_provisioned)

    if creds is None:
        print("[setup] No saved Wi-Fi credentials found. Launching provisioning AP...")
        portal.start()
    else:
        print("[wifi] Found saved SSID '{}'. Starting non-blocking connect...".format(creds["ssid"]))
        wifi_mgr.start_connect()

    last_log_ms = ticks_ms()

    try:
        while True:
            now_ms = ticks_ms()

            # 1. Always run local autonomous lid control first (highest priority)
            controller.update(now_ms)

            # 2. Service Wi-Fi provisioning portal if active
            if portal.active:
                portal.poll(now_ms)
            else:
                # 3. Otherwise maintain STA Wi-Fi and MQTT supervision
                wifi_mgr.poll(now_ms)
                mqtt_mgr.poll(now_ms)

            # 4. Periodic serial diagnostic heartbeat (every 5 seconds)
            if ticks_diff(now_ms, last_log_ms) >= 5000:
                last_log_ms = now_ms
                dist_str = "{:.1f} cm".format(controller.distance) if controller.distance is not None else "no echo"
                print(
                    "[status] state={} lid={} led={} dist={} det={} wifi={} mqtt={}".format(
                        controller.effective_state,
                        controller.lid_state,
                        "ON" if controller.led.is_on else "OFF",
                        dist_str,
                        controller.detected,
                        wifi_mgr.is_connected,
                        mqtt_mgr.connected,
                    )
                )

            sleep_ms(config.LOOP_INTERVAL_MS)
    except KeyboardInterrupt:
        print("Stopped by user.")
    finally:
        if portal.active:
            portal.stop()
        servo.deinit()


if __name__ == "__main__":
    main()
