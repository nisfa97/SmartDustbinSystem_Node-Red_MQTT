# Hardware Setup & Wiring

## GPIO Assignment (Matches Assembled Prototype)

| Component | ESP32 GPIO | Direction / Signal | Notes |
|---|---:|---|---|
| **HC-SR04 TRIG** | `GPIO 2` | Output (3.3V) | Kept to match the existing assembled prototype wiring. |
| **HC-SR04 ECHO** | `GPIO 4` | Input (3.3V max) | **Requires 5V → 3.3V voltage divider** (e.g., `1 kΩ` + `2 kΩ`). |
| **Servo Signal** | `GPIO 13` | Output (PWM 50 Hz) | Hard-clamped to `1350 µs` (OPEN) – `2500 µs` (CLOSED). |
| **Blue LED** | `GPIO 26` | Output (3.3V) | Use `220 Ω – 330 Ω` series resistor to GND. |

*(No physical Wi-Fi reset button is wired on this printed prototype; Wi-Fi reset is available via serial REPL.)*

## Wiring Diagram

```text
 External 5V-6V Supply
  (+) -------------------> Servo VCC (Red)
  (-) ----+--------------> Servo GND (Brown/Black)
          |
          |                +---------------+
 Common   |                | ESP32         |
  GND ----+----------------+ GND           |
          |                |               |
          |                | GPIO 13 ------+---> Servo Signal (Orange/Yellow)
          |   [220-330 Ω]  |               |
          +----|<|---------+ GPIO 26       | (Blue LED)
          |                |               |
          |                | GPIO 2 -------+---> HC-SR04 TRIG
          |  +-- 2kΩ --+   |               |
          +--+ (GND)   +---+ GPIO 4 <------+--[1kΩ]-- HC-SR04 ECHO (5V)
             +---------+   | 5V (VIN) -----+---> HC-SR04 VCC
                           +---------------+
```

## Electrical Safety & Servo Protection

- Do **not** power the servo from the ESP32 `3.3V` pin.
- Always share a **common ground** between the external servo supply, ESP32, and HC-SR04.
- Verify the HC-SR04 Echo divider outputs ~`3.3 V` before connecting to `GPIO 4`.
- Tested safe mechanical servo limits are locked in `esp32/config.py`:
  - `SERVO_OPEN_PULSE_US = 1350` (default `90°`)
  - `SERVO_CLOSED_PULSE_US = 2500` (default `0°`)
  - `servo.py` strictly clamps all pulse outputs to `[1350, 2500] µs`.
