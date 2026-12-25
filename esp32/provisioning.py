"""Non-blocking SoftAP Wi-Fi provisioning portal for ESP32.

Runs at http://192.168.4.1/ when no Wi-Fi credentials are saved.
Uses non-blocking sockets so local ultrasonic lid control continues working
during setup. Never logs or returns saved Wi-Fi/MQTT passwords.
"""

import network
import socket
import gc
from time import ticks_ms, ticks_diff

try:
    import ujson as json
except ImportError:
    import json

import config
import storage


def _url_decode(value):
    """Minimal application/x-www-form-urlencoded decoder."""
    out = []
    i = 0
    s = value.replace("+", " ")
    length = len(s)
    while i < length:
        ch = s[i]
        if ch == "%" and i + 2 < length:
            try:
                out.append(chr(int(s[i + 1:i + 3], 16)))
                i += 3
                continue
            except ValueError:
                pass
        out.append(ch)
        i += 1
    return "".join(out)


def _parse_form(body):
    params = {}
    for pair in body.split("&"):
        if "=" in pair:
            k, v = pair.split("=", 1)
            params[_url_decode(k)] = _url_decode(v)
    return params


def _escape_html(text):
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _build_page(networks, message="", error="", connected_ip=""):
    options_html = []
    for net in networks:
        ssid = _escape_html(net["ssid"])
        rssi = net["rssi"]
        options_html.append(
            '<option value="{}">{} ({} dBm)</option>'.format(ssid, ssid, rssi)
        )
    options_str = "\n".join(options_html) if options_html else '<option value="">No networks found</option>'

    banner = ""
    if connected_ip:
        banner = '<div class="msg ok">Connected! Device IP: <strong>{}</strong>. Setup AP will close shortly.</div>'.format(
            _escape_html(connected_ip)
        )
    elif error:
        banner = '<div class="msg err">{}</div>'.format(_escape_html(error))
    elif message:
        banner = '<div class="msg info">{}</div>'.format(_escape_html(message))

    return """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Smart Dustbin Setup</title>
<style>
body{{font-family:system-ui,-apple-system,sans-serif;background:#0f172a;color:#e2e8f0;margin:0;padding:16px}}
.card{{max-width:440px;margin:18px auto;background:#1e293b;border-radius:12px;padding:20px;box-shadow:0 8px 24px rgba(0,0,0,.35)}}
h1{{margin:0 0 6px;font-size:1.35rem}}
p.sub{{margin:0 0 16px;color:#94a3b8;font-size:.9rem}}
label{{display:block;font-size:.85rem;margin:12px 0 4px;color:#cbd5e1}}
input,select{{width:100%;box-sizing:border-box;padding:10px;border-radius:8px;border:1px solid #334155;background:#0f172a;color:#f8fafc;font-size:.95rem}}
button{{width:100%;margin-top:16px;padding:12px;border:0;border-radius:8px;background:#38bdf8;color:#0f172a;font-weight:700;font-size:1rem;cursor:pointer}}
button.sec{{background:#334155;color:#e2e8f0;margin-top:8px}}
.msg{{padding:10px 12px;border-radius:8px;margin-bottom:12px;font-size:.9rem}}
.ok{{background:#064e3b;color:#a7f3d0}}
.err{{background:#7f1d1d;color:#fecaca}}
.info{{background:#1e3a5f;color:#bae6fd}}
.sep{{border-top:1px solid #334155;margin:18px 0 6px;padding-top:10px;font-size:.8rem;color:#94a3b8;text-transform:uppercase;letter-spacing:.04em}}
</style>
</head>
<body>
<div class="card">
<h1>Smart Dustbin Wi-Fi Setup</h1>
<p class="sub">Connect <strong>{device}</strong> to your local Wi-Fi and Mosquitto broker.</p>
{banner}
<form method="POST" action="/save">
<label for="ssid_sel">Detected Networks</label>
<select id="ssid_sel" onchange="if(this.value)document.getElementById('ssid').value=this.value">
<option value="">-- Choose a network --</option>
{options}
</select>
<label for="ssid">Wi-Fi SSID</label>
<input id="ssid" name="ssid" type="text" required placeholder="Enter or select SSID">
<label for="password">Wi-Fi Password</label>
<input id="password" name="password" type="password" placeholder="Leave blank if open">
<div class="sep">Local MQTT Broker (Mosquitto)</div>
<label for="mqtt_host">Broker IP or Hostname</label>
<input id="mqtt_host" name="mqtt_host" type="text" required placeholder="e.g. 192.168.1.50">
<label for="mqtt_port">Broker Port</label>
<input id="mqtt_port" name="mqtt_port" type="number" min="1" max="65535" value="{port}">
<label for="mqtt_user">MQTT Username (optional)</label>
<input id="mqtt_user" name="mqtt_user" type="text" placeholder="Optional">
<label for="mqtt_password">MQTT Password (optional)</label>
<input id="mqtt_password" name="mqtt_password" type="password" placeholder="Optional">
<button type="submit">Save &amp; Connect</button>
</form>
<form method="GET" action="/"><button class="sec" type="submit">Rescan Networks</button></form>
</div>
</body>
</html>""".format(
        device=_escape_html(config.DEVICE_ID),
        banner=banner,
        options=options_str,
        port=config.DEFAULT_MQTT_PORT,
    )


