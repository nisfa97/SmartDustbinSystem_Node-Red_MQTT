"""ESP32 Smart Dustbin configuration constants.

Hardware pins match the existing physical prototype wiring.
No Wi-Fi credentials are stored in source code.
"""

# Device identity
DEVICE_ID = "smartdustbin-001"
DEVICE_NAME = "Smart Dustbin"

# Hardware GPIO assignments (existing prototype wiring)
LED_PIN = 26
TRIG_PIN = 2      # Kept as requested to match existing prototype wiring
ECHO_PIN = 4      # Use 5V -> 3.3V voltage divider before connecting HC-SR04 ECHO
SERVO_PIN = 13

# Servo calibration (pulse widths in microseconds for 50 Hz PWM)
# Hardware-tested safe endpoints for the assembled dustbin lid.
# Hard-clamped in servo.py so the servo arm can NEVER travel past these limits.
SERVO_FREQ_HZ = 50
SERVO_OPEN_PULSE_US = 1350    # Tested OPEN position (mapped to default 90 deg)
SERVO_CLOSED_PULSE_US = 2200  # Tested CLOSED position (mapped to default 0 deg)
SERVO_REF_CLOSE_ANGLE = 0
SERVO_REF_OPEN_ANGLE = 90

# Ultrasonic sensor settings
ULTRASONIC_TIMEOUT_US = 30000
ULTRASONIC_MIN_CM = 2.0
ULTRASONIC_MAX_CM = 400.0
ULTRASONIC_SAMPLE_INTERVAL_MS = 100
ULTRASONIC_FILTER_WINDOW = 5

# Default runtime configuration (overridden by /config.json when present)
DEFAULT_CONFIG = {
    "detection_distance": 20.0,   # cm
    "close_delay": 1.0,           # seconds
    "servo_open_angle": 90,       # degrees
    "servo_close_angle": 0,       # degrees
    "config_version": 1,
}

# Validation bounds shared across firmware, backend, and frontend
MIN_DETECTION_DISTANCE_CM = 5.0
MAX_DETECTION_DISTANCE_CM = 100.0
MIN_CLOSE_DELAY_S = 1.0
MAX_CLOSE_DELAY_S = 30.0
MIN_SERVO_ANGLE = 0
MAX_SERVO_ANGLE = 180

# Local storage file paths (on ESP32 flash)
CONFIG_FILE = "config.json"
WIFI_FILE = "wifi.json"

# Control loop interval (non-blocking tick rate)
LOOP_INTERVAL_MS = 20

# Network / provisioning defaults (used starting in Phase 3)
SETUP_AP_SSID = "SmartDustbin-Setup"
SETUP_AP_PASSWORD = ""  # Empty = open AP during initial setup
DEFAULT_MQTT_PORT = 1883
STATUS_PUBLISH_INTERVAL_MS = 15000
DISTANCE_PUBLISH_INTERVAL_MS = 750
DISTANCE_CHANGE_THRESHOLD_CM = 1.0