class ProvisioningPortal:
    """Non-blocking SoftAP HTTP server for Wi-Fi and MQTT setup."""

    def __init__(self, wifi_manager, on_provisioned=None):
        self.wifi_manager = wifi_manager
        self.on_provisioned = on_provisioned
        self.ap = network.WLAN(network.AP_IF)
        self._server = None
        self.active = False

        self._networks = []
        self._pending_connect = False
        self._connect_started_ms = 0
        self._connect_timeout_ms = 18000
        self._close_ap_at_ms = None
        self._last_error = ""
        self._last_message = ""
        self._connected_ip = ""

    def scan_networks(self):
        """Scan nearby Wi-Fi networks sorted by signal strength."""
        try:
            self.wifi_manager.wlan.active(True)
            raw = self.wifi_manager.wlan.scan()
        except OSError:
            return []

        seen = {}
        for item in raw:
            try:
                ssid = item[0].decode("utf-8", "ignore").strip()
                rssi = item[3]
            except (IndexError, AttributeError):
                continue
            if not ssid:
                continue
            if ssid not in seen or rssi > seen[ssid]:
                seen[ssid] = rssi

        nets = [{"ssid": k, "rssi": v} for k, v in seen.items()]
        nets.sort(key=lambda n: n["rssi"], reverse=True)
        return nets

    def start(self):
        """Start the SoftAP and non-blocking HTTP server."""
        if self.active:
            return

        self.ap.active(True)
        if config.SETUP_AP_PASSWORD:
            self.ap.config(
                essid=config.SETUP_AP_SSID,
                password=config.SETUP_AP_PASSWORD,
                authmode=network.AUTH_WPA2_PSK,
            )
        else:
            self.ap.config(essid=config.SETUP_AP_SSID, authmode=network.AUTH_OPEN)

        self._networks = self.scan_networks()
        addr = socket.getaddrinfo("0.0.0.0", 80)[0][-1]
        self._server = socket.socket()
        self._server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._server.bind(addr)
        self._server.listen(2)
        self._server.setblocking(False)
        self.active = True
        print("[setup] AP '{}' started at http://192.168.4.1/".format(config.SETUP_AP_SSID))

    def stop(self):
        """Stop HTTP server and disable SoftAP."""
        if self._server is not None:
            try:
                self._server.close()
            except OSError:
                pass
            self._server = None
        try:
            self.ap.active(False)
        except OSError:
            pass
        self.active = False
        print("[setup] Provisioning AP stopped.")

    def _send_response(self, conn, status_code, content_type, body):
        payload = body.encode("utf-8") if isinstance(body, str) else body
        header = (
            "HTTP/1.1 {}\r\n"
            "Content-Type: {}\r\n"
            "Content-Length: {}\r\n"
            "Connection: close\r\n\r\n"
        ).format(status_code, content_type, len(payload))
        try:
            conn.send(header.encode("utf-8"))
            conn.send(payload)
        except OSError:
            pass

    def _handle_client(self, conn, now_ms):
        try:
            conn.settimeout(1.0)
            req = conn.recv(2048)
            if not req:
                return
            text = req.decode("utf-8", "ignore")
            lines = text.split("\r\n")
            if not lines:
                return
            parts = lines[0].split(" ")
            if len(parts) < 2:
                return
            method, path = parts[0], parts[1].split("?", 1)[0]

            if method == "GET" and path == "/status":
                status_obj = {
                    "connecting": self._pending_connect,
                    "connected": bool(self._connected_ip),
                    "ip": self._connected_ip,
                    "error": self._last_error,
                }
                self._send_response(conn, "200 OK", "application/json", json.dumps(status_obj))
                return

            if method == "POST" and path == "/save":
                body = text.split("\r\n\r\n", 1)[1] if "\r\n\r\n" in text else ""
                form = _parse_form(body)
                ssid = form.get("ssid", "").strip()
                password = form.get("password", "")
                mqtt_host = form.get("mqtt_host", "").strip()
                mqtt_user = form.get("mqtt_user", "").strip()
                mqtt_password = form.get("mqtt_password", "")
                try:
                    mqtt_port = int(form.get("mqtt_port", config.DEFAULT_MQTT_PORT))
                except ValueError:
                    mqtt_port = -1

                if not ssid:
                    self._last_error = "Wi-Fi SSID is required."
                elif not mqtt_host:
                    self._last_error = "MQTT broker IP/hostname is required."
                elif mqtt_port < 1 or mqtt_port > 65535:
                    self._last_error = "MQTT port must be between 1 and 65535."
                else:
                    creds = {
                        "ssid": ssid,
                        "password": password,
                        "mqtt_host": mqtt_host,
                        "mqtt_port": mqtt_port,
                        "mqtt_user": mqtt_user,
                        "mqtt_password": mqtt_password,
                    }
                    if storage.save_wifi_credentials(creds):
                        self._last_error = ""
                        self._last_message = "Credentials saved. Connecting to '{}'...".format(ssid)
                        self.wifi_manager.set_credentials(creds)
                        self.wifi_manager.start_connect(now_ms)
                        self._pending_connect = True
                        self._connect_started_ms = now_ms
                    else:
                        self._last_error = "Failed to save credentials to flash."

                html = _build_page(
                    self._networks,
                    message=self._last_message,
                    error=self._last_error,
                    connected_ip=self._connected_ip,
                )
                self._send_response(conn, "200 OK", "text/html; charset=utf-8", html)
                return

            # Default route: scan fresh list on GET /
            if method == "GET" and path == "/":
                self._networks = self.scan_networks()
            html = _build_page(
                self._networks,
                message=self._last_message,
                error=self._last_error,
                connected_ip=self._connected_ip,
            )
            self._send_response(conn, "200 OK", "text/html; charset=utf-8", html)
        except OSError:
            pass
        finally:
            try:
                conn.close()
            except OSError:
                pass
            gc.collect()

    def poll(self, now_ms=None):
        """Service incoming HTTP clients and track connection progress."""
        if not self.active:
            return
        if now_ms is None:
            now_ms = ticks_ms()

        # Check pending STA connection
        if self._pending_connect:
            if self.wifi_manager.is_connected:
                self._pending_connect = False
                self._connected_ip = self.wifi_manager.ip_address or ""
                self._last_error = ""
                self._close_ap_at_ms = now_ms + 5000
                print("[setup] Provisioning complete! IP: {}".format(self._connected_ip))
            elif ticks_diff(now_ms, self._connect_started_ms) >= self._connect_timeout_ms:
                self._pending_connect = False
                self._last_error = self.wifi_manager.get_error_message()
                self._last_message = ""
                print("[setup] Connection failed: {}".format(self._last_error))

        # Disable AP after confirmation grace period
        if self._close_ap_at_ms is not None and ticks_diff(now_ms, self._close_ap_at_ms) >= 0:
            self._close_ap_at_ms = None
            self.stop()
            if self.on_provisioned is not None:
                self.on_provisioned()
            return

        # Non-blocking accept
        try:
            conn, _ = self._server.accept()
        except OSError:
            return

        self._handle_client(conn, now_ms)
